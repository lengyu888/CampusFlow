"""The recall boundary must preserve approval, time and request relevance."""

import json
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from test_memory_tools import current_turn, scene

from campusflow_agent.memory_types import MemoryOperation
from campusflow_agent.tools import build_tools


def save(memory, key, value):
    return memory.store.operate("student-001", MemoryOperation(
        operation_id=uuid4(), base_revision=memory.store.snapshot("student-001").revision,
        action="save", key=key, value=value)).items


def test_request_relevance_keeps_health_out_of_schedule_query():
    _, memory = scene()
    save(memory, "session_minutes", "25")
    save(memory, "health", "我对花粉过敏")
    with current_turn("明天有哪些课程"):
        prompt = memory.prompt_context("student-001")
    assert "花粉" not in prompt
    assert '"session_minutes"' not in prompt


def test_v2_recall_uses_typed_values_and_does_not_refresh_evidence():
    _, memory = scene()
    save(memory, "session_minutes", "25")
    before = memory.store.snapshot("student-001")
    with current_turn("帮我安排复习"):
        prompt = memory.prompt_context("student-001")
    assert '"schema_version":2' in prompt
    assert '"value":25' in prompt
    assert memory.store.snapshot("student-001") == before


def test_review_candidates_are_separate_and_expired_are_not_recalled():
    _, memory = scene()
    save(memory, "preferred_period", "morning")
    save(memory, "daily_minutes", "120")
    past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    memory.store.connection.execute("UPDATE memory_items SET review_at=?", (past,))
    memory.store.connection.execute(
        "UPDATE memory_items SET expires_at=? WHERE key='daily_minutes'", (past,))
    memory.store.connection.commit()
    with current_turn("帮我安排复习"):
        prompt = memory.prompt_context("student-001")
    assert '"review_candidates":[{"key":"preferred_period"' in prompt
    assert '"daily_minutes"' not in prompt
    assert "不能作为确定约束" in prompt


def test_management_query_preserves_lifecycle_and_usage_warning():
    campus, memory = scene()
    save(memory, "response_style", "concise")
    past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    memory.store.connection.execute("UPDATE memory_items SET expires_at=?", (past,))
    memory.store.connection.commit()
    tools = {tool.name: tool for tool in build_tools(campus, memory_service=memory)}
    with current_turn("查看我的长期记忆"):
        result = tools["query_memories"].invoke({})
    assert result["items"][0]["approval_status"] == "accepted"
    assert result["items"][0]["lifecycle_status"] == "expired"
    assert "不能作为当前" in result["usage_notice"]
    json.dumps(result, ensure_ascii=False)


def test_agent_cannot_review_without_explicit_current_confirmation():
    _, memory = scene()
    item = save(memory, "response_style", "concise")[0]
    result = memory.agent_manage("student-001", session_id="session", message="你好",
        turn_id="not-confirmed", action="review", memory_id=item.memory_id,
        base_revision=memory.store.snapshot("student-001").revision)
    assert result["status"] == "rejected"


def test_agent_reviews_exact_record_with_explicit_confirmation():
    _, memory = scene()
    item = save(memory, "response_style", "concise")[0]
    result = memory.agent_manage("student-001", session_id="session",
        message="确认我的简洁回答偏好仍然有效", turn_id="confirmed", action="review",
        memory_id=item.memory_id, base_revision=memory.store.snapshot("student-001").revision)
    assert result["status"] == "applied"


def test_review_rejects_negated_confirmation_and_ambiguous_target():
    _, memory = scene()
    item = save(memory, "response_style", "concise")[0]
    save(memory, "preferred_period", "morning")
    for index, text in enumerate(["确认这些记忆仍然有效", "确认我的简洁回答偏好不再有效"]):
        result = memory.agent_manage("student-001", session_id="session", message=text,
            turn_id=f"ambiguous-{index}", action="review", memory_id=item.memory_id,
            base_revision=memory.store.snapshot("student-001").revision)
        assert result["status"] == "rejected"


def test_review_can_match_chinese_value_with_multiple_memories():
    _, memory = scene()
    item = save(memory, "response_style", "concise")[0]
    save(memory, "preferred_period", "morning")
    result = memory.agent_manage("student-001", session_id="session",
        message="确认我的简洁回答偏好仍然有效", turn_id="multiple-confirmed", action="review",
        memory_id=item.memory_id, base_revision=memory.store.snapshot("student-001").revision)
    assert result["status"] == "applied"


def test_foreground_uses_grounded_expiry_even_when_model_omits_parameter():
    _, memory = scene()
    result = memory.agent_manage("student-001", session_id="session",
        message="记住我偏好早上学习，有效至2099-01-01", turn_id="expiry-create", action="create",
        key="preferred_period", value="morning",
        base_revision=memory.store.snapshot("student-001").revision)
    assert result["status"] == "applied"
    assert memory.store.snapshot("student-001").items[0].expires_at == "2099-01-02T00:00:00+08:00"


def test_review_cannot_use_unrelated_date_as_expiry():
    _, memory = scene()
    item = save(memory, "response_style", "concise")[0]
    result = memory.agent_manage("student-001", session_id="session",
        message="确认简洁回答偏好仍然有效，我的考试日期是2099-01-01", turn_id="unrelated-expiry",
        action="review", memory_id=item.memory_id, explicit_valid_until=date(2099, 1, 1),
        base_revision=memory.store.snapshot("student-001").revision)
    assert result["status"] == "rejected"
    assert memory.store.snapshot("student-001").items[0].expires_at is None


