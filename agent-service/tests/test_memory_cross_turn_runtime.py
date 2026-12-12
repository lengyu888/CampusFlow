"""Cross-turn extraction uses the prepared server context and real SQLite effects."""

import asyncio
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from threading import RLock
from unittest.mock import patch
from uuid import uuid4

import pytest

from campusflow_agent.config import Settings
from campusflow_agent.memory_service import MemoryService
from campusflow_agent.memory_store import MemoryStore
from campusflow_agent.memory_types import MemoryOperation
from campusflow_agent.schemas import HistoryMessage


class ContextExtractor:
    def __init__(self):
        self.seen = []
        self.result = None

    async def extract(self, message, *, user_id, model, context=None):
        self.seen.append(context)
        if self.result is not None:
            return self.result
        assert context is not None
        return {"schema_version": 3, "items": [{
            "key": "preferred_period", "value": "morning",
            "assertion": {"message_ref": context.messages[-2].ref,
                          "quote": "以后学习安排尽量放上午"},
            "acceptance": {"message_ref": "current", "quote": message},
            "explicit_valid_until": None,
        }]}


def earlier_enablement():
    # Windows may give consecutive events the same timestamp. Keep the consent
    # boundary strictly before the first synthetic message without sleeping.
    return patch("campusflow_agent.memory_lifecycle.utc_now",
                 return_value=datetime.now(UTC) - timedelta(minutes=1))


@pytest.fixture
def scene():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    store = MemoryStore(connection, RLock())
    extractor = ContextExtractor()
    service = MemoryService(store, Settings(_env_file=None), extractor)
    with earlier_enablement():
        store.operate("u", MemoryOperation(operation_id=uuid4(), base_revision=0,
                                          action="settings", enabled=True))
    yield store, service, extractor
    connection.close()


def history():
    now = datetime.now(UTC)
    return [HistoryMessage(role="user", content="我晚上经常有社团活动", created_at=now),
            HistoryMessage(role="assistant", content="以后学习安排尽量放上午？", created_at=now)]


def prepare(service, message="对，之后都这么安排", turn="turn", previous=None):
    previous = history() if previous is None else previous
    service.prepare_turn("u", turn)
    service.prepare_context("u", turn, "s", message, previous)


def finish(store, service, message="对，之后都这么安排", turn="turn", succeeded=True):
    with store.lock, store.connection:
        service.finish_run_inner("u", turn, "s", message, "offline", succeeded)


async def test_prepared_history_enables_background_long_term_adoption(scene):
    store, service, extractor = scene
    prepare(service)
    finish(store, service)
    assert await service.process_once()
    assert len(extractor.seen) == 1 and extractor.seen[0] is not None
    item, = store.snapshot("u").items
    assert (item.key, item.value, item.status, item.origin, item.source_session_id) == (
        "preferred_period", "morning", "active", "auto", "s")
    assert item.source_excerpt == "对，之后都这么安排"
    row = store.connection.execute(
        "SELECT evidence_chain_json FROM memory_items WHERE memory_id=?", (item.memory_id,),
    ).fetchone()
    assert "以后学习安排尽量放上午" in json.dumps(json.loads(row[0]), ensure_ascii=False)
    assert store.connection.execute("SELECT message,context_json FROM memory_jobs").fetchone() == (
        "", None)
    assert store.connection.execute("SELECT count(*) FROM memory_run_context").fetchone()[0] == 0


def test_prepared_history_gives_foreground_the_same_adoption_rules(scene):
    store, service, _ = scene
    prepare(service)
    result = service.agent_manage("u", session_id="s", message="对，之后都这么安排",
                                  turn_id="turn", action="create",
                                  key="preferred_period", value="morning")
    assert result["status"] == "applied"
    item, = store.snapshot("u").items
    assert (item.value, item.origin, item.status) == ("morning", "auto", "active")


async def test_foreground_and_background_same_turn_do_not_duplicate_or_reconfirm(scene):
    store, service, _ = scene
    prepare(service)
    result = service.agent_manage("u", session_id="s", message="对，之后都这么安排",
                                  turn_id="turn", action="create",
                                  key="preferred_period", value="morning")
    assert result["status"] == "applied"
    before = store.snapshot("u").revision
    finish(store, service)
    if await service.process_once():
        assert store.snapshot("u").revision == before
    assert len(store.snapshot("u").items) == 1
    assert store.snapshot("u").proposals == []


