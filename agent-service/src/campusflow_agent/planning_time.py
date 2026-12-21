"""Time boundaries for forward-looking, same-day planning only."""

import re
from collections.abc import Iterator
from datetime import datetime

_TODAY = re.compile(r"今天|今日|今晚|今夜|接下来|从现在|剩余时间|余下时间")
_WRITE = re.compile(r"创建|新建|添加|新增|生成|设置|改到|调整|帮我建")
_HISTORY = re.compile(r"回顾|复盘|回放|回忆|回看|历史查询")
_READ = re.compile(r"查询|查看|列出|显示")
_PLAN = re.compile(r"安排|规划|计划|建议|怎么学|如何学|复习|自习|空档")
_NEW_ACTION = (
    r"请?再?(?:接下来|从现在)?(?:帮我|给我|为我)?(?:今晚|今天|下午|晚上)?"
    rf"(?:安排|规划|建议|{_WRITE.pattern})"
)
_REQUEST_BREAK = re.compile(
    r"[。；;！？!?\n]|然后|再帮我|接着|(?<!合)并(?!非|不)且?"
    rf"|[再后，,]\s*(?={_NEW_ACTION})"
)
_FILTER = re.compile(
    r"(?:避开|跳过|排除|忽略|除去|不要|不含|不考虑)\s*"
    r"(?:已经|所有|那些|之前)?\s*(?:已完成|过去的|已结束|已过去|已上完)"
)


def _request_parts(message: str) -> Iterator[str]:
    """Keep comma-separated backfill details together until the next action."""
    for request in _REQUEST_BREAK.split(message):
        for part in re.split(r"[，,]", request):
            if re.search(r"补录|补记", part):
                break
            yield _FILTER.sub("", part)


def remaining_day(message: str) -> bool:
    """A filter on completed work is not a request to review it."""
    if not _TODAY.search(message):
        return False
    for intent in _request_parts(message):
        if _HISTORY.search(intent):
            continue
        if _READ.search(intent) and not re.search(r"建议|如何|怎么|剩余|接下来", intent):
            continue
        if _WRITE.search(intent) and re.search(r"待办|任务|计划|日程|复习|学习", intent):
            return True
        if re.search(r"已完成|过去的", intent) and not re.search(
            r"剩余|接下来|从现在|未完成|建议|规划|帮我安排", intent
        ):
            continue
        if _PLAN.search(intent):
            return True
    return False


def check_start(start: datetime | None, floor: datetime | None) -> None:
    if start is not None and floor is not None:
        local = start if start.tzinfo else start.replace(tzinfo=floor.tzinfo)
        if local < floor:
            raise ValueError(
                f"新安排不得早于北京时间 {floor.isoformat(timespec='minutes')}，请重选时段。"
            )


_DIGITS = "零一二三四五六七八九"
_HOUR = r"(?:[01]?\d|2[0-3]|[零一二两三四五六七八九]|十[一二三四五六七八九]?|二十[一二三]?)"
_MINUTE = (
    r"(?:[0-5]?\d|[零一二两三四五六七八九]|零[一二三四五六七八九]"
    r"|[一二三四五]?十[一二三四五六七八九]?)"
)
_PERIOD = r"凌晨|早上|上午|中午|下午|傍晚|晚上|今晚"
_INTERVAL = re.compile(
    rf"(?<!\d)(?P<hour>{_HOUR})\s*"
    rf"(?:[:：](?P<minute>[0-5]\d)|[点时](?:钟|(?P<half>半)|\s*(?P<cn>{_MINUTE})分?)?)"
    rf"\s*[-–—~～至到]+\s*(?:(?:{_PERIOD})\s*)?"
    rf"(?:{_HOUR}(?:[:：][0-5]\d|[点时])|24[:：]00)"
)
_FACTS = re.compile(r"课表|已排课程|今天课程|回顾|已有安排|已结束|已完成|已过去|已上完")
_ADVICE = re.compile(
    r"剩余|余下时间|建议|时间块|复习计划|(?:今天|今日)的?(?:计划|安排)|今晚|接下来|"
    r"后续(?:学习|复习)?安排|学习安排|复习安排|安排复习|自习|空档"
)
_FUTURE = re.compile(r"明天|后天|明日|次日")
_CLAUSE = re.compile(r"[；;，,。！？!?]|(?=建议今天|建议今日|建议今晚|接下来|后续安排)")


