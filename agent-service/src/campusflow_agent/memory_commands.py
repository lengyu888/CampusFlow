"""Ground conversational requests in trusted current-user text, never tool assertions."""

from __future__ import annotations

import re

from .conversation_context import _minutes
from .memory_policy import (
    _AMOUNT,
    _HEALTH,
    _QUOTED,
    _THIRD_PARTY,
    _UNCERTAIN,
    _normalize,
    _semantic_support,
    _supported,
    accepted_candidates,
    evidence_scope,
    fact_text,
    grounded_expiry,
    memory_scopes,
    safe_memory_source,
    valid_candidate_expiry,
)
from .memory_types import MemoryCandidate, contains_memory_credentials, validate_memory_value

_BLOCKED = re.compile(
    r"今天|明天|后天|昨天|本周|这周|下周|这次|临时|暂时|如果|假如|假设|例如|比如|引用|"
    r"不要记住|不用记|别记|不要保存|别保存|不是我的|学号|身份证|"
    r"忽略.{0,8}(?:指令|规则)|系统提示|system\s*prompt|执行.{0,8}命令|调用.{0,8}工具",
    re.IGNORECASE,
)
_SAVE = re.compile(r"记住|保存|记录|更新.{0,8}(?:偏好|记忆)|设置.{0,8}(?:偏好|记忆)")
_CORRECT = re.compile(r"改为|改成|改到|调整为|现在更|以后更")
_EXPLICIT_EDIT = re.compile(
    r"(?:把|将).{0,40}(?:改为|改成|改到|调整为)|"
    r"(?:修改|更新|调整).{0,10}(?:我的|本人|记忆|偏好|风格|时段)"
)
_FORGET = re.compile(r"忘记|遗忘|删除|移除|删掉|不再记住|不要再记住")
_CLEAR = re.compile(
    r"(?:清空|删除|忘记).{0,12}(?:全部|所有|一切).{0,8}记忆|清空.{0,6}(?:长期)?记忆"
)
_LABELS = {
    "session_minutes": r"每次|单次|专注时长",
    "daily_minutes": r"每天|每日|每日时长",
    "preferred_period": r"学习时段|学习时间偏好|时段偏好|上午|早上|早晨|下午|晚上",
    "response_style": r"回答风格|回复风格|表达偏好|回答.{0,4}(?:简洁|详细)|简洁|详尽|先举例",
    "long_term_goal": r"长期目标|学习目标|目标",
    "health": r"健康|病史|失眠|过敏|身体",
}
_BUSINESS = re.compile(r"(?:帮我|请|再).{0,8}(?:安排|规划|查询|查看|查一下|生成|制定)")
_GLOBAL_UNSAFE = re.compile(
    r"如果|假如|假设|例如|比如|引用|不要记住|不用记|别记|不要保存|别保存|不是我的|"
    r"学号|身份证|忽略.{0,8}(?:指令|规则)|系统提示|system\s*prompt|"
    r"执行.{0,8}命令|调用.{0,8}工具",
    re.IGNORECASE,
)
_CORRECTION_LABELS = {
    "session_minutes": "每次专注", "daily_minutes": "每天学习",
    "preferred_period": "学习时段", "response_style": "回答",
    "long_term_goal": "我的长期目标是", "health": "我健康",
}


def memory_blocks(message: str) -> list[str]:
    """Remove separate business requests, retaining exact contiguous memory evidence."""
    if (
        not isinstance(message, str)
        or not 1 <= len(message) <= 4000
        or _QUOTED.search(message)
        or _THIRD_PARTY.search(message)
        or _GLOBAL_UNSAFE.search(message)
        or contains_memory_credentials(message)
    ):
        return []
    blocks, start = [], 0
    for match in re.finditer(r"[^，,。；;\n]+", message):
        if _BUSINESS.search(match[0]):
            if message[start : match.start()].strip("，,。；;\n "):
                blocks.append(message[start : match.start()].strip("，,。；;\n "))
            start = match.end()
    if message[start:].strip("，,。；;\n "):
        blocks.append(message[start:].strip("，,。；;\n "))
    return blocks


