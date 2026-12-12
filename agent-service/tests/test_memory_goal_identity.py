"""Goal identity must preserve evidence and all differentiating constraints."""

import importlib
import importlib.util

import pytest


def identity():
    assert importlib.util.find_spec("campusflow_agent.memory_goal_identity") is not None
    return importlib.import_module("campusflow_agent.memory_goal_identity")


@pytest.mark.parametrize(("value", "expected"), [
    ("我确定要考研，以后按考研备考安排学习", "考研"),
    ("我的长期目标是2027年考上复旦大学计算机研究生", "2027年考上复旦大学计算机研究生"),
    ("我确定要完成个人小说，以后按完成个人小说安排学习", "完成个人小说"),
    ("我确定要2027年考研，以后按考研备考安排学习", "2027年考研"),
    ("考研，2027年之前完成", "考研，2027年之前完成"),
    ("考研，以后按2027年考研备考安排学习", "考研，以后按2027年考研备考安排学习"),
    ("考研和学好英语", "考研和学好英语"),
])
def test_canonical_goal_removes_only_supported_confirmation_and_repetition(value, expected):
    assert identity().canonical_goal_value(value, f"请记住：{value}。") == expected


def test_canonicalization_cannot_rescue_a_rewritten_unsupported_candidate():
    with pytest.raises(ValueError, match="evidence"):
        identity().canonical_goal_value("准备考研", "我确定要考研，以后按考研备考安排学习")


@pytest.mark.parametrize(("left", "right", "expected"), [
    ("考研", "我确定要考研，以后按考研备考安排学习", "same"),
    ("完成个人小说", "我的长期目标是完成个人小说", "same"),
    ("考研", "准备考研", "possible"),
    ("考研", "2027年考研", "possible"),
    ("考研", "考研和学好英语", "possible"),
    ("2027年考研", "2028年考研", "possible"),
    ("考上复旦大学", "考上北京大学", "possible"),
    ("考研", "完成个人小说", "different"),
])
def test_relation_requires_proven_identity_and_never_uses_containment_as_same(
    left, right, expected,
):
    assert identity().goal_relation(left, right) == expected
    assert identity().goal_relation(right, left) == expected
