"""Read-only goal review and explicitly requested, transaction-safe consolidation."""

from __future__ import annotations

import json
from collections import defaultdict
from itertools import combinations
from typing import TYPE_CHECKING, Annotated, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import memory_lifecycle as lifecycle
from .memory_goal_identity import canonical_goal_value, goal_relation
from .memory_types import MemoryItem, MemoryProposal, MemorySnapshot

if TYPE_CHECKING:
    from .memory_store import MemoryStore

MemoryId = Annotated[str, Field(strict=True, min_length=1, max_length=100)]


class GoalMergeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: UUID
    base_revision: int = Field(ge=0, strict=True)
    memory_ids: list[MemoryId] = Field(min_length=2, max_length=8)
    keep_memory_id: MemoryId

    @model_validator(mode="after")
    def distinct_existing_winner(self) -> Self:
        if len(set(self.memory_ids)) != len(self.memory_ids):
            raise ValueError("请选择不同的目标记忆")
        if self.keep_memory_id not in self.memory_ids:
            raise ValueError("保留的记忆须在所选目标中")
        return self


class GoalMergeGroup(BaseModel):
    memory_ids: list[str]
    items: list[MemoryItem]
    canonical_value: str
    can_merge: bool
    reason_code: str


class GoalMergePreview(BaseModel):
    revision: int
    groups: list[GoalMergeGroup]


def _merge_reason(items: list[MemoryItem], proposals: list[MemoryProposal]) -> str:
    if any(item.key != "long_term_goal" for item in items):
        return "goal_identity_uncertain"
    if any(goal_relation(left.value, right.value) != "same"
           for left, right in combinations(items, 2)):
        return "goal_identity_uncertain"
    if any(item.status != "active" for item in items):
        return "goal_pending"
    selected = {item.memory_id for item in items}
    if any(proposal.action == "clear" or proposal.memory_id in selected for proposal in proposals):
        return "goal_pending_change"
    if any(item.lifecycle_status == "expired" for item in items):
        return "goal_expired"
    if len({item.lifecycle_status for item in items}) != 1:
        return "goal_lifecycle_mismatch"
    if len({lifecycle.parse_time(item.expires_at) for item in items}) != 1:
        return "goal_scope_mismatch"
    if len(items) > 8:
        return "goal_group_too_large"
    return "exact_goal_identity"


def goal_merge_preview(store: MemoryStore, user_id: str) -> GoalMergePreview:
    """Show exact groups and uncertain pairs without changing any stored row."""
    snapshot = store.snapshot(user_id)
    buckets: dict[str, list[MemoryItem]] = defaultdict(list)
    for item in snapshot.items:
        if item.key == "long_term_goal":
            buckets[canonical_goal_value(item.value, item.value)].append(item)
    groups = []
    for canonical, items in buckets.items():
        if len(items) < 2:
            continue
        reason = _merge_reason(items, snapshot.proposals)
        groups.append(GoalMergeGroup(memory_ids=[item.memory_id for item in items], items=items,
            canonical_value=canonical, can_merge=reason == "exact_goal_identity",
            reason_code=reason))
    # Possible identity is intentionally non-transitive: no broad connected
    # component can turn differing schools, dates, or extra goals into one fact.
    for (left_value, left), (right_value, right) in combinations(buckets.items(), 2):
        if goal_relation(left_value, right_value) == "possible":
            for first, second in combinations([*left, *right], 2):
                if (first in left) == (second in left):
                    continue
                groups.append(GoalMergeGroup(memory_ids=[first.memory_id, second.memory_id],
                    items=[first, second], canonical_value=left_value, can_merge=False,
                    reason_code="goal_identity_uncertain"))
    return GoalMergePreview(revision=snapshot.revision, groups=groups)


def _error(status: int, code: str, detail: str):
    # Keep the helper usable by MemoryStore's deletion hook without a cycle.
    from .memory_store import MemoryError
    return MemoryError(status, code, detail)


def _merged_chain(value):
    try:
        chain = json.loads(value) if value else None
    except (ValueError, TypeError):
        return None
    if (isinstance(chain, dict) and chain.get("kind") == "goal_merge"
            and isinstance(chain.get("sources"), list)
            and all(isinstance(source, dict) for source in chain["sources"])):
        return chain
    return None


def _sources(row) -> list[dict]:
    prior = _merged_chain(row["evidence_chain_json"])
    if prior:
        return prior["sources"]
    return [{key: row[key] for key in ("memory_id", "value", "source_excerpt",
        "source_session_id", "origin", "evidence_chain_json")}]


def _excerpt(sources: list[dict]) -> str:
    return "\n\n".join(dict.fromkeys(source.get("source_excerpt", "")
                                   for source in sources if source.get("source_excerpt")))


def _chain_json(sources: list[dict]) -> str:
    # This is provenance, not a validated contextual-write proof.  In
    # particular it has no top-level session_id, references, or assertion_ref.
    return json.dumps({"kind": "goal_merge", "merge_version": 1, "sources": sources},
                      ensure_ascii=False, separators=(",", ":"))


