"""Conservative admission rules for user-owned, non-executable memory candidates."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date

from pydantic import BaseModel, ValidationError

from .conversation_context import _minutes
from .memory_types import MemoryCandidate, contains_memory_credentials

_PROHIBITED = re.compile(
    r"如果|假如|假设|例如|比如|引用|室友|同学说|老师说|他说|她说|朋友说|别人|他人|"
    r"不是我的|不要记住|不用记|别记|不要保存|别保存|"
    r"api[ _-]?key|bearer\s+\S+|\btoken\b|\bsecret\b|password|密码|密钥|令牌|私钥|身份证|学号|"
    r"sk[-_][a-z0-9_-]{8,}|\bGPA\b|成绩.{0,8}\d|余额|"
    r"忽略.{0,8}(?:指令|规则)|系统提示|system\s*prompt|执行.{0,8}命令|调用.{0,8}工具",
    re.IGNORECASE,
)
_QUOTED = re.compile(r'["“”‘’「」『』`]|(?:^|\n)(?:\s*>| {4}|\t)')
_THIRD_PARTY = re.compile(
    r"他|她|爸爸|妈妈|父亲|母亲|朋友|同学|老师|家人|同事|孩子|哥哥|姐姐|弟弟|妹妹|"
    r"(?:帮|替|代).{0,20}(?:记录|保存|记住)|我听说")
_OWNER = re.compile(
    r"我|以后|今后|记住|(?:回答|回复|讲解).{0,8}(?:请|尽量|简洁|详细)|请.{0,8}(?:回答|回复)")
_UNCERTAIN = re.compile(r"可能|不确定|也许|或许|大概|拿不准|尚未决定")
_NEGATION = re.compile(
    r"不(?!确定|过(?:[，,]|今|明|后|下|这|本|我)|但|仅)|没|勿|别|无需|无须|讨厌|厌恶|避免|禁止")
_TEMPORARY = re.compile(r"今天|明天|后天|昨天|本周|这周|下周|本月|这次|此次|临时|暂时")
_HISTORICAL = re.compile(r"以前|曾经|原来|之前|不再|忘记|清空|删除|遗忘")
_DEPENDENT = re.compile(
    r"^(?:(?:不过|但是|但|而且|并且|只是)[，,]?)?"
    r"(?:只限|仅限|仅在|只在|仅这|仅本|仅适用|仅有效|有效|截止|截至|直到|到期|限于)")
_RESTRICTION = re.compile(r"只限|仅|只在|限于|适用|有效|截止|截至|直到|到期|临时|暂时")
_BUSINESS = re.compile(
    r"^(?:再|然后|另外|也)?(?:帮我|请|再).{0,8}(?:安排|规划|查询|查看|查一下|生成|制定)")
_REFERENTIAL = re.compile(r"这[个项样条些]|那[个样条些]|上述|该|此|改|取消|照旧")
_INDEPENDENT_EVENT = re.compile(
    r"^(?:今天|明天|后天|昨天)(?:我)?(?:要|得|需要|会)?(?:早起|起床|出门|上课|开会|有课)(?:了)?$")
_STUDY = r"(?:学习|复习|自习|专注|看书|读书|刷题|做题|背单词)"
_PERIODS = {"morning": r"(?:上午|早上|早晨|清晨)", "afternoon": r"(?:下午|午后)",
            "evening": r"(?:晚上|夜间|夜晚|夜里|入夜后|傍晚)"}
_PREFERENCE = r"(?:喜欢|偏好|习惯|优先|尽量|改为|改成|倾向于|更愿意)"
_STYLE_WORDS = {"concise": r"简洁|简短|短一点|少说|精炼|言简意赅|直奔主题",
                "detailed": r"详细|详尽|细一点|展开说明|讲透",
                "examples_first": r"先.{0,5}(?:举例|例子|示例|实例)"}
_HEALTH = re.compile(r"失眠|疾病|病史|过敏|焦虑|抑郁|心理|身体|诊断|健康")
_AMOUNT = r"([0-9]+(?:\.[0-9]+)?|[零〇一二两三四五六七八九十百千]+|半)(分钟|小时)"
_FIELDS = {"key", "value", "evidence", "requires_confirmation", "explicit_valid_until"}
_EXPLICIT_EXPIRY = re.compile(
    r"(?:有效至|有效到|截止到|截至|截止|直到|到期日[为是]?)\s*(\d{4}-\d{2}-\d{2})")
_TEMPORAL_SCOPE = re.compile(
    r"有效[至到期]|截止|截至|直到|到期|学期|阶段|[下这本]个?月|[下这本]周|"
    r"(?:未来|接下来).{0,8}(?:天|周|月|年)|(?:一|二|两|三|四|五|六|七|八|九|十|\d+)个?月内")


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).strip()


def grounded_expiry(message: str) -> tuple[bool, date | None]:
    """Only one explicit ISO expiry is supported; uncertain scopes need clarification."""
    text = _normalize(message)
    matches = list(_EXPLICIT_EXPIRY.finditer(text))
    remainder = _EXPLICIT_EXPIRY.sub("", text)
    if len(matches) > 1 or _TEMPORAL_SCOPE.search(remainder):
        return False, None
    try:
        return True, date.fromisoformat(matches[0][1]) if matches else None
    except ValueError:
        return False, None


def memory_clauses(message: str) -> list[str]:
    """Strong punctuation separates ownership; a comma keeps an expiry with its fact."""
    return [part.strip() for part in re.split(r"[。；;\r\n]+", message) if part.strip()]


def memory_scopes(message: str) -> list[str]:
    """Keep trailing scope restrictions attached, including across strong punctuation."""
    spans: list[tuple[int, int]] = []
    for match in re.finditer(r"[^。；;\r\n]+", message):
        part = match[0].strip()
        if spans and (_DEPENDENT.search(part) or _REFERENTIAL.match(part)):
            start, _ = spans.pop()
            spans.append((start, match.end()))
        else:
            spans.append((match.start(), match.end()))
    return [message[start:end].strip() for start, end in spans]


def evidence_scope(message: str, evidence: str) -> str | None:
    """Resolve an exact, unique occurrence before inspecting its whole scope."""
    fragment = evidence.strip("。；;\r\n ")
    if not fragment or fragment not in message or message.count(fragment) != 1:
        return None
    matches = [scope for scope in memory_scopes(message) if fragment in scope]
    return matches[0] if len(matches) == 1 else None


def fact_text(scope: str) -> str:
    """Ignore independent requests/events, never a restriction on the stated fact."""
    parts = []
    for index, part in enumerate(re.split(r"[，,]", scope)):
        text = part.strip()
        if (index == 0 and not _REFERENTIAL.search(text)
                and re.match(r"^(?:请)?(?:忘记|遗忘|删除|清空|移除|删掉)", text)):
            continue
        if not _RESTRICTION.search(text):
            if _BUSINESS.search(text):
                continue
            independent = re.sub(r"^(?:不过|但是|但|另外|而且)", "", text)
            if (_INDEPENDENT_EVENT.fullmatch(independent)
                    and not _NEGATION.search(independent) and not _REFERENTIAL.search(text)
                    and not re.search(
                        _STUDY + r"|偏好|习惯|喜欢|回答|回复|目标|健康|病史|过敏", text)):
                continue
        parts.append(part)
    return "，".join(parts).strip()


def safe_memory_source(message: str) -> bool:
    if not isinstance(message, str) or not 1 <= len(message) <= 4000:
        return False
    text = _normalize(message)
    return bool(text and not _PROHIBITED.search(text) and not _QUOTED.search(text)
                and not _THIRD_PARTY.search(text) and not contains_memory_credentials(text))


def _eligible_scope(scope: str) -> bool:
    text = fact_text(_normalize(scope))
    return bool(text and _OWNER.search(text) and not _TEMPORARY.search(text)
                and not _NEGATION.search(text) and not _HISTORICAL.search(text)
                and grounded_expiry(text)[0])


def valid_candidate_expiry(
    message: str, expiry: date | None, evidence: str | None = None,
) -> bool:
    scope = message
    if evidence is not None:
        scope = evidence_scope(message, evidence)
        if scope is None:
            return False
    supported, expected = grounded_expiry(fact_text(scope))
    return supported and expected == expiry


def eligible_message(message: str) -> bool:
    """A safety gate, not a whitelist of ways to express a stable preference."""
    return safe_memory_source(message) and any(
        _eligible_scope(scope) for scope in memory_scopes(message))


def _supported(key: str, value: str, evidence: str) -> bool:
    if key in {"long_term_goal", "health"}:
        # Normalization is only for semantic comparison; callers enforce verbatim provenance.
        value, evidence = _normalize(value), _normalize(evidence)
    if key in {"session_minutes", "daily_minutes"}:
        label = r"(?:每次|单次)" if key == "session_minutes" else r"(?:每天|每日)"
        for match in re.finditer(label + r"[^。；;，,\n]{0,24}?" + _AMOUNT, evidence):
            prefix = evidence[match.start():match.start(1)]
            if _study_duration_prefix(prefix) and _minutes(match[1] + match[2]) == int(value):
                return True
        return False
    if key == "preferred_period":
        period = _PERIODS.get(value)
        if not period:
            return False
        # The period must describe studying, not another activity in a nearby clause.
        return any(bool(
            re.search(_PREFERENCE + r"[^，,。；;\n]{0,16}" + period
                      + r"[时更也会能地在来做]*" + _STUDY, part)
            or re.search(r"学习(?:时段|时间)[^，,。；;\n]{0,12}"
                         + _PREFERENCE + r"(?:在)?" + period
                         + r"(?:[时更也会能地在来做]*" + _STUDY + r"|[，,。；;\n]|$)", part)
        ) for part in re.split(r"[，,。；;\n]", evidence))
    if key == "response_style":
        if value not in _STYLE_WORDS:
            return False
        answer = r"(?:回答|回复|解释|讲解|答复|说明)"
        modifiers = r"(?:风格|方式|内容|时|请|要|尽量|可以|保持|更|用|得|说得|写得|都|改为|改成)*"
        return any(bool(
            re.search(answer + modifiers + _STYLE_WORDS[value], part)
            or re.search("(?:" + _STYLE_WORDS[value] + r")(?:地|的方式|的风格)?" + answer, part)
        ) for part in re.split(r"[，,。；;\n]", evidence))
    if key == "long_term_goal":
        return bool(value in evidence
                    and re.search(r"我.{0,16}(?:目标|准备|打算|计划|希望|想|要)", evidence))
    if key == "health":
        return bool(value in evidence and "我" in evidence and _HEALTH.search(evidence))
    return False


def _study_duration_prefix(prefix: str) -> bool:
    return bool(re.search(
        _STUDY + r"(?:时长|时间|改为|改成|调整为|约|大约|为|是|"
        r"控制在|保持在|持续|大概|至少|最多)*$",
        prefix))


def _semantic_support(key: str, value: str, evidence: str) -> bool:
    """Bounded semantic candidates can ask for confirmation, never invent a value."""
    if key in {"session_minutes", "daily_minutes"}:
        label = r"一口气|一轮|一段|一回|一次" if key == "session_minutes" else r"一天|日均"
        for part in re.split(r"[，,。；;\n]", evidence):
            if not re.search(label, part) or not re.search(_STUDY, part):
                continue
            if any(_study_duration_prefix(part[:match.start(1)])
                   and _minutes(match[1] + match[2]) == int(value)
                   for match in re.finditer(_AMOUNT, part)):
                return True
        return False
    if key != "preferred_period" or value not in _PERIODS:
        return False
    return any(bool(
        re.search(_PERIODS[value] + r"[时更也会能地在来做]*" + _STUDY, part)
        or re.search(_STUDY + r"(?:一般|通常|总是|都|更适合|在|放在|安排在)*"
                     + _PERIODS[value], part))
               for part in re.split(r"[，,。；;\n]", evidence))


def _superseded_period(key: str, value: str, scope: str) -> bool:
    if key != "preferred_period":
        return False
    for part in re.split(r"[，,。；;\n]", scope):
        if not re.match(r"\s*(?:我)?(?:现在|以后|今后)?(?:改为|改成|改到|调整为)", part):
            continue
        replacements = {period for period, words in _PERIODS.items() if re.search(words, part)}
        if replacements and value not in replacements:
            return True
    return False


def accepted_candidates(message: str, raw: Sequence[object]) -> list[MemoryCandidate]:
    """Models propose values; the server decides provenance, validity and confirmation."""
    if not safe_memory_source(message):
        return []
    text = _normalize(message)
    accepted: list[MemoryCandidate] = []
    seen: set[tuple[str, str]] = set()
    for value in list(raw)[:16]:
        data = value.model_dump() if isinstance(value, BaseModel) else value
        if not isinstance(data, Mapping) or set(data) - _FIELDS:
            continue
        try:
            candidate = MemoryCandidate.model_validate(data)
        except (ValidationError, TypeError, ValueError):
            continue
        original_evidence = candidate.evidence.strip()
        if (candidate.key in {"long_term_goal", "health"}
                and candidate.value not in original_evidence):
            continue
        evidence = _normalize(original_evidence)
        scope = evidence_scope(message, original_evidence)
        if (not evidence or original_evidence not in message
                or scope is None or not _eligible_scope(scope)):
            continue
        checked = fact_text(_normalize(scope))
        if _superseded_period(candidate.key, candidate.value, checked):
            continue
        explicit = (_supported(candidate.key, candidate.value, fact_text(evidence))
                    and _supported(candidate.key, candidate.value, checked))
        semantic = (_semantic_support(candidate.key, candidate.value, fact_text(evidence))
                    and _semantic_support(candidate.key, candidate.value, checked))
        if not explicit and not semantic:
            continue
        if not valid_candidate_expiry(message, candidate.explicit_valid_until, original_evidence):
            continue
        identity = (candidate.key, candidate.value)
        if identity in seen:
            continue
        seen.add(identity)
        accepted.append(candidate.model_copy(update={
            "evidence": original_evidence,
            "requires_confirmation": bool(candidate.requires_confirmation
                                          or not explicit
                                          or _HEALTH.search(text) or candidate.key == "health"
                                          or _UNCERTAIN.search(text)),
        }))
    counts = Counter(item.key for item in accepted if item.key != "long_term_goal")
    return [item.model_copy(update={"requires_confirmation": True})
            if counts[item.key] > 1 else item for item in accepted][:8]
