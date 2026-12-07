"""Explicit goal consolidation keeps constraints, evidence, and owner isolation."""

import importlib
import importlib.util
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from threading import RLock
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from campusflow_agent import memory_lifecycle
from campusflow_agent.memory_api import register_memories
from campusflow_agent.memory_store import MemoryStore
from campusflow_agent.memory_types import MemoryCandidate, MemoryOperation

URL = "/api/v1/memories/goal-merges"
AUTH = {"Authorization": "alice"}


@pytest.fixture
async def scene(tmp_path, monkeypatch):
    clock = datetime(2026, 12, 6, 8, tzinfo=UTC)
    monkeypatch.setattr(memory_lifecycle, "utc_now", lambda: clock)
    connection = sqlite3.connect(tmp_path / "goals.sqlite", check_same_thread=False)
    store = MemoryStore(connection, RLock())
    store.operate("alice", MemoryOperation(operation_id=uuid4(), base_revision=0,
                                         action="settings", enabled=True))
    app = FastAPI()

    def user(authorization: str | None = Header(default=None)):
        if not authorization:
            raise HTTPException(401)
        return SimpleNamespace(user_id=authorization)

    register_memories(app, store, user)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield store, connection, client, clock
    connection.close()


def legacy_goal(store, value, *, user="alice", status="active", excerpt=None,
                session="source-a", expires_at=None, review_at=None, origin="auto"):
    memory_id = str(uuid4())
    with store._transaction():
        store._ensure_state(user)
        store._write_item(user, "long_term_goal", value, status,
                          excerpt if excerpt is not None else f"我的长期目标是{value}",
                          session, origin, memory_id)
        if expires_at is not None:
            store.connection.execute("UPDATE memory_items SET expires_at=? WHERE memory_id=?",
                                     (expires_at, memory_id))
        if review_at is not None:
            store.connection.execute("UPDATE memory_items SET review_at=? WHERE memory_id=?",
                                     (review_at, memory_id))
        store.connection.execute("UPDATE memory_state SET revision=revision+1 WHERE user_id=?",
                                 (user,))
    return memory_id


def merge_body(store, ids, keep=None):
    return {"operation_id": str(uuid4()), "base_revision": store.snapshot("alice").revision,
            "memory_ids": ids, "keep_memory_id": keep or ids[0]}


async def test_preview_is_read_only_and_distinguishes_exact_from_more_specific_goals(scene):
    store, _, client, _ = scene
    first = legacy_goal(store, "考研")
    second = legacy_goal(store, "我确定要考研，以后按考研备考安排学习", session="source-b")
    specific = legacy_goal(store, "2027年考研")
    legacy_goal(store, "完成个人小说")
    before = store.snapshot("alice").model_dump(mode="json")
    response = await client.get(URL, headers=AUTH)
    assert response.status_code == 200
    data = response.json()
    assert data["revision"] == before["revision"]
    exact = next(group for group in data["groups"] if set(group["memory_ids"]) == {first, second})
    assert exact["can_merge"] is True and exact["canonical_value"] == "考研"
    assert exact["items"] == [item for item in before["items"]
                              if item["memory_id"] in {first, second}]
    assert any(not group["can_merge"] and specific in group["memory_ids"]
               for group in data["groups"])
    assert store.snapshot("alice").model_dump(mode="json") == before


async def test_explicit_merge_preserves_winner_id_full_evidence_and_lifecycle(scene):
    store, connection, client, _ = scene
    first = legacy_goal(store, "考研", excerpt="我明确准备考研。", session="source-a")
    second = legacy_goal(store, "我确定要考研，以后按考研备考安排学习",
                         excerpt="我确定要考研，以后按考研备考安排学习。", session="source-b")
    before = next(item for item in store.snapshot("alice").items if item.memory_id == second)
    response = await client.post(URL, headers=AUTH, json=merge_body(store, [first, second], second))
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert (item["memory_id"], item["value"], item["origin"]) == (second, "考研", "auto")
    assert "我明确准备考研。" in item["source_excerpt"]
    assert "我确定要考研，以后按考研备考安排学习。" in item["source_excerpt"]
    for field in ("created_at", "last_evidenced_at", "last_confirmed_at",
                  "expires_at", "review_at"):
        assert item[field] == getattr(before, field)
    chain = json.loads(connection.execute(
        "SELECT evidence_chain_json FROM memory_items").fetchone()[0])
    assert chain["kind"] == "goal_merge"
    assert {source["source_session_id"] for source in chain["sources"]} == {"source-a", "source-b"}


