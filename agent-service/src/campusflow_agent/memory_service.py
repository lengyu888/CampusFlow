"""Durable extraction coordinator and bounded, owner-scoped recall projection."""
from __future__ import annotations

import asyncio
import re
import time
from datetime import date
from typing import Protocol, get_args
from uuid import NAMESPACE_URL, uuid5

from .config import Settings
from .experience_service import ExperienceError
from .memory_commands import (
    candidate_command_text,
    clear_requested,
    confirmation_matches,
    delete_targets,
    eligible_correction,
    explicit_management,
    extraction_text,
    grounded_correction,
    grounded_write,
    safe_command,
)
from .memory_context import MEMORY_USAGE_NOTICE, memory_context
from .memory_conversation import (
    MemoryConversation,
    MemoryExtractionResultV3,
    build_conversation,
    contextual_candidates,
    contextual_write,
    has_contextual_intent,
)
from .memory_goal_identity import canonical_goal_value
from .memory_policy import (
    accepted_candidates,
    eligible_message,
    fact_text,
    memory_scopes,
    valid_candidate_expiry,
)
from .memory_receipts import Action, MemoryWriteOutcome, record_inner, status_text
from .memory_review import review_authorized
from .memory_store import MemoryError, MemoryStore
from .memory_types import MemoryCandidate, MemoryExtractionResultV2, MemoryKey, MemorySnapshot


class Extractor(Protocol):
    async def extract(
        self, message: str, *, user_id: str, model: str,
        context: MemoryConversation | None = None,
    ) -> MemoryExtractionResultV2 | MemoryExtractionResultV3: ...


