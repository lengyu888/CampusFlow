"""Regression cases from the signed-in simulator, with synthetic data."""

from datetime import UTC, datetime

import httpx
import pytest
from test_agent_runtime import chunk, run, setup, tool_turn
from test_hduhelp_turn_refresh import invoke, scene
from test_proposal_context_budget import weekly_plan

from campusflow_agent.agent import AgentService
from campusflow_agent.answer_checks import status_answer, status_lookups
from campusflow_agent.campus_data import CampusDataStore
from campusflow_agent.campus_data_status import campus_data_status, campus_status_evidence
from campusflow_agent.schemas import ToolTrace
from campusflow_agent.store import CampusStore
from campusflow_agent.tools import CURRENT_USER_ID, build_tools


@pytest.mark.parametrize("question", [
    "只检查寝室电费实时查询是否成功，回答查询状态和时间即可。",
    "只查长期记忆功能是否可用，核对临时十五分钟有没有被当作长期偏好。",
    "只用校园地点检索，查三教和图书馆的正式名称和入口。",
])
async def test_unverified_result_is_not_published(monkeypatch, question):
    claim = "实时查询成功，获取时间 14:02，已确认。"
    service, _ = setup(monkeypatch, [[chunk(claim, finish="stop")]])
    reply, events = await run(service, message=question)
    assert claim not in reply.message
    assert not any(claim in str(data) for _, data in events)


async def test_unrelated_or_unavailable_read_is_not_proof(monkeypatch):
    claim = "寝室电费查询成功，余额为 50。"
    for name, args in [("get_planning", {}), ("get_electricity_balance", {})]:
        service, _ = setup(monkeypatch, [
            tool_turn(name, args), [chunk(claim, finish="stop")],
        ])
        reply, events = await run(service, message="帮我查电费余额")
        assert reply.tool_traces[0].tool_name == name
        assert claim not in reply.message
        assert not any(claim in str(data) for _, data in events)
    assert not status_lookups("不要查询电费，只解释查询状态如何查看")


async def test_missing_tool_claim_split_across_stream_frames(monkeypatch):
    service, _ = setup(monkeypatch, [
        [chunk("本次查询"), chunk("成功，获取时间为 12:00", finish="stop")],
    ])
    reply, events = await run(service, message="请实时核实查询状态和获取时间。")
    assert not reply.tool_traces
    assert "无法核实" in reply.message
    assert all("12:00" not in str(data) for _, data in events)


def test_electricity_status_uses_only_live_timestamp():
    for live in (False, True):
        at = datetime.now(UTC)
        status = campus_data_status("electricity", at, live=live)
        trace = ToolTrace(
            tool_call_id="live", tool_name="get_electricity_balance", status="success",
            result={"bound": True, "balance": 678.9, "room_name": "private-room",
                    "available": True, "data_status": status.model_dump(mode="json"),
                    "evidence": [campus_status_evidence("electricity", status).model_dump(
                        mode="json")]},
        )
        answer = status_answer(trace)
        assert ("查询成功" in answer) is live
        assert "678.9" not in answer and "private-room" not in answer


def test_duplicate_titles_and_campus_local_date_do_not_cross_accounts():
    store = CampusStore()
    for user in ("student-001", "student-002"):
        for day in (1, 2):
            store.create_task(
                user, title="同名事项", start_at=datetime(2030, 11, day, 18, tzinfo=UTC)
            )
    owner = CURRENT_USER_ID.set("student-001")
    try:
        planning = next(t for t in build_tools(store) if t.name == "get_planning")
        matches = planning.invoke({"keyword": "同名"})
        assert matches["query"]["matched_total"] == 2
        assert {t["task_id"] for t in matches["tasks"]} == {
            t.task_id for t in store.list_tasks("student-001")
        }
        assert len(planning.invoke({"date": "2030-11-03"})["tasks"]) == 1
        assert not planning.invoke({"keyword": "同名", "date": "2030-11-01"})["tasks"]
    finally:
        CURRENT_USER_ID.reset(owner)


def test_single_task_is_addressable_outside_overview():
    store = CampusStore(":memory:")
    user = "student-001"
    for i in range(29):
        store.create_task(user, title=f"其他{i}")
    item = store.create_task(
        user, title="临时自习",
        start_at=datetime.fromisoformat("2030-11-01T19:00:00+08:00"),
        end_at=datetime.fromisoformat("2030-11-01T19:10:00+08:00"),
    )
    token = CURRENT_USER_ID.set(user)
    try:
        tools = {t.name: t for t in build_tools(store)}
        day = tools["get_schedule"].invoke({"date": "2030-11-01"})
        assert day["items"][0]["task_id"] == item.task_id
        overview = tools["get_planning"].invoke({"keyword": "临时自习", "date": "2030-11-01"})
        assert [t["task_id"] for t in overview["tasks"]] == [item.task_id]
        assert overview["total_tasks"] == 30
        edit = tools["propose_task_change"].invoke({
            "action": "update", "title": item.title, "task_id": day["items"][0]["task_id"],
            "start_at": "2030-11-01T19:20:00+08:00", "end_at": "2030-11-01T19:30:00+08:00",
        })
        assert edit["status"] == "pending" and edit["target_task_id"] == item.task_id
        store.confirm_proposal(edit["proposal_id"], user)
        after = tools["get_schedule"].invoke({"date": "2030-11-01"})
        assert after["items"][0]["start"] == "19:20"
        remove = tools["propose_task_change"].invoke({
            "action": "delete", "title": item.title, "task_id": overview["tasks"][0]["task_id"],
        })
        assert remove["status"] == "pending" and remove["target_task_id"] == item.task_id
        assert len(store.list_tasks(user)) == 30
        store.confirm_proposal(remove["proposal_id"], user)
        assert tools["get_planning"].invoke({"keyword": "临时自习"})["tasks"] == []
        assert len(store.list_tasks(user)) == 29
    finally:
        CURRENT_USER_ID.reset(token)


