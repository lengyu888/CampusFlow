import asyncio
import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from campusflow_agent.accounts import AccountStore
from campusflow_agent.agent import AgentService
from campusflow_agent.config import Settings
from campusflow_agent.planning_time import checked_advice, remaining_day
from campusflow_agent.skills import SkillStore
from campusflow_agent.store import CampusStore
from campusflow_agent.tools import build_tools


def test_remaining_day_distinguishes_course_facts_and_future_advice():
    now = datetime.fromisoformat("2026-12-17T17:37:00+08:00")
    assert remaining_day("根据课表和待办建议今天剩余时间如何学习")
    assert remaining_day("请根据我的课表和待办安排今晚的学习")
    for msg in ("今天有哪些课程？", "请回顾今天学习计划", "安排明天的复习", "补录今天的安排"):
        assert not remaining_day(msg)
    facts = "今天课表\n08:05–09:40 第一节\n剩余时间建议\n"
    for valid in ("17:37–18:20 复习", "明天 09:00–09:30 预习", "2026-12-18 08:00–09:00 复习"):
        assert checked_advice(facts + valid, now) == facts + valid
    for invalid in ("09:40–10:00 复习", "16:50 至 18:30 学习", "下午 3:00-4:00 自习"):
        assert "重试" in checked_advice(facts + invalid, now)
    assert "23:59" in AgentService._build_system_prompt(datetime(2026, 12, 17, 15, 59, tzinfo=UTC))


@pytest.mark.parametrize("answer", [
    "今天剩余时间建议：上午9点40分到10点复习",
    "建议上午九点四十分至十点复习",
    "下午三点半到四点整理错题",
    "课表回顾：08:00–09:00 已结束；建议今天 09:40–10:00 复习",
    "课表回顾：08:00–09:00 已结束，建议今天 09:40–10:00 复习",
    "课表回顾：08:00–09:00 已结束 | 建议今天 09:40–10:00 复习",
    "## 今天的课表\n08:00–09:00 数学\n## 后续安排\n09:40–10:00 复习",
    "课表回顾\n08:00–09:00 数学\n**后续安排：**\n| 09:40–10:00 | 复习 |",
    "明天 08:00–09:00 看书；今天 09:40–10:00 复习",
])
def test_past_advice_is_checked_independently(answer):
    now = datetime.fromisoformat("2026-12-18T15:35:00+08:00")
    assert "重试" in checked_advice(answer, now)


@pytest.mark.parametrize("answer", [
    "课表回顾：08:00–09:00 已结束；建议今天 15:35–16:00 复习",
    "## 今天的课表\n上午九点四十分到十点 数学\n## 后续安排\n下午四点到五点复习",
    "今天已完成 08:00–09:00 复习，今晚 7点半到9点看书",
    "明天上午9点40分到10点复习",
    "## 明天的复习计划\n09:40–10:00 复习",
    "今天剩余安排：下午3点35分到4点复习",
])
def test_history_and_valid_intervals_are_preserved(answer):
    now = datetime.fromisoformat("2026-12-18T15:35:00+08:00")
    assert checked_advice(answer, now) == answer


@pytest.mark.parametrize("answer,blocked", [
    ("今天 18:00–19:00 英语，明天上午，09:00–10:00 高数", False),
    ("## 今天的课表\n08:00–09:00 数学\n## 今天的计划\n09:40–10:00 复习", True),
    ("建议 **09:00**–**10:00** 复习", True),
    ("建议 **18:00**–**19:00** 复习", False),
    ("## 今天的课表\n**08:05**–**09:40** 数学\n## 今天的计划\n18:00–19:00 英语", False),
    ("明天上午，09:00–10:00 高数，今天，09:00–10:00 英语", True),
    ("明天 09:00–10:00 阅读。建议 **09:00**–**10:00** 复习", True),
    ("## 明天\n09:00–10:00 高数\n## 今天的计划\n09:00–10:00 英语", True),
    ("## 明天的复习计划\n### 上午\n09:00–10:00 高数", False),
    ("## 今天的课表\n### 上午\n08:00–09:00 数学\n## 今天的计划\n18:00–19:00 英语", False),
    ("## 今天的课表\n### 上午\n08:00–09:00 数学\n### 复习建议\n09:40–10:00 复习", True),
    ("## 明天\n### 上午\n09:00–10:00 高数\n## 复习建议\n09:00–10:00 英语", True),
    ("## 明天\n### 今天的计划\n18:00–19:00 英语\n### 上午\n09:00–10:00 高数", False),
    ("## 明天\n09:00–10:00 高数\n**接下来的安排**\n09:00–10:00 复习", True),
    ("## 明天\n09:00–10:00 高数\n**剩余时间建议**\n09:00–10:00 复习", True),
    ("## 明天剩余时间\n09:00–10:00 高数", False),
    ("## 今天的课表\n08:00–09:00 数学\n**今天的安排**\n09:40–10:00 复习", True),
    ("## 今天的课表\n08:00–09:00 数学\n**今天的复习安排**\n09:40–10:00 复习", True),
    ("## 今天的计划\n09:00–10:00 复习（跳过已完成的题）", True),
    ("09:00–10:00 复习（排除所有已完成的题）", True),
    ("今天 09:00–10:00 已完成复习，建议 18:00–19:00 练习（避开已完成的题）", False),
])
def test_advice_date_and_section_scope(answer, blocked):
    now = datetime.fromisoformat("2026-12-18T17:37:00+08:00")
    result = checked_advice(answer, now)
    if blocked:
        assert "重试" in result
    else:
        assert result == answer