async def test_merge_retry_never_replays_deleted_goal_and_reused_id_is_rejected(scene):
    store, _, client, _ = scene
    ids = [legacy_goal(store, "考研"), legacy_goal(store, "我的长期目标是考研")]
    body = merge_body(store, ids)
    first = await client.post(URL, headers=AUTH, json=body)
    assert first.status_code == 200
    assert (await client.post(URL, headers=AUTH, json=body)).json() == first.json()
    changed = await client.post(URL, headers=AUTH, json={**body, "keep_memory_id": ids[1]})
    assert changed.status_code == 409 and changed.json()["code"] == "MEMORY_OPERATION_REUSED"
    store.operate("alice", MemoryOperation(operation_id=uuid4(),
        base_revision=store.snapshot("alice").revision, action="clear"))
    assert (await client.post(URL, headers=AUTH, json=body)).json()["items"] == []


async def test_merge_from_a_second_connection_rejects_the_stale_preview_revision(scene):
    store, connection, client, _ = scene
    ids = [legacy_goal(store, "考研"), legacy_goal(store, "我的长期目标是考研")]
    body = merge_body(store, ids)
    path = connection.execute("PRAGMA database_list").fetchone()[2]
    second_connection = sqlite3.connect(path)
    try:
        second_store = MemoryStore(second_connection, RLock())
        assert (await client.post(URL, headers=AUTH, json=body)).status_code == 200
        assert importlib.util.find_spec("campusflow_agent.memory_goal_merge") is not None
        helper = importlib.import_module("campusflow_agent.memory_goal_merge")
        from campusflow_agent.memory_store import MemoryError
        request = helper.GoalMergeRequest.model_validate({**body, "operation_id": str(uuid4())})
        with pytest.raises(MemoryError) as stale:
            helper.merge_goals(second_store, "alice", request)
        assert stale.value.code == "MEMORY_REVISION_CONFLICT"
        assert [item.memory_id for item in second_store.snapshot("alice").items] == [ids[0]]
    finally:
        second_connection.close()


@pytest.mark.parametrize("difference", [
    "more_specific", "school", "expiry", "expired", "pending", "lifecycle",
])
async def test_merge_rejects_goals_with_differentiating_constraints_without_mutation(
    scene, difference,
):
    store, _, client, clock = scene
    first = legacy_goal(store, "考研")
    changes = {"value": "我的长期目标是考研"}
    if difference == "more_specific":
        changes["value"] = "2027年考研"
    elif difference == "school":
        changes["value"] = "考上复旦大学研究生"
    elif difference == "expiry":
        changes["expires_at"] = (clock + timedelta(days=20)).isoformat()
    elif difference == "expired":
        changes["expires_at"] = (clock - timedelta(days=1)).isoformat()
    elif difference == "pending":
        changes["status"] = "pending"
    elif difference == "lifecycle":
        changes["review_at"] = (clock - timedelta(days=1)).isoformat()
    second = legacy_goal(store, **changes)
    before = store.snapshot("alice")
    response = await client.post(URL, headers=AUTH, json=merge_body(store, [first, second]))
    assert response.status_code == 409
    assert response.json()["code"] == "MEMORY_GOAL_MERGE_UNSAFE"
    assert store.snapshot("alice") == before


async def test_merge_rechecks_revision_owner_and_invalidates_leased_old_jobs(scene):
    store, connection, client, _ = scene
    ids = [legacy_goal(store, "考研"), legacy_goal(store, "我的长期目标是考研")]
    assert (await client.get(URL)).status_code == 401
    assert (await client.get(URL, headers={"Authorization": "bob"})).json()["groups"] == []
    foreign = await client.post(URL, headers={"Authorization": "bob"}, json={
        **merge_body(store, ids), "base_revision": 0})
    assert foreign.status_code == 404
    stale = {**merge_body(store, ids), "base_revision": 0}
    assert (await client.post(URL, headers=AUTH, json=stale)).status_code == 409
    with connection:
        store.enqueue_inner("alice", "old-run", "old-session", "我的长期目标是2027年考研",
                            "offline", store.capture("alice"))
    job = store.claim_job()
    assert job is not None
    assert (await client.post(URL, headers=AUTH, json=merge_body(store, ids))).status_code == 200
    store.complete_job(job.job_id, [MemoryCandidate(key="long_term_goal", value="2027年考研",
        evidence="我的长期目标是2027年考研")])
    assert [item.value for item in store.snapshot("alice").items] == ["考研"]
    assert connection.execute("SELECT status FROM memory_jobs").fetchone()[0] == "retired"


