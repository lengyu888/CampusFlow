"""Time boundaries for forward-looking, same-day planning only."""

import re
from datetime import datetime


def remaining_day(message: str) -> bool:
    if re.search(r"补录|回放|回忆|历史查询", message):
        return False
    if re.search(r"回顾|复盘|已完成|过去的", message) and not re.search(
        r"剩余|接下来|从现在", message
    ):
        return False
    return bool(
        re.search(r"今晚|今夜|今天|今日|接下来|从现在|剩余时间|余下时间", message)
        and re.search(r"安排|规划|计划|建议|怎么学|如何学|复习|自习|空档", message)
        and not re.search(
            r"^(?:请)?(?:查询|查看|列出|显示|回看)[^，。；]*(?:安排|计划)[？?。]?$", message
        )
    )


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
    r"剩余|建议|时间块|复习计划|今晚|接下来|后续(?:学习|复习)?安排|学习安排|安排复习|自习|空档"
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


def _future(text: str, floor: datetime) -> bool:
    date = re.search(r"(?<!\d)(20\d\d-\d\d-\d\d)(?!\d)", text)
    return bool(_FUTURE.search(text) or (date and date[1] > floor.date().isoformat()))


def checked_advice(answer: str, floor: datetime | None) -> str:
    """Check only forward-looking turns. Keep the original text for safe answers."""
    if floor is None:
        return answer
    section = "today"
    for line in answer.splitlines():
        if not _INTERVAL.search(line):
            if _future(line, floor) and not re.search(r"今天|今日|今晚", line):
                section = "future"
            elif _ADVICE.search(line):
                section = "today"
            elif _FACTS.search(line):
                section = "facts"
            continue

        # A quoted lesson and a new suggestion can share one Markdown line.
        for clause in _CLAUSE.split(line):
            for match in _INTERVAL.finditer(clause):
                prefix = clause[:match.start()]
                if _future(prefix, floor):
                    continue
                if section == "future" and not re.search(r"今日|今天|今晚|接下来", prefix):
                    continue
                if re.search(r"已结束|已完成|已过去|已上完", clause):
                    continue
                if (section == "facts" or _FACTS.search(clause)) and not _ADVICE.search(clause):
                    continue
                if _start_minutes(match, prefix) < floor.hour * 60 + floor.minute:
                    return (f"当前北京时间 {floor:%H:%M}，本轮建议包含已经过去的时段。"
                            "请重试，仅安排从现在开始的空档。")
    return answer