@pytest.mark.parametrize("prompt,expected", [
    ("请查看今天的课表和复习计划", False),
    ("请先查看今天的课表并列出已完成的复习任务", False),
    ("请查看今天的课表并根据空档安排今晚复习", True),
    ("请查看今天的空档并为今晚创建一个复习待办", True),
    ("查看今天课表后安排今晚复习", True),
    ("补录今天的待办，复习高数", False),
    ("补录今天的待办，内容是复习高数，帮我规划今晚自习", True),
    ("请补录今天上午的待办，内容是复习高数，接下来帮我规划自习", True),
    ("先回顾今天的计划并安排今晚复习", True),
])
def test_today_request_scope(prompt, expected):
    assert remaining_day(prompt) is expected


def test_remaining_day_rejects_past_task_and_plan_before_preview():
    now = datetime.fromisoformat("2026-12-17T17:37:00+08:00")
    tools = {tool.name: tool for tool in build_tools(CampusStore(), planning_floor=now)}
    task = {"title": "复习", "start_at": "2026-12-17T09:36:00Z", "end_at": "2026-12-17T10:00:00Z"}
    with pytest.raises(ValueError, match="不得早于"):
        tools["propose_task_change"].invoke({"action": "create", **task})
    with pytest.raises(ValueError, match="不得早于"):
        tools["propose_plan"].invoke({
            "title": "今晚", "summary": "复习",
            "milestones": [{"title": "阅读", "tasks": [task]}],
        })


def test_system_prompt_injects_shanghai_date_and_relative_time_rules() -> None:
    prompt = AgentService._build_system_prompt(datetime(2026, 10, 3, 18, 0, tzinfo=UTC))

    assert "当前日期：2026-10-04（星期日）" in prompt
    assert "2026-10-04T02:00+08:00" in prompt
    assert "近期课程\u201d默认范围：2026-10-04 至 2026-10-10" in prompt
    assert "不得再次询问当前日期" in prompt
    assert "用户只要求查询、推荐或建议时" in prompt
    assert "最终答复必须自包含" in prompt


def test_extract_tool_activity_surfaces_plan_proposal() -> None:
    proposal = {
        "proposal_id": "proposal-plan-001",
        "action": "create",
        "kind": "plan",
        "title": "全流程回归学习计划",
        "payload": {
            "milestones": [
                {
                    "title": "完成当日复习",
                    "tasks": [{"title": "复习计算机网络"}],
                }
            ]
        },
        "conflicts": [],
        "status": "pending",
    }
    messages = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "id": "call-plan-001",
                    "name": "propose_plan",
                    "args": {"title": proposal["title"]},
                }
            ],
        ),
        ToolMessage(
            content=json.dumps(proposal, ensure_ascii=False),
            tool_call_id="call-plan-001",
            name="propose_plan",
        ),
    ]

    traces, pending = AgentService._extract_tool_activity(messages)

    assert traces[0].tool_name == "propose_plan"
    assert pending[0].kind == "plan"
    assert pending[0].title == "全流程回归学习计划"


