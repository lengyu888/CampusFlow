"""Agent tool boundary: real memory persistence and offline provider execution."""

import asyncio
import json
import sqlite3
from contextlib import contextmanager
from uuid import uuid4

import httpx
import pytest
from langchain_openai import ChatOpenAI
from test_agent_runtime import Client, chunk, run, setup, tool_turn

from campusflow_agent.config import Settings
from campusflow_agent.memory_service import MemoryService
from campusflow_agent.memory_store import MemoryStore
from campusflow_agent.memory_types import MemoryOperation
from campusflow_agent.schemas import ToolTrace
from campusflow_agent.store import CampusStore
from campusflow_agent.tool_presentation import present_tool_trace
from campusflow_agent.tools import CURRENT_USER_ID, build_tools


class NoExtraction:
    async def extract(self, *args, **kwargs):
        return []


def scene(campus=None):
    campus = campus or CampusStore()
    connection = campus._connection or sqlite3.connect(":memory:", check_same_thread=False)
    memory = MemoryService(MemoryStore(connection, campus._lock),
                           Settings(_env_file=None), NoExtraction())
    memory.store.operate("student-001", MemoryOperation(
        operation_id=uuid4(), base_revision=0, action="settings", enabled=True))
    return campus, memory


@contextmanager
def current_turn(message, turn_id="test-turn", user="student-001"):
    from campusflow_agent.memory_tools import CURRENT_MEMORY_TURN, MemoryTurn
    owner = CURRENT_USER_ID.set(user)
    token = CURRENT_MEMORY_TURN.set(MemoryTurn(user, "session", message, turn_id))
    try:
        yield
    finally:
        CURRENT_MEMORY_TURN.reset(token)
        CURRENT_USER_ID.reset(owner)


def test_current_account_can_create_update_and_delete_without_setting_page():
    campus, memory = scene()
    tools = {t.name: t for t in build_tools(campus, memory_service=memory)}
    with current_turn("记住，以后回答尽量简洁", "create"):
        created = tools["manage_memory"].invoke({"action": "create", "key": "response_style",
            "value": "concise", "base_revision": memory.store.snapshot("student-001").revision})
    assert created["status"] == "applied"
    item = memory.store.snapshot("student-001").items[0]
    with current_turn("把我的回答风格改成详细", "update"):
        updated = tools["manage_memory"].invoke({"action": "update", "key": "response_style",
            "value": "detailed", "memory_id": item.memory_id,
            "base_revision": memory.store.snapshot("student-001").revision})
    assert updated["status"] == "applied"
    assert memory.store.snapshot("student-001").items[0].value == "detailed"
    with current_turn("忘记我的回答风格偏好", "delete"):
        request = {"action": "delete", "memory_id": item.memory_id,
                   "base_revision": memory.store.snapshot("student-001").revision}
        deleted = tools["manage_memory"].invoke(request)
        replayed = tools["manage_memory"].invoke(request)
    assert deleted["status"] == "applied"
    assert replayed["status"] == "applied"
    assert not memory.store.snapshot("student-001").items


def test_tool_cannot_write_without_current_message_or_borrow_another_owner():
    campus, memory = scene()
    tools = {t.name: t for t in build_tools(campus, memory_service=memory)}
    result = tools["manage_memory"].invoke({"action": "create", "key": "response_style",
        "value": "concise", "base_revision": 1})
    assert result["status"] == "rejected"
    with current_turn("记住，以后回答简洁"):
        owner = CURRENT_USER_ID.set("someone-else")
        try:
            result = tools["manage_memory"].invoke({"action": "create", "key": "response_style",
                "value": "concise", "base_revision": 1})
        finally:
            CURRENT_USER_ID.reset(owner)
    assert result["status"] == "rejected"
    assert not memory.store.snapshot("student-001").items