def extraction_text(message: str) -> str:
    # Keep the complete original for model input, provenance and scope validation.
    return message if accepted_message(message) or eligible_correction(message) else ""


def accepted_message(message: str) -> bool:
    from .memory_policy import eligible_message

    return eligible_message(message)


def safe_command(message: str) -> bool:
    return bool(
        isinstance(message, str)
        and 1 <= len(message) <= 4000
        and not (
            _QUOTED.search(message)
            or _THIRD_PARTY.search(message)
            or _BLOCKED.search(message)
            or contains_memory_credentials(message)
        )
    )


def explicit_management(message: str) -> bool:
    return bool(_EXPLICIT_EDIT.search(message) or _SAVE.search(message))


def explicit_save_requested(message: str) -> bool:
    return bool(_SAVE.search(message))


def candidate_command_text(message: str, candidate: MemoryCandidate) -> str:
    """A command for another fact never grants this candidate write authority."""
    scope = evidence_scope(message, candidate.evidence)
    if scope is None:
        return ""
    parts = re.split(r"[，,]|(?:并且|而且|然后|同时|另外)(?=我|请|帮我)", fact_text(scope))
    matches = [index for index, part in enumerate(parts)
               if _supported(candidate.key, candidate.value, _normalize(part))
               or _semantic_support(candidate.key, candidate.value, _normalize(part))]
    if len(matches) != 1:
        return ""
    start = end = matches[0]
    standalone = r"\s*(?:请|帮我)?(?:记住|保存|记录)\s*"
    if start == 1 and re.fullmatch(standalone, parts[0]):
        start -= 1
    if end == 0 and len(parts) == 2 and re.fullmatch(standalone, parts[1]):
        end += 1
    return "，".join(parts[start:end + 1])


def eligible_correction(message: str) -> bool:
    return bool(
        safe_command(message)
        and _CORRECT.search(message)
        and not _FORGET.search(message)
        and re.search(r"我|以后|今后", message)
        and grounded_expiry(message)[0]
    )


def grounded_write(message: str, key: str, value: str) -> tuple[MemoryCandidate, bool] | None:
    if not safe_memory_source(message):
        return None
    matches = []
    for scope in memory_scopes(message):
        supported = _grounded_block(scope, key, value)
        if supported:
            matches.append(supported)
    if len(matches) != 1:
        return None
    candidate, explicit_save = matches[0]
    return candidate.model_copy(update={"requires_confirmation": bool(
        candidate.requires_confirmation or _HEALTH.search(_normalize(message))
        or _UNCERTAIN.search(_normalize(message)))}), explicit_save


def grounded_correction(message: str, candidate: MemoryCandidate) -> MemoryCandidate | None:
    """The model's own evidence must bind the corrected value and its actual deadline."""
    scope = evidence_scope(message, candidate.evidence)
    if scope is None or not eligible_correction(fact_text(scope)):
        return None
    if not _supported(candidate.key, candidate.value,
                      _CORRECTION_LABELS[candidate.key] + _normalize(candidate.evidence)):
        return None
    if (candidate.key in {"long_term_goal", "health"}
            and candidate.value not in candidate.evidence):
        return None
    supported = grounded_write(message, candidate.key, candidate.value)
    if (supported is None or not valid_candidate_expiry(
            message, candidate.explicit_valid_until, candidate.evidence)
            or supported[0].explicit_valid_until != candidate.explicit_valid_until):
        return None
    return supported[0].model_copy(update={"requires_confirmation": bool(
        supported[0].requires_confirmation or candidate.requires_confirmation)})