def test_extract_route_request_from_natural_language() -> None:
    assert AgentService._extract_route_request(
        "我想从六教到菜鸟驿站拿快递，请给我生成地图路线图。"
    ) == ("六教", "菜鸟驿站")
    assert AgentService._extract_route_request("今天有哪些课？") is None


def test_authorized_context_exposes_read_tools_without_installing_skills() -> None:
    accounts = AccountStore(":memory:")
    user = accounts.register(
        email="student@example.com",
        password="password123",
        display_name="测试学生",
        api_key_encrypted="encrypted",
        api_key_hint="•••• test",
    )
    accounts.update_onboarding(
        user_id=user.user_id,
        school="杭州电子科技大学",
        campus="下沙校区",
        semester="2026-2027 第一学期",
        timetable=[{"date": "2026-10-08", "title": "操作系统"}],
        campus_map={"places": [{"name": "六教"}]},
    )
    accounts.save_hduhelp_connection(
        user_id=user.user_id,
        access_token_encrypted="encrypted-pat",
        refresh_token_encrypted=None,
        token_type="Bearer",
        scopes=[],
        expires_at=datetime.max.replace(tzinfo=UTC),
        auth_mode="pat",
        token_hint="•••• test",
    )
    accounts.save_hduhelp_resources(
        user_id=user.user_id,
        resources={
            "identity": "encrypted-identity",
            "grades": "encrypted-grades",
            "card_balance": "encrypted-card",
        },
        errors={},
    )
    service = AgentService(
        Settings(app_env="test"),
        CampusStore(),
        SkillStore(),
        accounts,
    )

    allowed = service.allowed_tools_for_user(user.user_id)

    assert allowed is not None
    assert {
        "get_schedule",
        "find_campus_places",
        "plan_campus_route",
        "get_hduhelp_profile",
        "get_hduhelp_academics",
        "get_hduhelp_campus_life",
        "get_unused_classrooms",
        "get_classroom_usage",
        "get_electricity_balance",
    } <= allowed
    assert "propose_plan" not in allowed


@pytest.mark.asyncio
async def test_route_intent_without_map_keys_reports_setup_without_remote_model() -> None:
    store = CampusStore()
    skills = SkillStore()
    skills.install("student-001", "campus-navigator", ["places.read"])
    service = AgentService(
        Settings(_env_file=None, app_env="test",
                 baidu_map_browser_ak=None, baidu_map_server_ak=None), store, skills)
    service.account_store = SimpleNamespace(
        get_user=lambda _: SimpleNamespace(school="杭电", campus="下沙"),
        get_context=lambda _: ([], {}),
        list_hduhelp_resources=lambda _: [],
        get_hduhelp_status=lambda _: {"configured": False},
    )

    reply = await service.chat(
        user_id="student-001",
        session_id="route-session",
        api_key="",
        model_name="deepseek-flash",
        message="我想从六教到菜鸟驿站拿快递，请给我生成地图路线图。",
    )

    assert "地图服务尚未配置" in reply.message
    assert reply.tool_traces[0].tool_name == "plan_campus_route"
    assert reply.tool_traces[0].result["available"] is False
    assert reply.tool_traces[0].result["code"] == "MAP_NOT_CONFIGURED"
    assert "path" not in reply.tool_traces[0].result
    assert [item.role for item in store.get_history("student-001", "route-session")] == [
        "user",
        "assistant",
    ]


@pytest.mark.parametrize("empty", [False, True])
async def test_legacy_chat_uses_frozen_history_and_leaves_commit_to_api(monkeypatch, empty):
    from campusflow_agent.schemas import HistoryMessage

    store = CampusStore()
    service = AgentService(Settings(_env_file=None, app_env="test"), store)
    frozen = (
        []
        if empty
        else [
            HistoryMessage(role="user", content="已核对问题", created_at=datetime.now(UTC)),
            HistoryMessage(role="assistant", content="已核对回答", created_at=datetime.now(UTC)),
        ]
    )
    captured = []

    async def invoke(value):
        captured.extend(value["messages"])
        return {"messages": [*value["messages"], AIMessage(content="新回答")]}

    def forbidden(*args):
        raise AssertionError("Unfrozen read or independent history write")

    monkeypatch.setattr(store, "get_history", forbidden)
    monkeypatch.setattr(store, "append_history", forbidden)
    monkeypatch.setattr(service, "_build_graph", lambda **kwargs: SimpleNamespace(ainvoke=invoke))
    reply = await service.chat(
        user_id="u",
        session_id="s",
        api_key="offline-key",
        model_name="deepseek-flash",
        message="继续",
        frozen_history=frozen,
        persist_history=False,
    )
    assert reply.message == "新回答"
    assert [m.content for m in captured] == [m.content for m in frozen] + ["继续"]