@pytest.mark.parametrize("message", ["好的", "不是这样", "只明天这么安排", "为什么要上午？"])
async def test_non_adoption_does_not_create_background_fact(scene, message):
    store, service, _ = scene
    prepare(service, message)
    finish(store, service, message)
    if await service.process_once():
        assert store.snapshot("u").items == []
    assert store.snapshot("u").items == []


def test_failed_turn_removes_prepared_context_and_never_queues(scene):
    store, service, _ = scene
    prepare(service)
    finish(store, service, succeeded=False)
    assert store.connection.execute("SELECT count(*) FROM memory_jobs").fetchone()[0] == 0
    assert store.connection.execute("SELECT count(*) FROM memory_run_context").fetchone()[0] == 0


async def test_clear_barrier_blocks_old_history_in_a_new_turn(scene):
    store, service, _ = scene
    previous = history()
    store.operate("u", MemoryOperation(operation_id=uuid4(),
        base_revision=store.snapshot("u").revision, action="clear"))
    prepare(service, previous=previous)
    finish(store, service)
    if await service.process_once():
        assert store.snapshot("u").items == []
    assert store.snapshot("u").items == []


async def test_prepared_context_cannot_be_replayed_after_an_external_memory_edit(scene):
    store, service, _ = scene
    prepare(service)
    store.operate("u", MemoryOperation(operation_id=uuid4(),
        base_revision=store.snapshot("u").revision, action="clear"))
    finish(store, service)
    assert not await service.process_once()
    assert store.snapshot("u").items == []


async def test_durable_run_uses_the_history_from_before_its_current_answer(tmp_path):
    from campusflow_agent.agent import AgentReply
    from campusflow_agent.run_service import RunService
    from campusflow_agent.schemas import AgentRunRequest
    from campusflow_agent.store import CampusStore

    class Runtime:
        async def run(self, **kwargs):
            return AgentReply(message="以后学习安排尽量放上午？" if not kwargs["frozen_history"]
                              else "当前助手回答不应进入本轮证据")

    settings = Settings(_env_file=None, database_path=str(tmp_path / "runs.sqlite"))
    campus = CampusStore(settings.database_path)
    runs = RunService(campus, Runtime(), settings)
    extractor = ContextExtractor()
    memory = MemoryService(MemoryStore(runs.connection, campus._lock), settings, extractor)
    runs.memory_service = memory
    with earlier_enablement():
        memory.store.operate("u", MemoryOperation(operation_id=uuid4(), base_revision=0,
                                                  action="settings", enabled=True))
    first = runs.start("u", AgentRunRequest(run_id=uuid4(), session_id="s",
                       message="我晚上经常有社团活动"), "offline")
    await runs.tasks[first.run_id]
    extractor.result = {"schema_version": 2, "items": []}
    while await memory.process_once():
        pass
    extractor.result = None
    frozen = runs.session_context("u", "s")
    second = runs.start("u", AgentRunRequest(run_id=uuid4(), session_id="s",
        message="对，之后都这么安排", session_mode="continue",
        expected_context_revision=frozen.context_revision), "offline")
    await runs.tasks[second.run_id]
    assert runs.get("u", second.run_id).status == "succeeded"
    assert await memory.process_once()
    assert [(item.value, item.status) for item in memory.store.snapshot("u").items] == [
        ("morning", "active")]
    context = extractor.seen[-1]
    assert [part.text for part in context.messages] == [
        "我晚上经常有社团活动", "以后学习安排尽量放上午？", "对，之后都这么安排"]
    await runs.shutdown()


async def test_direct_agent_decorator_prepares_context_before_foreground_tools(scene):
    from campusflow_agent.memory_tools import memory_execution

    store, service, _ = scene
    previous = history()

    class OwnerStore:
        def get_history(self, user_id, session_id):
            assert (user_id, session_id) == ("u", "s")
            return previous

    class Direct:
        long_term_memory = service
        store = OwnerStore()

        @memory_execution
        async def chat(self, *, user_id, session_id, message, model_name, **kwargs):
            from campusflow_agent.memory_tools import CURRENT_MEMORY_TURN
            turn = CURRENT_MEMORY_TURN.get()
            return service.agent_manage(user_id, session_id=session_id, message=message,
                turn_id=turn.turn_id, action="create", key="preferred_period", value="morning")

    result = await Direct().chat(user_id="u", session_id="s", message="对，之后都这么安排",
                                 model_name="offline", frozen_history=history())
    assert result["status"] == "applied"
    assert [(item.value, item.status) for item in store.snapshot("u").items] == [
        ("morning", "active")]


