"""Frozen server conversation and conservative, independently checked V3 evidence.

The model proposes references and typed values. It has no role, approval, identity,
timestamp, management, or permission fields. Only the server snapshot owns those.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .conversation_context import _minutes
from .memory_policy import (
    _AMOUNT,
    _EXPLICIT_EXPIRY,
    _HEALTH,
    _NEGATION,
    _PERIODS,
    _STUDY,
    _STYLE_WORDS,
    _TEMPORARY,
    _UNCERTAIN,
    _semantic_support,
    _supported,
    evidence_scope,
    grounded_expiry,
    memory_scopes,
    safe_memory_source,
)
from .memory_types import MemoryCandidate, encode_memory_value, validate_memory_value

_REFERENCE = re.compile(r"这么|这样|这个|这项|这条|上述|刚才|你说的|照此|按此")
_REJECT = re.compile(
    r"[?？]|吗|么[，,。！!\s]*$|好不好|行不行|可不可以|能不能|是否|"
    r"试试|试一|考虑|建议|你觉得|或者|还是|也许|可能|取消|清除|清空|删除|忘记|"
    r"两[个项条点]|多个|这些|那些|分别|只限|仅|只在|限于"
)
_SOURCE_BLOCK = re.compile(r"或者|还是|二选一|任选|可能|也许|假设|取消|清除|删除|忘记")
_TEXT_TOPICS = {"long_term_goal": re.compile(r"目标|准备|打算|计划|希望|想|要"),
                "health": _HEALTH}
_REFERENCE_TOPICS = {"long_term_goal": re.compile(r"目标"),
                     "health": re.compile(r"健康|身体|病史|过敏|失眠")}
_STRICT_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_ADOPTION_SCOPE = re.compile(
    r"(?:(?:对|是的?|好的?|没错|同意|确认|可以|行)[，,\s]*)?"
    r"(?:我(?:确认|同意)?[，,\s]*)?"
    r"(?:从今以后|以后|今后|之后|长期|一直)(?:就|都|请|要|会|继续|一直)*"
    r"(?:"
    r"(?:这么|这样)(?:安排|做|来|执行|回答|回复)"
    r"|(?:按照|按|照)(?:这个|刚才(?:的|说的)?|你说的|上述)"
    r"(?:长期|学习)?(?:安排|方案|时长|偏好|目标|健康情况|方式|风格)?"
    r"(?:来|做|安排|执行|回答|回复)?"
    r"|(?:记住|保存|记录|采用|保持)(?:这个|这项|这条|上述)"
    r"(?:长期|学习)?(?:目标|健康情况|时长|偏好|安排|方式|风格|方案)"
    r")"
)
_CONDITIONAL = re.compile(r"只在|只限|只能|仅|限于|除非|只要|取决|前提|条件|视情况")
_WEEK_SCOPE = re.compile(r"周末|工作日|每周|周[一二三四五六日天]|星期[一二三四五六日天]")
_UNRECOGNIZED_END = re.compile(
    r"\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}|结束|终止|停止|到期|截至|截止|直到|有效|"
    r"(?:\d+|[一二两三四五六七八九十]+)(?:天|周|个?月|年)(?:内|后|为限)"
)
_USER_FACT_PATTERNS = {
    "long_term_goal": re.compile(
        r"(?:我的?(?:长期|学习)?目标(?:是|为)|我(?:准备|打算|计划|希望|想|要))(.+)"),
    "health": re.compile(r"我(?:有|患有|存在)(.+)"),
}


def _time(value: datetime | str) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("Evidence needs a trusted, timezone-aware server timestamp")
    return value.astimezone(UTC)


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class ConversationMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    ref: str = Field(strict=True, min_length=1, max_length=40)
    role: Literal["user", "assistant"]
    text: str = Field(strict=True, min_length=1, max_length=4000)
    created_at: str = Field(strict=True, min_length=1, max_length=50)

    @field_validator("created_at")
    @classmethod
    def valid_time(cls, value: str) -> str:
        _time(value)
        return value


def _revision(data: dict) -> str:
    content = {"current_ref": data["current_ref"], "messages": data["messages"]}
    return hashlib.sha256(_json(content).encode("utf-8")).hexdigest()


class MemoryConversation(BaseModel):
    """The retained window is a tuple of frozen messages, including current user."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal[1] = 1
    user_id: str = Field(strict=True, min_length=1, max_length=200)
    session_id: str = Field(strict=True, min_length=1, max_length=200)
    turn_id: str = Field(strict=True, min_length=1, max_length=200)
    generation: int = Field(strict=True, ge=0)
    current_ref: Literal["current"] = "current"
    context_revision: str = Field(strict=True, pattern=r"^[0-9a-f]{64}$")
    messages: tuple[ConversationMessage, ...] = Field(min_length=3, max_length=7)

    @field_validator("version", mode="before")
    @classmethod
    def valid_version(cls, value):
        if type(value) is not int or value != 1:
            raise ValueError("Unsupported conversation protocol")
        return value

    @model_validator(mode="after")
    def checked_window(self) -> Self:
        data = self.model_dump(mode="json", exclude={"context_revision"})
        if self.context_revision != _revision(data):
            raise ValueError("Conversation revision does not match server snapshot")
        if len(self.messages) % 2 != 1 or sum(len(m.text) for m in self.messages) > 8000:
            raise ValueError("Conversation exceeds a complete, bounded history window")
        if (self.messages[-1].ref != self.current_ref
                or self.messages[-1].role != "user"
                or len({m.ref for m in self.messages}) != len(self.messages)):
            raise ValueError("Conversation needs one unique current user reference")
        last = None
        for index, message in enumerate(self.messages):
            if message.role != ("user" if index % 2 == 0 else "assistant"):
                raise ValueError("Conversation must contain consecutive complete pairs")
            if index < len(self.messages) - 1 and message.ref == self.current_ref:
                raise ValueError("Current reference belongs only to current user")
            timestamp = _time(message.created_at)
            if last is not None and timestamp < last:
                raise ValueError("Conversation cannot cross an out-of-order boundary")
            if not safe_memory_source(message.text):
                raise ValueError("Unsafe conversation source")
            last = timestamp
        return self