async def test_legacy_direct_route_obeys_caller_owned_history_commit(monkeypatch):
    from campusflow_agent.agent import AgentReply

    store = CampusStore()
    service = AgentService(Settings(_env_file=None, app_env="test"), store)
    monkeypatch.setattr(
        service, "_direct_route_reply", lambda **kwargs: AgentReply(message="路线估算")
    )

    def forbidden(*args):
        raise AssertionError("Direct route must not independently append history")

    monkeypatch.setattr(store, "append_history", forbidden)
    reply = await service.chat(
        user_id="u",
        session_id="s",
        api_key="offline-key",
        model_name="deepseek-flash",
        message="路线",
        frozen_history=[],
        persist_history=False,
    )
    assert reply.message == "路线估算"


@pytest.mark.asyncio
async def test_user_message_is_persisted_before_model_reply() -> None:
    store = CampusStore()
    service = AgentService(Settings(app_env="test"), store)
    history_when_model_ran: list[list[str]] = []

    class FakeGraph:
        async def ainvoke(self, payload: dict) -> dict:
            history_when_model_ran.append(
                [item.role for item in store.get_history("student-001", "pending-session")]
            )
            return {"messages": [AIMessage(content="已收到，正在安排。")]}

    service._build_graph = lambda **kwargs: FakeGraph()  # type: ignore[method-assign]

    reply = await service.chat(
        user_id="student-001",
        session_id="pending-session",
        api_key="test-key",
        model_name="deepseek-v4-pro",
        message="帮我安排今天的复习",
    )

    # 模型开始工作时，用户提问已经可在历史目录中查询到。
    assert history_when_model_ran == [["user"]]
    assert store.list_sessions("student-001")[0].status == "active"
    assert reply.message == "已收到，正在安排。"
    assert [item.role for item in store.get_history("student-001", "pending-session")] == [
        "user",
        "assistant",
    ]


@pytest.mark.parametrize("persist_history", [False, True])
@pytest.mark.parametrize("failure_type", [RuntimeError, asyncio.CancelledError])
async def test_legacy_failed_chat_only_closes_history_when_it_owns_commit(
    monkeypatch, persist_history, failure_type
):
    store = CampusStore()
    service = AgentService(Settings(_env_file=None, app_env="test"), store)

    async def invoke(value):
        raise failure_type("offline failure")

    monkeypatch.setattr(service, "_build_graph", lambda **kwargs: SimpleNamespace(ainvoke=invoke))

    with pytest.raises(failure_type):
        await service.chat(
            user_id="u",
            session_id="s",
            api_key="offline-key",
            model_name="deepseek-flash",
            message="继续安排",
            frozen_history=[] if not persist_history else None,
            persist_history=persist_history,
        )

    history = store.get_history("u", "s")
    if persist_history:
        assert [item.role for item in history] == ["user", "assistant"]
        assert store.list_sessions("u")[0].status == "active"
    else:
        assert history == []
        assert store.list_sessions("u") == []


@pytest.mark.parametrize("answer", [
    "今天 09:00 开始复习高数，持续一小时。",
    "建议今天上午九点开始复习一小时。",
    "建议在 2026-12-21 19:00–20:00 复习高数。",
    "## 今天的课表\n08:00–09:00 数学\n\n**备考方案**\n09:00–10:00 背单词",
    "明天 09:00–10:00 英语；今天 10:00–11:00 自习。",
])
def test_past_advice_with_single_starts_and_explicit_days(answer):
    now = datetime.fromisoformat("2026-12-22T14:12:00+08:00")
    assert "重试" in checked_advice(answer, now)


def test_day_context_continues_across_a_list_and_review_task_is_forward_looking():
    now = datetime.fromisoformat("2026-12-22T14:12:00+08:00")
    answer = "今天 19:00–20:00 复习高数。明天 09:00–10:00 英语；10:00–11:00 物理。"
    assert checked_advice(answer, now) == answer
    assert remaining_day("请帮我创建今天的复盘待办")
    assert remaining_day("请制定本周学习计划，结合课表，避开已经结束的时段，先生成待确认提案。")
    assert not remaining_day("请复盘今天的学习")