def test_route_anaphora_and_teaching_building_names():
    question = "查下沙校区三教的正式名称。从图书馆到该教学楼步行怎么走？请给路线图。"
    assert AgentService._extract_route_request(question) == ("图书馆", "三教")
    store = CampusDataStore()
    for name in ("三教", "第3教学楼", "第三教学楼"):
        assert "信礼楼" in store.plan_route("图书馆", name).destination.aliases
        assert store.route_context("图书馆", name)[1].place_id == "teaching-3"
        assert [place.place_id for place in store.find_places(name)] == ["teaching-3"]
    assert AgentService._extract_route_request("三教和四教。从图书馆到该楼怎么走") is None
    for name in ("十三教", "三教北门", "三教315", "第3教学楼附近"):
        with pytest.raises(KeyError):
            store.route_context("图书馆", name)


def test_place_name_merges_only_confirmed_aliases_across_maps():
    reference = CampusDataStore().find_places("三教")[0].model_dump(mode="json")
    local = {"name": "第3教研楼（信礼楼）", "aliases": ["3教"]}
    trace = ToolTrace(tool_call_id="test", status="success", tool_name="find_campus_places",
                      arguments={"query": "三教"}, result={"items": [local, reference]})
    assert "第三教学科研楼" in status_answer(trace)
    assert "入口尚未确认" in status_answer(trace)
    trace.result["items"][0] = {"name": "另一栋楼", "aliases": ["3教"]}
    assert "未能唯一定位" in status_answer(trace)


async def test_plan_cannot_resurrect_a_deleted_conflict(monkeypatch):
    stale = "注意，已删除的临时自习仍与本计划时间重叠。"
    service, _ = setup(monkeypatch, [
        tool_turn("get_schedule", {"date": "2030-11-01"}, "day"),
        tool_turn("propose_plan", weekly_plan(3), "plan"),
        [chunk(stale, finish="stop")],
    ])
    reply, events = await run(service, message="查当天日程并创建计划预览。")
    assert reply.pending_actions and not reply.pending_actions[0].conflicts
    assert stale not in reply.message
    assert not any(stale in str(data) for _, data in events)


async def test_current_conflict_cannot_be_hidden_by_model(monkeypatch):
    service, _ = setup(monkeypatch, [
        tool_turn("propose_plan", weekly_plan(3)), [chunk("没有任何冲突。", finish="stop")],
    ])
    service.store.create_task(
        "student-001", title="仍在日程中的自习",
        start_at=datetime.fromisoformat("2030-11-01T14:00:00+08:00"),
        end_at=datetime.fromisoformat("2030-11-01T14:25:00+08:00"),
    )
    reply, _ = await run(service, message="创建计划并检查冲突。")
    assert reply.pending_actions[0].conflicts
    assert "仍在日程中的自习" in reply.message and "没有任何冲突" not in reply.message


@pytest.mark.parametrize(("resource", "code", "issue", "hint"), [
    ("grades", 711000005, "not_open", "教务处"),
    ("exams", 711000005, "not_open", "教务处"),
    ("library_bookings", 40920, "service_authorization", "服务授权"),
])
async def test_hdu_business_errors_keep_the_reason(
    tmp_path, monkeypatch, resource, code, issue, hint
):
    def handler(request):
        return httpx.Response(200, json={"code": code, "msg": "private detail", "data": None})

    name = "get_hduhelp_campus_life" if resource == "library_bookings" else "get_hduhelp_academics"
    agent, user, http = scene(tmp_path, monkeypatch, handler, [
        tool_turn(name, {"resource": resource}), [chunk("查询完成", finish="stop")],
    ])
    try:
        reply, _ = await invoke(agent, user)
        trace = reply.tool_traces[0]
        result = trace.result[resource]
        assert result["data"] is None and result["data_status"]["issue"] == issue
        assert hint in trace.display.summary and "private detail" not in repr(trace)
        assert agent.account_store.get_hduhelp_issue_codes(user)[resource] == issue
        assert agent.account_store.get_hduhelp_status(user)["connection_state"] == "connected"
    finally:
        await http.aclose()