def test_query_is_bounded_paged_and_never_exposes_other_accounts():
    campus, memory = scene()
    for index in range(15):
        memory.store.operate("student-001", MemoryOperation(operation_id=uuid4(),
            base_revision=memory.store.snapshot("student-001").revision,
            action="save", key="long_term_goal", value=f"目标{index}"))
    memory.store.operate("someone-else", MemoryOperation(operation_id=uuid4(),
        base_revision=0, action="save", key="long_term_goal", value="不可见的目标"))
    tools = {t.name: t for t in build_tools(campus, memory_service=memory)}
    with current_turn("有哪些长期目标"):
        page = tools["query_memories"].invoke({"key": "long_term_goal", "limit": 5})
        second = tools["query_memories"].invoke({"key": "long_term_goal", "offset": 5, "limit": 5})
    assert len(page["items"]) == 5
    assert page["next_offset"] == 5 and page["matched_total"] == 15
    assert not {i["memory_id"] for i in page["items"]} & {i["memory_id"] for i in second["items"]}
    assert "不可见" not in str(page)


def test_querying_latest_revision_can_recover_a_rejected_initial_version():
    campus, memory = scene()
    tools = {t.name: t for t in build_tools(campus, memory_service=memory)}
    with current_turn("记住，以后回答尽量简洁", "revision-retry"):
        first = tools["manage_memory"].invoke({"action": "create", "key": "response_style",
            "value": "concise", "base_revision": 0})
        assert first["status"] == "conflict"
        current = tools["query_memories"].invoke({})
        second = tools["manage_memory"].invoke({"action": "create", "key": "response_style",
            "value": "concise", "base_revision": current["revision"]})
    assert second["status"] == "applied"
    assert memory.store.snapshot("student-001").items[0].value == "concise"


async def test_streaming_tool_update_refreshes_recall_before_next_model_request(monkeypatch):
    service, _ = setup(monkeypatch, [])
    _, memory = scene(service.store)
    memory.store.operate("student-001", MemoryOperation(operation_id=uuid4(),
        base_revision=1, action="save", key="preferred_period", value="evening"))
    item = memory.store.snapshot("student-001").items[0]
    provider = Client([
        tool_turn("query_memories", {"key": "preferred_period"}, "memory-query"),
        tool_turn("manage_memory", {"action": "update", "key": "preferred_period",
            "value": "morning", "memory_id": item.memory_id, "base_revision": 2}, "memory-update"),
        [chunk("学习时段已更新为早上。", finish="stop")],
    ])
    monkeypatch.setattr(service, "_build_runtime_client", lambda **kwargs: provider)
    service.long_term_memory = memory
    reply, _ = await run(service, message="把我的学习时段改成早上")
    assert reply.tool_traces[1].result["status"] == "applied"
    assert memory.store.snapshot("student-001").items[0].value == "morning"
    assert '"value":"evening"' in provider.requests[0]["messages"][0]["content"]
    context = provider.requests[2]["messages"][0]["content"]
    assert '"value":"morning"' in context
    assert '"value":"evening"' not in context


@pytest.mark.parametrize("status,state", [("applied", "success"), ("pending", "pending"),
    ("unchanged", "success"), ("conflict", "unavailable"), ("rejected", "unavailable")])
def test_memory_receipts_have_truthful_display_states(status, state):
    display = present_tool_trace(ToolTrace(tool_call_id="memory", tool_name="manage_memory",
        status="success", result={"memory_operation": True, "status": status,
            "action": "update", "message": "偏好状态已核对", "revision": 2}), [])
    assert display.state == state
    assert display.label == "长期记忆"
    assert "来源与获取时间未核验" not in display.summary


def test_memory_write_tools_available_with_no_installed_business_skills():
    from campusflow_agent.agent import AgentService
    from campusflow_agent.skills import SkillStore
    campus, memory = scene()
    service = AgentService(Settings(_env_file=None), campus, SkillStore())
    service.long_term_memory = memory
    assert {"query_memories", "manage_memory", "resolve_memory_conflict"} <= (
        service.allowed_tools_for_user("student-001"))
    assert "propose_plan" not in service.allowed_tools_for_user("student-001")


