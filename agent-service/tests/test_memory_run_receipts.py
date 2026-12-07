"""Run completion and automatic memory completion are distinct owner-scoped results."""

from uuid import uuid4

import pytest
from test_memory_runtime import operation, scene

from campusflow_agent.agent import AgentReply
from campusflow_agent.memory_tools import CURRENT_MEMORY_TURN
from campusflow_agent.schemas import AgentRunRequest, ToolTrace


async def test_receipt_endpoint_is_owner_scoped_and_old_runs_are_unavailable(client):
    from test_api import complete_onboarding, register

    await register(client)
    await complete_onboarding(client)
    app = client._transport.app
    request = {"run_id": str(uuid4()), "session_id": "receipt-api", "message": "你好"}
    started = await client.post("/api/v1/agent-runs", json=request)
    assert started.status_code == 200
    task = app.state.run_service.tasks.get(request["run_id"])
    if task:
        await task
    url = "/api/v1/agent-runs/" + request["run_id"] + "/memory"
    receipt = await client.get(url)
    assert receipt.status_code == 200
    assert receipt.json()["state"] == "unavailable"
    assert receipt.json()["outcomes"] == []
    assert (await client.get("/api/v1/agent-runs/" + str(uuid4()) + "/memory")).status_code == 404
    await client.post("/api/v1/auth/logout")
    assert (await client.get(url)).status_code == 401
    await client.post("/api/v1/auth/register", json={"email": "other@example.com",
        "password": "correct-horse-42", "display_name": "other", "api_key": "test-only"})
    assert (await client.get(url)).status_code == 404


async def test_legacy_chat_does_not_persist_a_false_final_memory_verdict(client):
    from test_api import complete_onboarding, register

    await register(client)
    await complete_onboarding(client)
    app = client._transport.app
    memory = app.state.memory_service
    snapshot = (await client.get("/api/v1/memories")).json()
    await client.post("/api/v1/memories/operations", json={"operation_id": str(uuid4()),
        "base_revision": snapshot["revision"], "action": "settings", "enabled": True})

    async def chat(**kwargs):
        turn = CURRENT_MEMORY_TURN.get()
        result = memory.agent_manage(turn.user_id, session_id=turn.session_id,
            turn_id=turn.turn_id, message=turn.message, action="create",
            key="long_term_goal", value="准备考研")
        return AgentReply(message="没有写入成功，不够稳定。", tool_traces=[ToolTrace(
            tool_name="manage_memory", arguments={}, result=result, status="success",
            tool_call_id="memory")])

    app.state.agent_service.chat = chat
    response = await client.post("/api/v1/chat", json={"session_id": "legacy-receipt",
        "message": "我想要考研"})
    assert response.status_code == 200
    assert "后台核验" in response.json()["message"]
    history = (await client.get("/api/v1/sessions/legacy-receipt/history")).json()
    assert "不够稳定" not in str(history)


@pytest.mark.parametrize("mixed", [False, True])
async def test_run_result_uses_actual_memory_state_and_preserves_other_answers(tmp_path, mixed):
    runs, _, memory = scene(tmp_path)

    class Extractor:
        async def extract(self, message, **_):
            return [{"key": "long_term_goal", "value": "考研", "evidence": "我想要考研"}]

    memory.extractor = Extractor()
    text = "我想要考研，帮我查询课程" if mixed else "我想要考研"

    class Runtime:
        async def run(self, **_):
            turn = CURRENT_MEMORY_TURN.get()
            result = memory.agent_manage("u", session_id="s", turn_id=turn.turn_id, message=text,
                action="create", key="long_term_goal", value="准备考研")
            traces = [ToolTrace(tool_name="manage_memory", arguments={}, result=result,
                                status="success", tool_call_id="m")]
            if mixed:
                traces.append(ToolTrace(tool_name="get_schedule", arguments={},
                                        result={"items": []},
                                        status="success", tool_call_id="schedule"))
            return AgentReply(message=("课程查询结果必须保留" if mixed
                                       else "没有写入成功，不够稳定。"),
                              tool_traces=traces)

    runs.agent = Runtime()
    request = AgentRunRequest(run_id=uuid4(), session_id="s", message=text)
    try:
        started = runs.start("u", request, "offline")
        await runs.tasks[started.run_id]
        final = runs.get("u", started.run_id)
        assert final.memory_receipt.state == "processing"
        if mixed:
            assert final.result.message == "课程查询结果必须保留"
        else:
            assert "后台核验" in final.result.message
            assert "不够稳定" not in final.result.message
        assert await memory.process_once()
        completed = runs.get("u", started.run_id)
        assert completed.memory_receipt.state == "completed"
        assert any(item.state == "applied" for item in completed.memory_receipt.outcomes
                   if not item.attempt)
        assert runs.events("u", started.run_id, 0).snapshot.memory_receipt.state == "completed"
        assert runs.recent("u")[0].memory_receipt.state == "completed"
    finally:
        await runs.shutdown()


async def test_memory_failure_receipt_does_not_claim_success(tmp_path):
    runs, runtime, memory = scene(tmp_path)
    operation(memory, enabled=False)
    request = AgentRunRequest(run_id=uuid4(), session_id="s", message="我想要考研")
    try:
        run = runs.start("u", request, "offline")
        await runs.tasks[run.run_id]
        final = runs.get("u", run.run_id)
        assert final.memory_receipt is None or final.memory_receipt.state in {
            "blocked", "unavailable"}
        assert final.status == "succeeded" and final.result.message == "已回复"
    finally:
        await runs.shutdown()


@pytest.mark.parametrize("message", [
    "我想要考研，请解释一下考研和保研的区别",
    "记住我要考研，再给我一句鼓励的话",
    "我想要考研，考研和保研有什么区别",
])
def test_mixed_natural_language_answer_is_preserved_without_business_tool(tmp_path, message):
    runs, _, memory = scene(tmp_path)
    reply = AgentReply(message="这里是业务回答，必须保留。", tool_traces=[ToolTrace(
        tool_name="manage_memory", arguments={}, result={}, status="success",
        tool_call_id="memory")])
    assert memory.reply_for_turn("u", "mixed", message, reply) == reply.message
    runs.connection.close()
