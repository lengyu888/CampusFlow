"""Account-owned countdowns with calendar-day offsets in Beijing time."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from sqlite3 import Row
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StrictBool

from .accounts import AccountStore, UserRecord
from .exam_countdowns import SHANGHAI, ExamSchedule, read_schedule
from .hduhelp_refresh import RefreshCoordinator

MAX_COUNTDOWNS = 100
CountdownCategory = Literal["exam", "deadline", "event", "holiday"]


def shanghai_today() -> date:
    return datetime.now(SHANGHAI).date()


def _read_date(value: object) -> object:
    if type(value) is date or (
        isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)
    ):
        return value
    raise ValueError("日期须使用 YYYY-MM-DD 格式")


def _clean_title(value: str) -> str:
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValueError("名称不能为空")
    return cleaned


CountdownDate = Annotated[date, BeforeValidator(_read_date)]
CountdownTitle = Annotated[str, Field(min_length=1, max_length=60), AfterValidator(_clean_title)]
CountdownNote = Annotated[str, Field(max_length=200), AfterValidator(str.strip)]


class CountdownWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: CountdownTitle
    target_date: CountdownDate
    category: CountdownCategory = "event"
    note: CountdownNote = ""
    pinned: StrictBool = False


class CountdownPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: CountdownTitle | None = None
    target_date: CountdownDate | None = None
    category: CountdownCategory | None = None
    note: CountdownNote | None = None
    pinned: StrictBool | None = None


class Countdown(BaseModel):
    countdown_id: str
    title: str
    target_date: date
    category: CountdownCategory
    note: str
    pinned: bool
    days_left: int
    created_at: str
    updated_at: str


class ExamCountdown(Countdown):
    source: Literal["hduhelp"] = "hduhelp"
    exam_time: str
    classroom: str
    seat: str


class CountdownOverview(BaseModel):
    items: list[ExamCountdown | Countdown]
    exam_message: str
    can_refresh_exams: bool


class CountdownError(RuntimeError):
    def __init__(self, status_code: int, code: str, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.code = code


def _countdown(row: Row, today: date) -> Countdown:
    target = date.fromisoformat(row["target_date"])
    return Countdown(
        countdown_id=row["countdown_id"],
        title=row["title"],
        target_date=target,
        category=row["category"],
        note=row["note"],
        pinned=bool(row["pinned"]),
        days_left=(target - today).days,
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class CountdownStore:
    def __init__(self, accounts: AccountStore) -> None:
        self.accounts = accounts
        # Keep the toolkit table shape so existing countdowns remain readable.
        with accounts._lock, accounts._connection:
            accounts._connection.executescript("""
                CREATE TABLE IF NOT EXISTS toolkit_countdowns (
                    countdown_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    target_date TEXT NOT NULL,
                    category TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    pinned INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS toolkit_countdowns_user
                    ON toolkit_countdowns(user_id, target_date);
            """)

    def _owned(self, user_id: str, countdown_id: str) -> Row:
        row = self.accounts._connection.execute(
            "SELECT * FROM toolkit_countdowns WHERE user_id = ? AND countdown_id = ?",
            (user_id, countdown_id),
        ).fetchone()
        if row is None:
            raise CountdownError(404, "NOT_FOUND", "倒数日不存在或已删除。")
        return row

    def list(self, user_id: str, schedule: ExamSchedule | None = None) -> list[Countdown]:
        with self.accounts._lock:
            rows = self.accounts._connection.execute(
                "SELECT * FROM toolkit_countdowns WHERE user_id = ?", (user_id,)
            ).fetchall()
        today = shanghai_today()
        items = [_countdown(row, today) for row in rows]
        if schedule:
            items.extend(
                ExamCountdown(
                    countdown_id=exam.key(user_id), title=exam.title, target_date=exam.day,
                    category="exam", note="", pinned=False, days_left=(exam.day - today).days,
                    created_at=schedule.stamp, updated_at=schedule.stamp, exam_time=exam.hours,
                    classroom=exam.classroom, seat=exam.seat,
                )
                for exam in schedule.exams
            )
        # Pinned first, then upcoming soonest first, then past most recent first.
        return sorted(
            items,
            key=lambda item: (
                not item.pinned,
                item.days_left < 0,
                abs(item.days_left),
                (item.exam_time or "24:00") if isinstance(item, ExamCountdown) else "",
                item.title,
                item.countdown_id,
            ),
        )

    def create(self, user_id: str, payload: CountdownWrite) -> Countdown:
        connection = self.accounts._connection
        with self.accounts._lock, connection:
            # Serialize the limit check with the insert even across service processes.
            connection.execute("BEGIN IMMEDIATE")
            count = connection.execute(
                "SELECT COUNT(*) FROM toolkit_countdowns WHERE user_id = ?", (user_id,)
            ).fetchone()[0]
            if count >= MAX_COUNTDOWNS:
                raise CountdownError(
                    409, "COUNTDOWN_LIMIT", f"最多保存 {MAX_COUNTDOWNS} 个倒数日。"
                )
            countdown_id = f"cd-{uuid4().hex[:16]}"
            now = datetime.now(UTC).isoformat()
            connection.execute(
                "INSERT INTO toolkit_countdowns (countdown_id, user_id, title, target_date, "
                "category, note, pinned, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    countdown_id, user_id, payload.title, payload.target_date.isoformat(),
                    payload.category, payload.note, int(payload.pinned), now, now,
                ),
            )
            row = self._owned(user_id, countdown_id)
        return _countdown(row, shanghai_today())

    def update(self, user_id: str, countdown_id: str, patch: CountdownPatch) -> Countdown:
        fields = patch.model_dump(mode="json")
        connection = self.accounts._connection
        with self.accounts._lock, connection:
            if any(value is not None for value in fields.values()):
                connection.execute(
                    "UPDATE toolkit_countdowns SET title = COALESCE(:title, title), "
                    "target_date = COALESCE(:target_date, target_date), "
                    "category = COALESCE(:category, category), note = COALESCE(:note, note), "
                    "pinned = COALESCE(:pinned, pinned), updated_at = :updated_at "
                    "WHERE user_id = :user_id AND countdown_id = :countdown_id",
                    {
                        **fields,
                        "updated_at": datetime.now(UTC).isoformat(),
                        "user_id": user_id,
                        "countdown_id": countdown_id,
                    },
                )
            row = self._owned(user_id, countdown_id)
        return _countdown(row, shanghai_today())

    def delete(self, user_id: str, countdown_id: str) -> None:
        connection = self.accounts._connection
        with self.accounts._lock, connection:
            deleted = connection.execute(
                "DELETE FROM toolkit_countdowns WHERE user_id = ? AND countdown_id = ?",
                (user_id, countdown_id),
            ).rowcount
            if not deleted:
                raise CountdownError(404, "NOT_FOUND", "倒数日不存在或已删除。")


def register_countdowns(
    app: FastAPI, accounts: AccountStore, current_user_dependency, refresh: RefreshCoordinator,
) -> None:
    require_user = Depends(current_user_dependency)
    countdowns = CountdownStore(accounts)

    @app.exception_handler(CountdownError)
    async def countdown_error_handler(request: Request, exc: CountdownError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"detail": str(exc), "code": exc.code}
        )

    def overview(user_id: str, response: Response, issue=None) -> CountdownOverview:
        response.headers["Cache-Control"] = "private, no-store"
        schedule = read_schedule(refresh, user_id, issue)
        return CountdownOverview(
            items=countdowns.list(user_id, schedule),
            exam_message=schedule.message, can_refresh_exams=schedule.can_refresh,
        )

    @app.get("/api/v1/toolkit/countdowns", response_model=CountdownOverview | list[Countdown])
    async def list_countdowns(
        response: Response, include_exams: bool = False, user: UserRecord = require_user,
    ):
        # Legacy clients assume that every entry in the array is editable.
        if include_exams:
            return overview(user.user_id, response)
        return countdowns.list(user.user_id)

    @app.post("/api/v1/toolkit/countdowns/refresh-exams", response_model=CountdownOverview)
    async def refresh_exams(response: Response, user: UserRecord = require_user):
        turn = refresh.turn(user.user_id)
        try:
            await turn.ensure(("exams",), budget=7.5)
            issue = turn.snapshot(user.user_id, "exams")["data_status"]["issue"]
            return overview(user.user_id, response, issue)
        finally:
            await turn.close()

    @app.post("/api/v1/toolkit/countdowns", response_model=Countdown, status_code=201)
    async def create_countdown(payload: CountdownWrite, user: UserRecord = require_user):
        return countdowns.create(user.user_id, payload)

    @app.patch("/api/v1/toolkit/countdowns/{countdown_id}", response_model=Countdown)
    async def update_countdown(
        countdown_id: str, payload: CountdownPatch, user: UserRecord = require_user
    ):
        return countdowns.update(user.user_id, countdown_id, payload)

    @app.delete("/api/v1/toolkit/countdowns/{countdown_id}", status_code=204)
    async def delete_countdown(countdown_id: str, user: UserRecord = require_user) -> Response:
        countdowns.delete(user.user_id, countdown_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