class MemoryService:
    def __init__(self, store: MemoryStore, settings: Settings, extractor: Extractor):
        self.store, self.settings, self.extractor = store, settings, extractor
        self.closed = False
        self._wake = asyncio.Event()
        self._worker: asyncio.Task | None = None
        self.preferences = None
        self.experiences = None
        with store.lock, store.connection:
            store.connection.execute("""
                CREATE TABLE IF NOT EXISTS memory_run_context (
                    user_id TEXT NOT NULL, run_id TEXT NOT NULL, generation INTEGER NOT NULL,
                    created_at REAL NOT NULL, PRIMARY KEY(user_id, run_id)
                )
            """)
            columns = {row[1] for row in store.connection.execute(
                "PRAGMA table_info(memory_run_context)")}
            for name in ("context_json", "session_id"):
                if name not in columns:
                    store.connection.execute(
                        f"ALTER TABLE memory_run_context ADD COLUMN {name} TEXT")
            self._prune_contexts_inner()

    def capture(self, user_id: str) -> int | None:
        return self.store.capture(user_id) if self.settings.agent_memory_enabled else None

    def _prune_contexts_inner(self) -> None:
        self.store.connection.execute(
            "DELETE FROM memory_run_context WHERE created_at<?",
            (time.time() - max(self.settings.agent_timeout_seconds,
                              self.settings.agent_memory_timeout_seconds) * 2,))
        if self.store.connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                                          "AND name='agent_runs'").fetchone():
            self.store.connection.execute(
                "DELETE FROM memory_run_context WHERE EXISTS (SELECT 1 FROM agent_runs a "
                "WHERE a.user_id=memory_run_context.user_id AND a.run_id=memory_run_context.run_id "
                "AND a.status NOT IN ('queued','running'))")

    def prepare_run_inner(self, user_id: str, run_id: str) -> None:
        generation = self.capture(user_id)
        if generation is not None:
            self.store.prepare_turn_inner(user_id, run_id)
            self.store.connection.execute(
                "INSERT OR IGNORE INTO memory_run_context(user_id,run_id,generation,created_at) "
                "VALUES(?,?,?,?)",
                (user_id, run_id, generation, time.time()),
            )

    def prepare_turn(self, user_id: str, turn_id: str) -> int | None:
        if not self.settings.agent_memory_enabled:
            return None
        with self.store._transaction():
            return self.store.prepare_turn_inner(user_id, turn_id)

    def prepare_context_inner(self, user_id: str, turn_id: str, session_id: str,
                              message: str, history, context_revision=None) -> None:
        """Freeze the execution input, never the answer produced by this execution."""
        generation = self.capture(user_id)
        if generation is None:
            return
        self.store.prepare_turn_inner(user_id, turn_id)
        turn = self.store._execute(
            "SELECT generation,evidenced_at FROM memory_turns WHERE user_id=? AND turn_id=?",
            (user_id, turn_id)).fetchone()
        if turn is None or turn["generation"] != generation:
            return
        # The conversation builder computes its own immutable content fingerprint.
        context = build_conversation(
            user_id, session_id, turn_id, generation, message, history,
            evidenced_at=turn["evidenced_at"],
            max_pairs=self.settings.agent_memory_context_pairs,
            max_chars=self.settings.agent_memory_context_max_chars,
            after=self.store.context_floor(user_id),
        ) if has_contextual_intent(message) else None
        self._prune_contexts_inner()
        self.store.connection.execute(
            "INSERT INTO memory_run_context(user_id,run_id,generation,created_at,"
            "context_json,session_id) VALUES(?,?,?,?,?,?) "
            "ON CONFLICT(user_id,run_id) DO UPDATE SET "
            "context_json=CASE WHEN memory_run_context.session_id IS NULL "
            "THEN excluded.context_json ELSE memory_run_context.context_json END,"
            "session_id=COALESCE(memory_run_context.session_id,excluded.session_id)",
            (user_id, turn_id, generation, time.time(),
             context.model_dump_json() if context else None, session_id))

    def prepare_context(self, user_id: str, turn_id: str, session_id: str,
                        message: str, history, context_revision=None) -> None:
        with self.store._transaction():
            self.prepare_context_inner(
                user_id, turn_id, session_id, message, history, context_revision)

    def _prepared_context(self, user_id: str, turn_id: str, session_id: str,
                          message: str) -> MemoryConversation | None:
        row = self.store._execute(
            "SELECT r.context_json,t.generation FROM memory_run_context r "
            "JOIN memory_turns t ON t.user_id=r.user_id AND t.turn_id=r.run_id "
            "WHERE r.user_id=? AND r.run_id=? AND r.session_id=?",
            (user_id, turn_id, session_id)).fetchone()
        if row is None or not row["context_json"] or row["generation"] != self.capture(user_id):
            return None
        try:
            context = MemoryConversation.model_validate_json(row["context_json"])
        except ValueError:
            return None
        current = next((part for part in context.messages if part.ref == context.current_ref), None)
        if (context.user_id != user_id or context.session_id != session_id
                or context.turn_id != turn_id or current is None or current.text != message):
            return None
        # Only this exact turn can have been rebased by a foreground operation.
        return context.model_copy(update={"generation": row["generation"]})

    def finish_run_inner(self, user_id: str, run_id: str, session_id: str, message: str,
                         model: str, succeeded: bool) -> None:
        row = self.store.connection.execute(
            "SELECT generation FROM memory_turns WHERE user_id=? AND turn_id=?",
            (user_id, run_id),
        ).fetchone()
        if row is not None and succeeded:
            context = self._prepared_context(user_id, run_id, session_id, message)
            self.enqueue_inner(user_id, "run:" + run_id, session_id, message, model, row[0],
                               context=context)
        self.store.connection.execute(
            "DELETE FROM memory_run_context WHERE user_id=? AND run_id=?", (user_id, run_id),
        )

    def _agent_snapshot(self, user_id: str) -> MemorySnapshot:
        """Gate model reads independently of the owner's settings and deletion API."""
        if self.settings.agent_memory_enabled:
            snapshot = self.store.snapshot(user_id)
            if snapshot.enabled:
                return snapshot
        return MemorySnapshot(enabled=False, revision=0, items=[])

    def agent_query(self, user_id: str) -> dict:
        return {**self._agent_snapshot(user_id).model_dump(mode="json"),
                "usage_notice": MEMORY_USAGE_NOTICE}

    def reply_for_turn(self, user_id, turn_id, message, reply, *, pending_extraction=False):
        """Replace only a pure memory-write verdict; preserve unrelated business answers."""
        names = {trace.tool_name for trace in reply.tool_traces}
        if (not names.intersection({"manage_memory", "resolve_memory_conflict"})
                or names - {"query_memories", "manage_memory", "resolve_memory_conflict"}
                or reply.pending_actions
                or not self._pure_memory_statement(message)):
            return reply.message
        receipt = self.store.turn_receipt(user_id, turn_id)
        if (pending_extraction and self.capture(user_id) is not None
                and (eligible_message(message) or eligible_correction(message))):
            receipt = receipt.model_copy(update={"state": "processing"})
        return status_text(receipt)

    @staticmethod
    def _pure_memory_statement(message):
        # Ambiguous or mixed requests keep their complete answer. The separate
        # receipt still supplies the authoritative memory result.
        if re.search(r"[?？]|怎么|如何|为什么|哪些|什么|区别|解释|介绍|分析|比较|推荐|鼓励|"
                     r"给我|建议|(?:帮我|请|再).{0,8}(?:安排|规划|查询|查看|生成|制定)", message):
            return False
        clauses = [part.strip() for part in re.split(r"[，,。；;\n]", message) if part.strip()]
        return bool(clauses) and all(re.fullmatch(
            r"(?:(?:请|帮我)?(?:记住|保存|记录|忘记|遗忘|清空|删除|移除|复核|确认)|"
            r"我|本人|接受|采用|保留|拒绝|同意|以后按|今后按).+", part) for part in clauses)

    def _rejected(self, user_id, action, message, *, turn_id=None, session_id="", key=None,
                  value=None, reason_code="POLICY_BLOCKED", final_for_turn=True):
        if turn_id:
            with self.store._transaction():
                if self.store.prepare_turn_inner(user_id, turn_id) is not None:
                    record_inner(self.store, user_id, turn_id, session_id,
                        "attempt:" + self.store._digest(
                            {"action": action, "key": key, "value": value}),
                        MemoryWriteOutcome(key=key if key in get_args(MemoryKey) else None,
                            state="blocked", reason_code=reason_code,
                            action=action if action in get_args(Action) else "extract",
                            attempt=True))
        return {"memory_operation": True, "status": "rejected", "action": action,
                "message": message, "reason_code": reason_code, "final_for_turn": final_for_turn,
                "revision": self.store.snapshot(user_id).revision}

    def agent_manage(self, user_id: str, *, session_id: str, message: str, turn_id: str,
                     action: str, key=None, value=None, memory_id=None, base_revision=None,
                     explicit_valid_until: date | None = None, clear_expiry: bool = False) -> dict:
        request_payload = {"action": action, "key": key, "value": value,
                           "memory_id": memory_id, "session_id": session_id}
        if explicit_valid_until is not None or clear_expiry:
            request_payload.update(explicit_valid_until=(explicit_valid_until.isoformat()
                if explicit_valid_until else None), clear_expiry=clear_expiry)
        receipt = self.store.agent_receipt(user_id, turn_id, request_payload)
        if receipt is not None:
            return receipt
        snapshot = self.store.snapshot(user_id)
        if base_revision is None:
            base_revision = snapshot.revision
        if (not self.settings.agent_memory_enabled or not snapshot.enabled):
            return self._rejected(user_id, action, "请先在设置中开启长期记忆。")
        fields = {}
        if explicit_valid_until is not None:
            if (not safe_command(message) or (action not in {"create", "update"}
                    and not valid_candidate_expiry(message, explicit_valid_until))):
                return self._rejected(user_id, action, "有效期需要本人原话中的明确日期。")
            fields["explicit_valid_until"] = explicit_valid_until
        if clear_expiry:
            if (not safe_command(message) or not re.search(
                    r"取消.{0,8}(?:期限|有效期)|不再设.{0,8}期限", message)
                    or re.search(
                        r"(?:不|别|勿|不要|无需|无须|不用).{0,6}取消|保留.{0,8}(?:期限|有效期)",
                        message)):
                return self._rejected(user_id, action, "取消有效期需要本人明确要求。")
            fields["clear_expiry"] = True
        if fields and action not in {"create", "update", "review"}:
            return self._rejected(user_id, action, "此操作不能修改有效期。")
        if action in {"create", "update"}:
            candidate = grounded_write(message, key, value)
            context = None
            if candidate is None:
                context = self._prepared_context(user_id, turn_id, session_id, message)
                contextual = contextual_write(context, key, value) if context else None
                if contextual:
                    candidate = (contextual[0], False)
                    fields.update(context_json=context.model_dump_json(),
                                  context_proof=contextual[1])
            if candidate is None:
                return self._rejected(user_id, action,
                    "本次候选内容未得到原话支持，即时操作未执行；这不代表后台核验的最终结果。",
                    turn_id=turn_id, session_id=session_id, key=key, value=value,
                    reason_code="VALUE_NOT_SUPPORTED", final_for_turn=False)
            item, explicit_save = candidate
            if item.key == "long_term_goal" and item.value in item.evidence:
                item = item.model_copy(update={
                    "value": canonical_goal_value(item.value, item.evidence)})
                value = item.value
            command_text = "" if context else candidate_command_text(message, item)
            if (explicit_valid_until is not None
                    and explicit_valid_until != item.explicit_valid_until):
                return self._rejected(user_id, action, "有效期必须与本人表达的截止范围一致。")
            if item.explicit_valid_until is not None:
                fields["explicit_valid_until"] = item.explicit_valid_until
            if key == "long_term_goal" and (action == "update" or memory_id):
                goals = [goal for goal in snapshot.items
                         if goal.key == key and goal.status == "active"]
                mentioned = [goal for goal in goals if goal.value in message]
                referents = mentioned or (goals if explicit_management(command_text) else [])
                if (len(referents) != 1 or (memory_id is not None
                        and referents[0].memory_id != memory_id)):
                    return self._rejected(user_id, action, "请明确说明要修改的唯一长期目标。")
                memory_id = referents[0].memory_id
            fields.update({"evidence": item.evidence, "explicit_save": explicit_save,
                      "explicit_update": explicit_management(command_text),
                      "requires_confirmation": item.requires_confirmation})
            if self.preferences is not None:
                settings = self.preferences.snapshot(user_id)
                expected = {"session_minutes": str(settings.session_minutes),
                            "daily_minutes": str(settings.daily_minutes),
                            "preferred_period": settings.preferred_period}
                if settings.enabled and key in expected and expected[key] not in {"any", value}:
                    fields["requires_confirmation"] = True
                    fields["confirmation_reason"] = (
                        "与手动学习设置冲突，需要本人确认；学习设置保持独立并优先使用。")
        elif action == "review":
            current = next((item for item in snapshot.items if item.memory_id == memory_id), None)
            if not review_authorized(snapshot.items, message, memory_id):
                return self._rejected(
                    user_id, action, "请本人明确确认唯一记忆的当前保存值仍然有效。")
            key, value = current.key, current.value
        elif action == "delete":
            matches = delete_targets(message, self.store.snapshot(user_id).items,
                                      key=key, value=value, memory_id=memory_id)
            if len(matches) != 1:
                return self._rejected(user_id, action,
                    "请明确要遗忘的唯一记忆；多个目标需要分别说明。")
            memory_id, key, value = matches[0].memory_id, matches[0].key, matches[0].value
        elif action == "clear":
            if not clear_requested(message):
                return self._rejected(user_id, action, "请明确说明是否要清空全部长期记忆。")
            key = value = memory_id = None
        else:
            return self._rejected(user_id, action, "不支持的记忆操作。")
        try:
            result = self.store.agent_change(user_id, session_id=session_id, turn_id=turn_id,
                action=action, key=key, value=value, memory_id=memory_id,
                base_revision=base_revision, request_payload=request_payload, **fields)
        except MemoryError as exc:
            result = {**self._rejected(user_id, action, exc.detail),
                    "status": "conflict" if exc.status_code == 409 else "rejected"}
        if result["status"] in {"conflict", "rejected"}:
            code = "REVISION_CONFLICT" if result["status"] == "conflict" else "POLICY_BLOCKED"
            result.update(reason_code=code, final_for_turn=True)
            with self.store._transaction():
                record_inner(self.store, user_id, turn_id, session_id,
                    self.store._target(key, value) if key else "*",
                    MemoryWriteOutcome(key=key, state="blocked", reason_code=code, action=action))
        return result

    def resolve_proposal(self, user_id, proposal_id, decision, operation_id, base_revision):
        return self.store.resolve_proposal(
            user_id, proposal_id, decision, operation_id, base_revision)

    def agent_resolve(self, user_id: str, *, session_id: str, message: str, turn_id: str,
                      proposal_id: str, decision: str, base_revision=None) -> dict:
        snapshot = self.store.snapshot(user_id)
        operation_id = uuid5(NAMESPACE_URL,
            f"campusflow-memory-resolve:{turn_id}:{proposal_id}:{decision}")
        prior = self.store._execute("SELECT 1 FROM memory_operations WHERE user_id=? "
                                   "AND operation_id=?", (user_id, str(operation_id))).fetchone()
        if prior and confirmation_matches(message, decision, ""):
            return {"memory_operation": True, "status": "applied", "action": "resolve",
                    "message": "已接受记忆变更。" if decision == "accept" else "已保留原记忆。",
                    "revision": snapshot.revision}
        pending = [p for p in snapshot.proposals if p.source_session_id == session_id]
        proposal = next((p for p in pending if p.proposal_id == proposal_id), None)
        if (not self.settings.agent_memory_enabled or not snapshot.enabled or proposal is None
                or len(pending) != 1
                or not confirmation_matches(message, decision, proposal.action)):
            return self._rejected(user_id, "resolve",
                "当前原话或会话没有唯一可确认的记忆变更，请本人明确确认。")
        try:
            resolved = self.store.resolve_proposal(user_id, proposal_id, decision, operation_id,
                snapshot.revision if base_revision is None else base_revision,
                turn_id=turn_id, session_id=session_id)
            return {"memory_operation": True, "status": "applied", "action": "resolve",
                    "message": "已接受记忆变更。" if decision == "accept" else "已保留原记忆。",
                    "revision": resolved.revision}
        except MemoryError as exc:
            return {**self._rejected(user_id, "resolve", exc.detail),
                    "status": "conflict" if exc.status_code == 409 else "rejected"}

    def enqueue_inner(self, user_id: str, source_id: str, session_id: str, message: str,
                      model: str, generation: int | None, *,
                      context: MemoryConversation | None = None) -> bool:
        contextual = context is not None and has_contextual_intent(message)
        if not contextual:
            message = extraction_text(message)
        if (generation is None or not self.settings.agent_memory_enabled
                or not (contextual or eligible_message(message) or eligible_correction(message))):
            return False
        queued = self.store.enqueue_inner(
            user_id, source_id, session_id, message, model, generation,
            context_json=context.model_dump_json() if contextual else None)
        if queued:
            self._wake.set()
        return queued

    def delete_session_inner(self, user_id: str, session_id: str) -> None:
        self.store.delete_session_inner(user_id, session_id)
        self.store.connection.execute(
            "DELETE FROM memory_run_context WHERE user_id=? AND session_id=?",
            (user_id, session_id))
        # Standalone stores used by API/unit consumers need not have the runtime tables.
        if self.store.connection.execute(
                "SELECT 1 FROM sqlite_master WHERE name='agent_runs'").fetchone():
            self.store.connection.execute(
                "DELETE FROM memory_run_context WHERE user_id=? AND run_id IN "
                "(SELECT run_id FROM agent_runs WHERE user_id=? AND session_id=?)",
                (user_id, user_id, session_id),
            )

    def prompt_context(self, user_id: str, message: str | None = None) -> str:
        snapshot = self._agent_snapshot(user_id)
        if not snapshot.enabled:
            return ""
        if message is None:
            from .memory_tools import CURRENT_MEMORY_TURN
            turn = CURRENT_MEMORY_TURN.get()
            if turn is not None and turn.user_id == user_id:
                message = turn.message
        context = memory_context(snapshot.items, message)
        if self.experiences is not None:
            try:
                context += self.experiences.context(user_id, message)
            except ExperienceError:
                # Advisory experience availability must not block the current plan
                # or discard the independently validated personal profile context.
                pass
        return context

    async def process_once(self) -> bool:
        if self.closed:
            return False
        with self.store.lock, self.store.connection:
            self._prune_contexts_inner()
        if not self.settings.agent_memory_enabled:
            return False
        job = self.store.claim_job()
        if job is None:
            return False
        failure_outcome = "extraction_failed"
        try:
            proofs = {}
            if job.context_json:
                context = MemoryConversation.model_validate_json(job.context_json)
                raw = await self.extractor.extract(
                    job.message, user_id=job.user_id, model=job.model, context=context)
                failure_outcome = "validation_failed"
                batch = (raw if isinstance(raw, MemoryExtractionResultV3)
                         else MemoryExtractionResultV3.model_validate(raw))
                admitted = contextual_candidates(context, batch)
                candidates = [item for item, _ in admitted]
                proofs = {(item.key, item.value): proof for item, proof in admitted}
                raw = batch.items
            else:
                raw = await self.extractor.extract(
                    job.message, user_id=job.user_id, model=job.model)
                failure_outcome = "validation_failed"
                candidates, raw = self._single_turn_candidates(job.message, raw)
            if self.preferences is not None:
                explicit = self.preferences.snapshot(job.user_id)
                if explicit.enabled:
                    values = {"session_minutes": str(explicit.session_minutes),
                              "daily_minutes": str(explicit.daily_minutes)}
                    if explicit.preferred_period != "any":
                        values["preferred_period"] = explicit.preferred_period
                    candidates = [item.model_copy(update={"requires_confirmation": True})
                                  if item.key in values and item.value != values[item.key]
                                  else item for item in candidates]
            failure_outcome = "apply_failed"
            self.store.complete_job(job.job_id, candidates, outcome=(
                "accepted" if candidates else "rejected" if raw else "no_memory"),
                context_proofs=proofs if job.context_json else None)
        except asyncio.CancelledError:
            self.store.fail_job(job.job_id, outcome=failure_outcome)
            raise
        except Exception:
            # Fixed job states only: provider diagnostics and credentials are never persisted.
            self.store.fail_job(job.job_id, outcome=failure_outcome)
        return True

    @staticmethod
    def _single_turn_candidates(message: str, raw):
        if isinstance(raw, MemoryExtractionResultV2):
            raw = [item.model_dump() for item in raw.to_candidates()]
        elif isinstance(raw, dict):
            batch = MemoryExtractionResultV2.model_validate(raw)
            raw = [item.model_dump() for item in batch.to_candidates()]
        elif not isinstance(raw, list) or len(raw) > 8:
            raise ValueError("MEMORY_BATCH_INVALID")
        else:
            # Legacy adapters remain supported, but malformed batches cannot partly write.
            raw = [MemoryCandidate.model_validate(item).model_dump() for item in raw]
        candidates = accepted_candidates(message, raw)
        if any(eligible_correction(fact_text(scope)) for scope in memory_scopes(message)):
            for value in raw:
                if value.get("evidence", "") not in message:
                    continue
                if any(item.key == value.get("key") and item.value == value.get("value")
                       for item in candidates):
                    continue
                supported = grounded_correction(message, MemoryCandidate.model_validate(value))
                if supported:
                    candidates.append(supported)
        return candidates, raw

    async def _loop(self) -> None:
        while not self.closed:
            self._wake.clear()
            try:
                if await self.process_once():
                    continue
            except asyncio.CancelledError:
                raise
            except Exception:
                # Database contention is retried at the polling interval; chat stays independent.
                pass
            try:
                await asyncio.wait_for(self._wake.wait(), self.settings.agent_memory_poll_seconds)
            except TimeoutError:
                pass

    def start(self) -> None:
        if not self.settings.agent_memory_enabled or self._worker is not None:
            return
        self.closed = False
        self._worker = asyncio.create_task(self._loop(), name="campusflow-memory")

    async def shutdown(self) -> None:
        self.closed = True
        if self._worker is not None:
            self._worker.cancel()
            await asyncio.gather(self._worker, return_exceptions=True)
            self._worker = None
