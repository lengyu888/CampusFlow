"""Read-only calendar entries derived from the account's encrypted HDUHelp exam snapshot."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

from .campus_data_status import ISSUE_MESSAGES, campus_data_status, campus_resource_issue
from .hduhelp_refresh import RefreshCoordinator
from .schemas import CampusDataIssue

SHANGHAI = ZoneInfo("Asia/Shanghai")
_CLOCK = r"\d{1,2}:\d{2}(?::\d{2})?"
_INTERVAL = re.compile(rf"({_CLOCK})(?:\s*[-–—~～至]\s*({_CLOCK}))?")


@dataclass(frozen=True)
class Exam:
    title: str
    day: date
    hours: str
    classroom: str
    seat: str

    def key(self, user_id: str) -> str:
        identity = json.dumps([user_id, self.title, self.day.isoformat(), self.hours])
        return "he-" + uuid5(NAMESPACE_URL, identity).hex


def _field(row: dict, *keys: str) -> str:
    for key in keys:
        value = row.get(key)
        if type(value) in (str, int) and str(value).strip():
            return " ".join(str(value).split())
    return ""


def _clock(value: str) -> str:
    return time.fromisoformat(value.zfill(5 if len(value) <= 5 else 8)).strftime("%H:%M")


def _when(row: dict) -> tuple[date, str]:
    day = _field(row, "examDate", "date")
    value = _field(row, "examTime", "time", "startTime").replace("：", ":")
    if re.match(r"^\d{4}[-/]\d{2}[-/]\d{2}", value):
        day = value[:10]
        # HDUHelp uses a space and hyphen for a range. fromisoformat alone would
        # interpret the end time (e.g. -11:00) as a negative UTC offset.
        if "T" in value or value.endswith("Z") or "+" in value:
            start = datetime.fromisoformat(value)
            if start.tzinfo:
                start = start.astimezone(SHANGHAI)
            return start.date(), start.strftime("%H:%M")
        value = value[10:].lstrip(" T")
    target = date.fromisoformat(day.replace("/", "-"))
    match = _INTERVAL.fullmatch(value)
    if not match:
        return target, ""
    try:
        start = _clock(match[1])
        end = match[2] or _field(row, "endTime")
        return target, start + ("–" + _clock(end) if end else "")
    except ValueError:
        return target, ""


def parse_exams(data: object) -> tuple[list[Exam], int]:
    if isinstance(data, dict):
        data = next((data[k] for k in ("exams", "items", "data") if isinstance(data.get(k), list)),
                    None)
    if not isinstance(data, list):
        raise ValueError("Invalid exam list")
    exams: dict[tuple[str, date, str], Exam] = {}
    skipped = 0
    for row in data:
        if not isinstance(row, dict) or not (title := _field(row, "course", "courseName", "name")):
            skipped += 1
            continue
        try:
            day, hours = _when(row)
        except (ValueError, OverflowError):
            skipped += 1
            continue
        exams[title, day, hours] = Exam(
            title, day, hours, _field(row, "classroom", "roomName", "room", "location"),
            _field(row, "seat", "seatNo", "seatNumber"),
        )
    return list(exams.values()), skipped


@dataclass(frozen=True)
class ExamSchedule:
    message: str
    can_refresh: bool
    exams: tuple[Exam, ...] = ()
    stamp: str = ""


def read_schedule(
    refresh: RefreshCoordinator, user_id: str, attempted_issue: CampusDataIssue | None = None,
) -> ExamSchedule:
    accounts = refresh.accounts
    with accounts._lock:
        issue = campus_resource_issue(accounts, user_id, "exams")
        if issue == "not_connected":
            return ExamSchedule("连接 HDUHelp 后可同步考试安排。", False)
        if issue == "auth_invalid":
            return ExamSchedule(ISSUE_MESSAGES[issue], False)
        item = accounts.get_hduhelp_resource(user_id, "exams")
    issue = attempted_issue or issue
    if not item:
        return ExamSchedule(ISSUE_MESSAGES[issue] if issue else "尚未同步考试安排。", True)
    try:
        exams, skipped = parse_exams(json.loads(refresh.vault.decrypt(item["encrypted_data"])))
    except (ValueError, TypeError):
        return ExamSchedule(ISSUE_MESSAGES["cache_unreadable"], True)
    stamp = item["synced_at"]
    status = campus_data_status("exams", stamp, issue=issue)
    parts = [f"{len(exams)} 场考试" if exams else "暂无考试安排"]
    if skipped:
        parts.append(f"{skipped} 条安排缺少有效日期或课程")
    if status.updated_at:
        parts.append(status.updated_at.astimezone(SHANGHAI).strftime("%m/%d %H:%M 同步"))
    if issue:
        parts.append(ISSUE_MESSAGES[issue] + "显示上次同步结果。")
    elif status.state in {"stale", "unverified"}:
        parts.append("请重新同步确认最新安排")
    return ExamSchedule(" · ".join(parts), True, tuple(exams), stamp)
