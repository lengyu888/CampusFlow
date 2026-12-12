"""Conservative, affirmative authorization for reviewing an exact saved value."""

import re

from .memory_commands import _named_values, safe_command
from .memory_types import MemoryItem

_VALID = r"(?:仍然有效|依然有效|仍适用|继续有效)"
_DENIED = re.compile(
    r"不|没|未|别|勿|拒绝|无法|尚待|待确认|待复核|可能|也许|或许|大概|如果|假如|是否|吗|"
    r"[?？]|删除|清空|忘记|遗忘")
_LABELS = {
    "session_minutes": r"单次|每次|专注", "daily_minutes": r"每日|每天",
    "preferred_period": r"学习时段|时段偏好|学习偏好", "response_style": r"回答|回复",
    "long_term_goal": r"目标", "health": r"健康|过敏|病史|失眠",
}


def review_authorized(items: list[MemoryItem], message: str, memory_id: str | None) -> bool:
    if (not safe_command(message) or _DENIED.search(message)
            or not re.search(r"(?:确认|复核)[^。；;\n]{0,120}" + _VALID, message)):
        return False
    target = next((item for item in items if item.memory_id == memory_id), None)
    if target is None:
        return False
    # A value-free deictic reference is safe only when the account has one item.
    direct = re.fullmatch(
        r"(?:请)?(?:我)?(?:确认|复核)(?:这条|该条|这项|唯一一条|唯一)(?:长期)?记忆" + _VALID
        + r"(?:[，,](?:有效至|有效到|截至|截止到)\d{4}-\d{2}-\d{2}|[，,]取消有效期)?[。！!\s]*",
        message,
    )
    if direct and len(items) == 1:
        return True
    mentioned = []
    for item in items:
        if not re.search(_LABELS[item.key], message):
            continue
        if item.key in {"health", "long_term_goal"}:
            matches = item.value in message
        else:
            matches = _named_values(message, item.key) == {item.value}
        if matches:
            mentioned.append(item.memory_id)
    return mentioned == [memory_id]
