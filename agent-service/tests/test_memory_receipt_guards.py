"""Receipts reflect committed writes without bypassing pending or lifecycle guards."""

import asyncio
import sqlite3
from datetime import UTC, datetime, timedelta
from threading import RLock
from uuid import uuid4

import pytest

from campusflow_agent import memory_lifecycle
from campusflow_agent.agent import AgentReply
from campusflow_agent.config import Settings
from campusflow_agent.memory_service import MemoryService
from campusflow_agent.memory_store import MemoryError, MemoryStore
from campusflow_agent.memory_types import MemoryCandidate, MemoryOperation
from campusflow_agent.schemas import ToolTrace


class OfflineExtractor:
    def __init__(self):
        self.items = []
        self.wait = False
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def extract(self, message, *, user_id, model):
        self.started.set()
        if self.wait:
            await self.release.wait()
        return self.items


@pytest.fixture
def scene(tmp_path, monkeypatch):
    clock = datetime(2026, 12, 6, 8, tzinfo=UTC)
    monkeypatch.setattr(memory_lifecycle, "utc_now", lambda: clock)
    connection = sqlite3.connect(tmp_path / "receipt.sqlite3", check_same_thread=False)
    store = MemoryStore(connection, RLock())
    extractor = OfflineExtractor()
    service = MemoryService(store, Settings(_env_file=None), extractor)
    operate(store, action="settings", enabled=True)
    yield store, connection, service, extractor
    connection.close()


def operate(store, **fields):
    return store.operate("u", MemoryOperation(operation_id=uuid4(),
        base_revision=store.snapshot("u").revision, **fields))


def enqueue(scene, turn, message):
    store, connection, service, _ = scene
    service.prepare_turn("u", turn)
    with store.lock, connection:
        service.finish_run_inner("u", turn, "source-session", message, "offline", True)
    assert store.turn_receipt("u", turn).state == "processing"


def actual_outcomes(store, turn):
    return [item for item in store.turn_receipt("u", turn).outcomes if not item.attempt]


def test_pending_foreground_cannot_be_promoted_by_an_unconfirmed_worker_candidate(scene):
    store, _, service, _ = scene
    turn = "pending-goal"
    message = "我可能准备考研"
    service.prepare_turn("u", turn)
    foreground = service.agent_manage("u", session_id="source-session", message=message,
        turn_id=turn, action="create", key="long_term_goal", value="考研")
    assert foreground["status"] == "pending"
    before = store.snapshot("u")
    enqueue(scene, turn, message)
    job = store.claim_job()
    assert job is not None
    store.complete_job(job.job_id, [MemoryCandidate(key="long_term_goal", value="考研",
        evidence=message, requires_confirmation=False)], outcome="accepted")
    after = store.snapshot("u")
    assert [(item.memory_id, item.status) for item in after.items] == [
        (before.items[0].memory_id, "pending")]
    assert after.proposals == before.proposals
    outcomes = actual_outcomes(store, turn)
    assert len(outcomes) == 1 and outcomes[0].state == "pending"
    assert outcomes[0].proposal_id == foreground["proposal_id"]


@pytest.mark.parametrize("decision,message", [("accept", "采用新值"), ("reject", "保留原记录")])
def test_confirmation_turn_has_its_own_transactional_verdict(scene, decision, message):
    store, _, service, _ = scene
    pending = service.agent_manage("u", session_id="source-session", turn_id="propose",
        message="请记住我有长期失眠", action="create", key="health", value="长期失眠")
    assert pending["status"] == "pending"
    service.prepare_turn("u", "confirm")
    result = service.agent_resolve("u", session_id="source-session", turn_id="confirm",
        message=message, proposal_id=pending["proposal_id"], decision=decision,
        base_revision=pending["revision"])
    assert result["status"] == "applied"
    receipt = store.turn_receipt("u", "confirm")
    assert receipt.state == "completed"
    outcome = receipt.outcomes[0]
    assert outcome.action == "resolve"
    assert outcome.state == ("applied" if decision == "accept" else "unchanged")
    if decision == "accept":
        assert outcome.memory_id == store.snapshot("u").items[0].memory_id
    reply = AgentReply(message="原模型回复", tool_traces=[ToolTrace(
        tool_name="resolve_memory_conflict", arguments={}, result=result, status="success",
        tool_call_id="resolve")])
    rendered = service.reply_for_turn("u", "confirm", message, reply)
    assert "尚未写入" not in rendered
    assert ("已完成" if decision == "accept" else "已保留") in rendered
    assert service.agent_resolve("u", session_id="source-session", turn_id="confirm",
        message=message, proposal_id=pending["proposal_id"], decision=decision,
        base_revision=pending["revision"]) == result


