"""Convert tool results into small, deliberately non-sensitive display summaries."""

from __future__ import annotations

from datetime import UTC, date, datetime
from math import isfinite
from typing import Any

from pydantic import ValidationError

from .campus_data_status import ISSUE_MESSAGES, campus_data_status
from .evidence import data_evidence, safe_source_url
from .hduhelp_query import SnapshotQuery, precise_page_size
from .knowledge import (
    CAMPUS,
    SCHOOL,
    KnowledgeSearchResponse,
    KnowledgeService,
    coverage_evidence,
    reference_evidence,
)
from .route_presentation import route_failure
from .schemas import (
    CampusDataStatus,
    CampusRoute,
    DataEvidence,
    PendingAction,
    ToolDisplaySummary,
    ToolTrace,
)

_LABELS = {
    "get_schedule": "课表与事务",
    "get_weather": "校园天气",
    "search_campus_notices": "校园通知",
    "search_campus_knowledge": "官方参考资料",
    "find_campus_places": "校园地点",
    "plan_campus_route": "校园路线",
    "get_hduhelp_profile": "校园档案",
    "get_hduhelp_academics": "学业资料",
    "get_hduhelp_campus_life": "校园生活资料",
    "get_unused_classrooms": "空闲教室",
    "get_classroom_usage": "教室占用",
    "get_electricity_balance": "寝室电费",
    "propose_task_change": "待办提案",
    "propose_plan": "计划提案",
    "propose_plan_change": "计划修改提案",
    "get_planning": "计划与待办",
    "query_memories": "长期记忆",
    "manage_memory": "长期记忆",
    "resolve_memory_conflict": "长期记忆",
}

_SNAPSHOT_FIELDS = {
    "get_hduhelp_profile": ("identity", "person"),
    "get_hduhelp_academics": ("grades", "exams"),
    "get_hduhelp_campus_life": (
        "card_balance",
        "library_bookings",
        "library_attendance",
        "library_reading",
        "library_seat_reservations",
        "sunrun_overview",
        "sunrun_group",
        "sunrun_detail",
        "subscriptions",
    ),
}
_LIVE_RESOURCES = {
    "get_unused_classrooms": "classrooms",
    "get_classroom_usage": "classroom_usage",
    "get_electricity_balance": "electricity",
}


def _unverified(label: str) -> ToolDisplaySummary:
    return ToolDisplaySummary(label=label, state="unverified", summary="未获得可核验的结构化结果。")


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _finite_number(value: Any) -> bool:
    if type(value) not in {int, float}:
        return False
    try:
        return isfinite(value)
    except OverflowError:
        return False


def _positive_integer(value: Any) -> bool:
    return type(value) is int and value > 0


