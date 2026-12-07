"""Synchronous, source-bound planning feedback; no model or extraction job channel."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from .experience_context import project_context
from .experience_store import (
    admission_inner,
    consume_environment_inner,
    ensure_schema,
    environment_inner,
    reset_inner,
    table_exists,
)
from .experience_types import (
    ExperienceItem,
    ExperienceObservation,
    ExperienceOperation,
    ExperienceSnapshot,
    ExperienceSource,
)

SHANGHAI = ZoneInfo("Asia/Shanghai")
MAX_OBSERVATIONS = 1000
MAX_ITEMS = 200
MAX_OPERATIONS = 10_000
MAX_SOURCES = 500


class ExperienceError(RuntimeError):
    """Only fixed public descriptions cross the API boundary."""

    def __init__(self, status_code, code, detail):
        super().__init__(detail)
        self.status_code = self.status = status_code
        self.code, self.detail = code, detail


def _digest(value):
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
        ).encode()
    ).hexdigest()


def _time(value):
    result = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("Timezone required")
    return result.astimezone(UTC)


class ExperienceService:
    def __init__(self, memory_store, focus_service, *, clock=None, feature_enabled=True):
        self.store, self.focus = memory_store, focus_service
        self.connection = memory_store.connection
        self.clock = clock or (lambda: datetime.now(UTC))
        self.feature_enabled = bool(feature_enabled)
        self.store._experience_clock = self._now
        with self._transaction():
            ensure_schema(self.connection)
            environment_inner(self.connection, self.feature_enabled, self._now().isoformat())

    @contextmanager
    def _transaction(self):
        try:
            # Some planner projections already own the same history transaction.
            with self.store.lock:
                if self.connection.in_transaction:
                    yield
                else:
                    with self.store._transaction():
                        yield
        except sqlite3.Error as exc:
            raise ExperienceError(
                500, "EXPERIENCE_FAILED", "规划经验暂时无法核对，请稍后重试原操作。"
            ) from exc

    def _rows(self, sql, values=()):
        return self.store._execute(sql, values).fetchall()

    def _one(self, sql, values=()):
        return self.store._execute(sql, values).fetchone()

    def _now(self):
        return _time(self.clock())

    def _state(self, user_id):
        self.connection.execute(
            "INSERT OR IGNORE INTO experience_state(user_id) VALUES(?)", (user_id,)
        )
        consume_environment_inner(self.connection, user_id)
        return self._one("SELECT * FROM experience_state WHERE user_id=?", (user_id,))

    def _memory_enabled(self, user_id):
        state = self.store._state(user_id)
        return bool(self.feature_enabled and state and state["enabled"])

    def _has_sources(self):
        return all(
            table_exists(self.connection, table)
            for table in ("planning_tasks", "focus_records", "plans", "plan_milestones")
        )

    def _source(self, user_id, record_id, state, now):
        if not state["cutoff"] or not self._has_sources():
            return None
        row = self._one(
            "SELECT r.record_id,r.task_id,r.revision AS record_revision,r.created_at AS "
            "record_created,r.state,r.payload_json,t.* FROM focus_records r JOIN planning_tasks t "
            "ON t.user_id=r.user_id AND t.task_id=r.task_id WHERE r.user_id=? AND r.record_id=? "
            "AND r.state='ended'",
            (user_id, record_id),
        )
        if row is None:
            return None
        try:
            payload = json.loads(row["payload_json"])
            target = payload.get("target_ms")
            ended = _time(payload["ended_at"])
            cutoff = _time(state["cutoff"])
            saved = (
                self._one(
                    "SELECT 1 FROM experience_observations WHERE user_id=? AND record_id=?",
                    (user_id, record_id),
                )
                is not None
            )
            excluded = (
                self._one(
                    "SELECT 1 FROM experience_excluded_records WHERE user_id=? AND record_id=?",
                    (user_id, record_id),
                )
                is not None
            )
            if (
                type(target) is not int
                or not 60_000 <= target <= 14_400_000
                or target % 60_000 != 0
                or not now - timedelta(days=30) < ended <= now
                or (
                    not saved
                    and (
                        excluded
                        or _time(row["record_created"]) < cutoff
                        or _time(payload["started_at"]) < cutoff
                    )
                )
                or payload.get("record_id") != record_id
                or payload.get("user_id") != user_id
                or payload.get("task_id") != row["task_id"]
                or payload.get("revision") != row["record_revision"]
                or payload.get("state") != "ended"
            ):
                return None
            task = {
                key: row[key]
                for key in row.keys()
                if key
                not in {"record_id", "record_revision", "record_created", "state", "payload_json"}
            }
            scope_id, label = "task:" + row["task_id"], row["title"]
            plan, milestone = None, None
            if row["plan_id"]:
                plan = self._one(
                    "SELECT * FROM plans WHERE user_id=? AND plan_id=?", (user_id, row["plan_id"])
                )
                if plan is None:
                    return None
                scope_id, label = "plan:" + row["plan_id"], plan["title"]
            if row["milestone_id"]:
                milestone = self._one(
                    "SELECT * FROM plan_milestones WHERE user_id=? "
                    "AND milestone_id=? AND plan_id=?",
                    (user_id, row["milestone_id"], row["plan_id"]),
                )
                if milestone is None or plan is None:
                    return None
                scope_id = f"milestone:{row['plan_id']}:{row['milestone_id']}"
                label = f"{plan['title']} / {milestone['title']}"
            return {
                "wire": ExperienceSource(
                    record_id=record_id,
                    task_id=row["task_id"],
                    task_title=row["title"][:500],
                    record_revision=row["record_revision"],
                    task_version=row["task_version"],
                    target_minutes=target // 60_000,
                    ended_at=ended.isoformat(),
                ),
                "scope_id": scope_id,
                "scope_label": label[:240],
                "ended": ended,
                "digest": _digest(
                    [
                        task,
                        payload,
                        dict(plan) if plan else None,
                        dict(milestone) if milestone else None,
                    ]
                ),
            }
        except (ValueError, TypeError, KeyError, OverflowError):
            return None

    def _bump(self, user_id):
        self.connection.execute(
            "UPDATE experience_state SET revision=revision+1 WHERE user_id=?", (user_id,)
        )

    def _refresh(self, user_id, state, now):
        rows = self._rows(
            "SELECT * FROM experience_observations WHERE user_id=? "
            "ORDER BY vote_seq,observation_id LIMIT ?",
            (user_id, MAX_OBSERVATIONS + 1),
        )
        if len(rows) > MAX_OBSERVATIONS:
            raise ExperienceError(409, "EXPERIENCE_LIMIT_REACHED", "规划经验容量已满，请先清理。")
        groups = {}
        for observation in rows:
            source = self._source(user_id, observation["record_id"], state, now)
            if (
                source is None
                or source["digest"] != observation["source_digest"]
                or source["wire"].record_revision != observation["record_revision"]
                or source["wire"].task_version != observation["task_version"]
            ):
                self.connection.execute(
                    "DELETE FROM experience_observations WHERE user_id=? AND observation_id=?",
                    (user_id, observation["observation_id"]),
                )
                continue
            if observation["session_id"] and not self._session_alive(
                user_id, observation["session_id"]
            ):
                self.connection.execute(
                    "DELETE FROM experience_observations WHERE user_id=? AND observation_id=?",
                    (user_id, observation["observation_id"]),
                )
                continue
            groups.setdefault(observation["experience_id"], []).append((observation, source))
        items, observations = [], []
        for experience_id, evidence in groups.items():
            item = self._one(
                "SELECT * FROM experience_items WHERE user_id=? AND experience_id=?",
                (user_id, experience_id),
            )
            if item is None:
                continue
            digest = _digest(
                [[dict(observation), source["digest"]] for observation, source in evidence]
            )
            if digest != item["evidence_digest"]:
                self.connection.execute(
                    "UPDATE experience_items SET evidence_digest=?,"
                    "confirmed_digest=NULL,updated_at=? WHERE user_id=? AND experience_id=?",
                    (digest, now.isoformat(), user_id, experience_id),
                )
                self._bump(user_id)
                item = self._one(
                    "SELECT * FROM experience_items WHERE user_id=? AND experience_id=?",
                    (user_id, experience_id),
                )
            # Ordered evidence makes the latest submitted feedback the only vote per task.
            latest = {
                observation["task_id"]: (observation, source) for observation, source in evidence
            }
            counts = {kind: 0 for kind in ("suitable", "too_long", "too_short", "unknown")}
            days = set()
            known_days = set()
            for observation, source in latest.values():
                counts[observation["feedback"]] += 1
                days.add(source["ended"].astimezone(SHANGHAI).date())
                if observation["feedback"] != "unknown":
                    known_days.add(source["ended"].astimezone(SHANGHAI).date())
            eligible = len(latest) - counts["unknown"] >= 3 and len(known_days) >= 2
            status = (
                "confirmed"
                if eligible and item["confirmed_digest"] == digest
                else "needs_review"
                if eligible and item["was_confirmed"]
                else "candidate"
                if eligible
                else "observing"
            )
            first = evidence[0][1]
            summary = (
                f"最近30天，{len(latest)}个独立任务、{len(days)}个自然日的"
                f"{item['target_minutes']}分钟反馈：合适{counts['suitable']}，"
                f"过长{counts['too_long']}，过短{counts['too_short']}，"
                f"未知{counts['unknown']}。仅描述反馈分布。"
            )
            expires = min(source["ended"] for _, source in evidence) + timedelta(days=30)
            items.append(
                ExperienceItem(
                    experience_id=experience_id,
                    scope_id=item["scope_id"],
                    scope_label=first["scope_label"],
                    target_minutes=item["target_minutes"],
                    sample_count=len(latest),
                    suitable_count=counts["suitable"],
                    too_long_count=counts["too_long"],
                    too_short_count=counts["too_short"],
                    unknown_count=counts["unknown"],
                    day_count=len(days),
                    status=status,
                    summary=summary,
                    updated_at=item["updated_at"],
                    expires_at=expires.isoformat(),
                )
            )
            observations.extend(
                ExperienceObservation(
                    observation_id=observation["observation_id"],
                    experience_id=experience_id,
                    record_id=observation["record_id"],
                    task_id=observation["task_id"],
                    task_title=source["wire"].task_title,
                    target_minutes=source["wire"].target_minutes,
                    feedback=observation["feedback"],
                    observed_at=observation["observed_at"],
                )
                for observation, source in evidence
            )
        return sorted(
            items, key=lambda item: (item.updated_at, item.experience_id), reverse=True
        ), observations

    def _snapshot(self, user_id, now, *, include_sources=True):
        state = self._state(user_id)
        memory_enabled = self._memory_enabled(user_id)
        enabled = bool(state["enabled"])
        items, observations = self._refresh(user_id, state, now)
        sources = []
        if enabled and memory_enabled and include_sources and self._has_sources():
            for row in self._rows(
                "SELECT r.record_id FROM focus_records r WHERE r.user_id=? "
                "AND r.state='ended' AND ((r.created_at>=? AND NOT EXISTS (SELECT 1 FROM "
                "experience_excluded_records e WHERE e.user_id=r.user_id "
                "AND e.record_id=r.record_id)) OR EXISTS (SELECT 1 FROM "
                "experience_observations o WHERE o.user_id=r.user_id AND o.record_id=r.record_id)) "
                "ORDER BY r.created_at DESC,r.record_id LIMIT ?",
                (user_id, state["cutoff"], 10_000),
            ):
                source = self._source(user_id, row["record_id"], state, now)
                if source:
                    sources.append(source["wire"])
                if len(sources) == MAX_SOURCES:
                    break
        return ExperienceSnapshot(
            enabled=enabled,
            memory_enabled=memory_enabled,
            revision=self._state(user_id)["revision"],
            items=items,
            observations=observations,
            sources=sources,
        )

    def snapshot(self, user_id):
        with self._transaction():
            return self._snapshot(user_id, self._now())

    def _session_alive(self, user_id, session_id):
        if self._one(
            "SELECT 1 FROM memory_deleted_sessions WHERE user_id=? AND session_id=?",
            (user_id, session_id),
        ):
            return False
        if not table_exists(self.connection, "conversation_sessions"):
            return False
        return (
            self._one(
                "SELECT 1 FROM conversation_sessions WHERE user_id=? AND session_id=? "
                "AND status<>'deleted'",
                (user_id, session_id),
            )
            is not None
        )

    @staticmethod
    def _not_found():
        raise ExperienceError(404, "EXPERIENCE_NOT_FOUND", "规划经验或来源不存在或不属于当前账号。")

    def _feedback(self, user_id, request, state, now):
        source = self._source(user_id, request.record_id, state, now)
        if source is None:
            self._not_found()
        if (
            source["wire"].record_revision != request.expected_record_revision
            or source["wire"].task_version != request.expected_task_version
        ):
            raise ExperienceError(409, "EXPERIENCE_SOURCE_STALE", "来源已变化，请刷新后重新反馈。")
        if request.session_id and not self._session_alive(user_id, request.session_id):
            self._not_found()
        if not self._memory_enabled(user_id) or not state["enabled"]:
            raise ExperienceError(409, "EXPERIENCE_DISABLED", "请先开启长期记忆和规划经验积累。")
        item = self._one(
            "SELECT * FROM experience_items WHERE user_id=? AND scope_id=? AND target_minutes=?",
            (user_id, source["scope_id"], source["wire"].target_minutes),
        )
        if item is None:
            if self._count("experience_items", user_id) >= MAX_ITEMS:
                raise ExperienceError(
                    409, "EXPERIENCE_LIMIT_REACHED", "规划经验容量已满，请先清理。"
                )
            experience_id = str(uuid4())
            self.connection.execute(
                "INSERT INTO experience_items(user_id,experience_id,scope_id,"
                "target_minutes,updated_at) VALUES(?,?,?,?,?)",
                (
                    user_id,
                    experience_id,
                    source["scope_id"],
                    source["wire"].target_minutes,
                    now.isoformat(),
                ),
            )
        else:
            experience_id = item["experience_id"]
        previous = self._one(
            "SELECT * FROM experience_observations WHERE user_id=? AND record_id=?",
            (user_id, request.record_id),
        )
        if previous is None and self._count("experience_observations", user_id) >= MAX_OBSERVATIONS:
            raise ExperienceError(409, "EXPERIENCE_LIMIT_REACHED", "规划经验容量已满，请先清理。")
        observation_id = previous["observation_id"] if previous else str(uuid4())
        self.connection.execute(
            "INSERT INTO experience_observations(user_id,observation_id,"
            "experience_id,record_id,task_id,record_revision,task_version,source_digest,feedback,"
            "session_id,observed_at,vote_seq) VALUES(?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(user_id,record_id) DO UPDATE SET experience_id=excluded.experience_id,"
            "record_revision=excluded.record_revision,task_version=excluded.task_version,"
            "source_digest=excluded.source_digest,feedback=excluded.feedback,"
            "session_id=excluded.session_id,observed_at=excluded.observed_at,vote_seq=excluded.vote_seq",
            (
                user_id,
                observation_id,
                experience_id,
                request.record_id,
                source["wire"].task_id,
                source["wire"].record_revision,
                source["wire"].task_version,
                source["digest"],
                request.feedback,
                request.session_id,
                now.isoformat(),
                state["revision"] + 1,
            ),
        )

    def _count(self, table, user_id):
        return self._one(f"SELECT COUNT(*) AS n FROM {table} WHERE user_id=?", (user_id,))["n"]

    def operate(self, user_id, request):
        try:
            body = (
                request.model_dump(mode="json", exclude_unset=True)
                if isinstance(request, ExperienceOperation)
                else request
            )
            request = ExperienceOperation.model_validate(body)
            fingerprint = _digest(request.model_dump(mode="json", exclude_unset=True))
        except (ValidationError, ValueError, TypeError, UnicodeError) as exc:
            raise ExperienceError(422, "EXPERIENCE_INVALID", "规划经验操作参数无效。") from exc
        with self._transaction():
            now = self._now()
            snapshot = self._snapshot(user_id, now)
            receipt = self._one(
                "SELECT fingerprint FROM experience_operations WHERE user_id=? AND operation_id=?",
                (user_id, str(request.operation_id)),
            )
            if receipt:
                if receipt["fingerprint"] != fingerprint:
                    raise ExperienceError(
                        409, "EXPERIENCE_OPERATION_REUSED", "操作标识已被使用，请重新发起。"
                    )
                return snapshot
            if request.base_revision != snapshot.revision:
                raise ExperienceError(
                    409, "EXPERIENCE_REVISION_CONFLICT", "规划经验已更新，请刷新。"
                )
            cleanup = request.action in {"clear", "delete", "delete_feedback"} or (
                request.action == "settings" and not request.enabled
            )
            if not cleanup and self._count("experience_operations", user_id) >= MAX_OPERATIONS:
                raise ExperienceError(
                    409, "EXPERIENCE_LIMIT_REACHED", "规划经验容量已满，请先清理。"
                )
            state = self._state(user_id)
            if request.action == "settings":
                if request.enabled and not snapshot.memory_enabled:
                    raise ExperienceError(409, "EXPERIENCE_DISABLED", "请先开启长期记忆。")
                if request.enabled and not state["enabled"]:
                    admission_inner(self.connection, user_id, cutoff=now.isoformat())
                elif not request.enabled:
                    admission_inner(self.connection, user_id, cutoff=now.isoformat())
                self.connection.execute(
                    "UPDATE experience_state SET enabled=? WHERE user_id=?",
                    (int(request.enabled), user_id),
                )
            elif request.action == "feedback":
                self._feedback(user_id, request, state, now)
            elif request.action == "clear":
                reset_inner(self.connection, user_id, cutoff=now.isoformat())
            elif request.action == "delete_feedback":
                changed = self.connection.execute(
                    "DELETE FROM experience_observations WHERE user_id=? AND observation_id=?",
                    (user_id, request.observation_id),
                ).rowcount
                if not changed:
                    self._not_found()
            else:
                item = self._one(
                    "SELECT * FROM experience_items WHERE user_id=? AND experience_id=?",
                    (user_id, request.experience_id),
                )
                if item is None:
                    self._not_found()
                if request.action == "delete":
                    self.connection.execute(
                        "DELETE FROM experience_observations WHERE user_id=? AND experience_id=?",
                        (user_id, request.experience_id),
                    )
                    self.connection.execute(
                        "DELETE FROM experience_items WHERE user_id=? AND experience_id=?",
                        (user_id, request.experience_id),
                    )
                else:
                    current = next(
                        (
                            item
                            for item in snapshot.items
                            if item.experience_id == request.experience_id
                        ),
                        None,
                    )
                    if (
                        not snapshot.enabled
                        or not snapshot.memory_enabled
                        or current is None
                        or current.status == "observing"
                    ):
                        raise ExperienceError(
                            409, "EXPERIENCE_NOT_READY", "证据不足或已变化，请先核对。"
                        )
                    self.connection.execute(
                        "UPDATE experience_items SET confirmed_digest="
                        "evidence_digest,was_confirmed=1,updated_at=? "
                        "WHERE user_id=? AND experience_id=?",
                        (now.isoformat(), user_id, request.experience_id),
                    )
            self._bump(user_id)
            self.connection.execute(
                "INSERT INTO experience_operations VALUES(?,?,?)",
                (user_id, str(request.operation_id), fingerprint),
            )
            return self._snapshot(user_id, now)

    def context(self, user_id, message):
        with self._transaction():
            snapshot = self._snapshot(user_id, self._now(), include_sources=False)
            scopes = {item.scope_id: item.scope_label.strip().casefold() for item in snapshot.items}
            overflow = False
            if self._has_sources():
                plans = self._rows(
                    "SELECT plan_id,title FROM plans WHERE user_id=? LIMIT 1001", (user_id,)
                )
                milestones = self._rows(
                    "SELECT m.plan_id,m.milestone_id,p.title AS plan_title,m.title "
                    "FROM plan_milestones m JOIN plans p ON p.user_id=m.user_id "
                    "AND p.plan_id=m.plan_id WHERE m.user_id=? LIMIT 1001",
                    (user_id,),
                )
                overflow = len(plans) > 1000 or len(milestones) > 1000
                scopes.update(
                    {
                        "plan:" + row["plan_id"]: row["title"][:240].strip().casefold()
                        for row in plans
                    }
                )
                scopes.update(
                    {
                        f"milestone:{row['plan_id']}:{row['milestone_id']}": (
                            f"{row['plan_title']} / {row['title']}"[:240].strip().casefold()
                        )
                        for row in milestones
                    }
                )
            counts = {}
            for label in scopes.values():
                counts[label] = counts.get(label, 0) + 1
            duplicates = {label for label, count in counts.items() if count > 1 or overflow}
            return project_context(snapshot, message, ambiguous_labels=duplicates)
