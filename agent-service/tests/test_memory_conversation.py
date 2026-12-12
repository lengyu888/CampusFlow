"""Cross-turn admission uses frozen, real-role quotes rather than model authority."""

import importlib
import json
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from campusflow_agent.schemas import HistoryMessage

NOW = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


def api():
    return importlib.import_module("campusflow_agent.memory_conversation")


def history(*texts):
    return [HistoryMessage(role="user" if i % 2 == 0 else "assistant", content=text,
                           created_at=NOW - timedelta(minutes=len(texts) - i))
            for i, text in enumerate(texts)]


def context(current="对，之后都这么安排", *texts, **kwargs):
    return api().build_conversation(
        "u1", "s1", "t1", 4, current,
        history(*(texts or ("我晚上经常有社团活动", "以后学习安排尽量放上午？"))),
        evidenced_at=NOW, **kwargs,
    )


def payload(ctx, *, key="preferred_period", value="morning", assertion=None,
            acceptance=None, context_refs=None, expiry=None):
    source = next(item for item in reversed(ctx.messages[:-1]) if item.role == "assistant")
    return {"schema_version": 3, "items": [{
        "key": key, "value": value,
        "assertion": assertion or {"message_ref": source.ref, "quote": source.text},
        "acceptance": acceptance or {"message_ref": "current", "quote": ctx.messages[-1].text},
        "context_refs": context_refs or [], "explicit_valid_until": expiry,
    }]}


def extracted(ctx, **kwargs):
    return api().contextual_candidates(ctx, api().MemoryExtractionResultV3.model_validate(
        payload(ctx, **kwargs)))


def test_snapshot_is_frozen_keeps_only_three_complete_pairs_and_current():
    texts = [f"问题{i}" if i % 2 == 0 else f"回答{i}" for i in range(10)]
    ctx = context("对，以后都这样安排", *texts)
    assert [item.text for item in ctx.messages] == texts[-6:] + ["对，以后都这样安排"]
    assert ctx.messages[-1].ref == "current"
    with pytest.raises(ValidationError):
        ctx.generation = 9
    with pytest.raises(ValidationError):
        ctx.messages[0].text = "伪造"


def test_snapshot_budget_never_truncates_a_pair_or_crosses_an_unsafe_gap():
    assert context("对，以后都这样安排", "a" * 20, "b" * 20, max_chars=30) is None
    ctx = context("对，以后都这样安排", "旧资料", "旧提议", "密码 abc", "危险回答",
                  "最新提问", "最新回答")
    assert [item.text for item in ctx.messages] == ["最新提问", "最新回答", "对，以后都这样安排"]


def test_snapshot_after_boundary_excludes_whole_straddling_pair():
    assert context(after=NOW - timedelta(minutes=1, seconds=30)) is None
    assert context(after=NOW - timedelta(minutes=2)) is None
    assert context(after=NOW - timedelta(minutes=3)) is not None
    assert context(after="invalid") is None


@pytest.mark.parametrize("text", ["好的", "对", "不是，以后不要这样", "以后都这样吗？",
                                   "对，今天就这样", "好的，暂时照这个安排", "以后不是这样"])
def test_intent_rejects_weak_negated_question_and_temporary_acceptance(text):
    assert not api().has_contextual_intent(text)


def test_explicit_long_term_acceptance_preserves_current_user_evidence():
    ctx = context()
    candidate, proof = extracted(ctx)[0]
    assert (candidate.key, candidate.value, candidate.evidence) == (
        "preferred_period", "morning", "对，之后都这么安排")
    assert not candidate.requires_confirmation
    chain = json.loads(api().validated_chain(ctx.model_dump_json(), proof, candidate))
    assert chain["session_id"] == "s1"
    assert len(chain["references"]) == 2
    assert {part["role"] for part in chain["references"]} == {"user", "assistant"}
    assert "我喜欢上午学习" not in json.dumps(chain, ensure_ascii=False)
    assert api().contextual_write(ctx, "preferred_period", "morning")[0] == candidate
    assert api().contextual_write(ctx, "preferred_period", "evening") is None


