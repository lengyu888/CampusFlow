from __future__ import annotations

import asyncio
import json
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from datetime import date as date_type
from typing import TYPE_CHECKING, Annotated

from langchain_core.tools import BaseTool, StructuredTool, tool
from pydantic import BaseModel, Field

from .accounts import AccountStore
from .baidu_maps import BaiduMapsError
from .campus_data_status import (
    campus_data_issue,
    campus_data_status,
    campus_resource_issue,
    campus_status_evidence,
)
from .campus_services import (
    UNVERIFIED_BUILDING,
    building_name,
    classroom_code,
    classroom_items,
    classroom_usage_items,
    electricity_overview,
)
from .evidence import campus_supported, data_evidence
from .hduhelp import HDUHelpError
from .hduhelp_access import HDUHelpAccess
from .hduhelp_query import (
    ACADEMIC_RESOURCES,
    CAMPUS_LIFE_RESOURCES,
    SnapshotQuery,
    select_snapshot,
)
from .hduhelp_refresh import CURRENT_HDU_TURN, snapshot_resources
from .key_vault import ApiKeyVault
from .knowledge import KnowledgeService
from .planning_time import check_start
from .route_presentation import failed_walk, route_failure, route_model_receipt
from .schemas import CampusDataIssue, CampusDataStatus, PlanEditRequest, PlanningActionRequest
from .store import CampusStore
from .timetable_service import TimetableService

if TYPE_CHECKING:
    from .memory_service import MemoryService
    from .weather import WeatherService

CURRENT_USER_ID: ContextVar[str] = ContextVar("campusflow_user_id", default="demo-student")


class PlanTaskInput(BaseModel):
    title: str = Field(min_length=1, max_length=120, description="待办标题")
    start_at: datetime | None = Field(
        default=None,
        description="开始时间，ISO 8601 格式，例如 2026-10-05T10:00:00+08:00",
    )
    end_at: datetime | None = Field(
        default=None,
        description="结束时间，ISO 8601 格式，例如 2026-10-05T11:30:00+08:00",
    )
    reminder_minutes: int | None = Field(
        default=None,
        ge=0,
        le=10080,
        description="提前提醒的分钟数，例如提前 10 分钟填写 10",
    )
    location: str | None = Field(default=None, max_length=120, description="执行地点")


class PlanMilestoneInput(BaseModel):
    title: str = Field(min_length=1, max_length=120, description="里程碑标题")
    due_at: datetime | None = Field(
        default=None,
        description="里程碑截止时间，ISO 8601 格式",
    )
    tasks: list[PlanTaskInput] = Field(
        min_length=1,
        max_length=12,
        description="该里程碑下的待办列表",
    )