def _date_string(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _timestamp(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _snapshot_has_content(resource: str, data: dict | list) -> bool | None:
    """Inspect only known HDUHelp fields; None means an unrecognized shape."""
    if not data:
        return False
    collections = {
        "grades": (("grades", "courses", "items"), ("courseName", "name", "course", "score")),
        "exams": (("exams", "items", "data"), ("courseName", "course", "name", "examTime")),
        "library_bookings": (
            ("items", "bookings", "data"),
            ("seatName", "seat", "name", "startTime"),
        ),
        "library_seat_reservations": (
            ("items", "reservations", "data"),
            ("room", "roomName", "seatNo", "seat", "reserveDate"),
        ),
        "subscriptions": (("items", "subscriptions", "data"), ("name", "title", "enabled")),
    }
    recognized = False
    content = False
    if resource in collections:
        aliases, item_fields = collections[resource]
        rows = (
            data
            if isinstance(data, list)
            else next((data[key] for key in aliases if key in data), None)
        )
        if rows is not None:
            if not isinstance(rows, list):
                return None
            recognized = True
            for item in rows:
                if not isinstance(item, dict) or not any(
                    _nonempty_string(item.get(key))
                    or _finite_number(item.get(key))
                    or type(item.get(key)) is bool
                    for key in item_fields
                ):
                    return None
            content = bool(rows)
        if resource != "grades":
            return content if recognized else None
    if not isinstance(data, dict):
        return content if recognized else None
    text_fields = {
        "identity": (
            "id",
            "userId",
            "user_id",
            "openId",
            "open_id",
            "name",
            "nickname",
            "nickName",
            "status",
            "identityType",
            "identity_type",
        ),
        "person": (
            "unitName",
            "college",
            "department",
            "majorName",
            "major",
            "grade",
            "enrollmentYear",
            "staffStateName",
            "statusName",
            "status",
        ),
    }
    if resource in text_fields:
        for key in text_fields[resource]:
            if key not in data:
                continue
            recognized = True
            value = data[key]
            if value is None or value == "":
                continue
            if not _nonempty_string(value) and not _finite_number(value):
                return None
            content = True
        return content if recognized else None
    if resource == "library_attendance" and "stats" in data:
        data = data["stats"]
    elif resource == "library_reading" and "summary" in data:
        data = data["summary"]
    if not isinstance(data, dict):
        return None
    if resource == "library_reading" and data.get("hasRecord") is False:
        return False
    numeric_fields = {
        "grades": ("gpa",),
        "card_balance": ("balance", "amount"),
        "library_attendance": (
            "totalVisitCount",
            "visits",
            "count",
            "totalStayHours",
            "totalTime",
            "duration",
            "totalStayDays",
            "days",
        ),
        "library_reading": ("totalBooks", "borrowCount", "count", "unreturnedCount"),
        "sunrun_overview": ("validCount", "totalDistance"),
    }
    for key in numeric_fields.get(resource, ()):
        if key not in data:
            continue
        recognized = True
        value = data[key]
        if resource == "grades" and isinstance(value, dict):
            total = value.get("total")
            if not isinstance(total, dict) or not any(
                field in total for field in ("gradePointAverage", "gpa", "value")
            ):
                return None
            value = next(
                (total[field] for field in ("gradePointAverage", "gpa", "value") if field in total),
                None,
            )
        if value is None or value == "":
            continue
        if isinstance(value, str):
            try:
                value = float(value)
            except ValueError:
                return None
        if not _finite_number(value):
            return None
        content = True  # A reported zero balance or statistic remains valid data.
    return content if recognized else None


def _list_summary(name: str, result: Any, label: str) -> ToolDisplaySummary:
    if isinstance(result, dict):
        result = result.get("items")
    if not isinstance(result, list):
        return _unverified(label)
    for item in result:
        if not isinstance(item, dict):
            return _unverified(label)
        if name == "get_schedule":
            valid = (
                _nonempty_string(item.get("title"))
                and _date_string(item.get("date"))
                and isinstance(item.get("start"), str)
                and isinstance(item.get("end"), str)
            )
        elif name == "search_campus_notices":
            valid = (
                _nonempty_string(item.get("notice_id"))
                and _nonempty_string(item.get("title"))
                and isinstance(item.get("content"), str)
                and _timestamp(item.get("published_at"))
                and _nonempty_string(item.get("source"))
            )
        else:
            valid = (
                _nonempty_string(item.get("name"))
                and isinstance(item.get("category"), str)
                and (item.get("open") is None or type(item.get("open")) is bool)
            )
        if not valid:
            return _unverified(label)
    if not result:
        empty_text = {
            "get_schedule": "该查询范围未查到课程或事务。",
            "search_campus_notices": "未查到匹配的校园通知。",
            "find_campus_places": "未查到匹配的校园地点。",
        }
        return ToolDisplaySummary(label=label, state="empty", summary=empty_text[name])
    summary = {
        "get_schedule": f"返回 {len(result)} 条课程或事务记录。",
        "search_campus_notices": f"返回 {len(result)} 条校园通知，请留意适用日期。",
        "find_campus_places": f"返回 {len(result)} 个校园地点，开放状态以现场为准。",
    }
    return ToolDisplaySummary(label=label, state="success", summary=summary[name])


def _precise_snapshot_summary(name: str, result: dict, label: str) -> ToolDisplaySummary:
    metadata = result.get("query")
    if not isinstance(metadata, dict) or not isinstance(metadata.get("filters"), dict):
        return _unverified(label)
    if metadata.get("scope") != "synced_snapshot" or metadata.get("upstream_complete") is not None:
        return _unverified(label)
    try:
        query = SnapshotQuery(resource=metadata.get("resource"), limit=metadata.get("limit"),
                              offset=metadata.get("offset"), **metadata["filters"])
        query.validate(_SNAPSHOT_FIELDS[name])
    except (ValueError, TypeError):
        return _unverified(label)
    snapshot = result.get(query.resource)
    if not isinstance(snapshot, dict) or snapshot.get("resource") != query.resource:
        return _unverified(label)
    status = metadata.get("status")
    if status == "unavailable" and snapshot.get("needs_sync") is True:
        return ToolDisplaySummary(label=label, state="unavailable",
                                  summary="暂无可用的已同步资料，请先连接并同步。")
    if status == "unsupported" and snapshot.get("data") is None:
        return ToolDisplaySummary(label=label, state="unverified",
                                  summary="资料字段或结构不支持本次精确筛选，未返回未经筛选的明细。")
    source_count = metadata.get("source_items")
    total = metadata.get("matched_total")
    returned = metadata.get("returned")
    unknown = metadata.get("unfilterable_count")
    missing = metadata.get("missing_fields")
    if (status not in {"ready", "empty", "partial"}
            or snapshot.get("needs_sync") is not False
            or not _timestamp(snapshot.get("synced_at"))
            or any(type(value) is not int or value < 0
                   for value in (source_count, total, returned, unknown))
            or total + unknown > source_count
            or returned > min(query.limit, max(0, total - query.offset))
            or precise_page_size(query.resource, snapshot.get("data")) != returned
            or metadata.get("filter_complete") is not (unknown == 0)
            or not isinstance(missing, dict)
            or bool(missing) != bool(unknown)
            or any(key not in {"semester", "date", "keyword"}
                   or type(value) is not int or not 1 <= value <= unknown
                   for key, value in missing.items())):
        return _unverified(label)
    more = query.offset + returned < total
    size_limited = metadata.get("page_limited_by_size")
    if (type(size_limited) is not bool
            or (size_limited and (not returned or not more or returned >= query.limit))
            or (not size_limited and returned != min(query.limit, max(0, total - query.offset)))
            or metadata.get("has_more") is not more
            or metadata.get("next_offset") != (query.offset + returned if more else None)
            or (status == "partial") != bool(unknown)
            or (status == "ready" and not returned)
            or (status == "empty" and returned)):
        return _unverified(label)
    if unknown:
        return ToolDisplaySummary(label=label, state="unverified", summary=(
            f"已读取快照本页 {returned} 条；另有 {unknown} 条无法筛选，结果不完整。"
        ))
    if not returned:
        return ToolDisplaySummary(label=label, state="empty", summary=(
            f"已同步快照本页无记录，已知匹配 {total} 条；不代表上游没有记录。"
        ))
    return ToolDisplaySummary(label=label, state="success", summary=(
        f"已读取快照本页 {returned} 条，已知匹配 {total} 条"
        + ("，可继续分页" if more else "") + "；不代表上游全部历史。"
    ))


def _snapshot_summary(name: str, result: dict, label: str) -> ToolDisplaySummary:
    if result.get("connected") is False:
        return ToolDisplaySummary(
            label=label, state="unavailable", summary="校园数据源尚未连接或配置。"
        )
    fields = _SNAPSHOT_FIELDS[name]
    if result.get("connected") is not True or not any(key in result for key in fields):
        return _unverified(label)
    if "query" in result:
        return _precise_snapshot_summary(name, result, label)
    count = 0
    for key in fields:
        snapshot = result.get(key)
        if snapshot is None:
            continue
        if isinstance(snapshot, dict) and snapshot.get("needs_sync") is True:
            if snapshot.get("data") is not None:
                return _unverified(label)
            continue
        if (
            not isinstance(snapshot, dict)
            or snapshot.get("resource") != key
            or not _timestamp(snapshot.get("synced_at"))
            or not isinstance(snapshot.get("data"), dict | list)
        ):
            return _unverified(label)
        has_content = _snapshot_has_content(key, snapshot["data"])
        if has_content is None:
            return _unverified(label)
        if has_content:
            count += 1
    if count == 0:
        return ToolDisplaySummary(
            label=label, state="empty", summary="已连接，但暂无可用的已同步资料。"
        )
    return ToolDisplaySummary(
        label=label, state="success", summary=f"返回 {count} 类已同步资料，摘要不展示个人明细。"
    )


def _live_summary(name: str, result: dict, label: str) -> ToolDisplaySummary:
    if result.get("available") is False:
        return ToolDisplaySummary(
            label=label, state="unavailable", summary="校园实时服务暂不可用。"
        )
    if result.get("available") is not True:
        return _unverified(label)
    if name == "get_electricity_balance":
        if result.get("bound") is False:
            return ToolDisplaySummary(
                label=label, state="unavailable", summary="尚未绑定寝室电表。"
            )
        if result.get("bound") is not True or "balance" not in result:
            return _unverified(label)
        if result["balance"] is None:
            return ToolDisplaySummary(label=label, state="empty", summary="暂未取得电费余额。")
        if not _finite_number(result["balance"]):
            return _unverified(label)
        return ToolDisplaySummary(
            label=label, state="success", summary="已取得电费数据，摘要不展示余额及房间信息。"
        )
    rows = result.get("classrooms" if name == "get_unused_classrooms" else "usage")
    if not isinstance(rows, list):
        return _unverified(label)
    for item in rows:
        if not isinstance(item, dict):
            return _unverified(label)
        if name == "get_unused_classrooms":
            valid = _nonempty_string(item.get("location_id")) and _nonempty_string(
                item.get("location_name")
            )
        else:
            valid = (
                _nonempty_string(item.get("course_name"))
                and _positive_integer(item.get("week"))
                and _positive_integer(item.get("weekday"))
                and item["weekday"] <= 7
                and _positive_integer(item.get("section"))
            )
        if not valid:
            return _unverified(label)
    if name == "get_unused_classrooms" and result.get("scan_complete") is False:
        return ToolDisplaySummary(
            label=label, state="success" if rows else "empty",
            summary=f"仅查阅部分记录，返回 {len(rows)} 间教室。可按楼栋或节次缩小范围。",
        )
    if not rows:
        text = "该条件下未查到空闲教室。" if name == "get_unused_classrooms" else "未返回占用记录。"
        return ToolDisplaySummary(label=label, state="empty", summary=text)
    text = (
        f"返回 {len(rows)} 间教室。"
        if name == "get_unused_classrooms"
        else f"返回 {len(rows)} 条占用记录。"
    )
    return ToolDisplaySummary(label=label, state="success", summary=text)


def _proposal_summary(
    name: str, result: dict, pending_actions: list[PendingAction], label: str
) -> ToolDisplaySummary:
    if result.get("status") != "pending" or not _nonempty_string(result.get("proposal_id")):
        return _unverified(label)
    try:
        proposal = PendingAction.model_validate(result)
    except ValidationError:
        return _unverified(label)
    kind = "plan" if name in {"propose_plan", "propose_plan_change"} else "task"
    matched = next(
        (
            action
            for action in pending_actions
            if action.proposal_id == proposal.proposal_id
            and action.kind == kind
            and action.action == proposal.action
            and action.status == "pending"
        ),
        None,
    )
    if proposal.kind != kind or proposal.status != "pending" or matched is None:
        return _unverified(label)
    text = "已生成提案，等待你确认；尚未写入任务。"
    if matched.conflicts:
        text += f"请先查看 {len(matched.conflicts)} 项冲突。"
    return ToolDisplaySummary(label=label, state="pending", summary=text)


def _present_content(trace: ToolTrace, pending_actions: list[PendingAction]) -> ToolDisplaySummary:
    """Summarize known shapes; never copy arbitrary result, argument or error strings."""
    name = trace.tool_name
    label = _LABELS.get(name, "其他工具")
    if trace.status == "error":
        return ToolDisplaySummary(
            label=label, state="error", summary="本次工具调用失败，未获得可用结果。"
        )
    if name not in _LABELS:
        return _unverified(label)
    result = trace.result
    if name in {"get_schedule", "search_campus_notices", "find_campus_places"}:
        return _list_summary(name, result, label)
    if not isinstance(result, dict):
        return _unverified(label)
    if name in _SNAPSHOT_FIELDS:
        return _snapshot_summary(name, result, label)
    if name in _LIVE_RESOURCES:
        return _live_summary(name, result, label)
    if name in {"propose_task_change", "propose_plan", "propose_plan_change"}:
        return _proposal_summary(name, result, pending_actions, label)
    if name == "get_planning":
        from .schemas import PlanningOverview

        try:
            if not isinstance(result.get("tasks"), list) or not isinstance(
                result.get("plans"), list
            ):
                return _unverified(label)
            overview = PlanningOverview.model_validate(result)
        except ValidationError:
            return _unverified(label)
        query = result.get("query")
        if isinstance(query, dict) and query.get("scope") == "tasks_only":
            return ToolDisplaySummary(
                label=label, state="success" if overview.tasks else "empty",
                summary=f"匹配 {len(overview.tasks)} 项待办，账号共 {overview.total_tasks} 项。",
            )
        return ToolDisplaySummary(
            label=label,
            state="success" if overview.tasks or overview.plans else "empty",
            summary=(
                f"返回 {len(overview.plans)} 项计划、{len(overview.tasks)} 项待办，可按 ID 核对。"
            ),
        )
    if name == "plan_campus_route":
        if result.get("available") is False:
            return ToolDisplaySummary(
                label=label, state="unavailable",
                summary=route_failure(result.get("code", "MAP_UPSTREAM_ERROR"))["message"],
            )
        if type(result.get("total_minutes")) is not int:
            return _unverified(label)
        try:
            route = CampusRoute.model_validate(result)
        except ValidationError:
            return _unverified(label)
        return ToolDisplaySummary(
            label=label,
            state="success",
            summary=(f"百度步行路线：约 {route.distance_meters} 米，"
                     f"预计 {route.total_minutes} 分钟。"
                     if route.provider == "baidu" else
                     f"已生成历史参考路线，步行约 {route.total_minutes} 分钟；时间和距离为估算。"),
        )
    if name == "get_weather":
        if result.get("available") is False:
            return ToolDisplaySummary(
                label=label, state="unavailable", summary="暂未取得可用的当前天气预报。"
            )
        low, high = result.get("temperature_min_c"), result.get("temperature_max_c")
        probability = result.get("precipitation_probability")
        if (
            result.get("available") is not True
            or not _date_string(result.get("date"))
            or not _nonempty_string(result.get("condition"))
            or not _nonempty_string(result.get("location_label"))
            or not _finite_number(low)
            or not _finite_number(high)
            or low > high
            or (
                probability is not None
                and (not _finite_number(probability) or not 0 <= probability <= 100)
            )
        ):
            return _unverified(label)
        return ToolDisplaySummary(
            label=label, state="success", summary="已取得城市级天气预报，不能视为校内实时实测。"
        )
    return _unverified(label)


def _source_records(result: Any) -> list[DataEvidence]:
    """Read only the explicit metadata envelope, never tool arguments/personal fields."""
    if not isinstance(result, dict) or not isinstance(result.get("evidence"), list):
        return []
    records: dict[str, DataEvidence] = {}
    for raw in result["evidence"][:20]:
        if not isinstance(raw, dict):
            continue
        try:
            item = DataEvidence.model_validate(raw)
        except ValidationError:
            continue
        if (
            not item.source_id.strip()
            or len(item.source_id) > 128
            or not item.label.strip()
            or len(item.label) > 120
            or len(item.note) > 1000
        ):
            continue
        item.url = safe_source_url(item.url)
        if item.expires_at is not None:
            if item.expires_at.tzinfo is None:
                item.status = "unverified"
            elif item.expires_at <= datetime.now(UTC) and item.status == "fresh":
                item.status = "stale"
        if (
            item.kind == "remote"
            and item.status == "fresh"
            and (item.updated_at is None or item.updated_at.tzinfo is None)
        ):
            item.status = "unverified"
        if item.kind in {"reference", "demo"} and item.status == "fresh":
            item.status = "unverified"
        records[item.source_id] = item
    return list(records.values())


def _campus_status_note(trace: ToolTrace, source: DataEvidence) -> str | None:
    resource = source.source_id.removeprefix("hduhelp:")
    result = trace.result
    if (
        source.kind != "remote"
        or not source.source_id.startswith("hduhelp:")
        or not isinstance(result, dict)
    ):
        return None
    if trace.tool_name in _SNAPSHOT_FIELDS and resource in _SNAPSHOT_FIELDS[trace.tool_name]:
        snapshot = result.get(resource)
    elif _LIVE_RESOURCES.get(trace.tool_name) == resource:
        snapshot = result
    else:
        return None
    if not isinstance(snapshot, dict):
        return None
    try:
        status = CampusDataStatus.model_validate(snapshot.get("data_status"))
    except ValidationError:
        return None
    # Generate the user-visible text from known states. Do not copy a result's
    # arbitrary message or interpolate provider diagnostics into the summary.
    if status.state == "unavailable":
        message = campus_data_status(resource, issue=status.issue).message
        if "refresh_state" in snapshot:
            return message + " 本轮未使用旧缓存。"
        return message
    stamp = source.updated_at if source.status != "unverified" else ""
    return campus_data_status(
        resource, stamp, issue=status.issue, live=status.state == "live"
    ).message


def _memory_display(trace: ToolTrace) -> ToolDisplaySummary:
    """Local memory receipts have their own authority, unrelated to campus evidence."""
    label = "长期记忆"
    if trace.status == "error":
        return ToolDisplaySummary(label=label, state="error",
                                  summary="记忆操作未完成，请核对当前记录。")
    result = trace.result
    if not isinstance(result, dict) or type(result.get("revision")) is not int:
        return _unverified(label)
    if trace.tool_name == "query_memories":
        if result.get("available") is False:
            return ToolDisplaySummary(label=label, state="unavailable",
                                      summary="当前对话未能读取长期记忆。")
        if (not isinstance(result.get("items"), list)
                or type(result.get("matched_total")) is not int):
            return _unverified(label)
        count = len(result["items"])
        return ToolDisplaySummary(label=label, state="success" if count else "empty",
            summary=f"已读取 {count} 条匹配的记忆，共 {result['matched_total']} 条符合查询条件。")
    status = result.get("status")
    if result.get("memory_operation") is not True or status not in {
        "applied", "pending", "unchanged", "conflict", "rejected"
    }:
        return _unverified(label)
    if status == "applied":
        messages = {"create": "长期记忆已新增。", "update": "长期记忆已更新。",
                    "delete": "指定长期记忆已删除。", "clear": "长期记忆已清空。"}
        summary = messages.get(result.get("action"), "记忆变更已处理，请核对当前记录。")
    else:
        summary = {"pending": "记忆变更待你确认，确认前不生效。",
                   "unchanged": "记忆无需重复修改，已保留当前记录。",
                   "conflict": "记忆已变化，本次未覆盖；请刷新后核对。",
                   "rejected": "未执行记忆操作，请核对要求或选择准确记录。"}[status]
    state = "success" if status in {"applied", "unchanged"} else (
        "pending" if status == "pending" else "unavailable")
    return ToolDisplaySummary(label=label, state=state, summary=summary)


def present_tool_trace(
    trace: ToolTrace, pending_actions: list[PendingAction]
) -> ToolDisplaySummary:
    if trace.tool_name in {"query_memories", "manage_memory", "resolve_memory_conflict"}:
        return _memory_display(trace)
    display = _present_content(trace, pending_actions)
    if trace.tool_name == "search_campus_knowledge":
        # Check results against the configured corpus before displaying citations.
        # Queries and raw result messages never enter the summary.
        if trace.status == "error":
            return display
        try:
            result = KnowledgeSearchResponse.model_validate(trace.result)
            knowledge = KnowledgeService()
            if any(hit != knowledge.source(hit.source_id, SCHOOL, CAMPUS) for hit in result.hits):
                return _unverified(display.label)
            expected = (
                [reference_evidence(hit) for hit in result.hits]
                if result.hits else [coverage_evidence()]
            )
            if result.evidence != expected:
                return _unverified(display.label)
        except (ValidationError, TypeError, ValueError):
            return _unverified(display.label)
        return ToolDisplaySummary(
            label=display.label,
            state="success" if result.hits else (
                "unavailable" if result.status == "unsupported" else "empty"
            ),
            summary=(f"找到 {len(result.hits)} 条已核对的官方静态参考资料；不代表实时状态。"
                     if result.hits else (
                         "当前学校或校区尚无已核对的参考资料。" if result.status == "unsupported"
                         else "已核对资料中未找到依据；不能据此推断学校没有相关规定。"
                     )),
            evidence=expected,
        )
    if trace.tool_name.startswith("propose_"):
        return display
    evidence = _source_records(trace.result)
    display.evidence = evidence or [
        data_evidence(
            "tool:unverified",
            "来源未核验",
            "reference",
            "unverified",
            note="该结果没有提供可核验的来源和获取时间。",
        )
    ]
    if trace.status == "error":
        return display
    if not evidence:
        if display.state not in {"error", "unavailable"}:
            display.state = "unverified"
        display.summary += " 来源与获取时间未核验。"
        return display
    states = {item.status for item in evidence}
    if any(item.kind == "demo" for item in evidence):
        display.state = "demo"
        display.summary = "包含演示数据，不能作为当前事实依据。"
    elif states == {"error"}:
        display.state = "error"
        display.summary = "本次数据源查询失败，未获得可用的当前结果。"
        if trace.tool_name in _SNAPSHOT_FIELDS and isinstance(trace.result, dict):
            # Read receipts from before data_status still carry refresh_state.
            for key in _SNAPSHOT_FIELDS[trace.tool_name]:
                snapshot = trace.result.get(key)
                if (isinstance(snapshot, dict) and snapshot.get("needs_sync") is True
                        and snapshot.get("data") is None):
                    reason = snapshot.get("refresh_state")
                    issue = "upstream_error" if reason == "failed" else reason
                    if isinstance(issue, str) and issue in ISSUE_MESSAGES:
                        display.summary = ISSUE_MESSAGES[issue]
                        break
    elif states == {"missing"}:
        display.state = "unavailable"
        display.summary = "数据源尚未配置或接入，不能据空结果推断没有记录。"
    elif "stale" in states:
        display.state = "unverified"
        display.summary = "包含已过期资料，请重新同步；不能作为当前事实。"
    elif "missing" in states and display.state == "empty":
        display.state = "unavailable"
        display.summary = "部分数据源缺失，不能据空结果推断没有课程或记录。"
    elif states != {"fresh"}:
        display.state = "unverified"
        display.summary += " 部分来源缺失或未经实时核验，请查看来源说明。"
    if len(evidence) == 1:
        status_note = _campus_status_note(trace, evidence[0])
        if status_note:
            if states == {"fresh"}:
                display.summary += " " + status_note
            elif states <= {"stale", "error", "missing", "unverified"}:
                display.summary = status_note + " 暂无可核验的当前结果。"
    return display