@pytest.mark.parametrize("first_value,first_status", [
    ("准备考研", "rejected"), ("考研", "applied"),
])
async def test_one_goal_result_does_not_consume_another_fact_in_the_same_turn(
    scene, first_value, first_status,
):
    store, _, service, extractor = scene
    turn = "two-facts"
    message = "我想要考研；我习惯每次专注25分钟。"
    extractor.items = [
        {"key": "long_term_goal", "value": "考研", "evidence": "我想要考研"},
        {"key": "session_minutes", "value": "25", "evidence": "我习惯每次专注25分钟"},
    ]
    service.prepare_turn("u", turn)
    result = service.agent_manage("u", session_id="source-session", message=message,
        turn_id=turn, action="create", key="long_term_goal", value=first_value)
    assert result["status"] == first_status
    enqueue(scene, turn, message)
    assert await service.process_once()
    assert {(item.key, item.value) for item in store.snapshot("u").items} == {
        ("long_term_goal", "考研"), ("session_minutes", "25")}
    outcomes = actual_outcomes(store, turn)
    assert {(item.key, item.state) for item in outcomes} == {
        ("long_term_goal", "applied"), ("session_minutes", "applied")}
    assert len(outcomes) == 2
    assert all(item.memory_id for item in outcomes)
    if first_status == "rejected":
        attempts = [item for item in store.turn_receipt("u", turn).outcomes if item.attempt]
        assert len(attempts) == 1 and attempts[0].reason_code == "VALUE_NOT_SUPPORTED"
    assert store.turn_receipt("another-owner", turn).state == "unavailable"
    assert store.turn_receipt("another-owner", turn).outcomes == []


@pytest.mark.parametrize("barrier", ["source_deleted", "clear", "disable"])
async def test_a_worker_already_in_flight_cannot_write_or_report_success_after_a_barrier(
    scene, barrier,
):
    store, connection, service, extractor = scene
    turn = "in-flight"
    extractor.items = [{"key": "long_term_goal", "value": "考研", "evidence": "我想要考研"}]
    extractor.wait = True
    enqueue(scene, turn, "我想要考研")
    worker = asyncio.create_task(service.process_once())
    try:
        await asyncio.wait_for(extractor.started.wait(), timeout=2)
        if barrier == "source_deleted":
            with connection:
                service.delete_session_inner("u", "source-session")
        elif barrier == "clear":
            operate(store, action="clear")
        else:
            operate(store, action="settings", enabled=False)
        extractor.release.set()
        assert await asyncio.wait_for(worker, timeout=2)
    finally:
        extractor.release.set()
        if not worker.done():
            worker.cancel()
            await asyncio.gather(worker, return_exceptions=True)
    assert store.snapshot("u").items == []
    assert store.snapshot("u").proposals == []
    receipt = store.turn_receipt("u", turn)
    assert receipt.state == "blocked"
    assert all(item.state != "applied" for item in receipt.outcomes)
    assert connection.execute("SELECT status,message,context_json FROM memory_jobs").fetchone() == (
        "retired", "", None)


async def test_accepted_job_with_an_expired_target_has_no_applied_receipt(scene):
    store, connection, service, extractor = scene
    saved = operate(store, action="save", key="long_term_goal", value="考研").items[0]
    with connection:
        connection.execute("UPDATE memory_items SET expires_at=? WHERE memory_id=?",
            ((memory_lifecycle.utc_now() - timedelta(days=1)).isoformat(), saved.memory_id))
    before = store.snapshot("u")
    extractor.items = [{"key": "long_term_goal", "value": "考研", "evidence": "我想要考研"}]
    enqueue(scene, "expired-target", "我想要考研")
    assert await service.process_once()
    assert connection.execute("SELECT status,outcome FROM memory_jobs").fetchone() == (
        "done", "accepted")
    assert store.snapshot("u") == before
    outcomes = actual_outcomes(store, "expired-target")
    assert len(outcomes) == 1 and outcomes[0].state == "blocked"
    assert outcomes[0].state != "applied"


def test_future_consistency_schema_is_rejected_without_mutating_or_backing_up(scene, tmp_path):
    store, connection, _, _ = scene
    operate(store, action="save", key="session_minutes", value="25")
    with connection:
        connection.execute("UPDATE memory_schema_versions SET version=2 "
                           "WHERE component='memory_consistency'")
    before = tuple(connection.iterdump())
    with pytest.raises(MemoryError) as unsupported:
        MemoryStore(connection, RLock())
    assert unsupported.value.code == "MEMORY_SCHEMA_UNSUPPORTED"
    assert unsupported.value.status_code == 409
    assert tuple(connection.iterdump()) == before
    assert list(tmp_path.glob("*-backup-*.sqlite3")) == []
    assert not connection.in_transaction


def test_existing_database_consistency_migration_backs_up_and_is_idempotent(scene, tmp_path):
    store, connection, _, _ = scene
    connection.execute("PRAGMA journal_mode=WAL")
    before = operate(store, action="save", key="session_minutes", value="25")
    with connection:
        connection.execute("DROP TABLE memory_turn_results")
        connection.execute("DELETE FROM memory_schema_versions "
                           "WHERE component='memory_consistency'")
    migrated = MemoryStore(connection, RLock())
    backups = list(tmp_path.glob("receipt.memory-consistency-v0-backup-*.sqlite3"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as backup:
        assert backup.execute("SELECT value FROM memory_items").fetchone() == ("25",)
        assert backup.execute("SELECT 1 FROM sqlite_master "
                              "WHERE name='memory_turn_results'").fetchone() is None
        assert backup.execute("SELECT version FROM memory_schema_versions "
                              "WHERE component='memory_consistency'").fetchone() is None
    assert migrated.snapshot("u") == before
    assert connection.execute("SELECT version FROM memory_schema_versions "
                              "WHERE component='memory_consistency'").fetchone() == (1,)
    restarted = MemoryStore(connection, RLock())
    assert restarted.snapshot("u") == before
    assert list(tmp_path.glob("receipt.memory-consistency-v0-backup-*.sqlite3")) == backups
    assert not connection.in_transaction