def build_tools(
    store: CampusStore,
    allowed_tool_names: set[str] | None = None,
    hduhelp_store: AccountStore | None = None,
    credential_vault: ApiKeyVault | None = None,
    hduhelp_access: HDUHelpAccess | None = None,
    weather_service: WeatherService | None = None,
    knowledge_service: KnowledgeService | None = None,
    refresh_coordinator=None,
    memory_service: MemoryService | None = None,
    planning_floor: datetime | None = None,
) -> list[BaseTool]:
    knowledge = knowledge_service or KnowledgeService()
    def profile():
        if hduhelp_store is not None:
            try:
                return hduhelp_store.get_user(CURRENT_USER_ID.get())
            except KeyError:
                pass
        return None

    def static_campus_available() -> bool:
        user = profile()
        return user is not None and campus_supported(user.school or "", user.campus or "")

    def refresh_saved_context() -> None:
        if hduhelp_store is None:
            return
        try:
            timetable, campus_map = hduhelp_store.get_context(CURRENT_USER_ID.get())
        except KeyError:
            return
        store.set_user_context(CURRENT_USER_ID.get(), timetable=timetable, campus_map=campus_map)

    def missing_source(source_id: str, label: str, note: str, *, status="missing") -> list[dict]:
        return [
            data_evidence(source_id, label, "remote", status, note=note).model_dump(mode="json")
        ]

    def campus_metadata(resource: str, status: CampusDataStatus) -> dict:
        return {
            "data_status": status.model_dump(mode="json"),
            "evidence": [campus_status_evidence(resource, status).model_dump(mode="json")],
        }

    def live_failure(resource: str, issue: CampusDataIssue = "upstream_error") -> dict:
        status = campus_data_status(resource, issue=issue)
        return {
            "available": False,
            "message": status.message,
            **campus_metadata(resource, status),
        }

    def live_metadata(resource: str) -> dict:
        return campus_metadata(resource, campus_data_status(resource, datetime.now(UTC), live=True))

    def hduhelp_connected() -> bool:
        return (
            hduhelp_store is not None
            and credential_vault is not None
            and hduhelp_store.get_hduhelp_status(CURRENT_USER_ID.get())["configured"]
        )

    def hduhelp_resource(name: str, *, connected: bool) -> dict:
        turn = CURRENT_HDU_TURN.get()
        if turn is not None:
            return turn.snapshot(CURRENT_USER_ID.get(), name)
        user_id = CURRENT_USER_ID.get()
        snapshot = None
        issue: CampusDataIssue | None = "not_connected"
        if connected:
            snapshot = hduhelp_store.get_hduhelp_resource(user_id, name)
            issue = campus_resource_issue(hduhelp_store, user_id, name)
        synced_at = snapshot["synced_at"] if snapshot is not None else None
        status = campus_data_status(name, synced_at, issue=issue)
        data = None
        # Preserve the cache-only path's TTL policy. Do not decrypt expired,
        # unverified, or disconnected snapshots for model context.
        if snapshot is not None and status.state == "cached":
            try:
                saved = json.loads(credential_vault.decrypt(snapshot["encrypted_data"]))
                if not isinstance(saved, dict | list):
                    raise ValueError("unsupported snapshot shape")
                data = saved
            except (ValueError, TypeError):
                status = campus_data_status(name, synced_at, issue="cache_unreadable")
        return {
            "resource": name,
            "data": data,
            "synced_at": synced_at,
            "needs_sync": data is None,
            **campus_metadata(name, status),
        }

    def hduhelp_group(names: list[str]) -> dict:
        connected = hduhelp_connected()
        snapshots = {name: hduhelp_resource(name, connected=connected) for name in names}
        return {
            "connected": connected,
            **snapshots,
            "evidence": [item for value in snapshots.values() for item in value["evidence"]],
        }

    def hduhelp_selection(
        allowed: tuple[str, ...], resource: str | None, semester: str | None,
        start_date: str | None, end_date: str | None, keyword: str | None,
        limit: int, offset: int,
    ) -> dict:
        if resource is None:
            if any(value is not None for value in (semester, start_date, end_date, keyword)) or (
                limit != 10 or offset != 0
            ):
                raise ValueError("resource is required when filtering or paginating")
            return hduhelp_group(list(allowed))
        query = SnapshotQuery(resource, semester, start_date, end_date, keyword, limit, offset)
        query.validate(allowed)
        connected = hduhelp_connected()
        snapshot, metadata = select_snapshot(
            hduhelp_resource(resource, connected=connected), query,
        )
        return {"connected": connected, "query": metadata, resource: snapshot,
                "evidence": snapshot["evidence"]}

    @tool
    def get_schedule(
        date: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict:
        """查询当前学生的课程和已确认事务。

        单日查询只传 date（YYYY-MM-DD）；“近期、本周”等范围查询传 start_date 和
        end_date（均为 YYYY-MM-DD）。不要把“今天、明天、近期”等中文相对时间直接传入。
        """
        if date and (start_date or end_date):
            raise ValueError("date cannot be combined with start_date or end_date")
        if date:
            start = end = _parse_schedule_date(date, "date")
        else:
            if not start_date or not end_date:
                raise ValueError("provide date, or both start_date and end_date")
            start = _parse_schedule_date(start_date, "start_date")
            end = _parse_schedule_date(end_date, "end_date")
        if end < start:
            raise ValueError("end_date must not be earlier than start_date")
        if (end - start).days > 31:
            raise ValueError("schedule range cannot exceed 32 days")

        result: list[dict[str, str]] = []
        user_id = CURRENT_USER_ID.get()
        if hduhelp_store is not None:
            # The snapshot reads content and provenance in the same SQLite SELECT.
            # Do not combine an in-memory old timetable with newly saved metadata.
            snapshot = TimetableService(hduhelp_store, store).snapshot(user_id)
            course_source = snapshot.evidence[0]
            result.extend(
                {
                    "date": item.date.isoformat(),
                    "title": item.title,
                    "start": item.start_time,
                    "end": item.end_time,
                    "location": item.location,
                    "teacher": item.teacher,
                    "source": "用户确认的课表",
                }
                for item in snapshot.entries
                if start <= item.date <= end
            )
            for task in store.list_tasks(user_id):
                if task.start_at is None:
                    continue
                begins = store._campus_local(task.start_at)
                if start <= begins.date() <= end:
                    ends = store._campus_local(task.end_at) if task.end_at else None
                    result.append(
                        {
                            "date": begins.date().isoformat(),
                            "task_id": task.task_id,
                            "status": task.status,
                            "title": task.title,
                            "start": begins.strftime("%H:%M"),
                            "end": ends.strftime("%H:%M") if ends else "",
                            "location": task.location or "",
                            "teacher": "",
                            "source": "已确认事务",
                        }
                    )
            user = profile()
            has_timetable = (
                bool(snapshot.entries)
                or course_source.updated_at is not None
                or (user is not None and user.onboarding_complete)
            )
        else:
            current = start
            while current <= end:
                date_key = current.isoformat()
                result.extend(
                    {"date": date_key, **item} for item in store.get_schedule(user_id, date_key)
                )
                current += timedelta(days=1)
            has_timetable = user_id in store._user_schedules
            course_source = data_evidence(
                "timetable:user",
                "用户保存的课表",
                "user",
                "unverified",
                note="来自当前账号保存的课程；未记录原始保存时间，非实时教务数据。",
            )
        result.sort(key=lambda item: (item["date"], item["start"]))
        if not has_timetable:
            course_source.status = "missing"
            course_source.note = "尚未确认课表，不能据空集推断无课。"
        return {
            "items": result,
            "evidence": [
                course_source.model_dump(mode="json"),
                data_evidence(
                    "user:planning",
                    "已确认的计划与待办",
                    "user",
                    "fresh",
                    note="本次读取当前账号已保存的事务；不是学校教务信息。",
                ).model_dump(mode="json"),
            ],
        }

    @tool
    async def get_weather(date: str) -> dict:
        """查询指定日期的城市级天气预报。检查 available 与 evidence，不能用过期预报推断当前天气。"""
        if weather_service is None:
            return store.get_weather(date)
        user = profile()
        result = await weather_service.forecast(
            date,
            user.school or "" if user else "",
            user.campus or "" if user else "",
        )
        return result.model_dump(mode="json")

    @tool
    def search_campus_notices(keyword: str = "") -> dict:
        """查询校园参考通知。当前未接入官方通知源，空结果不等于学校没有公告。"""
        return {
            "items": store.search_notices(keyword) if static_campus_available() else [],
            "evidence": missing_source(
                "campus:notices",
                "学校官方通知",
                "当前尚未接入学校官方通知源，演示通知不会用于真实查询。",
            ),
        }

    @tool
    def search_campus_knowledge(query: Annotated[str, Field(min_length=1, max_length=200)]) -> dict:
        """检索当前账号校区已核对的校方参考资料。

        只作静态参考：命中时引用 [title·section]，有原文链接时附链接，附件注明文件名与页码或章节。
        涉及学期通知时按命中资料标注的学期、适用人群和时间回答。
        missing/unsupported 时明确缺少依据。不能据此回答实时座位、开放或个人数据。
        """
        user = profile()
        return knowledge.search(
            query, user.school or "" if user else "", user.campus or "" if user else ""
        ).model_dump(mode="json")

    @tool
    def find_campus_places(query: str, origin: str = "") -> dict:
        """查询校园地点与参考开放信息，例如图书馆、自习室、快递站。

        origin 可填写出发地点名称或别名；需要道路距离和步行耗时时，
        使用 plan_campus_route 查询百度步行规划，不推断地点列表中缺失的分钟数。
        """
        refresh_saved_context()
        supported = static_campus_available()
        items = store.find_places(query, CURRENT_USER_ID.get(), origin, include_reference=supported)
        evidence = [item for place in items for item in place.get("evidence", [])]
        if not evidence:
            evidence = [
                item.model_dump(mode="json") for item in store._campus_data.reference_evidence()
            ]
            if not supported:
                evidence = missing_source(
                    "campus:places",
                    "当前校区地点数据",
                    "当前校区没有参考数据，仅可查询用户自己保存的地点。",
                )
        # Keep result metadata bounded even when many places share the same source.
        unique = {item["source_id"]: item for item in evidence}
        return {"items": items, "evidence": list(unique.values())}

    def lookup_campus_route(
        origin: str, destination: str, *, deadline: float
    ) -> tuple[dict, dict | None]:
        if not static_campus_available():
            return {
                "available": False,
                "message": "当前校区尚未提供校园路线，请核对学校与校区设置。",
                "evidence": missing_source(
                    "campus:route",
                    "当前校区路线数据",
                    "该校区尚无参考路线，请核对学校与校区设置。",
                ),
            }, None
        try:
            route = store.plan_campus_route(
                origin, destination, user_id=CURRENT_USER_ID.get(), deadline=deadline)
        except BaiduMapsError as exc:
            return failed_walk(exc.code, store._campus_data, origin, destination), None
        except KeyError:
            return route_failure("MAP_PLACE_UNRESOLVED"), None
        data = route.model_dump(mode="json")
        receipt = route_model_receipt(data)
        if receipt is None:
            return route_failure("MAP_UPSTREAM_ERROR"), None
        return receipt, data

    def plan_campus_route(origin: str, destination: str) -> tuple[dict, dict | None]:
        """查询百度地图的校园步行路线，返回距离、预计耗时与分段指引。

        当用户询问“从哪里到哪里怎么走”、导航、拿快递路线或明确要求地图路线时调用。
        origin 和 destination 使用校园建筑、校门或生活服务地点名称，可使用简称。
        若提示入口待确认，请用户在校园导航页选择并确认具体地点后重试。
        """
        return lookup_campus_route(origin, destination, deadline=store.campus_route_deadline())

    async def plan_campus_route_async(origin: str, destination: str) -> tuple[dict, dict | None]:
        deadline = store.campus_route_deadline()
        return await asyncio.to_thread(lookup_campus_route, origin, destination, deadline=deadline)

    @tool
    def get_hduhelp_profile() -> dict:
        """读取当前用户已授权的 HDUHelp 身份与学籍；对话按配置自动更新。"""
        return hduhelp_group(["identity", "person"])

    @tool
    def get_hduhelp_academics(
        resource: str | None = None, semester: str | None = None,
        start_date: str | None = None, end_date: str | None = None, keyword: str | None = None,
        limit: Annotated[int, Field(strict=True, ge=1, le=20)] = 10,
        offset: Annotated[int, Field(strict=True, ge=0, le=100000)] = 0,
    ) -> dict:
        """查成绩/GPA或考试；对话按配置更新，优先指定 resource=grades/exams。

        semester 精确匹配原文，日期范围两端均填 YYYY-MM-DD；keyword 匹配已知名称字段。
        query 描述快照范围、未能筛选记录与后续页，不等于上游全量。无参数兼容旧整组查询。
        """
        return hduhelp_selection(ACADEMIC_RESOURCES, resource, semester, start_date, end_date,
                                keyword, limit, offset)

    @tool
    def get_hduhelp_campus_life(
        resource: str | None = None, semester: str | None = None,
        start_date: str | None = None, end_date: str | None = None, keyword: str | None = None,
        limit: Annotated[int, Field(strict=True, ge=1, le=20)] = 10,
        offset: Annotated[int, Field(strict=True, ge=0, le=100000)] = 0,
    ) -> dict:
        """查校园生活；对话按配置更新，优先指定一项 resource 并按需分页。

        resource: card_balance/library_bookings/library_attendance/library_reading/
        library_seat_reservations/sunrun_overview/sunrun_group/sunrun_detail/subscriptions。
        筛选与分页同学业工具；摘要通常不能按日期/学期过滤，须检查 query 状态与缺失说明。
        无参数兼容整组查询；本轮分页复用固定快照，不代表上游全部历史。
        """
        return hduhelp_selection(CAMPUS_LIFE_RESOURCES, resource, semester, start_date, end_date,
                                keyword, limit, offset)

    @tool
    async def get_unused_classrooms(
        building_id: str | None = None,
        week: int | None = None,
        weekday: int | None = None,
        sections: list[int] | None = None,
        limit: int = 20,
    ) -> dict:
        """实时查询 HDUHelp 空闲教室。

        building_id 可填 1-12、5n/5s、6n/6s、06（含中楼）；week 1-30、weekday 1-7、
        sections 节次。默认当前时段。优先返回自习候选，只推荐 self_study 为真的教室。
        scan_complete 为假时只查了部分记录，不得断言全部无空房。
        """
        if hduhelp_access is None:
            return live_failure("classrooms", "not_connected")
        size = max(1, min(limit, 50))
        params: dict[str, object] = {"status": "unused", "limit": 100}
        if building_id:
            params["buildingID"] = classroom_code(building_id)
        if week is not None:
            params["week"] = week
        if weekday is not None:
            params["weekday"] = weekday
        if sections:
            params["section"] = sections
        user_id = CURRENT_USER_ID.get()
        study, other = [], []
        seen = set()
        scanned = unverified = 0
        total = None
        try:
            for _ in range(10):
                page = await hduhelp_access.get_envelope(
                    user_id, "/hduhelp-neo/academic/classroom",
                    params={**params, "offset": scanned},
                )
                if not isinstance(page, dict):
                    raise ValueError("invalid classroom page")
                raw = page.get("data")
                rooms = classroom_items(raw)
                scanned += len(raw)
                pagination = page.get("pagination") or {}
                if not isinstance(pagination, dict):
                    raise ValueError("invalid classroom pagination")
                total = pagination.get("total")
                if type(total) is not int or total < 0:
                    total = None
                has_more = pagination.get("hasMore")
                if not isinstance(has_more, bool):
                    has_more = scanned < total if total is not None else len(raw) >= 100
                for room in rooms:
                    if room["location_id"] in seen:
                        continue
                    seen.add(room["location_id"])
                    if room["building_name"] == UNVERIFIED_BUILDING:
                        unverified += 1
                    elif room["available"]:
                        (study if room["self_study"] else other).append(room)
                if not has_more or not raw or len(study) >= size:
                    break
        except (HDUHelpError, TimeoutError) as exc:
            return live_failure("classrooms", campus_data_issue(exc))
        except (ValueError, TypeError, OverflowError):
            return live_failure("classrooms")
        return {
            "available": True,
            "building": building_name(building_id) if building_id else "全部教学楼",
            "time": "指定节次" if sections else "当前时段",
            "classrooms": (study + other)[:size],
            "unverified_count": unverified,
            "scanned_count": scanned,
            "raw_total": total,
            "scan_complete": not has_more,
            "self_study_count": len(study),
            "results_truncated": has_more or len(study) + len(other) > size,
            **live_metadata("classrooms"),
        }

    @tool
    async def get_classroom_usage(
        location_id: str,
        school_year: str | None = None,
        semester: str | None = None,
    ) -> dict:
        """实时查询指定教室本学期的周次、星期和节次占用安排。"""
        if hduhelp_access is None:
            return live_failure("classroom_usage", "not_connected")
        params: dict[str, object] = {"locationID": location_id}
        if school_year:
            params["schoolYear"] = school_year
        if semester:
            params["semester"] = semester
        try:
            payload = await hduhelp_access.get(
                CURRENT_USER_ID.get(),
                "/hduhelp-neo/academic/classroom/usage",
                params=params,
            )
            usage = classroom_usage_items(payload)
        except (HDUHelpError, TimeoutError) as exc:
            return live_failure("classroom_usage", campus_data_issue(exc))
        except (ValueError, TypeError, OverflowError):
            return live_failure("classroom_usage")
        return {
            "available": True,
            "location_id": location_id,
            "usage": usage,
            **live_metadata("classroom_usage"),
        }

    @tool
    async def get_electricity_balance() -> dict:
        """读取当前用户在 HDUHelp 绑定寝室的电费余额和近 14 天变化。"""
        if hduhelp_access is None:
            return live_failure("electricity", "not_connected")
        user_id = CURRENT_USER_ID.get()
        connected_at = (
            hduhelp_store.get_hduhelp_status(user_id).get("connected_at")
            if hduhelp_store is not None else None
        )
        try:
            binding, balance, history = await asyncio.gather(
                hduhelp_access.get(user_id, "/hduhelp-neo/campuslife/electric/binding"),
                hduhelp_access.get(user_id, "/hduhelp-neo/campuslife/electric/balance"),
                hduhelp_access.get(user_id, "/hduhelp-neo/campuslife/electric/history"),
            )
            if hduhelp_store is not None and (
                hduhelp_store.get_hduhelp_status(user_id).get("connected_at") != connected_at
            ):
                return live_failure("electricity", "connection_changed")
            overview = electricity_overview(binding, balance, history)
        except (HDUHelpError, TimeoutError) as exc:
            return live_failure("electricity", campus_data_issue(exc))
        except (ValueError, TypeError, OverflowError, OSError):
            return live_failure("electricity")
        updated_at = overview.get("balance_updated_at")
        if isinstance(updated_at, datetime):
            overview["balance_updated_at"] = updated_at.isoformat()
        return {
            "available": True,
            **overview,
            **live_metadata("electricity"),
        }

    @tool
    def get_planning(keyword: str = "", date: str | None = None) -> dict:
        """无参数读取本人计划和待办。定位待办时传标题关键词 keyword，可加原开始日 date
        （北京时间 YYYY-MM-DD）。筛选后只列匹配待办，统计仍为全局。重名须核实，勿猜 ID。
        """
        day = _parse_schedule_date(date, "date") if date is not None else None
        term = keyword.strip().casefold()
        overview = store.planning_overview(CURRENT_USER_ID.get())
        if term or day is not None:
            tasks = [
                item for item in overview.tasks
                if term in item.title.casefold() and (
                    day is None or (
                        item.start_at and store._campus_local(item.start_at).date() == day
                    )
                )
            ]
            result = {
                **overview.model_dump(mode="json", exclude={"tasks", "plans"}),
                "query": {"keyword": keyword.strip(), "date": date, "matched_total": len(tasks),
                          "total_plans": len(overview.plans), "scope": "tasks_only"},
                "tasks": [item.model_dump(mode="json") for item in tasks],
                "plans": [],
            }
        else:
            result = overview.model_dump(mode="json")
        return {
            **result,
            "evidence": [
                data_evidence(
                    "user:planning",
                    "已确认的计划与待办",
                    "user",
                    "fresh",
                    note="读取当前账号已保存的任务状态，不代表工具已执行新的修改。",
                ).model_dump(mode="json")
            ],
        }

    @tool
    def propose_task_change(
        action: str,
        title: str,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        reminder_minutes: int | None = None,
        location: str | None = None,
        reason: str | None = None,
        task_id: str | None = None,
        clear_fields: list[str] | None = None,
    ) -> dict:
        """生成待确认提案。update/delete 必须提供 get_planning 或 get_schedule 返回的 task_id。

        update 未填写的时间、地点、提醒保持原值；显式清空须在 clear_fields 列出字段名。
        不按相同标题猜测 ID，不直接执行。
        """
        if action not in {"create", "update", "delete"}:
            raise ValueError("action must be create, update, or delete")
        if action != "delete":
            check_start(start_at, planning_floor)
        if start_at and end_at and store._campus_local(start_at) >= store._campus_local(end_at):
            raise ValueError("end_at must be later than start_at")
        if reminder_minutes is not None and not 0 <= reminder_minutes <= 10080:
            raise ValueError("reminder_minutes must be between 0 and 10080")
        if action == "update":
            before = next(
                (t for t in store.list_tasks(CURRENT_USER_ID.get()) if t.task_id == task_id), None
            )
            if before is None:
                raise ValueError("必须先查询并提供当前账号的准确 task_id")
            clear = set(clear_fields or [])
            if not clear <= {"start_at", "end_at", "reminder_minutes", "location"}:
                raise ValueError("clear_fields 包含不支持的字段")
            start_at = (
                None
                if "start_at" in clear
                else start_at
                if start_at is not None
                else before.start_at
            )
            end_at = None if "end_at" in clear else end_at if end_at is not None else before.end_at
            reminder_minutes = (
                None
                if "reminder_minutes" in clear
                else reminder_minutes
                if reminder_minutes is not None
                else before.reminder_minutes
            )
            location = (
                None
                if "location" in clear
                else location
                if location is not None
                else before.location
            )

        proposal = store.create_proposal(
            user_id=CURRENT_USER_ID.get(),
            action=action,
            title=title,
            start_at=start_at,
            end_at=end_at,
            reminder_minutes=reminder_minutes,
            reason=reason,
            payload={"location": location} if location else {},
            target_task_id=task_id,
        )
        return proposal.model_dump(mode="json")

    @tool
    def propose_plan_change(
        action: str,
        plan_id: str,
        title: str | None = None,
        summary: str | None = None,
        target_date: str | None = None,
        clear_target_date: bool = False,
        reason: str | None = None,
    ) -> dict:
        """按准确 plan_id 生成 update/delete 提案。更新仅改计划信息；删除保留子任务为独立待办。

        未填写的字段保留，清空截止日期须显式 clear_target_date=true。不会替换子任务。
        """
        before = next(
            (
                p
                for p in store.planning_overview(CURRENT_USER_ID.get()).plans
                if p.plan_id == plan_id
            ),
            None,
        )
        if before is None or action not in {"update", "delete"}:
            raise ValueError("必须提供当前账号的准确 plan_id，action 为 update 或 delete")
        plan = (
            None
            if action == "delete"
            else PlanEditRequest(
                title=title if title is not None else before.title,
                summary=summary if summary is not None else before.summary,
                target_date=None
                if clear_target_date
                else target_date
                if target_date is not None
                else before.target_date,
            )
        )
        return (
            store.action_service()
            .preview(
                CURRENT_USER_ID.get(),
                PlanningActionRequest(
                    operation=f"{action}_plan", plan_id=plan_id, plan=plan, reason=reason
                ),
                source="agent",
            )
            .model_dump(mode="json")
        )

    @tool
    def propose_plan(
        title: str,
        summary: str,
        milestones: list[PlanMilestoneInput],
        target_date: str | None = None,
        reason: str | None = None,
    ) -> dict:
        """生成目标计划提案但不写入。

        每个任务必须使用 start_at、end_at、reminder_minutes 和 location 字段；
        reminder_minutes 是提前提醒分钟数，不是提醒时间。
        """
        if not title.strip():
            raise ValueError("title is required")
        if not milestones:
            raise ValueError("at least one milestone is required")
        for milestone in milestones:
            for task in milestone.tasks:
                check_start(task.start_at, planning_floor)
        proposal = store.create_plan_proposal(
            user_id=CURRENT_USER_ID.get(),
            title=title,
            summary=summary,
            target_date=target_date,
            milestones=[item.model_dump(mode="json") for item in milestones],
            reason=reason,
        )
        return proposal.model_dump(mode="json")

    available = [
        get_planning,
        get_schedule,
        get_weather,
        search_campus_notices,
        search_campus_knowledge,
        find_campus_places,
        StructuredTool.from_function(
            func=plan_campus_route,
            coroutine=plan_campus_route_async,
            response_format="content_and_artifact",
        ),
        get_hduhelp_profile,
        get_hduhelp_academics,
        get_hduhelp_campus_life,
        get_unused_classrooms,
        get_classroom_usage,
        get_electricity_balance,
        propose_task_change,
        propose_plan,
        propose_plan_change,
    ]
    if refresh_coordinator is not None:
        for adapter in available:
            if adapter.name not in {"get_hduhelp_profile", "get_hduhelp_academics",
                                     "get_hduhelp_campus_life"}:
                continue

            def wrap(original, name):
                async def refreshed(**kwargs):
                    turn = CURRENT_HDU_TURN.get()
                    if turn is not None:
                        await turn.ensure(snapshot_resources(name, kwargs))
                    return original(**kwargs)
                return refreshed

            adapter.coroutine = wrap(adapter.func, adapter.name)
    if memory_service is not None:
        from .memory_tools import build_memory_tools
        available.extend(build_memory_tools(memory_service))
    if allowed_tool_names is None:
        return available
    return [item for item in available if item.name in allowed_tool_names]


def _parse_schedule_date(value: str, field_name: str) -> date_type:
    try:
        return date_type.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be YYYY-MM-DD") from exc
