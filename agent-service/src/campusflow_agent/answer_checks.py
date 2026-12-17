"""Turn-local checks before an answer is streamed or added to history."""

import re
from datetime import timedelta, timezone

from .campus_data import TEACHING_BUILDING
from .schemas import PendingAction, ToolTrace
from .tool_presentation import present_tool_trace

_LOOKUP = re.compile(r"查|核实|核对|获取|检测|检查|是否|有没有|可用|开启|关闭|多少|余额|剩余|状态")
_STATUS = re.compile(r"是否成功|状态|成功了吗|成功没|获取时|可用|开启|关闭|能否查询")
_PLACE = re.compile(r"校园地点|建筑全称|(?:楼|教|图书馆).{0,12}(?:正式名称|入口)")
_NO_READ = re.compile(r"(?:别|禁止|不要|无需|不用|不)(?:再|实际|实时|去)?(?:调用|查|读取|联网)")
_CONFLICT = re.compile(r"冲突|重叠|撞课|撞车|撞期|占用|时段.{0,6}空闲|时间.{0,5}重合")
_CLAIM = re.compile(
    r"(?:查询|读取|获取|调用|检索|同步)(?:已)?成功|已实时(?:查询|获取|核实|查到)|"
    r"本次(?:已|刚刚)(?:查到|从.+?获取)|(?:获取|查询|更新时间)(?:时间|时刻)?[为：: ]+\d{1,4}[-:]"
)


def hold_for_verification(message: str) -> bool:
    """Keep unverified text out of partial answers on evidence-sensitive turns."""
    return bool(requested_reads(message) or _CONFLICT.search(message)
                or re.search(r"实时|工具.{0,6}成功|获取时[间刻]|查询状态", message))


def requested_reads(message: str) -> set[str]:
    if _NO_READ.search(message):
        return set()
    reads = set()
    if "电费" in message and _LOOKUP.search(message):
        reads.add("get_electricity_balance")
    if "记忆" in message and _LOOKUP.search(message) and not re.search(
        r"管理记忆|删除|清空|忘记|写入记忆|记住|移除", message
    ):
        reads.add("query_memories")
    if _PLACE.search(message):
        reads.add("find_campus_places")
    return reads


def status_lookups(message: str) -> list[tuple[str, dict]]:
    """Small, read-only requests can be answered without sending the payload to a model."""
    reads = requested_reads(message)
    if len(reads) != 1 or re.search(
        r"如何|怎么|为什么|创建|新建|修改|删除|清空|记住|忘记|课表|规划|天气|校园卡|"
        r"成绩|考试|预约|教室|待办|路线|导航|余额是多少|剩多少|引用|假如|假设|举例|翻译", message
    ):
        return []
    name = next(iter(reads))
    if name == "find_campus_places":
        if not re.search(r"正式名称|建筑全称|入口", message):
            return []
        terms = [m[0] for m in TEACHING_BUILDING.finditer(message)]
        if "图书馆" in message:
            terms.append("图书馆")
        return [(name, {"query": term}) for term in dict.fromkeys(terms)]
    if _STATUS.search(message) and re.search(r"只|仅|状态|是否成功|是否可用", message):
        return [(name, {})]
    return []


