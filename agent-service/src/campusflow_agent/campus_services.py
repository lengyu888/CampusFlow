from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

CLASSROOM_BUILDING_NAMES: dict[str, str] = {
    "1": "1教",
    "2": "2教",
    "3": "3教",
    "4": "4教",
    "5": "5教",
    "5n": "5教北楼",
    "5s": "5教南楼",
    "6": "6教",
    "6n": "6教北楼",
    "6s": "6教南楼",
    "7": "7教",
    "8": "8教",
    "9": "9教",
    "10": "10教",
    "11": "11教",
    "12": "12教",
}


def building_name(building_id: str) -> str:
    return CLASSROOM_BUILDING_NAMES.get(building_id.lower(), f"教学楼 {building_id}")


# 上游会把“校际选修课见通知”之类的非实体地点挂在 9999 等占位楼栋下，不能当作可去的空闲教室。
_PLACEHOLDER_BUILDING = re.compile(r"9{3,}")
_PLACEHOLDER_NAME_MARKERS = ("见通知",)
_LOCATION_SIDE = re.compile(r"(?:楼|教)([南北])|([南北])楼")


def is_placeholder_classroom(building_id: str, location_name: str) -> bool:
    if _PLACEHOLDER_BUILDING.fullmatch(building_id.strip()):
        return True
    return any(marker in location_name for marker in _PLACEHOLDER_NAME_MARKERS)


def classroom_building_label(building_id: str, location_name: str) -> str:
    """楼栋显示名；楼栋编号与教室名里的南/北不一致时标明待核对，不替上游判断哪个正确。"""
    label = building_name(building_id)
    key = building_id.strip().lower()
    if len(key) < 2 or key[-1] not in ("n", "s") or not key[:-1].isdigit():
        return label
    match = _LOCATION_SIDE.search(location_name)
    if match is None:
        return label
    side = "n" if (match.group(1) or match.group(2)) == "北" else "s"
    if side == key[-1]:
        return label
    base = CLASSROOM_BUILDING_NAMES.get(key[:-1], f"教学楼 {key[:-1]}")
    return f"{base}（南北楼待核对）"


def classroom_items(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise ValueError("invalid classroom response")
    result: list[dict[str, Any]] = []
    for raw in payload:
        if not isinstance(raw, dict) or not raw.get("locationID"):
            raise ValueError("invalid classroom item")
        building_id = str(raw.get("buildingID") or "")
        location_name = str(raw.get("locationName") or "未知教室")
        if is_placeholder_classroom(building_id, location_name):
            continue
        result.append(
            {
                "building_id": building_id,
                "building_name": classroom_building_label(building_id, location_name),
                "location_id": str(raw.get("locationID") or ""),
                "location_name": location_name,
                "capacity": int(raw.get("capacity") or 0),
                "self_study": bool(raw.get("selfStudy")),
                "available": bool(raw.get("available", True)),
                "school_year": str(raw.get("schoolYear") or ""),
                "semester": str(raw.get("semester") or ""),
            }
        )
    return result


def classroom_usage_items(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise ValueError("invalid classroom usage response")
    result: list[dict[str, Any]] = []
    for raw in payload:
        if not isinstance(raw, dict):
            raise ValueError("invalid classroom usage item")
        week = int(raw.get("week") or 0)
        weekday = int(raw.get("weekday") or 0)
        section = int(raw.get("section") or 0)
        if week < 1 or not 1 <= weekday <= 7 or section < 1:
            raise ValueError("invalid classroom usage time")
        result.append(
            {
                "week": week,
                "weekday": weekday,
                "section": section,
                "course_name": str(raw.get("courseName") or "课程占用"),
                "location_name": str(raw.get("locationName") or ""),
                "start_time": str(raw.get("startTime") or ""),
                "end_time": str(raw.get("endTime") or ""),
            }
        )
    return result


def electricity_overview(
    binding: Any,
    balance: Any,
    history: Any,
) -> dict[str, Any]:
    if not all(isinstance(item, dict) for item in (binding, balance, history)):
        raise ValueError("invalid electricity response")
    meter_id = str(binding.get("meterId") or balance.get("meterId") or "")
    timestamp = balance.get("time")
    updated_at: datetime | None = None
    if isinstance(timestamp, (int, float)) and timestamp > 0:
        updated_at = datetime.fromtimestamp(timestamp, tz=UTC)

    history_items: list[dict[str, str]] = []
    raw_history = history.get("history")
    if isinstance(raw_history, list):
        for item in raw_history:
            if not isinstance(item, dict):
                continue
            history_items.append(
                {
                    "date": str(item.get("time") or ""),
                    "balance": str(item.get("fee") or ""),
                    "change": str(item.get("change") or "-"),
                }
            )

    return {
        "bound": bool(meter_id or binding.get("roomId")),
        "room_name": str(
            balance.get("roomName") or binding.get("roomName") or ""
        ),
        "campus_name": str(binding.get("campusName") or ""),
        "building_name": str(binding.get("buildingName") or ""),
        "floor_name": str(binding.get("floorName") or ""),
        "meter_hint": f"•••• {meter_id[-4:]}" if meter_id else "",
        "balance": (
            float(balance["balance"])
            if isinstance(balance.get("balance"), (int, float))
            else None
        ),
        "balance_updated_at": updated_at,
        "daily_average": str(history.get("average") or ""),
        "history": history_items,
    }