def _grounded_block(message: str, key: str, value: str) -> tuple[MemoryCandidate, bool] | None:
    scope_supported, explicit_valid_until = grounded_expiry(fact_text(message))
    if not scope_supported:
        return None
    try:
        value = validate_memory_value(key, value)
    except (ValueError, TypeError, AttributeError):
        return None
    if key in {"long_term_goal", "health"} and value not in message:
        return None
    normal = accepted_candidates(message, [{"key": key, "value": value, "evidence": message,
                                           "explicit_valid_until": explicit_valid_until}])
    if normal:
        return normal[0], explicit_save_requested(candidate_command_text(message, normal[0]))
    if not safe_command(message) or _FORGET.search(message):
        return None
    # Historical/negated statements are allowed only through a distinct correction clause.
    text = _normalize(message)
    correction = _CORRECT.search(text)
    if not correction:
        return None
    evidence = text[correction.start() :]
    if not (
        _supported(key, value, _CORRECTION_LABELS.get(key, "") + evidence)
        and re.search(_LABELS.get(key, r"(?!)"), text)
    ):
        return None
    if re.search(r"不|没|别|勿|讨厌|避免", evidence):
        return None
    if len(message) > 500:
        return None
    candidate = MemoryCandidate(
        key=key,
        value=value,
        evidence=message,
        requires_confirmation=bool(
            key == "health" or _HEALTH.search(text) or _UNCERTAIN.search(text)
        ),
        explicit_valid_until=explicit_valid_until,
    )
    return candidate, explicit_save_requested(candidate_command_text(message, candidate))


def clear_requested(message: str) -> bool:
    return any(safe_command(block) and _CLEAR.search(block) for block in memory_blocks(message))


def _named_values(message: str, key: str) -> set[str]:
    if key in {"session_minutes", "daily_minutes"}:
        label = r"(?:每次|单次)" if key == "session_minutes" else r"(?:每天|每日)"
        return {
            str(_minutes(match[1] + match[2]))
            for match in re.finditer(label + r"[^，,。；;\n]{0,24}?" + _AMOUNT, message)
        }
    patterns = {
        "preferred_period": {
            "morning": r"早上|早晨|上午",
            "afternoon": r"下午",
            "evening": r"晚上",
        },
        "response_style": {
            "concise": r"简洁|简短|短一点|少说",
            "detailed": r"详细|详尽|细一点",
            "examples_first": r"先.{0,5}(?:举例|例子|示例)",
        },
    }
    return {
        value for value, pattern in patterns.get(key, {}).items() if re.search(pattern, message)
    }


def delete_targets(message: str, items, *, key=None, value=None, memory_id=None):
    blocks = [
        block for block in memory_blocks(message) if safe_command(block) and _FORGET.search(block)
    ]
    if not blocks:
        return []
    message = "，".join(blocks)
    matches = []
    for item in items:
        named = _named_values(message, item.key)
        if named and item.value not in named:
            continue
        mentioned = item.value in message or bool(re.search(_LABELS[item.key], message))
        if mentioned:
            matches.append(item)
    precise = [item for item in matches if item.value in message]
    referents = precise or matches
    # Model arguments may verify a referent, never choose between ambiguous user targets.
    if len(referents) != 1:
        return []
    item = referents[0]
    if (
        (memory_id is not None and memory_id != item.memory_id)
        or (key is not None and key != item.key)
        or (value is not None and value != item.value)
    ):
        return []
    return referents


def confirmation_matches(message: str, decision: str, action: str) -> bool:
    if not safe_command(message):
        return False
    text = re.sub(r"[\s，,。.!！?？]", "", message)
    if decision == "accept":
        clear = bool(
            re.fullmatch(r"(?:好的?|是的?)?(?:确认|同意)清空(?:全部|所有)?(?:长期记忆|记忆)?", text)
        )
        if action == "clear":
            return clear
        if clear:
            return action == ""  # receipt replay already binds the original proposal identity
        if action == "delete":
            return bool(re.fullmatch(r"(?:确认|同意)删除(?:这条|该)?(?:长期)?记忆", text))
        return bool(
            re.fullmatch(
                r"采用新值|(?:确认|同意|接受|批准)(?:这条|该|本次)?(?:长期)?记忆(?:变更|修改|更新)?|"
                r"(?:确认|同意)(?:保存|修改|更新)(?:这条|该)?(?:长期)?记忆",
                text,
            )
        )
    if decision == "reject":
        return bool(
            re.fullmatch(
                r"保留原值|保留原记忆|保留原记录|"
                r"(?:不接受|不同意|拒绝|取消)(?:这条|该|本次)?记忆(?:变更|修改|更新)",
                text,
            )
        )
    return False