async def test_direct_agent_ignores_caller_history_when_owner_history_is_empty(scene):
    from campusflow_agent.memory_tools import memory_execution

    store, service, _ = scene

    class OwnerStore:
        def get_history(self, user_id, session_id):
            return []

    class Direct:
        long_term_memory = service
        store = OwnerStore()

        @memory_execution
        async def chat(self, *, user_id, session_id, message, model_name, **kwargs):
            from campusflow_agent.memory_tools import CURRENT_MEMORY_TURN
            turn = CURRENT_MEMORY_TURN.get()
            return service.agent_manage(user_id, session_id=session_id, message=message,
                turn_id=turn.turn_id, action="create", key="preferred_period", value="morning")

    result = await Direct().chat(user_id="u", session_id="s", message="对，之后都这么安排",
                                 model_name="offline", frozen_history=history())
    assert result["status"] == "rejected"
    assert store.snapshot("u").items == []


async def test_legacy_http_chat_freezes_previous_pair_for_background_adoption(client, monkeypatch):
    from test_api import complete_onboarding, register

    from campusflow_agent.agent import AgentReply

    await register(client)
    await complete_onboarding(client)
    app = client._transport.app
    memory = app.state.memory_service
    extractor = ContextExtractor()
    memory.extractor = extractor

    async def reply(**kwargs):
        return AgentReply(message="以后学习安排尽量放上午？" if not kwargs["frozen_history"]
                          else "本轮助手回答不作本轮依据")

    monkeypatch.setattr(app.state.agent_service, "chat", reply)
    initial = (await client.get("/api/v1/memories")).json()
    with earlier_enablement():
        enabled = await client.post("/api/v1/memories/operations", json={
            "operation_id": str(uuid4()), "base_revision": initial["revision"],
            "action": "settings", "enabled": True})
    assert enabled.status_code == 200
    first = await client.post("/api/v1/chat", json={
        "session_id": "cross-http", "message": "我晚上经常有社团活动", "model": "deepseek-v4-pro"})
    assert first.status_code == 200
    extractor.result = {"schema_version": 2, "items": []}
    while await memory.process_once():
        pass
    extractor.result = None
    previous = await client.get("/api/v1/sessions/cross-http/context")
    assert previous.status_code == 200
    second = await client.post("/api/v1/chat", json={
        "session_id": "cross-http", "message": "对，之后都这么安排", "model": "deepseek-v4-pro",
        "session_mode": "continue",
        "expected_context_revision": previous.json()["context_revision"]})
    assert second.status_code == 200
    assert await memory.process_once()
    snapshot = (await client.get("/api/v1/memories")).json()
    assert [(item["value"], item["status"]) for item in snapshot["items"]] == [
        ("morning", "active")]
    assert [part.text for part in extractor.seen[-1].messages] == [
        "我晚上经常有社团活动", "以后学习安排尽量放上午？", "对，之后都这么安排"]


def test_first_preparation_without_history_stays_frozen_on_repeat(scene):
    store, service, _ = scene
    previous = history()
    service.prepare_turn("u", "turn")
    service.prepare_context("u", "turn", "s", "对，之后都这么安排", [])
    service.prepare_context("u", "turn", "s", "对，之后都这么安排", previous)
    prepared = store.connection.execute("SELECT context_json FROM memory_run_context").fetchone()
    assert prepared[0] is None


@pytest.mark.parametrize("action,extra", [("settings", {"enabled": False}), ("clear", {})])
def test_memory_disable_or_clear_immediately_erases_prepared_context(scene, action, extra):
    store, service, _ = scene
    prepare(service)
    assert store.connection.execute("SELECT context_json FROM memory_run_context").fetchone()[0]
    store.operate("u", MemoryOperation(operation_id=uuid4(),
        base_revision=store.snapshot("u").revision, action=action, **extra))
    rows = store.connection.execute("SELECT context_json FROM memory_run_context").fetchall()
    assert all(row[0] is None for row in rows)


async def test_worker_cleans_expired_orphan_preparation_without_another_new_turn(scene):
    store, service, _ = scene
    prepare(service)
    with store.connection:
        store.connection.execute("UPDATE memory_run_context SET created_at=0")
    assert not await service.process_once()
    assert store.connection.execute("SELECT count(*) FROM memory_run_context").fetchone()[0] == 0