def build_conversation(
    user_id: str, session_id: str, turn_id: str, generation: int,
    current_message: str, history: Sequence[object], *,
    evidenced_at: datetime | str, max_pairs: int = 3, max_chars: int = 8000,
    after: datetime | str | None = None,
) -> MemoryConversation | None:
    """Take a contiguous suffix; a bad pair or budget boundary ends the window.

    Nothing is truncated or repaired, and only HistoryMessage visible content is
    copied. In particular, ``tools`` metadata and tool result bodies never enter.
    """
    try:
        now = _time(evidenced_at)
        floor = _time(after) if after is not None else None
        if (type(max_pairs) is not int or type(max_chars) is not int
                or max_pairs < 1 or max_chars < 1
                or not safe_memory_source(current_message)
                or len(current_message) > min(max_chars, 8000)
                or (floor is not None and now <= floor)
                or not isinstance(history, Sequence) or isinstance(history, (str, bytes))):
            return None
        pairs: list[tuple[ConversationMessage, ConversationMessage]] = []
        used, end, ceiling = len(current_message), len(history), now
        while end >= 2 and len(pairs) < min(max_pairs, 3):
            first, second = history[end - 2], history[end - 1]
            if (getattr(first, "role", None) != "user"
                    or getattr(second, "role", None) != "assistant"):
                break
            start_time = _time(getattr(first, "created_at", None))
            end_time = _time(getattr(second, "created_at", None))
            a, b = getattr(first, "content", None), getattr(second, "content", None)
            if (not safe_memory_source(a) or not safe_memory_source(b)
                    or start_time > end_time or end_time > ceiling
                    or (floor is not None and start_time <= floor)
                    or used + len(a) + len(b) > min(max_chars, 8000)):
                break
            pairs.append((
                ConversationMessage(ref="pending", role="user", text=a,
                                    created_at=start_time.isoformat()),
                ConversationMessage(ref="pending", role="assistant", text=b,
                                    created_at=end_time.isoformat()),
            ))
            used, end, ceiling = used + len(a) + len(b), end - 2, start_time
        if not pairs:
            return None
        messages = [message.model_copy(update={"ref": f"h{index}"})
                    for index, message in enumerate(
                        message for pair in reversed(pairs) for message in pair)]
        messages.append(ConversationMessage(ref="current", role="user", text=current_message,
                                            created_at=now.isoformat()))
        data = {"version": 1, "user_id": user_id, "session_id": session_id,
                "turn_id": turn_id, "generation": generation, "current_ref": "current",
                "messages": [message.model_dump(mode="json") for message in messages]}
        return MemoryConversation.model_validate({**data, "context_revision": _revision(data)})
    except (ValidationError, TypeError, ValueError, AttributeError, OverflowError):
        return None


