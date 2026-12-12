"""Owner/turn scoped results of actual memory transactions, never model assertions."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .memory_goal_identity import goal_relation
from .memory_lifecycle import utc_now
from .memory_types import MemoryKey

Reason = Literal[
    "APPLIED", "NO_CHANGE", "EVIDENCE_REFRESHED", "CONFIRMATION_REQUIRED",
    "VALUE_NOT_SUPPORTED", "MEMORY_DISABLED", "SOURCE_UNSAFE", "SOURCE_DELETED",
    "REVISION_CONFLICT", "STALE_TURN", "EXTRACTION_FAILED", "VALIDATION_FAILED",
    "APPLY_FAILED", "NO_MEMORY", "UNSUPPORTED_ACTION", "EXPIRY_NOT_SUPPORTED",
    "CAPACITY_LIMIT", "RELATED_GOAL_REVIEW", "SUPERSEDED", "CONFIRMATION_REJECTED",
    "POLICY_BLOCKED",
]
Action = Literal["create", "update", "delete", "clear", "review", "resolve", "extract"]


class MemoryWriteOutcome(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: MemoryKey | None = None
    state: Literal["applied", "unchanged", "pending", "blocked", "failed"]
    reason_code: Reason
    memory_id: str | None = None
    proposal_id: str | None = None
    attempt: bool = False
    action: Action = "extract"


class MemoryTurnReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turn_id: str
    state: Literal["processing", "completed", "blocked", "failed", "unavailable"]
    revision: int = Field(default=0, ge=0)
    outcomes: list[MemoryWriteOutcome] = Field(default_factory=list, max_length=64)
    updated_at: str


def initialize_inner(store) -> None:
    store.connection.execute("""CREATE TABLE IF NOT EXISTS memory_turn_results (
        user_id TEXT NOT NULL, turn_id TEXT NOT NULL, result_id TEXT NOT NULL,
        session_id TEXT NOT NULL, payload TEXT NOT NULL, updated_at TEXT NOT NULL,
        PRIMARY KEY(user_id,turn_id,result_id))""")
    store.connection.execute(
        "INSERT OR IGNORE INTO memory_schema_versions VALUES('memory_consistency',1,?)",
        (utc_now().isoformat(),))


def record_inner(store, user_id, turn_id, session_id, identity, outcome: MemoryWriteOutcome):
    """Must share the caller's memory mutation transaction."""
    store.connection.execute(
        "INSERT INTO memory_turn_results VALUES(?,?,?,?,?,?) "
        "ON CONFLICT(user_id,turn_id,result_id) DO UPDATE SET "
        "payload=excluded.payload,updated_at=excluded.updated_at",
        (user_id, turn_id, identity, session_id, outcome.model_dump_json(), utc_now().isoformat()))


def operation_inner(store, user_id, turn_id, session_id, identity, *, action, key,
                    value, state, proposal_id=None, memory_id=None, reason_code=None):
    row = None
    if key and value is not None:
        row = store._execute(
            "SELECT memory_id FROM memory_items WHERE user_id=? AND key=? AND value=? "
            "ORDER BY CASE status WHEN 'active' THEN 0 ELSE 1 END LIMIT 1",
            (user_id, key, value)).fetchone()
    reason = reason_code or {"applied": "APPLIED", "unchanged": "NO_CHANGE",
                             "pending": "CONFIRMATION_REQUIRED"}[state]
    record_inner(store, user_id, turn_id, session_id, identity, MemoryWriteOutcome(
        key=key, state=state, reason_code=reason, action=action,
        memory_id=row[0] if row else memory_id, proposal_id=proposal_id))


def candidate_exists(store, user_id, turn_id, identity) -> bool:
    row = store._execute(
        "SELECT payload FROM memory_turn_results WHERE user_id=? AND turn_id=? AND result_id=?",
        (user_id, turn_id, identity)).fetchone()
    if not row:
        return False
    item = MemoryWriteOutcome.model_validate_json(row[0])
    return not item.attempt and item.state in {"applied", "unchanged", "pending", "blocked"}


def extraction_inner(store, job, candidate, before, changed):
    """Derive a candidate result from actual before/after rows, not job.accepted."""
    turn_id = job["source_id"].removeprefix("run:")
    identity = store._target(candidate.key, candidate.value)
    if candidate_exists(store, job["user_id"], turn_id, identity):
        return
    rows = [dict(row) for row in store._execute(
        "SELECT * FROM memory_items WHERE user_id=? AND key=?",
        (job["user_id"], candidate.key)).fetchall()]
    rows = [row for row in rows if row["value"] == candidate.value or (
        candidate.key == "long_term_goal"
        and goal_relation(row["value"], candidate.value) == "same")]
    pending = next((row for row in rows if row["status"] == "pending"), None)
    active = next((row for row in rows if row["status"] == "active"), None)
    prior = next((row for row in before if active and row["memory_id"] == active["memory_id"]
                  and (row["value"] == active["value"] or (candidate.key == "long_term_goal"
                       and goal_relation(row["value"], active["value"]) == "same"))
                  and row["status"] == "active"), None)
    proposal = (store._execute(
        "SELECT proposal_id FROM memory_proposals WHERE user_id=? AND pending_memory_id=?",
        (job["user_id"], pending["memory_id"])).fetchone() if pending else None)
    if pending and (changed or proposal):
        outcome = MemoryWriteOutcome(key=candidate.key, state="pending",
            reason_code="CONFIRMATION_REQUIRED", memory_id=pending["memory_id"],
            proposal_id=proposal[0] if proposal else None)
    elif active and changed:
        outcome = MemoryWriteOutcome(key=candidate.key,
            state="unchanged" if prior else "applied",
            reason_code="EVIDENCE_REFRESHED" if prior else "APPLIED", memory_id=active["memory_id"])
    else:
        outcome = MemoryWriteOutcome(key=candidate.key, state="blocked",
            reason_code="STALE_TURN", memory_id=active["memory_id"] if active else None)
    record_inner(store, job["user_id"], turn_id, job["session_id"], identity, outcome)