@pytest.mark.parametrize("change", [
    {"memory_ids": ["one"]}, {"memory_ids": ["one", "one"]},
    {"memory_ids": [str(index) for index in range(9)]}, {"keep_memory_id": "other"},
    {"user_id": "bob"}, {"operation_id": "not-a-uuid"}, {"base_revision": True},
])
async def test_merge_request_rejects_unbounded_or_forged_fields(scene, change):
    store, _, client, _ = scene
    ids = [legacy_goal(store, "考研"), legacy_goal(store, "我的长期目标是考研")]
    response = await client.post(URL, headers=AUTH, json={**merge_body(store, ids), **change})
    assert response.status_code == 422


async def test_deleting_merged_source_prunes_its_excerpt_and_last_auto_source_deletes_goal(scene):
    store, connection, client, _ = scene
    first = legacy_goal(store, "考研", excerpt="第一来源考研", session="source-a")
    second = legacy_goal(store, "我的长期目标是考研", excerpt="第二来源考研", session="source-b")
    response = await client.post(URL, headers=AUTH, json=merge_body(store, [first, second]))
    assert response.status_code == 200
    assert importlib.util.find_spec("campusflow_agent.memory_goal_merge") is not None
    helper = importlib.import_module("campusflow_agent.memory_goal_merge")
    with connection:
        assert helper.forget_merged_goal_source_inner(store, "alice", "source-a")
        store.delete_session_inner("alice", "source-a")
    remaining = store.snapshot("alice").items[0]
    assert remaining.memory_id == first
    assert remaining.source_session_id == "source-b"
    assert remaining.source_excerpt == "第二来源考研"
    assert "第一来源" not in connection.execute(
        "SELECT evidence_chain_json FROM memory_items").fetchone()[0]
    with connection:
        assert helper.forget_merged_goal_source_inner(store, "alice", "source-b")
        store.delete_session_inner("alice", "source-b")
    assert store.snapshot("alice").items == []


@pytest.mark.parametrize("contextual", [False, True])
async def test_refresh_retains_merged_provenance_and_appends_new_verified_context(
    scene, contextual,
):
    store, connection, client, _ = scene
    ids = [legacy_goal(store, "考研", excerpt="第一来源考研", session="source-a"),
           legacy_goal(store, "我的长期目标是考研", excerpt="第二来源考研", session="source-b")]
    response = await client.post(URL, headers=AUTH, json=merge_body(store, ids))
    assert response.status_code == 200
    module = importlib.import_module("campusflow_agent.memory_goal_merge")
    retain = getattr(module, "retain_merged_goal_sources", None)
    assert callable(retain)
    row = store._item("alice", ids[0])
    incoming = json.dumps({"version": 1, "session_id": "source-c",
                           "references": [{"quote": "第三来源考研"}]}) if contextual else None
    result = retain(row, "第三来源考研" if contextual else row["source_excerpt"],
                    "source-c" if contextual else row["source_session_id"], incoming)
    assert result["source_session_id"] == "source-a"
    assert "第一来源考研" in result["source_excerpt"]
    assert "第二来源考研" in result["source_excerpt"]
    sources = json.loads(result["evidence_chain_json"])["sources"]
    assert {source["source_session_id"] for source in sources} == (
        {"source-a", "source-b", "source-c"} if contextual else {"source-a", "source-b"})
    if contextual:
        assert sources[-1]["evidence_chain_json"] == incoming
        assert "第三来源考研" in result["source_excerpt"]
    # The helper cannot mutate the row or the database while deriving provenance.
    assert connection.execute("SELECT evidence_chain_json FROM memory_items").fetchone()[0] == (
        row["evidence_chain_json"])
