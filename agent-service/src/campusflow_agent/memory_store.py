"""SQLite memory, operation receipts, and leased extraction jobs.

All mutations serialize with BEGIN IMMEDIATE, including across connections.
The *_inner hooks deliberately share the caller's history/session transaction.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from uuid import NAMESPACE_URL, uuid4, uuid5

from pydantic import ValidationError

from . import memory_lifecycle as lifecycle
from . import memory_receipts as receipts
from .experience_store import (
    clear_digest as experience_clear_digest,
)
from .experience_store import (
    delete_session_inner as delete_session_experiences,
)
from .experience_store import (
    has_experiences,
)
from .experience_store import (
    parent_settings_inner as experience_parent_settings,
)
from .experience_store import (
    reset_inner as reset_experiences,
)
from .memory_commands import candidate_command_text, explicit_management, explicit_save_requested
from .memory_conversation import MemoryConversation, validated_chain
from .memory_goal_identity import canonical_goal_value, goal_relation
from .memory_types import (
    MemoryCandidate,
    MemoryItem,
    MemoryJob,
    MemoryOperation,
    MemoryProposal,
    MemorySnapshot,
)


class MemoryError(RuntimeError):
    """Only fixed public text reaches the API; never include candidate/provider text."""

    def __init__(self, status_code: int, code: str, detail: str):
        super().__init__(detail)
        self.status_code = self.status = status_code
        self.code, self.detail = code, detail


class MemoryStore:
    def __init__(self, connection: sqlite3.Connection, lock: RLock):
        self.connection, self.lock = connection, lock
        with self.lock:
            self._prepare_migration()
            self._initialize()

    def _initialize(self):
        with self.connection:
            self.connection.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS memory_schema_versions (
                    component TEXT PRIMARY KEY, version INTEGER NOT NULL, applied_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS memory_state (
                    user_id TEXT PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 0,
                    revision INTEGER NOT NULL DEFAULT 0, generation INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS memory_items (
                    memory_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, key TEXT NOT NULL,
                    value TEXT NOT NULL, status TEXT NOT NULL, source_excerpt TEXT NOT NULL,
                    source_session_id TEXT, origin TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_memory_owner ON memory_items(user_id);
                CREATE UNIQUE INDEX IF NOT EXISTS idx_memory_preference_slot
                    ON memory_items(user_id, key, status) WHERE key <> 'long_term_goal';
                CREATE TABLE IF NOT EXISTS memory_operations (
                    user_id TEXT NOT NULL, operation_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
                    PRIMARY KEY(user_id, operation_id)
                );
                CREATE TABLE IF NOT EXISTS memory_jobs (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE,
                    user_id TEXT NOT NULL, source_id TEXT NOT NULL, session_id TEXT NOT NULL,
                    generation INTEGER NOT NULL, model TEXT NOT NULL, message TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
                    lease_until REAL NOT NULL DEFAULT 0, lease_token TEXT NOT NULL DEFAULT '',
                    UNIQUE(user_id, source_id)
                );
                CREATE INDEX IF NOT EXISTS idx_memory_job_claim ON memory_jobs(status, seq);
                CREATE TABLE IF NOT EXISTS memory_deleted_sessions (
                    user_id TEXT NOT NULL, session_id TEXT NOT NULL,
                    PRIMARY KEY(user_id, session_id)
                );
                CREATE TABLE IF NOT EXISTS memory_proposals (
                    proposal_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, action TEXT NOT NULL,
                    memory_id TEXT, key TEXT, before_value TEXT, after_value TEXT,
                    reason TEXT NOT NULL, source_session_id TEXT, target_digest TEXT NOT NULL,
                    pending_memory_id TEXT, created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_memory_proposal_owner ON memory_proposals(user_id);
                CREATE TABLE IF NOT EXISTS memory_turns (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL,
                    turn_id TEXT NOT NULL, generation INTEGER NOT NULL, handled TEXT NOT NULL
                    DEFAULT '[]', UNIQUE(user_id, turn_id)
                );
                CREATE TABLE IF NOT EXISTS memory_key_versions (
                    user_id TEXT NOT NULL, target TEXT NOT NULL, seq INTEGER NOT NULL,
                    PRIMARY KEY(user_id, target)
                );
                CREATE TABLE IF NOT EXISTS memory_agent_operations (
                    user_id TEXT NOT NULL, operation_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
                    receipt TEXT NOT NULL, PRIMARY KEY(user_id, operation_id)
                );
            """)
            columns = {row[1] for row in self.connection.execute("PRAGMA table_info(memory_jobs)")}
            if "turn_seq" not in columns:
                self.connection.execute(
                    "ALTER TABLE memory_jobs ADD COLUMN turn_seq INTEGER DEFAULT 0")
            item_columns = {row[1] for row in self.connection.execute(
                "PRAGMA table_info(memory_items)")}
            valid_legacy_proposals = (self._valid_proposals_before_migration()
                if not {"created_at", "evidence_chain_json"} <= item_columns else [])
            self._migrate_context()
            self._migrate_lifecycle()
            receipts.initialize_inner(self)
            for proposal in valid_legacy_proposals:
                current = (self._item(proposal["user_id"], proposal["memory_id"])
                           if proposal["memory_id"] else None)
                digest = self._target_digest(proposal["user_id"], proposal["action"], current,
                                             proposal["key"])
                self.connection.execute(
                    "UPDATE memory_proposals SET target_digest=? WHERE proposal_id=?",
                    (digest, proposal["proposal_id"]))
            # Existing pending records remain operable through the original confirm API.
            for row in self._execute(
                "SELECT * FROM memory_items WHERE status='pending' AND memory_id NOT IN "
                "(SELECT pending_memory_id FROM memory_proposals "
                "WHERE pending_memory_id IS NOT NULL)"
            ).fetchall():
                active = self._active(row["user_id"], row["key"])
                self._create_proposal(row["user_id"], "update" if active else "create", active,
                    row["key"], row["value"], "这条记忆需要本人确认。", row["source_session_id"],
                    row["memory_id"])
            self.connection.execute(
                "INSERT OR IGNORE INTO memory_schema_versions(component,version,applied_at) "
                "VALUES ('long_term_memory',2,?)", (lifecycle.utc_now().isoformat(),))
            self.connection.execute(
                "UPDATE memory_schema_versions SET version=2,applied_at=? "
                "WHERE component='long_term_memory' AND version<2",
                (lifecycle.utc_now().isoformat(),))

    def _migrate_context(self):
        for table, name in (("memory_jobs", "context_json"),
                            ("memory_items", "evidence_chain_json"),
                            ("memory_state", "context_after")):
            columns = {row[1] for row in self.connection.execute(f"PRAGMA table_info({table})")}
            if name not in columns:
                self.connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} TEXT")
                if table == "memory_state":
                    # Old databases cannot prove which earlier histories followed a forget/edit.
                    self.connection.execute("UPDATE memory_state SET context_after=?",
                                            (lifecycle.utc_now().isoformat(),))
        self.connection.execute(
            "INSERT OR IGNORE INTO memory_schema_versions(component,version,applied_at) "
            "VALUES ('memory_context',1,?)", (lifecycle.utc_now().isoformat(),))
        self.connection.execute("UPDATE memory_schema_versions SET version=1,applied_at=? "
            "WHERE component='memory_context' AND version<1", (lifecycle.utc_now().isoformat(),))

    def _valid_proposals_before_migration(self):
        """Rebase only still-valid old previews; stale authorization must stay stale."""
        valid = []
        for proposal in self._execute("SELECT * FROM memory_proposals").fetchall():
            try:
                current = (self._item(proposal["user_id"], proposal["memory_id"])
                           if proposal["memory_id"] else None)
            except MemoryError:
                continue
            digest = self._target_digest(proposal["user_id"], proposal["action"], current,
                                         proposal["key"])
            if digest == proposal["target_digest"]:
                valid.append(dict(proposal))
        return valid

    def _prepare_migration(self):
        # executescript would silently commit the caller's transaction. Reject first,
        # outside the connection context, so neither backup nor failure alters it.
        if self.connection.in_transaction:
            raise MemoryError(409, "MEMORY_MIGRATION_TRANSACTION",
                              "记忆初始化需要独立事务，请先完成当前事务。")
        versions = self.connection.execute("SELECT name FROM sqlite_master WHERE type='table' "
                                            "AND name='memory_schema_versions'").fetchone()
        context_version = None
        if versions:
            for component, maximum in (("long_term_memory", 2), ("memory_context", 1),
                                       ("memory_consistency", 1)):
                row = self.connection.execute("SELECT version FROM memory_schema_versions "
                    "WHERE component=?", (component,)).fetchone()
                if row and row[0] > maximum:
                    raise MemoryError(409, "MEMORY_SCHEMA_UNSUPPORTED",
                                      "记忆数据库版本较新，无法迁移。")
                if component == "memory_context" and row:
                    context_version = row[0]
        columns = {row[1] for row in self.connection.execute("PRAGMA table_info(memory_items)")}
        required = {"created_at", "last_evidenced_at", "last_confirmed_at", "review_at",
                    "expires_at", "schema_version", "policy_version", "timestamp_source"}
        context_columns = {table: {row[1] for row in self.connection.execute(
            f"PRAGMA table_info({table})")}
            for table in ("memory_items", "memory_jobs", "memory_state")}
        needs_context = context_version != 1 or any(
            name not in context_columns[table] for table, name in (
            ("memory_items", "evidence_chain_json"), ("memory_jobs", "context_json"),
            ("memory_state", "context_after")))
        consistency = self.connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='memory_turn_results'").fetchone()
        if not columns or (required <= columns and not needs_context and consistency):
            return
        database = next((row[2] for row in self.connection.execute("PRAGMA database_list")
                         if row[1] == "main"), "")
        if not database:  # In-memory databases have no recovery file to preserve.
            return
        source = Path(database)
        label = ("memory-v1" if not required <= columns else
                 "memory-context-v0" if needs_context else "memory-consistency-v0")
        backup_path = source.with_name(f"{source.stem}.{label}-backup-{uuid4().hex}.sqlite3")
        # A separate SQLite file is necessary: copying the main file alone can miss WAL data.
        with backup_path.open("xb"):
            pass
        backup = sqlite3.connect(backup_path)
        try:
            self.connection.backup(backup)
        finally:
            backup.close()

    def _migrate_lifecycle(self):
        fields = {
            "schema_version": "INTEGER NOT NULL DEFAULT 2",
            "created_at": "TEXT", "last_evidenced_at": "TEXT", "last_confirmed_at": "TEXT",
            "review_at": "TEXT", "expires_at": "TEXT",
            "policy_version": "INTEGER NOT NULL DEFAULT 1",
            "timestamp_source": "TEXT NOT NULL DEFAULT 'legacy_updated_at'",
        }
        columns = {row[1] for row in self.connection.execute("PRAGMA table_info(memory_items)")}
        for name, declaration in fields.items():
            if name not in columns:
                self.connection.execute(f"ALTER TABLE memory_items ADD COLUMN {name} {declaration}")
        for row in self._execute("SELECT * FROM memory_items WHERE created_at IS NULL"):
            review = lifecycle.review_deadline(row["key"], row["updated_at"], None)
            self.connection.execute("UPDATE memory_items SET created_at=?,last_evidenced_at=?,"
                                    "review_at=? WHERE memory_id=?",
                                    (row["updated_at"], row["updated_at"], review,
                                     row["memory_id"]))
        columns = {row[1] for row in self.connection.execute("PRAGMA table_info(memory_jobs)")}
        if "evidenced_at" not in columns:
            self.connection.execute("ALTER TABLE memory_jobs ADD COLUMN evidenced_at TEXT")
        if "outcome" not in columns:
            self.connection.execute("ALTER TABLE memory_jobs ADD COLUMN outcome TEXT")
        columns = {row[1] for row in self.connection.execute("PRAGMA table_info(memory_turns)")}
        if "evidenced_at" not in columns:
            self.connection.execute("ALTER TABLE memory_turns ADD COLUMN evidenced_at TEXT")
        # A legacy job has no trustworthy message timestamp; retire rather than fabricate one.
        self.connection.execute("UPDATE memory_jobs SET status='retired',message='',"
                                "context_json=NULL,"
                                "lease_until=0,"
                                "lease_token='' WHERE evidenced_at IS NULL "
                                "AND status IN ('queued','running')")

    def _execute(self, sql: str, parameters=()) -> sqlite3.Cursor:
        # A cursor-local factory preserves every other service's connection configuration.
        cursor = self.connection.cursor()
        cursor.row_factory = sqlite3.Row
        return cursor.execute(sql, parameters)

    @contextmanager
    def _transaction(self):
        with self.lock:
            self.connection.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self.connection.rollback()
                raise
            else:
                self.connection.commit()

    def _state(self, user_id: str):
        return self._execute("SELECT * FROM memory_state WHERE user_id=?", (user_id,)).fetchone()

    def _ensure_state(self, user_id: str) -> None:
        self.connection.execute(
            "INSERT OR IGNORE INTO memory_state(user_id) VALUES (?)", (user_id,)
        )

    def snapshot(self, user_id: str) -> MemorySnapshot:
        with self.lock:
            rows = self._execute(
                "SELECT s.enabled,s.revision,i.memory_id,i.key,i.value,i.status,i.source_excerpt,"
                "i.source_session_id,i.origin,i.updated_at,i.schema_version,i.created_at,"
                "i.last_evidenced_at,i.last_confirmed_at,i.review_at,i.expires_at,"
                "i.policy_version,i.timestamp_source FROM (SELECT ? AS user_id) owner "
                "LEFT JOIN memory_state s USING(user_id) LEFT JOIN memory_items i USING(user_id) "
                "ORDER BY i.rowid",
                (user_id,),
            ).fetchall()
            return MemorySnapshot(
                enabled=bool(rows[0]["enabled"]),
                revision=rows[0]["revision"] or 0,
                items=[
                    MemoryItem(
                        **lifecycle.lifecycle_metadata(row["key"], row["status"], row),
                        **{
                            key: value
                            for key, value in dict(row).items()
                            if key not in {"enabled", "revision"}
                        }
                    )
                    for row in rows
                    if row["memory_id"] is not None
                ],
                proposals=[MemoryProposal(
                    proposal_id=row["proposal_id"], action=row["action"],
                    memory_id=row["memory_id"], key=row["key"], before=row["before_value"],
                    after=row["after_value"], reason=row["reason"],
                    source_session_id=row["source_session_id"] or "",
                    base_revision=rows[0]["revision"] or 0,
                ) for row in self._execute(
                    "SELECT * FROM memory_proposals WHERE user_id=? ORDER BY rowid", (user_id,)
                ).fetchall()],
            )

    @staticmethod
    def _digest(value) -> str:
        return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
            separators=(",", ":"), default=str).encode()).hexdigest()

    @staticmethod
    def _target(key, value=None) -> str:
        if key == "long_term_goal":
            if isinstance(value, str) and value.strip():
                value = canonical_goal_value(value, value)
            return key + ":" + MemoryStore._digest(value)
        return key

    def turn_receipt(self, user_id, turn_id):
        return receipts.query(self, user_id, turn_id)

    def _active(self, user_id, key):
        return self._execute("SELECT * FROM memory_items WHERE user_id=? AND key=? "
            "AND status='active' ORDER BY rowid LIMIT 1", (user_id, key)).fetchone()

    def _target_digest(self, user_id, action, current, key=None):
        if action == "clear":
            data = [dict(row) for row in self._execute(
                "SELECT * FROM memory_items WHERE user_id=? ORDER BY memory_id", (user_id,))]
            experience_revision = experience_clear_digest(self.connection, user_id)
            if experience_revision is not None:
                data.append({"experience_revision": experience_revision})
        elif current is not None:
            data = dict(current)
        else:
            data = [dict(row) for row in self._execute(
                "SELECT * FROM memory_items WHERE user_id=? AND key=? AND status='active'",
                (user_id, key))] if key != "long_term_goal" else []
        return self._digest(data)

    def _create_proposal(self, user_id, action, current, key, value, reason, session_id,
                         pending_id=None):
        # One pending scalar change per target; replacing it removes the old preview text.
        if key != "long_term_goal":
            self._purge_proposals(user_id, key=key, clear_only=action == "clear")
        proposal_id = str(uuid4())
        before = current["value"] if current else None
        if action == "clear":
            before = f"{len(self.snapshot(user_id).items)}条长期记忆"
        self.connection.execute(
            "INSERT INTO memory_proposals VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (proposal_id, user_id, action, current["memory_id"] if current else None, key,
             before, value, reason, session_id, self._target_digest(user_id, action, current, key),
             pending_id, datetime.now(UTC).isoformat()),
        )
        return proposal_id

    def _purge_proposals(self, user_id, *, key=None, memory_id=None, clear_only=False, value=None):
        clause, args = "user_id=?", [user_id]
        if clear_only:
            clause += " AND action='clear'"
        elif key is not None:
            clause += " AND key=?"
            args.append(key)
            if key == "long_term_goal":
                if value is None and memory_id is None:
                    return
                clause += " AND (after_value=? OR memory_id=?)"
                args.extend([value, memory_id])
        elif memory_id is not None:
            clause += " AND (memory_id=? OR pending_memory_id=? OR action='clear')"
            args.extend([memory_id, memory_id])
        rows = self._execute("SELECT pending_memory_id FROM memory_proposals WHERE " + clause,
                             args).fetchall()
        self.connection.execute("DELETE FROM memory_proposals WHERE " + clause, args)
        for row in rows:
            if row[0]:
                self.connection.execute("DELETE FROM memory_items WHERE user_id=? AND memory_id=? "
                                        "AND status='pending'", (user_id, row[0]))

    def prepare_turn_inner(self, user_id: str, turn_id: str) -> int | None:
        generation = self.capture(user_id)
        if generation is None:
            return None
        self.connection.execute(
            "INSERT OR IGNORE INTO memory_turns(user_id,turn_id,generation,evidenced_at) "
            "VALUES(?,?,?,?)", (user_id, turn_id, generation, lifecycle.utc_now().isoformat()))
        return self._execute("SELECT seq FROM memory_turns WHERE user_id=? AND turn_id=?",
                             (user_id, turn_id)).fetchone()[0]

    def _bump(self, user_id, turn_id=None, handled=None):
        self.connection.execute("UPDATE memory_state SET "
                                "revision=revision+1,generation=generation+1,context_after=? "
                                "WHERE user_id=?", (lifecycle.utc_now().isoformat(), user_id))
        self._retire_user_jobs(user_id, preserve_turn=turn_id)
        if turn_id is not None:
            self.connection.execute("UPDATE memory_turns SET generation=?,handled=? "
                "WHERE user_id=? AND turn_id=?", (self.capture(user_id), json.dumps(handled or []),
                                                user_id, turn_id))

    def _version(self, user_id, target, seq):
        self.connection.execute("INSERT INTO memory_key_versions VALUES(?,?,?) "
            "ON CONFLICT(user_id,target) DO UPDATE SET seq=MAX(seq,excluded.seq)",
            (user_id, target, seq))

    def _newer(self, user_id, target, seq):
        return bool(self._execute("SELECT 1 FROM memory_key_versions WHERE user_id=? "
            "AND target IN (?, '*') AND seq>?", (user_id, target, seq)).fetchone())

    def agent_receipt(self, user_id, turn_id, payload):
        operation_id = str(uuid5(NAMESPACE_URL,
            f"campusflow-memory:{turn_id}:{self._digest(payload)}"))
        with self.lock:
            row = self._execute("SELECT receipt FROM memory_agent_operations "
                "WHERE user_id=? AND operation_id=?", (user_id, operation_id)).fetchone()
            return json.loads(row[0]) if row else None

    def _prepared_context_json(self, user_id, turn_id):
        exists = self.connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                                         "AND name='memory_run_context'").fetchone()
        if not exists:
            return None
        row = self._execute("SELECT context_json FROM memory_run_context "
                            "WHERE user_id=? AND run_id=?", (user_id, turn_id)).fetchone()
        return row[0] if row else None

    def _validated_context_chain(self, context_json, proof_json, candidate, *, user_id,
                                  session_id, turn_id, generation, evidenced_at,
                                  message=None, prepared_json=None, require_prepared=False):
        """Recheck trusted identity and evidence while holding the write transaction."""
        if not context_json or not proof_json or (require_prepared and not prepared_json):
            return None
        try:
            context = MemoryConversation.model_validate_json(context_json)
            current = next((part for part in context.messages
                            if part.ref == context.current_ref), None)
            turn = self._execute("SELECT generation,evidenced_at FROM memory_turns "
                "WHERE user_id=? AND turn_id=?", (user_id, turn_id)).fetchone()
            state = self._state(user_id)
            evidence_time = lifecycle.parse_time(evidenced_at)
            if (context.user_id != user_id or context.session_id != session_id
                    or context.turn_id != turn_id or context.generation != generation
                    or turn is None or turn["generation"] != generation
                    or not state or not state["enabled"] or state["generation"] != generation
                    or current is None or current.role != "user"
                    or candidate.evidence not in current.text
                    or (message is not None and current.text != message)
                    or lifecycle.parse_time(current.created_at) != evidence_time
                    or lifecycle.parse_time(turn["evidenced_at"]) != evidence_time):
                return None
            if prepared_json is not None:
                prepared = MemoryConversation.model_validate_json(prepared_json)
                supplied = context.model_dump(mode="json", exclude={"generation"})
                frozen = prepared.model_dump(mode="json", exclude={"generation"})
                if supplied != frozen:
                    return None
            return validated_chain(context_json, proof_json, candidate)
        except (ValidationError, ValueError, TypeError, StopIteration):
            return None

    def agent_change(self, user_id, *, session_id, turn_id, action, key=None, value=None,
                     memory_id=None, base_revision=None, evidence="", explicit_save=False,
                     explicit_update=False, requires_confirmation=False, request_payload=None,
                     confirmation_reason=None, explicit_valid_until=None, clear_expiry=False,
                     context_json=None, context_proof=None):
        payload = request_payload or {"action": action, "key": key, "value": value,
                                      "memory_id": memory_id, "session_id": session_id}
        fingerprint = self._digest(payload)
        operation_id = str(uuid5(NAMESPACE_URL, f"campusflow-memory:{turn_id}:{fingerprint}"))
        with self._transaction():
            previous = self._execute("SELECT * FROM memory_agent_operations WHERE user_id=? "
                                    "AND operation_id=?", (user_id, operation_id)).fetchone()
            if previous:
                return json.loads(previous["receipt"])
            state = self._state(user_id)
            revision = state["revision"] if state else 0
            def result(status, message, proposal_id=None):
                reply = {"memory_operation": True, "status": status, "action": action,
                         "message": message, "revision": self.snapshot(user_id).revision}
                if proposal_id:
                    reply["proposal_id"] = proposal_id
                if status in {"applied", "pending", "unchanged"}:
                    receipts.operation_inner(self, user_id, turn_id, session_id,
                        self._target(key, value) if key else "*", action=action, key=key,
                        value=value, state=status, proposal_id=proposal_id, memory_id=memory_id)
                    self.connection.execute("INSERT INTO memory_agent_operations VALUES(?,?,?,?)",
                        (user_id, operation_id, fingerprint, json.dumps(reply, ensure_ascii=False)))
                return reply
            if not state or not state["enabled"]:
                return result("rejected", "请先在设置中开启长期记忆。")
            if base_revision is not None and base_revision != revision:
                return result("conflict", "记忆已更新，请重新查询后操作。")
            self.prepare_turn_inner(user_id, turn_id)
            turn = self._execute("SELECT * FROM memory_turns WHERE user_id=? AND turn_id=?",
                                 (user_id, turn_id)).fetchone()
            target = self._target(key, value) if key else "*"
            if (turn["generation"] != state["generation"]
                    or self._newer(user_id, target, turn["seq"])):
                return result("conflict", "已有较新的记忆操作，请按当前意图重新发起。")
            if self._execute("SELECT 1 FROM memory_deleted_sessions "
                             "WHERE user_id=? AND session_id=?",
                             (user_id, session_id)).fetchone():
                return result("rejected", "来源会话已删除，无法保存记忆。")
            evidence_chain = None
            if context_json is not None or context_proof is not None:
                if action not in {"create", "update"} or clear_expiry:
                    return result("rejected", "跨轮依据只能保存明确采纳的资料。")
                try:
                    contextual = MemoryCandidate(key=key, value=value, evidence=evidence,
                        requires_confirmation=requires_confirmation or key == "health",
                        explicit_valid_until=explicit_valid_until)
                except (ValidationError, ValueError, TypeError):
                    return result("rejected", "跨轮资料依据无效，请重新明确说明。")
                prepared = self._prepared_context_json(user_id, turn_id)
                evidence_chain = self._validated_context_chain(context_json, context_proof,
                    contextual, user_id=user_id, session_id=session_id, turn_id=turn_id,
                    generation=state["generation"], evidenced_at=turn["evidenced_at"],
                    prepared_json=prepared, require_prepared=True)
                if not evidence_chain:
                    return result("rejected", "跨轮资料依据无效，请重新明确说明。")
                explicit_save = explicit_update = False
                requires_confirmation = contextual.requires_confirmation
            current = self._item(user_id, memory_id) if memory_id else (
                self._active(user_id, key) if key and key != "long_term_goal" else None)
            if current is not None and key and current["key"] != key:
                return result("rejected", "记忆目标与类型不匹配。")
            if current is not None and current["status"] == "pending" and action != "delete":
                return result("rejected", "这条记忆尚待确认，请先接受或保留原变更。")
            handled = json.loads(turn["handled"])
            if target not in handled:
                handled.append(target)
            if action == "review":
                if current is None:
                    return result("rejected", "请指定要复核的准确记忆。")
                self._review_item(user_id, current["memory_id"], explicit_valid_until, clear_expiry)
                target = self._target(current["key"], current["value"])
                handled.append(target)
            elif action in {"create", "update"}:
                self._validate_expiry(explicit_valid_until, clear_expiry)
                if key == "long_term_goal" and current is None:
                    current = self._execute("SELECT * FROM memory_items WHERE user_id=? AND key=? "
                        "AND value=? AND status='active'", (user_id, key, value)).fetchone()
                    goals = self._execute("SELECT * FROM memory_items WHERE user_id=? AND key=? "
                        "AND status='active'", (user_id, key)).fetchall()
                    equivalents = [row for row in goals
                                   if goal_relation(row["value"], value) == "same"]
                    if current is None and len(equivalents) == 1:
                        current = equivalents[0]
                        value = current["value"]
                    elif current is None and any(
                            goal_relation(row["value"], value) != "different" for row in goals):
                        requires_confirmation = True
                        confirmation_reason = "可能与已有长期目标相关，请核对完整内容后确认。"
                if (current is not None and current["value"] == value
                        and current["status"] == "active"):
                    expiry_change = (clear_expiry or (explicit_valid_until and
                        lifecycle.expiry_from_date(explicit_valid_until) != current["expires_at"]))
                    if expiry_change:
                        return result("rejected", "修改有效期限请明确复核当前记忆并确认新期限。")
                    if lifecycle.lifecycle_metadata(key, "active", current)[
                            "lifecycle_status"] == "expired":
                        return result("rejected", "记忆已过期，请明确复核并指定新的有效期限。")
                    if key == "health" or requires_confirmation:
                        self.connection.execute(
                            "UPDATE memory_turns SET handled=? WHERE user_id=? AND turn_id=?",
                            (json.dumps(handled), user_id, turn_id))
                        self._version(user_id, target, turn["seq"])
                        return result("unchanged", "这条记忆已经存在，本次未复核或延长有效期。")
                    if explicit_save and current["origin"] != "manual":
                        self._purge_proposals(user_id, key=key, value=value,
                                              memory_id=current["memory_id"])
                        self._write_item(user_id, key, value, "active", "", None, "manual",
                                         current["memory_id"], evidence_at=turn["evidenced_at"])
                        self._version(user_id, target, turn["seq"])
                        self._bump(user_id, turn_id, handled)
                        return result("applied", "已独立保存这条长期记忆。")
                    self.connection.execute("UPDATE memory_turns SET handled=? WHERE user_id=? AND "
                        "turn_id=?", (json.dumps(handled), user_id, turn_id))
                    self._version(user_id, target, turn["seq"])
                    self._write_item(user_id, key, value, "active",
                        evidence if evidence_chain and current["origin"] == "auto"
                        else current["source_excerpt"],
                        session_id if evidence_chain and current["origin"] == "auto"
                        else current["source_session_id"], current["origin"], current["memory_id"],
                        confirmed=False, evidence_at=turn["evidenced_at"],
                        evidence_chain_json=evidence_chain if current["origin"] == "auto" else None)
                    self.connection.execute("UPDATE memory_state SET revision=revision+1 "
                                            "WHERE user_id=?", (user_id,))
                    return result("unchanged", "这条记忆已经保存。")
                scope_missing = bool(current and current["expires_at"] and
                                     not explicit_valid_until and not clear_expiry)
                context_expiry_change = bool(evidence_chain and current and explicit_valid_until
                    and lifecycle.expiry_from_date(explicit_valid_until) != current["expires_at"])
                if (scope_missing or context_expiry_change or requires_confirmation or (
                        current is not None and current["origin"] == "manual"
                        and not (explicit_save or explicit_update))):
                    reason = ("原记忆有明确有效期限，请先说明新内容的适用期限；"
                              "仅点击确认不会取消旧期限。" if scope_missing else
                              confirmation_reason) or (
                              "这条敏感或含糊信息需要本人确认。" if requires_confirmation else
                              "与本人已确认的记忆冲突，需要确认后替换。")
                    pending_id = self._pending_item(user_id, key, value, evidence, session_id,
                        explicit_valid_until, evidence_at=turn["evidenced_at"],
                        evidence_chain_json=evidence_chain)
                    proposal_id = self._create_proposal(user_id, "update" if current else "create",
                        current, key, value, reason, session_id, pending_id)
                    self._version(user_id, target, turn["seq"])
                    self._bump(user_id, turn_id, handled)
                    return result("pending", reason, proposal_id)
                self._purge_proposals(user_id, key=key, value=value,
                                      memory_id=current["memory_id"] if current else None)
                if current is not None and key == "long_term_goal":
                    self._version(user_id, self._target(key, current["value"]), turn["seq"])
                independent = explicit_save or (explicit_update and current is not None
                                                and current["origin"] == "manual")
                self._write_item(user_id, key, value, "active", "" if independent else evidence,
                    None if independent else session_id, "manual" if independent else "auto",
                    current["memory_id"] if current else None,
                    evidence_at=turn["evidenced_at"], evidence_chain_json=evidence_chain)
                if explicit_valid_until or clear_expiry:
                    saved = (self._active(user_id, key) if key != "long_term_goal"
                             else self._execute(
                        "SELECT * FROM memory_items WHERE user_id=? AND key=? AND value=? "
                        "AND status='active'", (user_id, key, value)).fetchone())
                    self.connection.execute(
                        "UPDATE memory_items SET expires_at=? WHERE memory_id=?",
                        (lifecycle.expiry_from_date(explicit_valid_until) if explicit_valid_until
                         else None, saved["memory_id"]))
            elif action == "delete":
                if current is None:
                    return result("rejected", "请明确要遗忘的唯一记忆。")
                target = self._target(current["key"], current["value"])
                handled.append(target)
                self._purge_proposals(user_id, memory_id=current["memory_id"])
                self.connection.execute("DELETE FROM memory_items WHERE user_id=? AND memory_id=?",
                                        (user_id, current["memory_id"]))
            elif action == "clear":
                if (not self.snapshot(user_id).items
                        and not has_experiences(self.connection, user_id)):
                    return result("unchanged", "目前没有需要清空的长期记忆。")
                proposal_id = self._create_proposal(user_id, "clear", None, None, None,
                    "清空全部长期记忆需要本人确认；不会删除原始聊天记录。", session_id)
                self._bump(user_id, turn_id, handled)
                return result("pending", "请确认是否清空全部长期记忆。", proposal_id)
            self._version(user_id, target, turn["seq"])
            self._bump(user_id, turn_id, handled)
            return result("applied", {"create": "已保存长期记忆。", "update": "已更新长期记忆。",
                                      "delete": "已删除这条长期记忆。",
                                      "review": "已复核这条长期记忆。"}[action])

    def _pending_item(self, user_id, key, value, evidence, session_id, explicit_valid_until=None,
                      *, evidence_at=None, evidence_chain_json=None):
        self._purge_proposals(user_id, key=key, value=value)
        prior = self._execute("SELECT memory_id FROM memory_items WHERE user_id=? AND key=? "
            "AND status='pending'", (user_id, key)).fetchone() if key != "long_term_goal" else None
        pending_id = prior[0] if prior else str(uuid4())
        self._write_item(user_id, key, value, "pending", evidence, session_id, "auto", pending_id,
                         explicit_valid_until=explicit_valid_until, evidence_at=evidence_at,
                         evidence_chain_json=evidence_chain_json)
        return pending_id

    def resolve_proposal(self, user_id, proposal_id, decision, operation_id, base_revision,
                         *, turn_id=None, session_id=""):
        if decision not in {"accept", "reject"}:
            raise MemoryError(422, "MEMORY_DECISION_INVALID", "请选择接受或保留原记忆。")
        fingerprint = self._digest({"proposal_id": proposal_id, "decision": decision,
                                    "base_revision": base_revision})
        with self._transaction():
            receipt = self._execute("SELECT fingerprint FROM memory_operations WHERE user_id=? "
                "AND operation_id=?", (user_id, str(operation_id))).fetchone()
            if receipt:
                if receipt[0] != fingerprint:
                    raise MemoryError(409, "MEMORY_OPERATION_REUSED",
                                      "操作标识已被使用，请重新发起操作。")
                return self.snapshot(user_id)
            proposal = self._execute("SELECT * FROM memory_proposals "
                                     "WHERE user_id=? AND proposal_id=?",
                                     (user_id, proposal_id)).fetchone()
            if proposal is None:
                raise MemoryError(404, "MEMORY_PROPOSAL_NOT_FOUND",
                                  "待确认变更不存在或已经处理，请刷新。")
            if base_revision != self.snapshot(user_id).revision:
                raise MemoryError(409, "MEMORY_REVISION_CONFLICT", "记忆已更新，请刷新后重新操作。")
            if decision == "accept":
                current = (self._item(user_id, proposal["memory_id"])
                           if proposal["memory_id"] else None)
                digest = self._target_digest(user_id, proposal["action"], current, proposal["key"])
                if digest != proposal["target_digest"]:
                    raise MemoryError(409, "MEMORY_PROPOSAL_STALE",
                                      "目标记忆已变化，请重新发起变更。")
                if proposal["action"] == "clear":
                    self.connection.execute("DELETE FROM memory_items WHERE user_id=?", (user_id,))
                    reset_experiences(self.connection, user_id)
                    self._purge_proposals(user_id)
                elif proposal["action"] == "delete":
                    self._purge_proposals(user_id, memory_id=proposal["memory_id"])
                    self.connection.execute("DELETE FROM memory_items "
                                            "WHERE user_id=? AND memory_id=?",
                                            (user_id, proposal["memory_id"]))
                else:
                    pending = (self._item(user_id, proposal["pending_memory_id"])
                               if proposal["pending_memory_id"] else None)
                    self._manual_save(user_id, MemoryOperation(operation_id=operation_id,
                        base_revision=base_revision, action="save", key=proposal["key"],
                        value=proposal["after_value"], memory_id=proposal["memory_id"],
                        explicit_valid_until=(lifecycle.parse_time(pending["expires_at"])
                            .astimezone(lifecycle.SHANGHAI).date() - lifecycle.timedelta(days=1))
                        if pending and pending["expires_at"] else None))
            if proposal["pending_memory_id"]:
                self.connection.execute("DELETE FROM memory_items WHERE user_id=? AND memory_id=? "
                    "AND status='pending'", (user_id, proposal["pending_memory_id"]))
            self.connection.execute("DELETE FROM memory_proposals "
                                    "WHERE user_id=? AND proposal_id=?",
                                    (user_id, proposal_id))
            receipts.resolve_inner(self, user_id, proposal, decision)
            if turn_id:
                self.prepare_turn_inner(user_id, turn_id)
                action = (proposal["action"] if proposal["action"] in {"clear", "delete"}
                          else "resolve")
                receipts.operation_inner(self, user_id, turn_id, session_id,
                    "resolve:" + proposal_id, action=action, key=proposal["key"],
                    value=proposal["after_value"] if decision == "accept" else None,
                    state="applied" if decision == "accept" else "unchanged",
                    reason_code="APPLIED" if decision == "accept" else "CONFIRMATION_REJECTED")
            self._bump(user_id)
            self.connection.execute("INSERT INTO memory_operations VALUES(?,?,?)",
                                    (user_id, str(operation_id), fingerprint))
            return self.snapshot(user_id)

    def capture(self, user_id: str) -> int | None:
        with self.lock:
            state = self._state(user_id)
            return state["generation"] if state and state["enabled"] else None

    def context_floor(self, user_id: str) -> str | None:
        with self.lock:
            state = self._state(user_id)
            return state["context_after"] if state else None

    def _item(self, user_id: str, memory_id: str):
        row = self._execute(
            "SELECT * FROM memory_items WHERE user_id=? AND memory_id=?",
            (user_id, memory_id),
        ).fetchone()
        if row is None:
            raise MemoryError(404, "MEMORY_NOT_FOUND", "这条记忆不存在或已删除，请刷新后重试。")
        return row

    def _write_item(self, user_id, key, value, status, excerpt, session_id, origin, memory_id=None,
                    *, evidence_at=None, confirmed=None, explicit_valid_until=None,
                    clear_expiry=False, inherited_expiry=None, confirmation_at=None,
                    evidence_chain_json=None):
        existing = memory_id and self._execute(
            "SELECT * FROM memory_items WHERE user_id=? AND memory_id=?",
            (user_id, memory_id)).fetchone()
        if (existing and key == "long_term_goal" and origin == "auto"
                and existing["origin"] == "auto" and not confirmed
                and goal_relation(existing["value"], value) == "same"):
            from .memory_goal_merge import retain_merged_goal_sources
            provenance = retain_merged_goal_sources(
                existing, excerpt, session_id, evidence_chain_json)
            excerpt = provenance["source_excerpt"]
            session_id = provenance["source_session_id"]
            evidence_chain_json = provenance["evidence_chain_json"]
        if not existing and not self._has_capacity(user_id):
            raise MemoryError(409, "MEMORY_LIMIT_REACHED", "最多保存100条记忆，请先删除部分记忆。")
        memory_id = memory_id or str(uuid4())
        now = lifecycle.utc_now().isoformat()
        evidence_at = evidence_at or now
        prior_evidence = existing["last_evidenced_at"] if existing else None
        evidenced = max(filter(None, (prior_evidence, evidence_at)),
                        key=lifecycle.parse_time)
        confirmed = origin == "manual" and status == "active" if confirmed is None else confirmed
        confirmed_at = ((confirmation_at or now) if confirmed else
                        existing["last_confirmed_at"] if existing else None)
        expiry = (lifecycle.expiry_from_date(explicit_valid_until) if explicit_valid_until else
                  None if clear_expiry else
                  existing["expires_at"] if existing else inherited_expiry)
        self.connection.execute(
            "INSERT INTO memory_items (memory_id,user_id,key,value,status,source_excerpt,"
            "source_session_id,origin,updated_at,schema_version,created_at,last_evidenced_at,"
            "last_confirmed_at,review_at,expires_at,policy_version,timestamp_source,"
            "evidence_chain_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 2, ?, ?, ?, ?, ?, 1, ?, ?) "
            "ON CONFLICT(memory_id) DO UPDATE SET key=excluded.key,value=excluded.value,"
            "status=excluded.status,source_excerpt=excluded.source_excerpt,"
            "source_session_id=excluded.source_session_id,origin=excluded.origin,"
            "updated_at=excluded.updated_at,last_evidenced_at=excluded.last_evidenced_at,"
            "last_confirmed_at=excluded.last_confirmed_at,review_at=excluded.review_at,"
            "expires_at=excluded.expires_at,timestamp_source=excluded.timestamp_source,"
            "evidence_chain_json=excluded.evidence_chain_json",
            (
                memory_id,
                user_id,
                key,
                value,
                status,
                excerpt,
                session_id,
                origin,
                now, existing["created_at"] if existing else now, evidenced, confirmed_at,
                lifecycle.review_deadline(key, evidenced, confirmed_at), expiry,
                "legacy_updated_at" if existing and existing["timestamp_source"]
                == "legacy_updated_at" else "server", evidence_chain_json,
            ),
        )

    def _has_capacity(self, user_id: str) -> bool:
        return (
            self._execute(
                "SELECT count(*) AS total FROM memory_items WHERE user_id=?", (user_id,)
            ).fetchone()["total"]
            < 100
        )

    def _manual_save(self, user_id: str, request: MemoryOperation) -> None:
        current = self._item(user_id, request.memory_id) if request.memory_id else None
        if current is None and request.key != "long_term_goal":
            current = self._active(user_id, request.key)
        scope_owner = (self._active(user_id, request.key)
                       if request.key != "long_term_goal" else current)
        if (scope_owner and scope_owner["expires_at"] and scope_owner["value"] != request.value
                and not request.explicit_valid_until and not request.clear_expiry):
            raise MemoryError(409, "MEMORY_SCOPE_REQUIRED", "请明确新记忆的有效期限。")
        self._validate_expiry(request.explicit_valid_until, request.clear_expiry)
        memory_id = current["memory_id"] if current else None
        self._purge_proposals(user_id, key=request.key, value=request.value,
                              memory_id=request.memory_id)
        self._purge_proposals(user_id, clear_only=True)
        if request.key != "long_term_goal":
            slots = self._execute(
                "SELECT memory_id,status FROM memory_items WHERE user_id=? AND key=? "
                "ORDER BY CASE status WHEN 'active' THEN 0 ELSE 1 END",
                (user_id, request.key),
            ).fetchall()
            if not memory_id and slots:
                memory_id = slots[0]["memory_id"]
            self.connection.execute(
                "DELETE FROM memory_items WHERE user_id=? AND key=? AND memory_id<>?",
                (user_id, request.key, memory_id or ""),
            )
        self._write_item(
            user_id, request.key, request.value, "active", "", None, "manual", memory_id,
            explicit_valid_until=request.explicit_valid_until, clear_expiry=request.clear_expiry,
        )

    @staticmethod
    def _validate_expiry(explicit_valid_until, clear_expiry=False):
        if explicit_valid_until and clear_expiry:
            raise MemoryError(422, "MEMORY_EXPIRY_INVALID", "请仅选择一种有效期限设置。")
        if explicit_valid_until:
            try:
                expiry = lifecycle.parse_time(lifecycle.expiry_from_date(explicit_valid_until))
            except (ValueError, OverflowError) as exc:
                raise MemoryError(422, "MEMORY_EXPIRY_INVALID", "有效期限格式或范围无效。") from exc
            if expiry <= lifecycle.utc_now():
                raise MemoryError(422, "MEMORY_EXPIRY_INVALID", "有效期限必须晚于当前时间。")

    def _review_item(self, user_id, memory_id, explicit_valid_until=None, clear_expiry=False):
        current = self._item(user_id, memory_id)
        if current["status"] != "active":
            raise MemoryError(409, "MEMORY_NOT_ACCEPTED", "请先确认待处理的记忆变更。")
        self._validate_expiry(explicit_valid_until, clear_expiry)
        if (lifecycle.lifecycle_metadata(current["key"], current["status"], current)[
                "lifecycle_status"] == "expired" and not explicit_valid_until and not clear_expiry):
            raise MemoryError(409, "MEMORY_SCOPE_REQUIRED", "记忆已过期，请明确新的有效期限。")
        self._purge_proposals(user_id, memory_id=memory_id)
        self._write_item(user_id, current["key"], current["value"], "active",
                         "", None, "manual", memory_id, confirmed=True,
                         evidence_at=current["last_evidenced_at"],
                         explicit_valid_until=explicit_valid_until, clear_expiry=clear_expiry)

    def _retire_user_jobs(self, user_id: str, *, preserve_turn=None) -> None:
        self.connection.execute(
            "UPDATE memory_jobs SET status='retired',message='',context_json=NULL,"
            "lease_until=0,lease_token='' "
            "WHERE user_id=? AND status IN ('queued','running')",
            (user_id,),
        )
        if self.connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                                   "AND name='memory_run_context'").fetchone():
            columns = {row[1] for row in self.connection.execute(
                "PRAGMA table_info(memory_run_context)")}
            if "context_json" in columns:
                self.connection.execute(
                    "UPDATE memory_run_context SET context_json=NULL WHERE user_id=? "
                    "AND (? IS NULL OR run_id<>?)", (user_id, preserve_turn, preserve_turn))

    def operate(self, user_id: str, request: MemoryOperation) -> MemorySnapshot:
        request = MemoryOperation.model_validate(
            request.model_dump(mode="json", exclude_unset=True)
        )
        fingerprint = hashlib.sha256(
            json.dumps(
                request.model_dump(mode="json", exclude_unset=True),
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        with self._transaction():
            receipt = self._execute(
                "SELECT fingerprint FROM memory_operations WHERE user_id=? AND operation_id=?",
                (user_id, str(request.operation_id)),
            ).fetchone()
            if receipt:
                if receipt["fingerprint"] != fingerprint:
                    raise MemoryError(
                        409, "MEMORY_OPERATION_REUSED", "操作标识已被使用，请重新发起操作。"
                    )
                return self.snapshot(user_id)
            state = self._state(user_id)
            if request.base_revision != (state["revision"] if state else 0):
                raise MemoryError(409, "MEMORY_REVISION_CONFLICT", "记忆已更新，请刷新后重新操作。")
            self._ensure_state(user_id)
            if request.action == "settings":
                self.connection.execute(
                    "UPDATE memory_state SET enabled=? WHERE user_id=?",
                    (int(request.enabled), user_id),
                )
                experience_parent_settings(self.connection, user_id, request.enabled,
                    cutoff=getattr(self, "_experience_clock", lambda: datetime.now(UTC))()
                    .isoformat())
            elif request.action == "save":
                self._manual_save(user_id, request)
            elif request.action == "review":
                self._review_item(user_id, request.memory_id, request.explicit_valid_until,
                                  request.clear_expiry)
            elif request.action == "confirm":
                item = self._item(user_id, request.memory_id)
                if item["status"] != "pending":
                    raise MemoryError(409, "MEMORY_NOT_PENDING", "这条记忆已确认，请刷新后查看。")
                self._manual_save(
                    user_id,
                    MemoryOperation(
                        operation_id=request.operation_id,
                        base_revision=request.base_revision,
                        action="save",
                        memory_id=request.memory_id,
                        key=item["key"],
                        value=item["value"],
                        explicit_valid_until=(lifecycle.parse_time(item["expires_at"])
                            .astimezone(lifecycle.SHANGHAI).date() - lifecycle.timedelta(days=1))
                        if item["expires_at"] else None,
                    ),
                )
            elif request.action == "delete":
                self._item(user_id, request.memory_id)
                self._purge_proposals(user_id, memory_id=request.memory_id)
                self.connection.execute(
                    "DELETE FROM memory_items WHERE user_id=? AND memory_id=?",
                    (user_id, request.memory_id),
                )
            else:
                self._purge_proposals(user_id)
                self.connection.execute("DELETE FROM memory_items WHERE user_id=?", (user_id,))
                reset_experiences(self.connection, user_id)
            self._bump(user_id)
            # Hash-only receipts preserve idempotency without retaining forgotten text.
            self.connection.execute(
                "INSERT INTO memory_operations VALUES (?, ?, ?)",
                (user_id, str(request.operation_id), fingerprint),
            )
            return self.snapshot(user_id)

    def enqueue_inner(
        self,
        user_id: str,
        source_id: str,
        session_id: str,
        message: str,
        model: str,
        generation: int | None,
        *,
        context_json: str | None = None,
    ) -> bool:
        with self.lock:
            state = self._state(user_id)
            if not state or not state["enabled"] or state["generation"] != generation:
                return False
            if self._execute(
                "SELECT 1 FROM memory_deleted_sessions WHERE user_id=? AND session_id=?",
                (user_id, session_id),
            ).fetchone():
                return False
            turn_id = source_id.removeprefix("run:")
            self.prepare_turn_inner(user_id, turn_id)
            turn = self._execute("SELECT seq,generation,evidenced_at FROM memory_turns "
                                 "WHERE user_id=? "
                                 "AND turn_id=?", (user_id, turn_id)).fetchone()
            if turn["generation"] != state["generation"]:
                return False
            result = self.connection.execute(
                "INSERT OR IGNORE INTO memory_jobs "
                "(id,user_id,source_id,session_id,generation,model,message,turn_seq,evidenced_at,"
                "context_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (uuid4().hex, user_id, source_id, session_id, generation, model, message[:4000],
                 turn["seq"], turn["evidenced_at"] or lifecycle.utc_now().isoformat(),
                 context_json),
            )
            return result.rowcount == 1

    def claim_job(self) -> MemoryJob | None:
        with self._transaction():
            now = time.time()
            # A crashed worker also consumes an attempt; three expired leases finish the job.
            self.connection.execute(
                "UPDATE memory_jobs SET status='failed',message='',context_json=NULL,"
                "lease_until=0,lease_token='' "
                "WHERE status='running' AND lease_until<=? AND attempts>=3",
                (now,),
            )
            row = self._execute(
                "SELECT j.* FROM memory_jobs j JOIN memory_state s ON s.user_id=j.user_id "
                "WHERE s.enabled=1 AND s.generation=j.generation AND j.attempts<3 "
                "AND (j.status='queued' OR (j.status='running' AND j.lease_until<=?)) "
                "AND NOT EXISTS (SELECT 1 FROM memory_jobs other WHERE other.user_id=j.user_id "
                "AND other.status='running' AND other.lease_until>?) ORDER BY j.seq LIMIT 1",
                (now, now),
            ).fetchone()
            if row is None:
                return None
            token = uuid4().hex
            self.connection.execute(
                "UPDATE memory_jobs SET status='running',attempts=attempts+1,lease_until=?,"
                "lease_token=? WHERE id=?",
                (now + 120, token, row["id"]),
            )
            return MemoryJob(
                job_id=f"{row['id']}:{token}",
                user_id=row["user_id"],
                source_id=row["source_id"],
                session_id=row["session_id"],
                message=row["message"],
                model=row["model"],
                generation=row["generation"],
                context_json=row["context_json"],
            )

    def _leased_job(self, job_id: str):
        identity, separator, token = job_id.partition(":")
        if not separator:
            return None
        return self._execute(
            "SELECT * FROM memory_jobs WHERE id=? AND lease_token=? AND status='running' "
            "AND lease_until>?",
            (identity, token, time.time()),
        ).fetchone()

    def _apply_candidate(self, job, candidate: MemoryCandidate, *, evidence_chain=None) -> bool:
        user_id, key = job["user_id"], candidate.key
        if key == "long_term_goal" and candidate.value in candidate.evidence:
            candidate = candidate.model_copy(update={
                "value": canonical_goal_value(candidate.value, candidate.evidence)})
        command_text = "" if evidence_chain else candidate_command_text(job["message"], candidate)
        target = self._target(key, candidate.value)
        turn = self._execute("SELECT handled FROM memory_turns WHERE seq=?",
                             (job["turn_seq"],)).fetchone()
        handled = json.loads(turn[0]) if turn else []
        if target in handled or "*" in handled or self._newer(user_id, target, job["turn_seq"]):
            return False
        rows = self._execute(
            "SELECT * FROM memory_items WHERE user_id=? AND key=?", (user_id, key)
        ).fetchall()
        if key == "long_term_goal" and not any(row["value"] == candidate.value for row in rows):
            equivalents = [row for row in rows if row["status"] == "active"
                           and goal_relation(row["value"], candidate.value) == "same"]
            if len(equivalents) == 1:
                candidate = candidate.model_copy(update={"value": equivalents[0]["value"]})
            elif any(goal_relation(row["value"], candidate.value) != "different" for row in rows):
                candidate = candidate.model_copy(update={"requires_confirmation": True})
        try:
            self._validate_expiry(candidate.explicit_valid_until)
        except MemoryError:
            return False
        if any(row["value"] == candidate.value for row in rows):
            self._version(user_id, target, job["turn_seq"])
            same = next((row for row in rows if row["value"] == candidate.value
                         and row["status"] == "active"), None)
            if same is None or lifecycle.lifecycle_metadata(key, "active", same)[
                    "lifecycle_status"] == "expired":
                return False
            if key == "health" or candidate.requires_confirmation:
                return False
            if (candidate.explicit_valid_until and lifecycle.expiry_from_date(
                    candidate.explicit_valid_until) != same["expires_at"]):
                return False
            if (same is not None and same["origin"] == "auto"
                    and explicit_save_requested(command_text)
                    and not candidate.requires_confirmation
                    and key != "health"):
                self._write_item(user_id, key, candidate.value, "active", "", None, "manual",
                                 same["memory_id"], evidence_at=job["evidenced_at"],
                                 confirmation_at=job["evidenced_at"])
                return True
            # Only a newer piece of user evidence can move the review deadline.
            if (same["last_evidenced_at"] and lifecycle.parse_time(job["evidenced_at"])
                    <= lifecycle.parse_time(same["last_evidenced_at"])):
                return False
            self._write_item(user_id, key, candidate.value, "active",
                candidate.evidence if evidence_chain and same["origin"] == "auto"
                else same["source_excerpt"],
                job["session_id"] if evidence_chain and same["origin"] == "auto"
                else same["source_session_id"], same["origin"], same["memory_id"],
                evidence_at=job["evidenced_at"], confirmed=False,
                evidence_chain_json=evidence_chain if same["origin"] == "auto" else None)
            return True
        manual_conflict = key != "long_term_goal" and any(
            row["origin"] == "manual" and row["status"] == "active" for row in rows
        )
        active = (next((row for row in rows if row["status"] == "active"), None)
                  if key != "long_term_goal" else None)
        missing_scope = bool(active and active["expires_at"] and not candidate.explicit_valid_until)
        expiry_change = bool(active and candidate.explicit_valid_until and
                             lifecycle.expiry_from_date(candidate.explicit_valid_until)
                             != active["expires_at"])
        pending = (missing_scope or expiry_change or candidate.requires_confirmation
                   or key == "health"
                   or (manual_conflict and not explicit_management(command_text)))
        status = "pending" if pending else "active"
        previous = next((row for row in rows if row["status"] == status), None)
        # Goals are independent facts rather than a scalar preference slot.
        memory_id = previous["memory_id"] if previous and key != "long_term_goal" else None
        if not memory_id and not self._has_capacity(user_id):
            return False
        if pending:
            self._purge_proposals(user_id, key=key, value=candidate.value)
        independent = not pending and (explicit_save_requested(command_text)
            or (manual_conflict and explicit_management(command_text)))
        self._write_item(
            user_id,
            key,
            candidate.value,
            status,
            "" if independent else candidate.evidence,
            None if independent else job["session_id"],
            "manual" if independent else "auto",
            memory_id,
            evidence_at=job["evidenced_at"], confirmed=independent,
            confirmation_at=job["evidenced_at"] if independent else None,
            explicit_valid_until=candidate.explicit_valid_until,
            evidence_chain_json=evidence_chain,
        )
        self._version(user_id, target, job["turn_seq"])
        if pending:
            pending_row = self._execute("SELECT memory_id FROM memory_items WHERE user_id=? "
                "AND key=? AND value=? AND status='pending' ORDER BY rowid DESC LIMIT 1",
                (user_id, key, candidate.value)).fetchone()
            active = self._active(user_id, key) if key != "long_term_goal" else None
            reason = ("原记忆有明确有效期限，请先说明新内容的适用期限；"
                      "仅点击确认不会取消旧期限。" if missing_scope else
                      "与已确认记忆或学习设置冲突，或包含敏感/含糊信息，需要本人确认。")
            self._create_proposal(user_id, "update" if active else "create", active, key,
                candidate.value, reason,
                job["session_id"], pending_row[0])
        return True

    def complete_job(self, job_id: str, candidates: list[MemoryCandidate], *, outcome=None,
                      context_proofs=None) -> None:
        outcome = outcome or ("accepted" if candidates else "no_memory")
        if outcome not in {"accepted", "no_memory", "rejected"}:
            raise ValueError("invalid memory job outcome")
        with self._transaction():
            job = self._leased_job(job_id)
            if job is None:
                return
            state = self._state(job["user_id"])
            current = bool(state and state["enabled"] and state["generation"] == job["generation"])
            changed = False
            if current:
                for raw in candidates[:16]:
                    try:
                        payload = raw.model_dump() if isinstance(raw, MemoryCandidate) else raw
                        candidate = MemoryCandidate.model_validate(payload)
                    except (ValidationError, ValueError, TypeError):
                        continue
                    if candidate.evidence not in job["message"]:
                        continue
                    evidence_chain = None
                    if job["context_json"] is not None:
                        proof = (context_proofs or {}).get((candidate.key, candidate.value))
                        evidence_chain = self._validated_context_chain(job["context_json"], proof,
                            candidate, user_id=job["user_id"], session_id=job["session_id"],
                            turn_id=job["source_id"].removeprefix("run:"),
                            generation=job["generation"], evidenced_at=job["evidenced_at"],
                            message=job["message"])
                        if not evidence_chain:
                            continue
                    elif context_proofs:
                        continue
                    if candidate.key == "long_term_goal" and candidate.value in candidate.evidence:
                        candidate = candidate.model_copy(update={"value":
                            canonical_goal_value(candidate.value, candidate.evidence)})
                    identity = self._target(candidate.key, candidate.value)
                    turn_id = job["source_id"].removeprefix("run:")
                    if receipts.candidate_exists(self, job["user_id"], turn_id, identity):
                        continue
                    before = [dict(row) for row in self._execute(
                        "SELECT * FROM memory_items WHERE user_id=? AND key=?",
                        (job["user_id"], candidate.key)).fetchall()]
                    applied = self._apply_candidate(job, candidate, evidence_chain=evidence_chain)
                    receipts.extraction_inner(self, job, candidate, before, applied)
                    changed = applied or changed
            if changed:
                self.connection.execute(
                    "UPDATE memory_state SET revision=revision+1 WHERE user_id=?", (job["user_id"],)
                )
            self.connection.execute(
                "UPDATE memory_jobs SET status=?,message='',context_json=NULL,"
                "lease_until=0,lease_token='',outcome=? "
                "WHERE id=?",
                ("done" if current else "retired", outcome if current else None, job["id"]),
            )

    def fail_job(self, job_id: str, *, outcome="extraction_failed") -> None:
        if outcome not in {"validation_failed", "extraction_failed", "apply_failed"}:
            raise ValueError("invalid memory job outcome")
        with self._transaction():
            job = self._leased_job(job_id)
            if job is None:
                return
            terminal = job["attempts"] >= 3
            self.connection.execute(
                "UPDATE memory_jobs SET status=?,message=?,context_json=?,"
                "lease_until=0,lease_token='',outcome=? "
                "WHERE id=?",
                ("failed" if terminal else "queued", "" if terminal else job["message"],
                 None if terminal else job["context_json"], outcome, job["id"]),
            )

    def delete_session_inner(self, user_id: str, session_id: str) -> None:
        with self.lock:
            self.connection.execute("DELETE FROM memory_turn_results "
                                    "WHERE user_id=? AND session_id=?",
                                    (user_id, session_id))
            from .memory_goal_merge import forget_merged_goal_source_inner
            merged_removed = forget_merged_goal_source_inner(self, user_id, session_id)
            delete_session_experiences(self.connection, user_id, session_id)
            self.connection.execute(
                "INSERT OR IGNORE INTO memory_deleted_sessions VALUES (?,?)", (user_id, session_id)
            )
            self.connection.execute(
                "UPDATE memory_jobs SET status='retired',message='',context_json=NULL,"
                "lease_until=0,lease_token='' "
                "WHERE user_id=? AND session_id=?",
                (user_id, session_id),
            )
            proposals = self._execute("SELECT proposal_id,pending_memory_id FROM memory_proposals "
                "WHERE user_id=? AND source_session_id=?", (user_id, session_id)).fetchall()
            for row in proposals:
                if row["pending_memory_id"]:
                    self.connection.execute("DELETE FROM memory_items "
                        "WHERE user_id=? AND memory_id=? "
                        "AND status='pending'", (user_id, row["pending_memory_id"]))
            self.connection.execute("DELETE FROM memory_proposals "
                                    "WHERE user_id=? AND source_session_id=?",
                                    (user_id, session_id))
            doomed = self._execute("SELECT memory_id FROM memory_items WHERE user_id=? "
                "AND source_session_id=? AND origin='auto'", (user_id, session_id)).fetchall()
            for row in doomed:
                self._purge_proposals(user_id, memory_id=row[0])
            removed = self.connection.execute(
                "DELETE FROM memory_items WHERE user_id=? AND source_session_id=? "
                "AND origin='auto'",
                (user_id, session_id),
            ).rowcount
            for row in self._execute("SELECT memory_id,evidence_chain_json FROM memory_items "
                    "WHERE user_id=? AND evidence_chain_json IS NOT NULL", (user_id,)).fetchall():
                try:
                    chain = json.loads(row["evidence_chain_json"])
                except (ValueError, TypeError):
                    continue
                if isinstance(chain, dict) and chain.get("session_id") == session_id:
                    self.connection.execute("UPDATE memory_items SET evidence_chain_json=NULL "
                        "WHERE user_id=? AND memory_id=?", (user_id, row["memory_id"]))
            if removed or proposals or merged_removed:
                self.connection.execute(
                    "UPDATE memory_state SET revision=revision+1 WHERE user_id=?", (user_id,)
                )