def test_business_confirmation_cannot_review_only_health_memory():
    _, memory = scene()
    item = save(memory, "health", "我对花粉过敏")[0]
    before = memory.store.snapshot("student-001")
    for index, text in enumerate(["确认提交计划", "确认删除这条记忆", "确认清空记忆",
                                  "确认我的简洁回答偏好仍然有效"]):
        result = memory.agent_manage("student-001", session_id="session", message=text,
            turn_id=f"business-confirm-{index}", action="review", memory_id=item.memory_id,
            base_revision=before.revision)
        assert result["status"] == "rejected"
    assert memory.store.snapshot("student-001") == before


def test_negative_expiry_removal_cannot_authorize_clear():
    _, memory = scene()
    result = memory.agent_manage("student-001", session_id="session",
        message="记住我偏好早上学习，有效至2099-01-01", turn_id="limited-preference",
        action="create", key="preferred_period", value="morning",
        base_revision=memory.store.snapshot("student-001").revision)
    assert result["status"] == "applied"
    before = memory.store.snapshot("student-001")
    for index, text in enumerate(["不取消有效期", "别取消期限", "保留有效期"]):
        result = memory.agent_manage("student-001", session_id="session",
            message=f"确认我的学习时段偏好仍然有效，但{text}",
            turn_id=f"negative-clear-{index}", action="review",
            memory_id=before.items[0].memory_id, clear_expiry=True,
            base_revision=before.revision)
        assert result["status"] == "rejected"
    assert memory.store.snapshot("student-001") == before


def test_health_recall_requires_personal_arrangement_not_general_health_topic():
    _, memory = scene()
    save(memory, "health", "我有长期失眠")
    for question in ["帮我查询学校健康讲座的地点", "解释过敏是什么", "给我推荐校园健康讲座"]:
        assert "长期失眠" not in memory.prompt_context("student-001", question)
    assert "长期失眠" in memory.prompt_context("student-001", "请结合我的健康情况安排运动计划")


async def test_staged_planning_uses_same_lifecycle_projection(monkeypatch):
    from test_agent_runtime import run, setup
    from test_staged_planning import PROMPT, proposal_turn, seed

    agent, provider = setup(monkeypatch, [proposal_turn()])
    seed(agent)
    _, memory = scene(agent.store)
    save(memory, "preferred_period", "morning")
    memory.store.connection.execute(
        "UPDATE memory_items SET expires_at='2020-01-01T00:00:00+00:00'")
    memory.store.connection.commit()
    save(memory, "response_style", "concise")
    agent.long_term_memory = memory
    reply, _ = await run(agent, message=PROMPT)
    assert reply.pending_actions
    system = provider.requests[0]["messages"][0]["content"]
    assert '"schema_version":2' in system
    assert '"response_style"' in system
    assert '"preferred_period"' not in system


@pytest.mark.parametrize("text", [
    "我还没确认这条记忆", "我不能确认这条记忆仍然有效", "我无法确认这条记忆仍然有效",
    "我不确定这条记忆是否有效", "这条记忆尚待确认", "我可能确认这条记忆仍然有效",
])
def test_review_requires_affirmative_confirmation(text):
    _, memory = scene()
    item = save(memory, "health", "我对花粉过敏")[0]
    before = memory.store.snapshot("student-001")
    result = memory.agent_manage("student-001", session_id="session", message=text,
        turn_id="not-affirmed", action="review", memory_id=item.memory_id,
        base_revision=before.revision)
    assert result["status"] == "rejected"
    assert memory.store.snapshot("student-001") == before


@pytest.mark.parametrize("key,value,text", [
    ("response_style", "concise", "确认我的详细回答偏好仍然有效"),
    ("session_minutes", "25", "确认我每次专注50分钟的偏好仍然有效"),
    ("health", "我对花粉过敏", "确认我对牛奶过敏的健康记忆仍然有效"),
])
def test_review_does_not_confirm_a_different_value(key, value, text):
    _, memory = scene()
    item = save(memory, key, value)[0]
    before = memory.store.snapshot("student-001")
    result = memory.agent_manage("student-001", session_id="session", message=text,
        turn_id="different-value", action="review", memory_id=item.memory_id,
        base_revision=before.revision)
    assert result["status"] == "rejected"
    assert memory.store.snapshot("student-001") == before


def test_review_denied_expiry_and_exact_health_confirmation():
    _, memory = scene()
    item = save(memory, "health", "我对花粉过敏")[0]
    before = memory.store.snapshot("student-001")
    denied = memory.agent_manage("student-001", session_id="session",
        message="确认我对花粉过敏的健康记忆仍然有效，但不能改为有效至2099-01-01",
        turn_id="denied-deadline", action="review", memory_id=item.memory_id,
        explicit_valid_until=date(2099, 1, 1), base_revision=before.revision)
    assert denied["status"] == "rejected"
    assert memory.store.snapshot("student-001") == before
    confirmed = memory.agent_manage("student-001", session_id="session",
        message="确认我对花粉过敏的健康记忆仍然有效", turn_id="exact-health",
        action="review", memory_id=item.memory_id, base_revision=before.revision)
    assert confirmed["status"] == "applied"


def test_review_single_direct_reference_and_explicit_renewal():
    _, memory = scene()
    item = save(memory, "response_style", "concise")[0]
    result = memory.agent_manage("student-001", session_id="session",
        message="确认这条记忆仍然有效，有效至2099-01-01", turn_id="explicit-renewal",
        action="review", memory_id=item.memory_id, explicit_valid_until=date(2099, 1, 1),
        base_revision=memory.store.snapshot("student-001").revision)
    assert result["status"] == "applied"
    assert memory.store.snapshot("student-001").items[0].expires_at == "2099-01-02T00:00:00+08:00"
