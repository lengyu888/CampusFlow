import asyncio
from uuid import uuid4

import pytest
from test_agent_runtime import chunk, run, setup
from test_api import complete_onboarding, register

from campusflow_agent.agent import AgentReply
from campusflow_agent.config import Settings
from campusflow_agent.memory_service import MemoryService
from campusflow_agent.memory_store import MemoryStore
from campusflow_agent.memory_types import MemoryOperation
from campusflow_agent.run_service import RunService
from campusflow_agent.schemas import AgentRunRequest, ChatRequest
from campusflow_agent.store import CampusStore


class Runtime:
    def __init__(self):
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.wait = False
        self.fail = False

    async def run(self, **kwargs):
        self.started.set()
        if self.wait:
            await self.release.wait()
        if self.fail:
            raise RuntimeError("synthetic runtime failure")
        return AgentReply(message="已回复")


class Extractor:
    async def extract(self, message, **kwargs):
        return [{"key": "session_minutes", "value": "25", "evidence": "我习惯每次专注25分钟",
                 "requires_confirmation": False}]


def operation(memory, action="settings", **fields):
    return memory.store.operate("u", MemoryOperation(operation_id=uuid4(),
        base_revision=memory.store.snapshot("u").revision, action=action, **fields))


def scene(tmp_path):
    settings = Settings(_env_file=None, database_path=str(tmp_path / "runtime.sqlite"))
    store, runtime = CampusStore(settings.database_path), Runtime()
    runs = RunService(store, runtime, settings)
    memory = MemoryService(MemoryStore(runs.connection, store._lock), settings, Extractor())
    runs.memory_service = memory
    operation(memory, enabled=True)
    return runs, runtime, memory


async def execute(runs):
    request = AgentRunRequest(run_id=uuid4(), session_id="memory-chat",
                              message="我习惯每次专注25分钟。")
    result = runs.start("u", request, "synthetic-provider")
    task = runs.tasks.get(result.run_id)
    if task:
        await task
    return runs.get("u", result.run_id)


async def test_successful_durable_run_queues_only_once_then_recalls_after_restart(tmp_path):
    runs, runtime, memory = scene(tmp_path)
    result = await execute(runs)
    assert result.status == "succeeded"
    assert len(runs.store.get_history("u", "memory-chat")) == 2
    assert await memory.process_once()
    assert not await memory.process_once()
    await runs.shutdown()
    reopened = MemoryStore(CampusStore(runs.settings.database_path)._connection, runs.store._lock)
    projection = MemoryService(reopened, runs.settings, Extractor())
    assert "25" in projection.prompt_context("u")
    assert not projection.prompt_context("someone-else")


async def test_failed_run_does_not_queue_or_save_memory(tmp_path):
    runs, runtime, memory = scene(tmp_path)
    runtime.fail = True
    result = await execute(runs)
    assert result.status == "failed"
    assert not await memory.process_once()
    assert not runs.store.get_history("u", "memory-chat")
    await runs.shutdown()


async def test_clearing_during_run_invalidates_its_future_extraction(tmp_path):
    runs, runtime, memory = scene(tmp_path)
    runtime.wait = True
    pending = asyncio.create_task(execute(runs))
    await runtime.started.wait()
    operation(memory, "clear")
    runtime.release.set()
    assert (await pending).status == "succeeded"
    assert not await memory.process_once()
    await runs.shutdown()


async def test_deleted_session_removes_derived_memory_but_keeps_manual_items(tmp_path):
    runs, runtime, memory = scene(tmp_path)
    await execute(runs)
    await memory.process_once()
    operation(memory, "save", key="response_style", value="concise")
    await runs.delete_session("u", "memory-chat")
    assert [(item.key, item.value) for item in memory.store.snapshot("u").items] == [
        ("response_style", "concise")]
    await runs.shutdown()


async def test_cancelled_run_does_not_queue_memory(tmp_path):
    runs, runtime, memory = scene(tmp_path)
    runtime.wait = True
    request = AgentRunRequest(
        run_id=uuid4(), session_id="memory-chat", message="我习惯每次专注25分钟。")
    result = runs.start("u", request, "synthetic-provider")
    await runtime.started.wait()
    await runs.cancel("u", result.run_id)
    assert not await memory.process_once()
    assert not memory.store.snapshot("u").items
    await runs.shutdown()


async def test_streaming_runtime_gets_long_term_projection_from_shared_prompt(monkeypatch):
    service, provider = setup(monkeypatch, [[chunk("收到", finish="stop")]], tools=[])
    class Memory:
        def prompt_context(self, user):
            assert user == "student-001"
            return "\n长期记忆测试标记"
    service.long_term_memory = Memory()
    await run(service, message="你好")
    assert "长期记忆测试标记" in provider.requests[0]["messages"][0]["content"]


async def test_legacy_http_chat_and_authenticated_management_share_durable_queue(client):
    await register(client)
    await complete_onboarding(client)
    app = client._transport.app
    memory = app.state.memory_service
    memory.extractor = Extractor()
    initial = await client.get("/api/v1/memories")
    enabled = await client.post("/api/v1/memories/operations", json={
        "operation_id": str(uuid4()), "base_revision": initial.json()["revision"],
        "action": "settings", "enabled": True})
    assert enabled.status_code == 200
    response = await client.post("/api/v1/chat", json={
        "session_id": "long-memory", "message": "我习惯每次专注25分钟。",
        "model": "deepseek-v4-pro"})
    assert response.status_code == 200
    assert await memory.process_once()
    snapshot = (await client.get("/api/v1/memories")).json()
    assert snapshot["items"][0]["value"] == "25"
    assert (await client.delete("/api/v1/sessions/long-memory")).status_code == 204
    assert not (await client.get("/api/v1/memories")).json()["items"]


async def test_worker_lifespan_starts_and_shutdown_is_bounded(client):
    app = client._transport.app
    memory = app.state.memory_service
    async with app.router.lifespan_context(app):
        assert memory._worker is not None
        await asyncio.sleep(0)
    assert memory.closed and memory._worker is None


def test_legacy_memory_enqueue_failure_rolls_back_in_memory_history():
    runs = RunService(CampusStore(), Runtime(), Settings(_env_file=None))
    frozen = runs.prepare_session("u", ChatRequest(session_id="s", message="我习惯晚上学习"))
    def fail():
        raise RuntimeError("synthetic outbox failure")
    with pytest.raises(RuntimeError):
        runs.sessions.append_checked(frozen, "我习惯晚上学习", "收到", "deepseek-v4-pro",
                                     on_append=fail)
    assert not runs.store.get_history("u", "s")