def _number(text: str) -> int:
    if text.isdecimal():
        return int(text)
    text = text.replace("两", "二")
    if "十" in text:
        tens, _, units = text.partition("十")
        return 10 * _DIGITS.index(tens or "一") + _DIGITS.index(units or "零")
    return _DIGITS.index(text[-1])


def _start_minutes(match: re.Match[str], prefix: str) -> int:
    hour = _number(match["hour"])
    minute = 30 if match["half"] else _number(match["minute"] or match["cn"] or "0")
    period = re.search(rf"({_PERIOD})\s*$", prefix)
    if period:
        if hour < 12 and period[1] in ("下午", "晚上", "今晚", "傍晚"):
            hour += 12
        elif hour == 12 and period[1] in ("凌晨", "上午"):
            hour = 0
    return hour * 60 + minute


_DAY_MARKER = re.compile(
    r"明天|明日|后天|次日|今天|今日|今晚|今夜|接下来|从现在|(?<!\d)20\d\d-\d\d-\d\d(?!\d)"
)


def _day_context(text: str, today: str, default: bool) -> bool:
    """Use the last explicit date before the interval, never a later date."""
    future = default and not _TODAY.search(text)
    for marker in _DAY_MARKER.finditer(text):
        day = marker[0]
        future = bool(_FUTURE.fullmatch(day) or (day.startswith("20") and day > today))
    return future


def _interval_lines(answer: str, today: str) -> Iterator[tuple[str, bool, bool]]:
    """Yield each time-bearing line with its timetable and future-day context."""
    facts = future_section = False
    sections = [(0, False, False)]
    for raw in answer.splitlines():
        line = _FILTER.sub("", re.sub(r"[*_`]", "", raw)).strip()
        if _INTERVAL.search(line):
            yield line, facts, future_section
            continue

        # A neutral subheading inherits its parent, never the previous sibling.
        depth = len(line) - len(line.lstrip("#"))
        if depth:
            while sections[-1][0] >= depth:
                sections.pop()
            _, facts, future_section = sections[-1]
        advice, history = _ADVICE.search(line), _FACTS.search(line)
        if advice or history:
            facts = not advice
        if depth or advice or history or line.endswith(("：", ":")) or _DAY_MARKER.match(line):
            future_section = _day_context(line, today, future_section)
        if depth:
            sections.append((depth, facts, future_section))


def checked_advice(answer: str, floor: datetime | None) -> str:
    """Validate a formatting-free copy; keep the original Markdown on success."""
    if floor is None:
        return answer
    today = floor.date().isoformat()
    for line, facts, future_section in _interval_lines(answer, today):
        # Commas can separate a day cue from its time. Sentence boundaries end that scope.
        for sentence in re.split(r"[。！？!?；;]", line):
            future = future_section
            for clause in _CLAUSE.split(sentence):
                cursor = 0
                for match in _INTERVAL.finditer(clause):
                    prefix = clause[cursor:match.start()]
                    cursor = match.end()
                    future = _day_context(prefix, today, future)
                    if future or re.search(r"已结束|已完成|已过去|已上完", clause):
                        continue
                    if (facts or _FACTS.search(clause)) and not _ADVICE.search(clause):
                        continue
                    if _start_minutes(match, prefix) < floor.hour * 60 + floor.minute:
                        return (f"当前北京时间 {floor:%H:%M}，本轮建议包含已经过去的时段。"
                                "请重试，仅安排从现在开始的空档。")
                future = _day_context(clause[cursor:], today, future)
    return answer