async def test_real_legacy_graph_updates_memory_and_rebuilds_system_prompt(monkeypatch):
    from campusflow_agent import agent as agent_module
    from campusflow_agent.agent import AgentService
    campus, memory = scene()
    memory.store.operate("student-001", MemoryOperation(operation_id=uuid4(),
        base_revision=1, action="save", key="preferred_period", value="evening"))
    item = memory.store.snapshot("student-001").items[0]
    requests = []

    async def handler(request):
        body = json.loads(request.content)
        requests.append(body)
        name = ["query_memories", "manage_memory", None][len(requests) - 1]
        arguments = {"key": "preferred_period"} if name == "query_memories" else {
            "action": "update", "key": "preferred_period", "value": "morning",
            "memory_id": item.memory_id, "base_revision": 2}
        message = {"role": "assistant", "content": "学习时段已更新。" if name is None else None}
        if name:
            message["tool_calls"] = [{"id": "legacy_" + str(len(requests)), "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)}}]
        return httpx.Response(200, json={"id": "offline", "object": "chat.completion",
            "created": 1, "model": "deepseek-v4-flash", "choices": [{"index": 0,
                "message": message, "finish_reason": "tool_calls" if name else "stop"}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        monkeypatch.setattr(agent_module, "ChatOpenAI",
            lambda **options: ChatOpenAI(**options, http_async_client=client))
        service = AgentService(Settings(_env_file=None), campus)
        service.long_term_memory = memory
        reply = await service.chat(user_id="student-001", session_id="session",
            message="把我的学习时段改成早上", api_key="offline", model_name="deepseek-flash",
            frozen_history=[], persist_history=False)
    assert reply.tool_traces[-1].result["status"] == "applied"
    assert memory.store.snapshot("student-001").items[0].value == "morning"
    assert '"value":"morning"' in requests[-1]["messages"][0]["content"]
    assert '"value":"evening"' not in requests[-1]["messages"][0]["content"]


async def test_cancel_after_write_keeps_committed_memory_and_durable_state(monkeypatch):
    service, _ = setup(monkeypatch, [
        tool_turn("manage_memory", {"action": "create", "key": "response_style",
            "value": "concise", "base_revision": 1}, "committed-memory"),
    ])
    _, memory = scene(service.store)
    service.long_term_memory = memory
    cancelled = False

    async def emit(kind, data):
        nonlocal cancelled
        if kind == "tool_end":
            cancelled = True

    def check():
        if cancelled:
            raise asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await run(service, message="记住，以后回答尽量简洁", emit=emit, check_cancelled=check)
    assert [(item.key, item.value) for item in memory.store.snapshot("student-001").items] == [
        ("response_style", "concise")]


async def test_explicit_memory_request_uses_tool_loop_before_staged_planning(monkeypatch):
    service, provider = setup(monkeypatch, [
        tool_turn("manage_memory", {"action": "create", "key": "response_style",
            "value": "concise", "base_revision": 1}, "mixed-memory"),
        [chunk("已保存简洁回答偏好，请补充学习目标。", finish="stop")],
    ], agent_staged_planning_enabled=True)
    _, memory = scene(service.store)
    service.long_term_memory = memory
    reply, _ = await run(service, message="记住，以后回答尽量简洁，再帮我安排本周学习计划")
    # A mixed request must not disappear into a plan-only shortcut.
    assert len(provider.requests) == 2
    assert reply.tool_traces[0].tool_name == "manage_memory"
    assert reply.tool_traces[0].result["status"] == "applied"
    assert memory.store.snapshot("student-001").items[0].value == "concise"


async def test_mixed_goal_deletion_keeps_business_time_scope_separate(monkeypatch):
    service, _ = setup(monkeypatch, [], agent_staged_planning_enabled=True)
    _, memory = scene(service.store)
    memory.store.operate("student-001", MemoryOperation(operation_id=uuid4(),
        base_revision=1, action="save", key="long_term_goal", value="考研"))
    item = memory.store.snapshot("student-001").items[0]
    provider = Client([
        tool_turn("manage_memory", {"action": "delete", "memory_id": item.memory_id,
            "base_revision": 2}, "delete-goal"),
        [chunk("已删除考研目标，请补充本周安排。", finish="stop")],
    ])
    monkeypatch.setattr(service, "_build_runtime_client", lambda **kwargs: provider)
    service.long_term_memory = memory
    reply, _ = await run(service, message="删除学习目标考研，再帮我安排本周学习计划")
    assert reply.tool_traces[0].result["status"] == "applied"
    assert not memory.store.snapshot("student-001").items
