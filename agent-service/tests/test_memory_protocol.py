from datetime import date
from uuid import uuid4

import pytest
from pydantic import ValidationError

from campusflow_agent.memory_commands import extraction_text, grounded_write
from campusflow_agent.memory_policy import accepted_candidates, eligible_message
from campusflow_agent.memory_types import (
    MemoryExtractionResultV2,
    MemoryItem,
    MemoryOperation,
)


def payload(key="session_minutes", value=25, **extra):
    return {"schema_version": 2, "items": [{"key": key, "value": value,
            "evidence": "我习惯每次专注25分钟", "explicit_valid_until": None, **extra}]}


def test_v2_batch_converts_strict_values_to_legacy_strings():
    batch = MemoryExtractionResultV2.model_validate(payload())
    assert batch.to_candidates()[0].value == "25"
    assert MemoryExtractionResultV2.model_validate({"schema_version": 2, "items": []})


@pytest.mark.parametrize("bad", ["25", True, 0, 1441, 25.0])
def test_v2_rejects_non_integer_or_out_of_range_durations(bad):
    with pytest.raises(ValidationError):
        MemoryExtractionResultV2.model_validate(payload(value=bad))


@pytest.mark.parametrize("bad", [
    payload(user_id="other"), payload(status="active"), payload(requires_confirmation=False),
    {"schema_version": 1, "items": []}, {"schema_version": True, "items": []},
    {"schema_version": 2, "items": payload()["items"] * 9},
    payload("preferred_period", "any"), payload("health", " "),
    payload(evidence="x" * 301), payload(explicit_valid_until="tomorrow"),
])
def test_invalid_schema_rejects_whole_batch(bad):
    with pytest.raises(ValidationError):
        MemoryExtractionResultV2.model_validate(bad)


def test_all_six_keys_have_typed_values():
    for key, value in [("session_minutes", 25), ("daily_minutes", 120),
                       ("preferred_period", "morning"), ("response_style", "concise"),
                       ("long_term_goal", "考研"), ("health", "长期失眠")]:
        assert MemoryExtractionResultV2.model_validate(payload(key, value)).items[0].value == value


def test_expiry_requires_supported_explicit_date_and_rejects_ambiguous_scope():
    text = "我习惯每次专注25分钟，有效至2026-12-31。"
    batch = MemoryExtractionResultV2.model_validate(payload(explicit_valid_until="2026-12-31"))
    assert eligible_message(text)
    result = accepted_candidates(text, batch.to_candidates())
    assert result[0].explicit_valid_until == date(2026, 12, 31)
    assert not accepted_candidates("我习惯每次专注25分钟。", batch.to_candidates())
    assert not accepted_candidates("我习惯每次专注25分钟，有效至2027-12-31。",
                                   batch.to_candidates())
    no_expiry = MemoryExtractionResultV2.model_validate(payload()).to_candidates()
    assert not accepted_candidates(text, no_expiry)
    assert not eligible_message("我习惯每次专注25分钟，有效到下个月。")
    assert not eligible_message("我喜欢晚上学习，直到学期结束。")
    assert not eligible_message("我习惯每次专注25分钟，未来三个月有效。")
    assert not eligible_message("我习惯每次专注25分钟，有效至2026-12-31，但仅这学期适用。")
    assert extraction_text(text) == text
    result = grounded_write(text, "session_minutes", "25")
    assert result[0].explicit_valid_until == date(2026, 12, 31)
    assert grounded_write("我以前晚上学习，现在改为上午，有效到下个月。",
                          "preferred_period", "morning") is None


def test_review_fields_and_existing_item_approval_mapping():
    operation = MemoryOperation(operation_id=uuid4(), base_revision=0, action="review",
                                memory_id="m", explicit_valid_until="2026-12-31")
    assert operation.explicit_valid_until == date(2026, 12, 31)
    with pytest.raises(ValidationError):
        MemoryOperation(operation_id=uuid4(), base_revision=0, action="delete",
                        memory_id="m", clear_expiry=True)
    with pytest.raises(ValidationError):
        MemoryOperation(operation_id=uuid4(), base_revision=0, action="review")
    item = MemoryItem(memory_id="m", key="preferred_period", value="morning", status="pending",
                      source_excerpt="", source_session_id=None, origin="auto", updated_at="x")
    assert item.approval_status == "pending"


@pytest.mark.parametrize("separator", ["；", ";", "。", "\n"])
def test_expiry_is_bound_to_the_unique_evidence_clause(separator):
    message = f"我习惯每次专注25分钟，有效至2099-01-01{separator}我偏好晚上学习"
    correct = {"schema_version": 2, "items": [
        {"key": "session_minutes", "value": 25, "evidence": "我习惯每次专注25分钟",
         "explicit_valid_until": "2099-01-01"},
        {"key": "preferred_period", "value": "evening", "evidence": "我偏好晚上学习",
         "explicit_valid_until": None},
    ]}
    candidates = MemoryExtractionResultV2.model_validate(correct).to_candidates()
    accepted = accepted_candidates(message, candidates)
    assert len(accepted) == 2
    wrongly_shared = candidates[1].model_copy(update={"explicit_valid_until": date(2099, 1, 1)})
    assert not accepted_candidates(message, [wrongly_shared])
    assert grounded_write(message, "preferred_period", "evening")[0].explicit_valid_until is None
    duration = grounded_write(message, "session_minutes", "25")
    assert duration[0].explicit_valid_until == date(2099, 1, 1)


def test_two_explicit_expiries_can_be_grounded_independently_but_duplicate_evidence_cannot():
    message = ("我习惯每次专注25分钟，有效至2099-01-01；"
               "我偏好晚上学习，有效至2099-02-01")
    raw = [
        {"key": "session_minutes", "value": "25", "evidence": "我习惯每次专注25分钟",
         "explicit_valid_until": "2099-01-01"},
        {"key": "preferred_period", "value": "evening", "evidence": "我偏好晚上学习",
         "explicit_valid_until": "2099-02-01"},
    ]
    assert len(accepted_candidates(message, raw)) == 2
    ambiguous = "我偏好晚上学习，有效至2099-01-01；我偏好晚上学习"
    raw[1]["explicit_valid_until"] = None
    assert not accepted_candidates(ambiguous, [raw[1]])
    assert grounded_write(ambiguous, "preferred_period", "evening") is None