@pytest.mark.parametrize("disk", [False, True])
async def test_run_started_before_clear_cannot_return_as_post_clear_history(tmp_path, disk):
    from campusflow_agent.agent import AgentReply
    from campusflow_agent.run_service import RunService
    from campusflow_agent.schemas import AgentRunRequest
    from campusflow_agent.store import CampusStore

    class Runtime:
        def __init__(self):
            self.started = asyncio.Event()
            self.release = asyncio.Event()

        async def run(self, **kwargs):
            if not kwargs["frozen_history"]:
                self.started.set()
                await self.release.wait()
                return AgentReply(message="以后学习安排尽量放上午？")
            return AgentReply(message="收到")

    campus = CampusStore(str(tmp_path / "barrier.sqlite")) if disk else CampusStore()
    runtime = Runtime()
    runs = RunService(campus, runtime, Settings(_env_file=None))
    memory = MemoryService(MemoryStore(runs.connection, campus._lock), runs.settings,
                           ContextExtractor())
    runs.memory_service = memory
    with earlier_enablement():
        memory.store.operate("u", MemoryOperation(operation_id=uuid4(), base_revision=0,
                                                  action="settings", enabled=True))
    # Model a request already in flight before the clear, even on coarse clocks.
    with patch("campusflow_agent.run_service.datetime") as clock:
        clock.now.return_value = datetime.now(UTC) - timedelta(seconds=1)
        first = runs.start("u", AgentRunRequest(run_id=uuid4(), session_id="s",
                           message="我习惯上午学习"), "offline")
    await runtime.started.wait()
    memory.store.operate("u", MemoryOperation(operation_id=uuid4(),
        base_revision=memory.store.snapshot("u").revision, action="clear"))
    boundary = datetime.fromisoformat(memory.store.context_floor("u"))
    runtime.release.set()
    await runs.tasks[first.run_id]
    second = runs.start("u", AgentRunRequest(run_id=uuid4(), session_id="s",
                        message="对，之后都这么安排"), "offline")
    await runs.tasks[second.run_id]
    if await memory.process_once():
        assert memory.store.snapshot("u").items == []
    assert memory.store.snapshot("u").items == []
    assert campus.get_history("u", "s")[0].created_at == first.created_at < boundary
    await runs.shutdown()


async def test_http_started_before_clear_keeps_original_input_time(client, monkeypatch):
    from test_api import complete_onboarding, register

    from campusflow_agent.agent import AgentReply

    await register(client)
    await complete_onboarding(client)
    app = client._transport.app
    memory = app.state.memory_service
    memory.extractor = ContextExtractor()
    started, release = asyncio.Event(), asyncio.Event()

    async def reply(**kwargs):
        if not kwargs["frozen_history"]:
            started.set()
            await release.wait()
            return AgentReply(message="以后学习安排尽量放上午？")
        return AgentReply(message="收到")

    monkeypatch.setattr(app.state.agent_service, "chat", reply)
    initial = (await client.get("/api/v1/memories")).json()
    await client.post("/api/v1/memories/operations", json={
        "operation_id": str(uuid4()), "base_revision": initial["revision"],
        "action": "settings", "enabled": True})
    first = asyncio.create_task(client.post("/api/v1/chat", json={
        "session_id": "barrier-http", "message": "我习惯上午学习", "model": "deepseek-v4-pro"}))
    await started.wait()
    revision = (await client.get("/api/v1/memories")).json()["revision"]
    cleared = await client.post("/api/v1/memories/operations", json={
        "operation_id": str(uuid4()), "base_revision": revision, "action": "clear"})
    assert cleared.status_code == 200
    release.set()
    assert (await first).status_code == 200
    second = await client.post("/api/v1/chat", json={
        "session_id": "barrier-http", "message": "对，之后都这么安排", "model": "deepseek-v4-pro"})
    assert second.status_code == 200
    await memory.process_once()
    assert (await client.get("/api/v1/memories")).json()["items"] == []


@pytest.mark.parametrize("disk", [False, True])
def test_direct_history_preserves_server_input_start_time(tmp_path, disk):
    from campusflow_agent.store import CampusStore

    campus = CampusStore(str(tmp_path / "history.sqlite")) if disk else CampusStore()
    input_time = datetime.now(UTC) - timedelta(minutes=1)
    campus.append_history("u", "s", "user", "我的学习安排", created_at=input_time)
    assert campus.get_history("u", "s")[0].created_at == input_time