def status_answer(trace: ToolTrace) -> str:
    display = trace.display or present_tool_trace(trace, [])
    if trace.status != "success" or not isinstance(trace.result, dict):
        return f"{display.label}本轮未能核实，请稍后重试。"
    result = trace.result
    if trace.tool_name == "get_electricity_balance":
        status = result.get("data_status")
        if display.state == "success" and isinstance(status, dict):
            for source in display.evidence:
                if (source.source_id == "hduhelp:electricity" and source.status == "fresh"
                        and source.updated_at
                        and status.get("state") == "live" and not status.get("issue")):
                    at = source.updated_at.astimezone(timezone(timedelta(hours=8)))
                    return f"寝室电费本次查询成功，获取时间为北京时间 {at:%Y-%m-%d %H:%M:%S}。"
        if display.state in {"unavailable", "error", "empty"}:
            return display.summary
        return "本轮未能核实实时电费和获取时间。"
    if trace.tool_name == "query_memories":
        if result.get("available") is not True or display.state not in {"success", "empty"}:
            return "当前无法读取长期记忆，请在设置中核对开关。本轮无法确认偏好是否已保存。"
        return "长期记忆可用。" + display.summary
    items = result.get("items")
    if not isinstance(items, list) or not all(isinstance(p, dict) for p in items):
        return "本轮未取得可核对的地点资料。"
    # A confirmed personal map often uses the package alias as its display name.
    # Never merge distinct buildings just because they share the search term.
    references = [p for p in items if p.get("place_id")]
    if len(references) == 1:
        reference = references[0]
        if all(p is reference or p.get("name") in reference.get("aliases", []) for p in items):
            items = references
    if len(items) != 1 or not items[0].get("name"):
        return "未能唯一定位该地点，请补充校区和建筑名称。"
    item = items[0]
    text = f"地点资料显示，{trace.arguments.get('query', '该地点')}为{item['name']}。"
    selection = item.get("selection")
    if isinstance(selection, dict) and selection.get("name"):
        text += f"已选地点为{selection['name']}。"
    else:
        text += "具体入口尚未确认，请在校园导航页选择。"
    if item.get("open_hours"):
        text += f"参考时段为 {item['open_hours']}，现场开放情况未知。"
    return text


def _proposal_summary(traces: list[ToolTrace], pending: list[PendingAction]) -> str:
    lines = []
    latest = {t.tool_name: t.result for t in traces if t.status == "success"}
    overview = latest.get("get_planning")
    if isinstance(overview, dict) and type(overview.get("total_tasks")) is int:
        lines.append(f"本轮核对到 {overview['total_tasks']} 项已保存待办。")
    schedule = latest.get("get_schedule")
    if isinstance(schedule, dict) and isinstance(schedule.get("items"), list):
        lines.append(f"本轮查询时段内有 {len(schedule['items'])} 条已保存日程。")
    for action in pending:
        kind = "计划" if action.kind == "plan" else "待办"
        text = f"「{action.title}」{kind}提案已生成，尚未执行。"
        review_needed = any(r.state not in {"none", "accepted"} for r in action.course_reviews)
        if action.conflicts:
            text += f"发现 {len(action.conflicts)} 项冲突，请先调整。"
            text += "、".join(action.conflicts[:3])
        elif action.action == "create" and not action.warnings and not review_needed:
            text += "本轮提案未列出冲突。"
        if action.warnings or review_needed:
            text += "请核对卡片中的提醒和课内安排。"
        lines.append(text)
    lines.append("请核对确认卡片后再决定是否执行。")
    return "\n".join(lines)


def checked_answer(message: str, answer: str, traces: list[ToolTrace],
                   pending: list[PendingAction]) -> str:
    if pending and (any(p.conflicts for p in pending)
                    or _CONFLICT.search(answer) or _CONFLICT.search(message)):
        return _proposal_summary(traces, pending)
    latest = {t.tool_name: t for t in traces}
    for name in sorted(requested_reads(message)):
        trace = latest.get(name)
        if trace is None:
            if name == "query_memories" and "manage_memory" in latest:
                continue
            return "本轮没有取得对应的查询结果，无法确认当前状态或获取时间。"
        display = trace.display or present_tool_trace(trace, [])
        if name == "find_campus_places":
            if not isinstance(trace.result, dict) or not trace.result.get("items"):
                return "本轮未查到匹配的校园地点，无法确认名称和入口。"
        elif (display.state not in {"success", "empty"} or _STATUS.search(message)
              or name == "get_electricity_balance" and display.state == "empty"):
            return status_answer(trace)
    if not any(t.status == "success" for t in traces) and _CLAIM.search(answer):
        return "本轮没有取得有效的查询结果，无法核实当前数据。"
    return answer