def _unsupported_limits(text: str) -> bool:
    remainder = _EXPLICIT_EXPIRY.sub("", text)
    if _CONDITIONAL.search(text) or _UNRECOGNIZED_END.search(remainder):
        return True
    return any(_WEEK_SCOPE.search(part) and re.search(
        _STUDY + r"|回答|回复|讲解|目标|健康", part)
        for part in re.split(r"[，,。；;\r\n]", text))


def _acceptance_scope(message: str) -> str | None:
    scopes = []
    for scope in memory_scopes(message):
        text = scope.strip("。；;！! \r\n")
        text = re.sub(r"[，,]\s*" + _EXPLICIT_EXPIRY.pattern + r"[。！!\s]*$", "", text)
        if _ADOPTION_SCOPE.fullmatch(text):
            scopes.append(scope)
    return scopes[0] if len(scopes) == 1 else None


def has_contextual_intent(message: str) -> bool:
    """Recognize an asserted adoption clause, never loose keyword co-occurrence."""
    return bool(safe_memory_source(message) and _acceptance_scope(message)
                and not _NEGATION.search(message) and not _TEMPORARY.search(message)
                and not _UNCERTAIN.search(message) and not _REJECT.search(message)
                and not _unsupported_limits(message) and grounded_expiry(message)[0])


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    message_ref: str = Field(strict=True, min_length=1, max_length=40)
    quote: str = Field(strict=True, min_length=1, max_length=500)