def query(store, user_id: str, turn_id: str) -> MemoryTurnReceipt:
    with store.lock:
        state = store._state(user_id)
        turn = store._execute("SELECT * FROM memory_turns WHERE user_id=? AND turn_id=?",
                              (user_id, turn_id)).fetchone()
        revision = state["revision"] if state else 0
        stamp = (turn["evidenced_at"] if turn else None) or utc_now().isoformat()
        if turn is None:
            return MemoryTurnReceipt(turn_id=turn_id, state="unavailable", revision=revision,
                                     updated_at=stamp)
        rows = store._execute(
            "SELECT payload,updated_at FROM memory_turn_results WHERE user_id=? AND turn_id=? "
            "ORDER BY updated_at LIMIT 64", (user_id, turn_id)).fetchall()
        items = [MemoryWriteOutcome.model_validate_json(row["payload"]) for row in rows]
        job = store._execute("SELECT status,outcome,session_id FROM memory_jobs "
            "WHERE user_id=? AND turn_seq=? ORDER BY seq DESC LIMIT 1",
            (user_id, turn["seq"])).fetchone()
        for index, item in enumerate(items):
            if item.attempt or item.action in {"delete", "clear"} or not item.memory_id:
                continue
            present = store._execute("SELECT 1 FROM memory_items WHERE user_id=? AND memory_id=?",
                                      (user_id, item.memory_id)).fetchone()
            if not present:
                items[index] = item.model_copy(update={"state": "blocked",
                                                       "reason_code": "SUPERSEDED"})
        valid = bool(state and state["enabled"] and turn["generation"] == state["generation"])
        if job and job["status"] in {"queued", "running"} and valid:
            result = "processing"
        elif job and job["status"] == "failed":
            result = "failed"
        elif any(not item.attempt and item.state in {"applied", "unchanged", "pending"}
                 for item in items):
            result = "completed"
        elif (job and job["status"] == "retired") or not valid:
            result = "blocked"
        elif job and job["status"] == "done":
            result = "completed"
        else:
            result = "blocked" if items else "unavailable"
        return MemoryTurnReceipt(turn_id=turn_id, state=result, revision=revision, outcomes=items,
                                 updated_at=max([stamp, *(row["updated_at"] for row in rows)]))


def resolve_inner(store, user_id, proposal, decision):
    rows = store._execute("SELECT turn_id,result_id,session_id,payload FROM memory_turn_results "
                          "WHERE user_id=?", (user_id,)).fetchall()
    for row in rows:
        item = MemoryWriteOutcome.model_validate_json(row["payload"])
        if item.proposal_id != proposal["proposal_id"]:
            continue
        saved = (store._execute("SELECT memory_id FROM memory_items WHERE user_id=? AND key=? "
            "AND value=? AND status='active'", (user_id, proposal["key"],
                                               proposal["after_value"])).fetchone()
                 if decision == "accept" and proposal["key"] else None)
        result = item.model_copy(update={"state": "applied" if decision == "accept" else "blocked",
            "reason_code": "APPLIED" if decision == "accept" else "CONFIRMATION_REJECTED",
            "memory_id": saved[0] if saved else None})
        record_inner(store, user_id, row["turn_id"], row["session_id"], row["result_id"], result)


def status_text(receipt: MemoryTurnReceipt) -> str:
    """A fixed server verdict for pure memory operations; no model-authored final claims."""
    actual = [item for item in receipt.outcomes if not item.attempt]
    if any(item.state == "pending" for item in actual):
        return "已生成待确认的记忆变更，请核对后确认；尚未生效。"
    if receipt.state == "processing":
        return ("本轮长期记忆正在后台核验，请查看记忆处理结果；"
                "尚未完成的处理不能视为写入成功或最终未写入。")
    if any(item.state == "applied" for item in actual):
        return "本轮记忆操作已完成，请以记忆处理结果和当前记忆列表为准。"
    if any(item.state == "unchanged" for item in actual):
        if any(item.reason_code == "CONFIRMATION_REJECTED" for item in actual):
            return "已保留原记忆，未采用这次待确认变更。"
        return "相关记忆已经存在，本轮未新增重复记录；请以记忆处理结果为准。"
    if receipt.state == "failed":
        return "本轮记忆核验未完成，请查看处理结果；没有把未完成的处理报告为写入成功。"
    return "本轮尚未写入新的长期记忆。请查看记忆处理结果中的具体原因。"