@pytest.mark.parametrize("assistant", [
    "以后学习安排上午还是晚上？", "以后学习安排上午，每次学习25分钟？",
    "以后学习不要安排上午？", "例如以后学习安排上午？", "以后学习安排上午，只限明天？",
    "以后学习安排上午。仅限这周", "以后学习安排上午？还是下午？",
])
def test_ambiguous_unsafe_or_temporary_assistant_scope_cannot_be_laundered(assistant):
    ctx = context("对，之后都这么安排", "我晚上有社团活动", assistant)
    if ctx is not None:
        quote = "以后学习安排上午" if "以后学习安排上午" in assistant else assistant
        ref = ctx.messages[-2].ref
        assert extracted(ctx, assertion={"message_ref": ref, "quote": quote}) == []


def test_reference_cannot_choose_old_proposal_or_forge_roles():
    ctx = context("对，之后都这么安排", "我晚上有活动", "以后学习安排上午？",
                  "我想调整一下", "以后学习安排下午？")
    assert extracted(ctx, assertion={"message_ref": ctx.messages[1].ref,
                                     "quote": ctx.messages[1].text}) == []
    assert extracted(ctx, assertion={"message_ref": "unknown", "quote": "上午"}) == []
    forged = payload(ctx)
    forged["items"][0]["assertion"]["role"] = "user"
    with pytest.raises(ValidationError):
        api().MemoryExtractionResultV3.model_validate(forged)


def test_acceptance_quote_cannot_hide_later_negation_or_expiry_changes():
    for text in ["对，之后都这么安排。不过不要记住", "对，之后都这么安排。仅限明天",
                 "对，之后都这么安排，不过取消有效期", "对，之后都这么安排，不是每天"]:
        ctx = context(text)
        if ctx is not None:
            assert extracted(ctx, acceptance={"message_ref": "current",
                                               "quote": "对，之后都这么安排"}) == []


def test_explicit_expiry_is_preserved_and_relative_deadline_is_rejected():
    ctx = context("对，之后都这么安排", "我的学习安排上午，有效至2027-01-31",
                  "以后学习安排上午，有效至2027-01-31？")
    assert extracted(ctx) == []
    candidate, proof = extracted(ctx, expiry="2027-01-31")[0]
    assert candidate.explicit_valid_until.isoformat() == "2027-01-31"
    assert api().validated_chain(ctx.model_dump_json(), proof, candidate) is not None
    ctx = context("对，之后都这么安排", "我晚上有活动", "以后学习安排上午，未来三个月有效？")
    assert extracted(ctx) == []