class _CandidateV3(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    assertion: EvidenceReference
    acceptance: EvidenceReference
    context_refs: tuple[EvidenceReference, ...] = Field(default=(), max_length=2)
    explicit_valid_until: date | None = None

    @field_validator("explicit_valid_until", mode="before")
    @classmethod
    def valid_date(cls, value):
        if value is not None and (type(value) is not date
                                  and (not isinstance(value, str)
                                       or not _STRICT_DATE.fullmatch(value))):
            raise ValueError("Expiry must be a YYYY-MM-DD date")
        return value


class MinuteCandidateV3(_CandidateV3):
    key: Literal["session_minutes", "daily_minutes"]
    value: int = Field(strict=True, ge=1, le=1440)


class PeriodCandidateV3(_CandidateV3):
    key: Literal["preferred_period"]
    value: Literal["morning", "afternoon", "evening"]


class StyleCandidateV3(_CandidateV3):
    key: Literal["response_style"]
    value: Literal["concise", "detailed", "examples_first"]


class TextCandidateV3(_CandidateV3):
    key: Literal["long_term_goal", "health"]
    value: str = Field(strict=True, min_length=1, max_length=240)

    @model_validator(mode="after")
    def checked_value(self) -> Self:
        if validate_memory_value(self.key, self.value) != self.value:
            raise ValueError("Free text values must be verbatim, not normalized")
        return self


MemoryCandidateV3 = Annotated[
    MinuteCandidateV3 | PeriodCandidateV3 | StyleCandidateV3 | TextCandidateV3,
    Field(discriminator="key"),
]


class MemoryExtractionResultV3(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[3]
    items: tuple[MemoryCandidateV3, ...] = Field(max_length=8)

    @field_validator("schema_version", mode="before")
    @classmethod
    def valid_version(cls, value):
        if type(value) is not int or value != 3:
            raise ValueError("Unsupported memory extraction protocol")
        return value


def _safe_assertion(text: str) -> bool:
    return bool(safe_memory_source(text) and not _NEGATION.search(text)
                and not _TEMPORARY.search(text) and not _SOURCE_BLOCK.search(text)
                and not _UNCERTAIN.search(text) and not _unsupported_limits(text)
                and grounded_expiry(text)[0])


def _referential_proposal(text: str) -> bool:
    return bool(_REFERENCE.search(text)
                and re.search(r"保持|记住|保存|记录|采用|按|照", text)
                and not re.search(r"改|调整|更新", text))


def _user_fact(text: str, key: str) -> tuple[str, str] | None:
    """Find one complete, verbatim user fact without using a proposed value."""
    pattern = _USER_FACT_PATTERNS.get(key)
    if pattern is None:
        return None
    facts = []
    for part in re.split(r"[，,。；;\r\n]", text):
        part = part.strip()
        matches = list(pattern.finditer(part))
        for match in matches:
            value = match[1].strip("？?！! ")
            if value:
                facts.append((value, part))
    return facts[0] if len(facts) == 1 else None


def _scalar_values(text: str) -> set[tuple[str, str]]:
    """Only finite scalar facts/proposals with a nearby, matching subject count."""
    found: set[tuple[str, str]] = set()
    for period, words in _PERIODS.items():
        arranged = any(re.search(
            _STUDY + r"(?:安排|时段|时间|尽量|都|放|在|到|为|是|选择|选|优先)*"
            + words, part) for part in re.split(r"[，,。；;\n]", text))
        if (_supported("preferred_period", period, text)
                or _semantic_support("preferred_period", period, text) or arranged):
            found.add(("preferred_period", period))
    for style in ("concise", "detailed", "examples_first"):
        if _supported("response_style", style, text):
            found.add(("response_style", style))
    for match in re.finditer(_AMOUNT, text):
        number = str(_minutes(match[1] + match[2]))
        for key in ("session_minutes", "daily_minutes"):
            if _supported(key, number, text) or _semantic_support(key, number, text):
                found.add((key, number))
    return found


def _ambiguous_scalar(text: str, key: str, value: str) -> bool:
    """Ambiguous mentions reject; they never create an ungrounded candidate."""
    styles = {name for name, words in _STYLE_WORDS.items() if re.search(words, text)}
    if re.search(r"回答|回复|解释|讲解|答复|说明", text) and styles:
        if key != "response_style" or styles != {value}:
            return True
    if key == "preferred_period":
        if {name for name, words in _PERIODS.items() if re.search(words, text)} != {value}:
            return True
    if re.search(r"每次|单次|每天|每日", text) and re.search(_AMOUNT, text):
        if key not in {"session_minutes", "daily_minutes"}:
            return True
        other = r"每天|每日" if key == "session_minutes" else r"每次|单次"
        if re.search(other, text) or len(list(re.finditer(_AMOUNT, text))) != 1:
            return True
    return False


def _parts(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"[，,。；;\r\n]", text) if part.strip()]


def _source_quote(message: ConversationMessage, key: str, value: str) -> str | None:
    if key in _TEXT_TOPICS:
        fact = _user_fact(message.text, key)
        return fact[1] if fact is not None and fact[0] == value else None
    parts = [part for part in _parts(message.text)
             if _scalar_values(part) == {(key, value)}]
    return parts[0] if len(parts) == 1 else None


def _related_scope(scope: str, key: str, value: str, *, role: str, current: bool) -> bool:
    if current:
        return has_contextual_intent(scope)
    if key not in _TEXT_TOPICS:
        return (key, value) in _scalar_values(scope)
    return bool(value in scope and _TEXT_TOPICS[key].search(scope)
                or role == "assistant" and _REFERENCE_TOPICS[key].search(scope))


def _expiry(
    context: MemoryConversation, key: str, value: str,
) -> tuple[bool, date | None, set[str]]:
    """Only related user scopes supply dates; assistant dates need that source."""
    user_dates: set[date] = set()
    assistant_dates: set[date] = set()
    refs: set[str] = set()
    for message in context.messages:
        for scope in memory_scopes(message.text):
            if not _related_scope(scope, key, value, role=message.role,
                                  current=message.ref == context.current_ref):
                continue
            supported, expiry = grounded_expiry(scope)
            if not supported:
                return False, None, set()
            if expiry is not None:
                (user_dates if message.role == "user" else assistant_dates).add(expiry)
                refs.add(message.ref)
    if len(user_dates) > 1 or not assistant_dates.issubset(user_dates):
        return False, None, set()
    return True, next(iter(user_dates), None), refs


def _quoted(context: MemoryConversation, reference: EvidenceReference):
    messages = [message for message in context.messages if message.ref == reference.message_ref]
    if len(messages) != 1:
        return None
    message = messages[0]
    if reference.quote not in message.text or message.text.count(reference.quote) != 1:
        return None
    scope = evidence_scope(message.text, reference.quote)
    return (message, scope) if scope is not None else None


def _admissible(context: MemoryConversation, item: _CandidateV3):
    last_user, last_assistant, current = context.messages[-3:]
    if (item.context_refs or not has_contextual_intent(current.text)
            or item.acceptance.message_ref != context.current_ref
            or _quoted(context, item.acceptance) is None
            or not has_contextual_intent(item.acceptance.quote)):
        return None
    # Inspect the full current text, full source message, and all context refs.
    # Short excerpts never remove a trailing negative or a historical deadline.
    assertion = _quoted(context, item.assertion)
    if assertion is None:
        return None
    source, scope = assertion
    references = [item.assertion, item.acceptance, *item.context_refs]
    if len({(ref.message_ref, ref.quote) for ref in references}) != len(references):
        return None
    for ref in references:
        resolved = _quoted(context, ref)
        if resolved is None:
            return None
        message, full_scope = resolved
        if message.ref != context.current_ref and not _safe_assertion(message.text):
            return None
        if not grounded_expiry(full_scope)[0]:
            return None
    if (source.ref not in {last_user.ref, last_assistant.ref}
            or not _safe_assertion(source.text) or not _safe_assertion(last_assistant.text)):
        return None
    for message in context.messages:
        supported, _ = grounded_expiry(message.text)
        if not supported:
            return None
        if message.ref != context.current_ref and not _safe_assertion(message.text):
            return None
    value = encode_memory_value(item.key, item.value)
    if _source_quote(source, item.key, value) is None:
        return None
    current_values = _scalar_values(current.text)
    if current_values and current_values != {(item.key, value)}:
        return None
    current_fact = _user_fact(current.text, item.key)
    if current_fact is not None and current_fact[0] != value:
        return None
    expiry_supported, expiry, _ = _expiry(context, item.key, value)
    if not expiry_supported or item.explicit_valid_until != expiry:
        return None
    if item.key in {"long_term_goal", "health"}:
        fact = _user_fact(source.text, item.key)
        quoted_fact = _user_fact(item.assertion.quote, item.key)
        if (source.role != "user" or source.ref != last_user.ref
                or fact is None or quoted_fact is None
                or fact[0] != item.value or quoted_fact[0] != item.value
                or item.value not in scope
                or "我" not in source.text or not _TEXT_TOPICS[item.key].search(source.text)
                or not _REFERENCE_TOPICS[item.key].search(last_assistant.text)
                or not _referential_proposal(last_assistant.text)
                or _scalar_values(last_assistant.text)
                or any(pattern.search(last_assistant.text)
                       for key, pattern in _REFERENCE_TOPICS.items() if key != item.key)):
            return None
        # A generic "this goal" cannot select one of multiple user facts.
        if (len(_TEXT_TOPICS[item.key].findall(source.text)) > 1
                or re.search(r"另外|还有|以及|并且|而且|同时|和|及|、", source.text)
                or _scalar_values(source.text)
                or any(pattern.search(source.text)
                       for key, pattern in _REFERENCE_TOPICS.items() if key != item.key)):
            return None
    else:
        wanted = {(item.key, value)}
        # A bare acceptance always binds the last complete exchange. A model
        # cannot choose an older proposal or one of several possible objects.
        source_values = _scalar_values(source.text)
        quote_values = _scalar_values(item.assertion.quote)
        if (source_values != wanted or quote_values != wanted
                or _ambiguous_scalar(source.text, item.key, value)
                or _ambiguous_scalar(last_assistant.text, item.key, value)):
            return None
        assistant_values = _scalar_values(last_assistant.text)
        if (source.role == "assistant" and assistant_values != wanted
                or source.role == "user" and assistant_values not in (set(), wanted)
                or any(pattern.search(last_assistant.text)
                       for pattern in _REFERENCE_TOPICS.values())):
            return None
        if (source.role == "user" and not assistant_values
                and not _referential_proposal(last_assistant.text)):
            return None
        if (not re.search(r"以后|今后|之后|建议|可以|尽量|安排|改为|改成|调整为|保持",
                          last_assistant.text)
                or re.search(r"(?:我|你)(?:习惯|喜欢|偏好|通常|经常)", last_assistant.text)):
            return None
    candidate = MemoryCandidate(
        key=item.key, value=value, evidence=_acceptance_scope(current.text),
        requires_confirmation=item.key == "health",
        explicit_valid_until=item.explicit_valid_until,
    )
    return candidate


def contextual_candidates(
    context: MemoryConversation, result: MemoryExtractionResultV3,
) -> list[tuple[MemoryCandidate, str]]:
    """Validate the complete V3 batch against a server-owned frozen snapshot."""
    if (not isinstance(context, MemoryConversation)
            or not isinstance(result, MemoryExtractionResultV3)):
        return []
    admitted = []
    for item in result.items:
        candidate = _admissible(context, item)
        if candidate is not None:
            admitted.append((candidate, item.model_dump_json()))
    # Even equivalent duplicate proposals are ambiguous model output, not a
    # reason to pick one. Current adoption is deliberately restricted to one.
    return admitted if len(admitted) == 1 and len(result.items) == 1 else []


def contextual_write(
    context: MemoryConversation, key: str, value: str | int,
) -> tuple[MemoryCandidate, str] | None:
    """Enumerate facts from text; tool arguments may only match the sole fact."""
    if (not isinstance(context, MemoryConversation)
            or not has_contextual_intent(context.messages[-1].text)):
        return None
    try:
        encoded = encode_memory_value(key, value)
        source_user, source_assistant, current = context.messages[-3:]
        scalar = _scalar_values(source_assistant.text)
        source = source_assistant
        if key in {"long_term_goal", "health"}:
            source = source_user
            fact = _user_fact(source.text, key)
            if fact is None or fact[0] != encoded:
                return None
        elif scalar != {(key, encoded)}:
            if scalar or _scalar_values(source_user.text) != {(key, encoded)}:
                return None
            source = source_user
        expiry_supported, expiry, _ = _expiry(context, key, encoded)
        if not expiry_supported:
            return None
        data = {"schema_version": 3, "items": [{
            "key": key, "value": int(encoded) if key.endswith("_minutes") else encoded,
            "assertion": {"message_ref": source.ref,
                          "quote": _source_quote(source, key, encoded)},
            "acceptance": {"message_ref": current.ref,
                           "quote": _acceptance_scope(current.text)},
            "context_refs": [], "explicit_valid_until": expiry,
        }]}
        admitted = contextual_candidates(context, MemoryExtractionResultV3.model_validate(data))
        return admitted[0] if len(admitted) == 1 else None
    except (ValidationError, TypeError, ValueError, KeyError):
        return None


def validated_chain(
    context_json: str, proof_json: str, candidate: MemoryCandidate,
) -> str | None:
    """Re-run admission and emit only the necessary server-canonical chain.

    The store must separately compare the frozen identity, generation, current
    text and timestamp with its transaction. This function grants no authority
    to save explicitly, overwrite manual edits, confirm, or change lifecycle.
    """
    try:
        context = MemoryConversation.model_validate_json(context_json)
        proof = json.loads(proof_json)
        result = MemoryExtractionResultV3.model_validate({"schema_version": 3, "items": [proof]})
        admitted = contextual_candidates(context, result)
        candidate = MemoryCandidate.model_validate(candidate.model_dump())
        if len(admitted) != 1:
            return None
        expected = admitted[0][0]
        if (expected.model_dump(exclude={"requires_confirmation"})
                != candidate.model_dump(exclude={"requires_confirmation"})
                or expected.requires_confirmation and not candidate.requires_confirmation):
            return None
        item = result.items[0]
        references = []
        source = next(message for message in context.messages
                      if message.ref == item.assertion.message_ref)
        required: dict[str, list[str]] = {
            item.assertion.message_ref: [_source_quote(
                source, candidate.key, candidate.value)],
            context.current_ref: [_acceptance_scope(context.messages[-1].text)],
        }
        if item.assertion.message_ref == context.messages[-3].ref:
            assistant = context.messages[-2]
            required[assistant.ref] = [part for part in _parts(assistant.text)
                                       if _referential_proposal(part)]
        for message in context.messages:
            for scope in memory_scopes(message.text):
                if (grounded_expiry(scope)[1] is not None
                        and _related_scope(scope, candidate.key, candidate.value,
                                           role=message.role,
                                           current=message.ref == context.current_ref)):
                    for part in _parts(scope):
                        if (_EXPLICIT_EXPIRY.search(part)
                                or _source_quote(message, candidate.key, candidate.value) == part):
                            required.setdefault(message.ref, []).append(part)
        # Only server-derived fact, adoption, disambiguation and deadline
        # scopes survive. Unrelated message content and model context refs do not.
        for message in context.messages:
            if message.ref not in required:
                continue
            quotes = list(dict.fromkeys(required[message.ref]))
            for quote in quotes:
                if not quote or any(quote != longer and quote in longer for longer in quotes):
                    continue
                references.append({"message_ref": message.ref, "role": message.role,
                                   "quote": quote, "created_at": message.created_at,
                                   "source": "server_conversation"})
        return _json({
            "version": 1, "session_id": context.session_id, "turn_id": context.turn_id,
            "context_revision": context.context_revision, "key": candidate.key,
            "value": candidate.value, "assertion_ref": item.assertion.message_ref,
            "acceptance_ref": context.current_ref, "references": references,
            "explicit_valid_until": (candidate.explicit_valid_until.isoformat()
                                     if candidate.explicit_valid_until else None),
        })
    except (ValidationError, TypeError, ValueError, AttributeError):
        return None
