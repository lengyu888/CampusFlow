"""Conservative weekly intent routing and real pending-plan integration, offline."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from test_agent_runtime import Client, chunk, run, setup, tool_turn
from test_memory_tools import scene as memory_scene
from test_proposal_context_budget import weekly_plan
from test_staged_planning import proposal_turn, seed

import campusflow_agent.planning_workflow as workflow
from campusflow_agent.accounts import AccountStore
from campusflow_agent.agent import AgentService
from campusflow_agent.config import Settings
from campusflow_agent.memory_types import MemoryOperation
from campusflow_agent.store import CampusStore

RECOMMENDED_PROMPT = "结合我的近期课程，帮我制定一周复习计划，分解为里程碑和待办，先生成提案。"


@pytest.mark.parametrize(
    "message",
    [
        RECOMMENDED_PROMPT,
        "请制定一周学习计划",
        "请制定未来七天的复习计划",
        "请制定未来7天学习计划",
        "请制定未来一周复习计划",
        "请为接下来一周制定学习计划",
    ],
)
def test_weekly_creation_synonyms_route_to_today_through_six_days_later(message):
    window = workflow.planning_window(message, datetime(2030, 11, 1, 4, tzinfo=UTC))
    assert window is not None
    assert (str(window.start), str(window.end)) == ("2030-11-01", "2030-11-07")


@pytest.mark.parametrize(
    "instant, expected",
    [
        ("2030-11-30T15:59:59+00:00", ("2030-11-30", "2030-12-06")),
        ("2030-11-30T16:00:00+00:00", ("2030-12-01", "2030-12-07")),
        ("2030-12-31T15:59:59+00:00", ("2030-12-31", "2031-01-06")),
        ("2030-12-31T16:00:00+00:00", ("2031-01-01", "2031-01-07")),
        ("2032-02-28T16:00:00+00:00", ("2032-02-29", "2032-03-06")),
    ],
)
def test_rolling_week_observes_shanghai_midnight_month_year_and_leap_day(instant, expected):
    window = workflow.planning_window(RECOMMENDED_PROMPT, datetime.fromisoformat(instant))
    assert window is not None
    assert (str(window.start), str(window.end)) == expected


@pytest.mark.parametrize(
    "message, instant, expected",
    [
        ("请制定本周复习计划", "2030-11-10T15:59:59+00:00", ("2030-11-04", "2030-11-10")),
        ("请制定本周学习计划", "2030-11-10T16:00:00+00:00", ("2030-11-11", "2030-11-17")),
        ("请制定下周复习计划", "2030-11-10T16:00:00+00:00", ("2030-11-18", "2030-11-24")),
        ("请制定下周学习计划", "2030-12-29T16:00:00+00:00", ("2031-01-06", "2031-01-12")),
        ("请制定2030-12-29至2031-01-04的复习计划", "2030-11-01T00:00:00+00:00",
         ("2030-12-29", "2031-01-04")),
    ],
)
def test_calendar_weeks_and_explicit_revision_ranges_keep_their_meaning(message, instant, expected):
    window = workflow.planning_window(message, datetime.fromisoformat(instant))
    assert window is not None
    assert (str(window.start), str(window.end)) == expected


@pytest.mark.parametrize(
    "message",
    [
        "不要制定一周学习计划",
        "别安排一周学习计划",
        "不需要制定本周学习计划",
        "暂不制定本周学习计划",
        "不制定本周学习计划",
        "不是要制定本周学习计划",
        "勿安排本周学习计划",
        "修改一周复习计划",
        "调整下周学习计划",
        "如何制定一周复习计划？",
        "如果有空，请制定本周学习计划",
        "若有空，请制定本周学习计划",
        "假设要制定本周学习计划",
        "当我有空时，请制定本周学习计划",
        "例如：请制定本周学习计划",
        "他说“请制定一周复习计划”",
        "他说「请制定本周学习计划」",
        "他说‘请制定本周学习计划’",
        "请制定本周和下周学习计划",
        "请制定一周学习计划，或者未来七天学习计划",
        "请制定一周学习计划，然后再制定一周学习计划",
        "请制定未来七天学习计划，也安排本周学习计划",
        "请制定未来七天学习计划，或未来两周复习计划",
        "请一周后制定学习计划",
        "请从明天开始制定一周学习计划",
        "请为下个月制定一周学习计划",
        "请从周三起制定一周学习计划",
        "请制定一周学习计划，从12月10日开始",
        "请制定2026-12-10开始的一周学习计划",
        "请制定2030-11-01至2030-11-07的一周学习计划",
        "请制定2030-11-01至2030-11-07学习计划，或2030-12-01至2030-12-07学习计划",
        "请制定2030-11-01至2030-11-07学习计划，也安排未来七天复习计划",
        "请制定2030-11-07至2030-11-01复习计划",
        "请制定2030-02-30至2030-03-07复习计划",
        "请制定2030-11-01至2030-12-15复习计划",
        "请制定每周学习计划",
    ],
)
def test_uncertain_ranges_or_non_creation_intents_stay_on_the_normal_path(message):
    assert workflow.planning_window(message, datetime(2030, 11, 1, tzinfo=UTC)) is None


@pytest.mark.parametrize(
    "message",
    [
        "下面是同学的原始需求：\n> 请制定一周复习计划\n\n请解释这句话。",
        "不应制定一周复习计划。",
        "请制定2030-11-01至2030-11-07的复习计划，从明天开始。",
        "请制定未来一周的复习计划，在两周后开始。",
    ],
    ids=["blockquote", "negative-should", "conflicting-iso-start", "delayed-chinese-weeks"],
)
def test_reviewed_quoted_negative_and_conflicting_starts_do_not_create_a_plan(message):
    assert workflow.planning_window(message, datetime(2030, 11, 1, tzinfo=UTC)) is None


@pytest.fixture
def fixed_planning_date(monkeypatch):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2030, 11, 1, 8, tzinfo=workflow.ZONE).astimezone(tz)

    monkeypatch.setattr(workflow, "datetime", FixedDateTime)


@pytest.mark.parametrize("mode", ["enabled", "account-off", "server-off"])
@pytest.mark.parametrize("preference", [
    "我喜欢早上安排", "我习惯早上学习", "我偏好早上复习", "按已保存的偏好安排",
])
async def test_weekly_plan_keeps_current_preferences_in_staged_request(
    monkeypatch, fixed_planning_date, mode, preference,
):
    # November 1–3 belong to the same Shanghai calendar week.
    plan = weekly_plan(3)
    plan["target_date"] = "2030-11-03"
    service, client = setup(
        monkeypatch, [proposal_turn(plan), [chunk("普通路径", finish="stop")]],
        agent_memory_enabled=mode != "server-off",
    )
    seed(service, task_count=0, course_count=1)
    _, memory = memory_scene(service.store)
    memory.settings = service.settings
    service.long_term_memory = memory
    if mode == "account-off":
        memory.store.operate("student-001", MemoryOperation(
            operation_id=uuid4(), base_revision=1, action="settings", enabled=False))

    message = f"生成本周学习计划，{preference}"
    reply, _ = await run(service, message=message)
    assert [trace.tool_name for trace in reply.tool_traces[:2]] == ["get_schedule", "get_planning"]
    assert len(client.requests) == 1
    assert message in client.requests[0]["messages"][-1]["content"]
    assert [tool["function"]["name"] for tool in client.requests[0]["tools"]] == ["propose_plan"]
    assert len(reply.pending_actions) == 1 and reply.pending_actions[0].status == "pending"
    assert not service.store.list_tasks("student-001")


@pytest.mark.parametrize("command", [
    "查询我的学习偏好", "请保存我喜欢早上学习的习惯", "我喜欢早上学习，请保存",
])
async def test_explicit_preference_management_keeps_the_tool_loop(monkeypatch, command):
    service, client = setup(monkeypatch, [
        tool_turn("query_memories", {}),
        [chunk("已核对偏好。", finish="stop")],
    ])
    _, service.long_term_memory = memory_scene(service.store)
    message = f"{command}，再帮我安排本周学习计划"
    assert workflow.planning_window(message) is not None
    reply, _ = await run(service, message=message)
    assert [trace.tool_name for trace in reply.tool_traces] == ["query_memories"]
    assert "manage_memory" in {tool["function"]["name"] for tool in client.requests[0]["tools"]}


@pytest.mark.parametrize("stale", [False, True], ids=["current-timetable", "stale-timetable"])
async def test_recommended_prompt_uses_real_timetable_and_only_prepares_verified_plan(
    monkeypatch, tmp_path, stale, fixed_planning_date,
):
    path = str(tmp_path / "planning-route.sqlite3")
    accounts, store = AccountStore(path), CampusStore(path)
    user = accounts.register(
        email="planning-route@example.invalid", password="synthetic-only",
        display_name="测试学生", api_key_encrypted="", api_key_hint="",
    ).user_id
    accounts.update_onboarding(
        user_id=user, school="测试大学", campus="测试校区", semester="测试学期",
        timetable=[{
            "date": "2030-11-01", "title": "已保存课程", "start_time": "08:00",
            "end_time": "09:00", "location": "教学楼", "teacher": "",
        }],
        campus_map={"places": []},
    )
    if stale:
        with accounts._connection:
            accounts._connection.execute(
                "UPDATE users SET timetable_source='subscription',timetable_updated_at=? "
                "WHERE user_id=?",
                ((datetime.now(UTC) - timedelta(days=2)).isoformat(), user),
            )
    service = AgentService(Settings(_env_file=None, app_env="test"), store, account_store=accounts)
    client = Client([proposal_turn(), [chunk("普通运行路径", finish="stop")]])
    monkeypatch.setattr(service, "_build_runtime_client", lambda **kwargs: client)
    events = []

    async def capture(kind, data):
        events.append((kind, data))

    reply = await service.run(
        user_id=user, session_id="route", api_key="synthetic-only",
        model_name="deepseek-flash", message=RECOMMENDED_PROMPT,
        emit=capture, check_cancelled=lambda: None,
    )
    names = [trace.tool_name for trace in reply.tool_traces]
    assert names[:2] == ["get_schedule", "get_planning"]
    assert reply.tool_traces[0].arguments == {
        "start_date": "2030-11-01", "end_date": "2030-11-07",
    }
    assert "get_weather" not in names
    assert store.list_tasks(user) == [] and store.planning_overview(user).plans == []
    if stale:
        assert reply.tool_traces[0].result["evidence"][0]["status"] == "stale"
        assert not reply.pending_actions and not store._proposals and not client.requests
        assert "尚未生成提案" in reply.message and "同步" in reply.message
    else:
        assert names[-1] == "propose_plan" and len(client.requests) == 1
        assert len(reply.pending_actions) == 1
        proposal = reply.pending_actions[0]
        assert proposal.status == "pending"
        assert store.get_proposal(proposal.proposal_id, user) == proposal
        assert sum(len(row["tasks"]) for row in proposal.payload["milestones"]) == 11
        assert "尚未写入" in reply.message
        assert [tool["function"]["name"] for tool in client.requests[0]["tools"]] == [
            "propose_plan",
        ]
    assert any(kind == "phase" for kind, _ in events)


@pytest.mark.parametrize("message", [
    "请结合我的课表，把本周学习目标拆成包含里程碑、时间块和提醒的完整计划，并先生成待确认提案。",
    "请结合我的课表，为本周制定一份学习计划，包含里程碑、时间块和提醒，只安排从现在开始的空档，先生成待确认提案。",
])
async def test_desktop_weekly_starters_use_one_schema_and_reject_elapsed_tasks(
    monkeypatch, fixed_planning_date, message,
):
    assert workflow.planning_window("请不要" + message) is None
    for hour in ("14", "07"):
        candidate = weekly_plan(3)
        candidate["target_date"] = "2030-11-03"
        first = candidate["milestones"][0]["tasks"][0]
        for key in ("start_at", "end_at"):
            first[key] = first[key].replace("T14:", f"T{hour}:")
        service, client = setup(monkeypatch, [proposal_turn(candidate)])
        seed(service, task_count=22, course_count=10)
        reply, _ = await run(service, message=message)
        assert len(client.requests) == 1
        names = [tool["function"]["name"] for tool in client.requests[0]["tools"]]
        assert names == ["propose_plan"]
        assert client.requests[0]["extra_body"]["thinking"]["type"] == "disabled"
        assert len(reply.pending_actions) == int(hour == "14")
        assert len(service.store.list_tasks("student-001")) == 22