def test_user_free_text_is_verbatim_and_health_stays_pending():
    ctx = context("对，以后就记住这个目标", "我的长期目标是考取教师资格证", "以后记住这个目标？")
    ref = {"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}
    candidate, _ = extracted(ctx, key="long_term_goal", value="考取教师资格证", assertion=ref)[0]
    assert candidate.value == "考取教师资格证"
    assert extracted(ctx, key="long_term_goal", value="通过教资考试", assertion=ref) == []
    ctx = context("对，以后就记住这个健康情况", "我有长期失眠", "以后记住这个健康情况？")
    ref = {"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}
    candidate, _ = extracted(ctx, key="health", value="长期失眠", assertion=ref)[0]
    assert candidate.requires_confirmation


def test_assistant_cannot_invent_free_text_or_a_pending_scalar():
    ctx = context("对，以后就记住这个目标", "我想努力学习", "你的长期目标是考取教师资格证？")
    assert extracted(ctx, key="long_term_goal", value="考取教师资格证") == []
    ctx = context("对，之后都这么安排", "我晚上有活动", "以后你可以选个合适的学习时段？")
    assert extracted(ctx) == []


def test_proof_is_revalidated_against_exact_candidate_and_snapshot():
    ctx = context()
    candidate, proof = extracted(ctx)[0]
    assert api().validated_chain("{}", proof, candidate) is None
    assert api().validated_chain(ctx.model_dump_json(), "{}", candidate) is None
    altered = candidate.model_copy(update={"value": "evening"})
    assert api().validated_chain(ctx.model_dump_json(), proof, altered) is None
    altered = candidate.model_copy(update={"requires_confirmation": True})
    assert api().validated_chain(ctx.model_dump_json(), proof, altered) is not None


def test_v3_schema_enforces_typed_values_and_closed_authority_fields():
    ctx = context()
    for patch in [{"value": 25}, {"approved": True}, {"requires_confirmation": False},
                  {"user_id": "another"}, {"created_at": "2026-01-01"}]:
        data = payload(ctx)
        data["items"][0].update(patch)
        with pytest.raises(ValidationError):
            api().MemoryExtractionResultV3.model_validate(data)
    data = payload(ctx, key="session_minutes", value="25")
    with pytest.raises(ValidationError):
        api().MemoryExtractionResultV3.model_validate(data)


def test_generation_rebind_preserves_content_revision_but_editing_text_does_not():
    ctx = context()
    data = ctx.model_dump(mode="json")
    data["generation"] = 5
    rebound = api().MemoryConversation.model_validate(data)
    assert rebound.context_revision == ctx.context_revision
    data["messages"][-2]["text"] = "以后学习安排下午？"
    with pytest.raises(ValidationError):
        api().MemoryConversation.model_validate(data)


@pytest.mark.parametrize("assistant", [
    "我习惯上午学习", "你习惯上午学习", "你的目标是考研，学习安排上午？",
])
def test_assistant_personal_assertions_and_multiple_objects_are_not_proposals(assistant):
    ctx = context("对，之后都这么安排", "我想调整学习安排", assistant)
    assert extracted(ctx) == []


def test_generic_acceptance_cannot_choose_between_two_user_free_text_facts():
    ctx = context("对，以后就记住这个目标", "我的长期目标是考取教师资格证，另外我计划考研",
                  "以后记住这个目标？")
    ref = {"message_ref": ctx.messages[0].ref, "quote": "我的长期目标是考取教师资格证"}
    assert extracted(ctx, key="long_term_goal", value="考取教师资格证", assertion=ref) == []


def test_context_reference_cannot_hide_a_deadline_from_an_earlier_exchange():
    ctx = context("对，之后都这么安排", "我希望学习安排上午，有效至2027-01-31", "可以考虑这个安排",
                  "我最近晚上有活动", "以后学习安排上午？")
    references = [{"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}]
    assert extracted(ctx, context_refs=references) == []


def test_confirmation_may_be_strengthened_but_health_can_never_be_downgraded():
    ctx = context("对，以后就记住这个健康情况", "我有长期失眠", "以后记住这个健康情况？")
    ref = {"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}
    candidate, proof = extracted(ctx, key="health", value="长期失眠", assertion=ref)[0]
    assert api().validated_chain(ctx.model_dump_json(), proof, candidate) is not None
    candidate = candidate.model_copy(update={"requires_confirmation": False})
    assert api().validated_chain(ctx.model_dump_json(), proof, candidate) is None


@pytest.mark.parametrize("assistant", [
    "以后我每次学习后跑步25分钟？", "以后每天学习后跑步25分钟？",
    "以后每次学习25分钟，每天90分钟？", "以后回答简洁和详细？",
])
def test_scalar_grounding_never_borrows_another_activity_or_ambiguous_modifier(assistant):
    ctx = context("对，之后都这么安排", "我想调整学习安排", assistant)
    if "回答" in assistant:
        assert extracted(ctx, key="response_style", value="concise") == []
    else:
        key = "daily_minutes" if assistant.startswith("以后每天") else "session_minutes"
        assert extracted(ctx, key=key, value=25) == []


def test_assistant_deadline_requires_user_grounding_and_unrelated_dates_do_not_transfer():
    ctx = context("对，之后都这么安排", "我晚上有活动", "以后学习安排上午，有效至2027-01-31？")
    assert extracted(ctx, expiry="2027-01-31") == []
    ctx = context("对，之后都这么安排", "我的社团活动有效至2027-01-31", "以后学习安排上午？")
    assert extracted(ctx, expiry="2027-01-31") == []
    assert extracted(ctx)[0][0].explicit_valid_until is None
    ctx = context("对，以后都这样安排，有效至2027-01-31", "我晚上有活动", "以后学习安排上午？")
    candidate, proof = extracted(ctx, expiry="2027-01-31")[0]
    chain = json.loads(api().validated_chain(ctx.model_dump_json(), proof, candidate))
    assert chain["explicit_valid_until"] == "2027-01-31"


def test_frontend_and_backend_can_share_the_same_unique_user_scalar_fact():
    ctx = context("对，之后都这么安排", "我每次学习45分钟", "以后保持这个学习安排？")
    ref = {"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}
    candidate, _ = extracted(ctx, key="session_minutes", value=45, assertion=ref)[0]
    assert api().contextual_write(ctx, "session_minutes", 45)[0] == candidate
    assert api().contextual_write(ctx, "session_minutes", 60) is None


def test_user_scalar_requires_a_real_assistant_referent_not_an_unrelated_response():
    ctx = context("对，之后都这么安排", "我每次学习45分钟", "以后工作可以吗？")
    ref = {"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}
    assert extracted(ctx, key="session_minutes", value=45, assertion=ref) == []


@pytest.mark.parametrize("assistant", ["以后这个学习安排你想改吗？", "以后调整这个学习安排？"])
def test_generic_change_question_cannot_reapprove_the_old_user_scalar(assistant):
    ctx = context("对，之后都这么安排", "我每次学习45分钟", assistant)
    ref = {"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}
    assert extracted(ctx, key="session_minutes", value=45, assertion=ref) == []


def test_generic_change_question_cannot_reapprove_the_old_user_text():
    ctx = context("对，以后就记住这个目标", "我的长期目标是考取教师资格证", "以后改变这个目标？")
    ref = {"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}
    assert extracted(ctx, key="long_term_goal", value="考取教师资格证", assertion=ref) == []


@pytest.mark.parametrize("current", [
    "等我确认之后再这么安排", "我想知道你以后为什么这么安排",
    "对，以后就这样安排，我要学习安排下午",
    "对，以后就这样安排。我要学习安排下午",
])
def test_review_adoption_is_asserted_now_and_never_ignores_a_new_value(current):
    ctx = context(current)
    assert extracted(ctx) == []
    assert api().contextual_write(ctx, "preferred_period", "morning") is None


@pytest.mark.parametrize(("user", "assistant"), [
    ("我只在周末上午学习", "以后学习安排上午？"),
    ("我晚上有活动", "以后学习安排上午，仅限周末？"),
    ("我晚上有活动", "以后学习安排上午。到2027-01-31结束。"),
    ("我晚上有活动", "以后学习安排上午。2027年1月31日停止。"),
])
def test_review_full_scopes_cannot_wash_conditions_or_unrecognized_endings(user, assistant):
    ctx = context("对，之后都这么安排", user, assistant)
    ref = {"message_ref": ctx.messages[-2].ref, "quote": "以后学习安排上午"}
    assert extracted(ctx, assertion=ref) == []
    assert api().contextual_write(ctx, "preferred_period", "morning") is None


@pytest.mark.parametrize("value", ["周末去图书馆", "我的长期目标", "教师资格"])
def test_review_free_text_is_the_recognized_complete_fact_in_both_paths(value):
    ctx = context("对，以后就记住这个目标", "我的长期目标是考取教师资格证，周末去图书馆",
                  "以后记住这个目标？")
    ref = {"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}
    assert extracted(ctx, key="long_term_goal", value=value, assertion=ref) == []
    assert api().contextual_write(ctx, "long_term_goal", value) is None


def test_review_complete_user_fact_stays_accepted_without_unrelated_private_details():
    ctx = context("对，以后就记住这个目标", "我的长期目标是考取教师资格证，周末去图书馆",
                  "以后记住这个目标？")
    ref = {"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}
    candidate, proof = extracted(
        ctx, key="long_term_goal", value="考取教师资格证", assertion=ref)[0]
    assert api().contextual_write(ctx, "long_term_goal", "考取教师资格证")[0] == candidate
    chain = api().validated_chain(ctx.model_dump_json(), proof, candidate)
    assert "考取教师资格证" in chain
    assert "图书馆" not in chain


def test_review_model_cannot_make_an_unrelated_address_a_retained_context_reference():
    ctx = context("对，之后都这么安排", "我住在梧桐路33号", "知道了", "我晚上有活动",
                  "以后学习安排上午？")
    refs = [{"message_ref": ctx.messages[0].ref, "quote": ctx.messages[0].text}]
    assert extracted(ctx, context_refs=refs) == []


def test_review_chain_keeps_only_assertion_and_acceptance_scopes_not_whole_messages():
    ctx = context("对，之后都这么安排。我的公寓门牌是十五号", "我晚上有活动",
                  "以后学习安排上午？。我的住址是梧桐路33号。")
    assertion = {"message_ref": ctx.messages[-2].ref, "quote": "以后学习安排上午"}
    acceptance = {"message_ref": "current", "quote": "对，之后都这么安排"}
    candidate, proof = extracted(ctx, assertion=assertion, acceptance=acceptance)[0]
    chain = api().validated_chain(ctx.model_dump_json(), proof, candidate)
    assert "十五号" not in candidate.evidence
    assert "梧桐路" not in chain
    assert "十五号" not in chain
    assert len(json.loads(chain)["references"]) == 2
    assert api().contextual_write(ctx, "preferred_period", "morning")[0] == candidate
