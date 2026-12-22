"""Context stops keep truthful receipts without executing or replaying pending calls."""

import copy
import json

import pytest
from langchain_core.tools import tool
from test_agent_runtime import Client, call, chunk, setup
from test_prepared_action_runtime import finish, plan, request

from campusflow_agent.agent import AgentBudgetExceeded, AgentService
from campusflow_agent.config import Settings
from campusflow_agent.run_service import RunService
from campusflow_agent.runtime_read_context import project_read_context
from campusflow_agent.schemas import RunPhaseDiagnostic, ToolTrace
from campusflow_agent.store import CampusStore


@pytest.mark.parametrize("visible_chars", [0, 250])
async def test_oversized_unexecuted_call_keeps_context_failure_and_safe_receipt(
    monkeypatch, visible_chars,
):
    executed = []

    @tool
    def propose_plan(text: str) -> dict:
        """Prepare an offline preview."""
        executed.append(text)
        return {"prepared": True}

    service, client = setup(
        monkeypatch,
        [[chunk("片" * visible_chars or None, reasoning="PRIVATE_REASONING" * 4,
                calls=[call("propose_plan", json.dumps({"text": "P" * 3600}), "unexecuted")],
                finish="tool_calls")]],
        tools=[propose_plan], agent_max_context_chars=4000,
        agent_max_output_chars=256 if visible_chars else 16000,
    )
    events = []

    async def emit(kind, data):
        events.append((kind, copy.deepcopy(data)))

    with pytest.raises(AgentBudgetExceeded) as failure:
        await service.run(user_id="student-001", session_id="new", api_key="offline",
                          model_name="deepseek-flash", message="请准备合成方案",
                          emit=emit, check_cancelled=lambda: None)

    assert failure.value.reason == "context"
    assert executed == [] and len(client.requests) == 1
    assert not any(kind == "tool_start" for kind, _ in events)
    metrics = [data for kind, data in events if kind == "phase"][-1]
    assert metrics["checkpoint"] == "before_tools"
    assert metrics["limit_chars"] == 4000
    assert metrics["context_chars"] > 4000
    assert metrics["argument_chars"] >= 3600 and metrics["reasoning_chars"] > 0
    assert metrics["system_chars"] > 0 and metrics["schema_chars"] > 0
    assert "PRIVATE_REASONING" not in repr(events) and "P" * 100 not in repr(events)
    visible = "".join(data["text"] for kind, data in events if kind == "answer_delta")
    if not visible_chars:
        assert "尚未生成提案" in visible
    else:
        assert len(visible) <= 256 and "片" * 250 in visible


def test_old_diagnostics_have_zeroed_optional_context_measurements():
    value = RunPhaseDiagnostic.model_validate({"phase": "planning"})
    assert value.checkpoint == "" and value.limit_chars == 0
    assert value.history_chars == 0 and value.tool_result_chars == 0
    assert value.before_context_chars == 0 and value.after_context_chars == 0


async def test_context_stop_in_partial_batch_preserves_only_the_real_preview(tmp_path, monkeypatch):
    settings = Settings(_env_file=None, database_path=str(tmp_path / "batch.db"), app_env="test")
    store = CampusStore(settings.database_path)
    runtime = AgentService(settings, store)
    sample = plan(CampusStore())
    args = json.dumps({"title": sample.title, "summary": "合成七天计划",
                       "target_date": "2030-11-07", "milestones": sample.payload["milestones"]})
    client = Client([[chunk(
        calls=[call("propose_plan", args, "first", 0),
               call("propose_plan", args, "never-run", 1)], finish="tool_calls",
    )]])
    monkeypatch.setattr(runtime, "_build_runtime_client", lambda **_: client)
    original = runtime._runtime_context

    def fail_after_first(system, history, turn, schemas):
        if any(item.get("tool_call_id") == "first" for item in turn):
            raise AgentBudgetExceeded("PRIVATE_FAILURE_BODY", reason="context")
        return original(system, history, turn, schemas)

    monkeypatch.setattr(runtime, "_runtime_context", fail_after_first)
    service = RunService(store, runtime, settings)
    try:
        run = service.start("u", request(), "offline")
        final = await finish(service, run.run_id)
        assert final.status == "budget_exceeded" and final.error_code == "RUN_CONTEXT_LIMIT"
        assert final.tool_calls == 1 and len(final.tool_progress) == 1
        assert final.diagnostics[-1].checkpoint == "before_tool"
        assert final.diagnostics[-1].limit_chars == 24000
        assert len(final.prepared_actions) == 1 and store.list_tasks("u") == []
        action = final.prepared_actions[0]
        assert store.get_proposal(action.proposal_id, "u").status == "pending"
        assert "已保留 1 份待确认提案" in final.partial_answer
        assert "尚未生成提案" not in final.partial_answer
        assert len(client.requests) == 1
        page = service.events("u", run.run_id, 0)
        assert "PRIVATE_FAILURE_BODY" not in page.model_dump_json()
    finally:
        await service.shutdown()


def test_read_projection_reports_actual_reduction_without_exposing_data():
    result = {"items": [{"date": "2030-11-01", "title": "PRIVATE_COURSE" * 50,
                         "start": "08:00", "end": "09:00"} for _ in range(100)]}
    trace = ToolTrace(tool_call_id="read", tool_name="get_schedule", arguments={},
                      status="success", result=result)
    turn = [{"role": "user", "content": "读取"},
            {"role": "assistant", "tool_calls": [{"id": "read", "type": "function",
             "function": {"name": "get_schedule", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": "read", "content": json.dumps(result)}]
    before = copy.deepcopy(turn)
    metrics = {}
    projected = project_read_context({"role": "system", "content": "合成"}, turn, [], 4000,
                                     [trace], measurements=metrics)
    assert metrics["before_context_chars"] > metrics["after_context_chars"]
    assert metrics["after_context_chars"] <= 4000
    assert metrics["tool_result_chars"] > 0
    assert all(isinstance(value, int) for value in metrics.values())
    assert "PRIVATE_COURSE" not in repr(metrics)
    assert projected != turn and turn == before and trace.result == result


async def test_overflowing_extra_read_summarizes_only_completed_receipts(monkeypatch):
    from test_agent_runtime import run, tool_turn

    service, client = setup(monkeypatch, [
        tool_turn("get_planning", {}, "done"),
        [chunk(reasoning="秘" * 14500, calls=[call("get_planning", "{}", "extra")],
               finish="tool_calls")],
        [chunk("已核对现有待办。", finish="stop")],
    ])
    reply, _ = await run(service, message="查询我的待办并概括")
    assert [t.tool_call_id for t in reply.tool_traces] == ["done"]
    assert "tools" not in client.requests[-1]
    assert "extra" not in repr(client.requests[-1]["messages"])
    assert "秘" * 20 not in repr(client.requests[-1])
    assert not reply.pending_actions