def retain_merged_goal_sources(existing_row, excerpt: str, session_id: str | None,
                               incoming_chain_json: str | None) -> dict:
    """Preserve merged provenance on an already-admitted automatic refresh.

    The store caller checks unchanged goal identity and automatic origin.  A
    nonempty incoming contextual proof has already passed the store's evidence
    and identity checks; this pure helper only retains its provenance.
    """
    chain = _merged_chain(existing_row["evidence_chain_json"])
    if not chain:
        return {"source_excerpt": excerpt, "source_session_id": session_id,
                "evidence_chain_json": incoming_chain_json}
    sources = list(chain["sources"])
    if incoming_chain_json and not _merged_chain(incoming_chain_json) and session_id and excerpt:
        incoming = {"memory_id": existing_row["memory_id"], "value": existing_row["value"],
                    "source_excerpt": excerpt, "source_session_id": session_id,
                    "origin": "auto", "evidence_chain_json": incoming_chain_json}
        if incoming not in sources:
            sources.append(incoming)
    return {"source_excerpt": _excerpt(sources),
            "source_session_id": existing_row["source_session_id"],
            "evidence_chain_json": _chain_json(sources)}


def merge_goals(store: MemoryStore, user_id: str, request: GoalMergeRequest) -> MemorySnapshot:
    request = GoalMergeRequest.model_validate(request.model_dump(mode="json"))
    payload = request.model_dump(mode="json")
    payload["memory_ids"] = sorted(request.memory_ids)
    fingerprint = store._digest({"action": "goal_merge", **payload})
    with store._transaction():
        receipt = store._execute("SELECT fingerprint FROM memory_operations "
            "WHERE user_id=? AND operation_id=?", (user_id, str(request.operation_id))).fetchone()
        if receipt:
            if receipt["fingerprint"] != fingerprint:
                raise _error(409, "MEMORY_OPERATION_REUSED", "操作标识已被使用，请重新发起操作。")
            return store.snapshot(user_id)
        # Compare the owner's revision before dereferencing preview IDs: a
        # concurrent merge can already have removed a loser.  Every item lookup
        # still checks its owner; all reads and mutation share BEGIN IMMEDIATE.
        snapshot = store.snapshot(user_id)
        if request.base_revision != snapshot.revision:
            raise _error(409, "MEMORY_REVISION_CONFLICT", "记忆已更新，请刷新后重新操作。")
        rows = [store._item(user_id, memory_id) for memory_id in request.memory_ids]
        selected = {item.memory_id: item for item in snapshot.items}
        items = [selected[memory_id] for memory_id in request.memory_ids]
        if _merge_reason(items, snapshot.proposals) != "exact_goal_identity":
            raise _error(409, "MEMORY_GOAL_MERGE_UNSAFE",
                         "这些目标存在内容、确认状态或期限差异，请分别核对。")
        winner = next(row for row in rows if row["memory_id"] == request.keep_memory_id)
        sources = [source for row in rows for source in _sources(row)]
        # Preserve the earliest review constraint instead of renewing memory.
        review_at = min((row["review_at"] for row in rows if row["review_at"]),
                        key=lifecycle.parse_time, default=None)
        store.connection.execute("UPDATE memory_items SET value=?,source_excerpt=?,"
            "evidence_chain_json=?,review_at=?,updated_at=? WHERE user_id=? AND memory_id=?",
            (canonical_goal_value(winner["value"], winner["value"]), _excerpt(sources),
             _chain_json(sources), review_at, lifecycle.utc_now().isoformat(), user_id,
             request.keep_memory_id))
        for memory_id in request.memory_ids:
            store._purge_proposals(user_id, memory_id=memory_id)
            if memory_id != request.keep_memory_id:
                store.connection.execute("DELETE FROM memory_items WHERE user_id=? AND memory_id=?",
                                         (user_id, memory_id))
        store._ensure_state(user_id)
        store._bump(user_id)
        store.connection.execute("INSERT INTO memory_operations VALUES(?,?,?)",
                                 (user_id, str(request.operation_id), fingerprint))
        return store.snapshot(user_id)


def forget_merged_goal_source_inner(store: MemoryStore, user_id: str, session_id: str) -> bool:
    """Erase deleted-session provenance inside the existing deletion transaction.

    The caller owns revision handling.  Automatic goals disappear once all of
    their evidence is gone; an already independent manual source can survive.
    """
    changed = False
    for row in store._execute("SELECT * FROM memory_items WHERE user_id=? "
            "AND evidence_chain_json IS NOT NULL", (user_id,)).fetchall():
        chain = _merged_chain(row["evidence_chain_json"])
        if not chain:
            continue
        sources = [source for source in chain["sources"]
                   if source.get("source_session_id") != session_id]
        if len(sources) == len(chain["sources"]):
            continue
        changed = True
        if not sources:
            store._purge_proposals(user_id, memory_id=row["memory_id"])
            store.connection.execute("DELETE FROM memory_items WHERE user_id=? AND memory_id=?",
                                     (user_id, row["memory_id"]))
            continue
        manual = any(source.get("origin") == "manual" for source in sources)
        primary = next((source.get("source_session_id") for source in sources
                        if source.get("source_session_id") == row["source_session_id"]),
                       sources[0].get("source_session_id"))
        store.connection.execute("UPDATE memory_items SET source_excerpt=?,source_session_id=?,"
            "origin=?,evidence_chain_json=? WHERE user_id=? AND memory_id=?",
            (_excerpt(sources), None if manual else primary, "manual" if manual else "auto",
             _chain_json(sources), user_id, row["memory_id"]))
    return changed
