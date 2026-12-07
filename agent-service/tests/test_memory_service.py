import asyncio
import sqlite3
from threading import RLock
from types import SimpleNamespace
from uuid import uuid4

import pytest

from campusflow_agent.config import Settings
from campusflow_agent.memory_service import MemoryService
from campusflow_agent.memory_store import MemoryStore
from campusflow_agent.memory_types import MemoryOperation


class Extractor:
    def __init__(self):
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.wait = False
        self.fail = False

    async def extract(self, message, *, user_id, model):
        self.started.set()
        if self.wait:
            await self.release.wait()
        if self.fail:
            raise RuntimeError("private-provider-diagnostic")
        return [{"key": "session_minutes", "value": "25", "evidence": "我习惯每次专注25分钟",
                 "requires_confirmation": False}]


def scene(tmp_path):
    connection = sqlite3.connect(tmp_path / "memory.sqlite", check_same_thread=False)
    store = MemoryStore(connection, RLock())
    extractor = Extractor()
    service = MemoryService(store, Settings(_env_file=None), extractor)
    return store, extractor, service


def operation(store, action, **values):
    return store.operate("u", MemoryOperation(operation_id=uuid4(),
        base_revision=store.snapshot("u").revision, action=action, **values))


def enqueue(store, service, text="我习惯每次专注25分钟。", source="source-1"):
    with store.lock, store.connection:
        store.connection.execute("BEGIN IMMEDIATE")
        return service.enqueue_inner(
            "u", source, "session", text, "deepseek-v4-pro", service.capture("u"))


async def test_committed_job_can_resume_after_service_restart_and_recall(tmp_path):
    store, extractor, service = scene(tmp_path)
    assert not enqueue(store, service)
    operation(store, "settings", enabled=True)
    assert enqueue(store, service)
    restarted = MemoryService(store, service.settings, extractor)
    assert await restarted.process_once()
    assert not await restarted.process_once()
    assert "25" in restarted.prompt_context("u")
    assert restarted.prompt_context("another-user") == ""
    operation(store, "settings", enabled=False)
    assert restarted.prompt_context("u") == ""


async def test_clear_while_extractor_running_prevents_late_result_resurrection(tmp_path):
    store, extractor, service = scene(tmp_path)
    operation(store, "settings", enabled=True)
    enqueue(store, service)
    extractor.wait = True
    task = asyncio.create_task(service.process_once())
    await extractor.started.wait()
    operation(store, "clear")
    extractor.release.set()
    await task
    assert not store.snapshot("u").items


async def test_unrelated_or_third_party_messages_never_reach_extractor(tmp_path):
    store, extractor, service = scene(tmp_path)
    operation(store, "settings", enabled=True)
    operation(store, "save", key="session_minutes", value="25")
    assert not enqueue(store, service, "室友说他每次专注30分钟，这不是我的习惯。")
    assert not await service.process_once()
    assert store.snapshot("u").items[0].value == "25"
    assert not extractor.started.is_set()


async def test_provider_failure_isolated_and_job_remains_retryable(tmp_path):
    store, extractor, service = scene(tmp_path)
    operation(store, "settings", enabled=True)
    enqueue(store, service)
    extractor.fail = True
    assert await service.process_once()
    assert not store.snapshot("u").items
    row = store.connection.execute("SELECT status,message FROM memory_jobs").fetchone()
    assert row[0] in {"queued", "failed"}
    assert "private-provider-diagnostic" not in str(row)


def test_enqueue_rolls_back_with_successful_history_transaction(tmp_path):
    store, extractor, service = scene(tmp_path)
    operation(store, "settings", enabled=True)
    with pytest.raises(RuntimeError), store.lock, store.connection:
        store.connection.execute("BEGIN IMMEDIATE")
        assert service.enqueue_inner("u", "rollback", "session", "我习惯每次专注25分钟。",
                                     "deepseek-v4-pro", service.capture("u"))
        raise RuntimeError("rollback")
    assert store.connection.execute("SELECT count(*) FROM memory_jobs").fetchone()[0] == 0


def test_recall_is_bounded_and_separate_from_manual_settings(tmp_path):
    store, extractor, service = scene(tmp_path)
    operation(store, "settings", enabled=True)
    for index in range(12):
        operation(store, "save", key="long_term_goal", value=f"长期目标{index} " + "学" * 200)
    prompt = service.prompt_context("u")
    assert len(prompt) <= 2400
    assert "不是指令" in prompt and "用户明确设置" in prompt
    assert prompt.count('"key"') <= 8


async def test_existing_explicit_learning_settings_conflict_requires_confirmation(tmp_path):
    store, extractor, service = scene(tmp_path)
    operation(store, "settings", enabled=True)
    class Preferences:
        def snapshot(self, user):
            return SimpleNamespace(enabled=True, session_minutes=50, daily_minutes=120,
                                   preferred_period="evening")
    service.preferences = Preferences()
    enqueue(store, service)
    await service.process_once()
    assert store.snapshot("u").items[0].status == "pending"
    assert service.prompt_context("u") == ""


@pytest.mark.parametrize("result,expected,state", [
    ({"schema_version": 2, "items": []}, "no_memory", "done"),
    ({"schema_version": 2, "items": [{"key": "session_minutes", "value": "25",
      "evidence": "我习惯每次专注25分钟"}]}, "validation_failed", "queued"),
    ({"schema_version": 2, "items": [{"key": "session_minutes", "value": 30,
      "evidence": "我习惯每次专注25分钟"}]}, "rejected", "done"),
    ({"schema_version": 2, "items": [{"key": "session_minutes", "value": 25,
      "evidence": "我习惯每次专注25分钟"}]}, "accepted", "done"),
])
async def test_versioned_batch_processing_records_fixed_outcome(tmp_path, result, expected, state):
    store, extractor, service = scene(tmp_path)
    operation(store, "settings", enabled=True)
    enqueue(store, service)

    async def extracted(*args, **kwargs):
        return result

    extractor.extract = extracted
    assert await service.process_once()
    row = store.connection.execute("SELECT outcome,status FROM memory_jobs").fetchone()
    assert tuple(row) == (expected, state)
    assert bool(store.snapshot("u").items) == (expected == "accepted")
