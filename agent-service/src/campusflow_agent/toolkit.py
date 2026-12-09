"""Study toolkit: countdowns, habit check-ins and a credit-weighted GPA ledger.

All data is entered explicitly by the account owner and stored next to the account in
SQLite, so the phone, Web and Windows clients see the same records. Nothing here is
inferred from conversations or written by the Agent.
"""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import Depends, Query, Request, status
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator

from .accounts import AccountStore, UserRecord

ZONE = ZoneInfo("Asia/Shanghai")
HABIT_WINDOW_DAYS = 35
MAX_COUNTDOWNS = 100
MAX_HABITS = 30
MAX_GRADES = 300

CountdownCategory = Literal["exam", "deadline", "event", "holiday"]
GradeScale = Literal["five", "standard4", "pku4"]


def shanghai_today() -> date:
    return datetime.now(ZONE).date()


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _clean(value: str) -> str:
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValueError("不能为空")
    return cleaned


class ToolkitError(RuntimeError):
    def __init__(self, status_code: int, code: str, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------- countdowns


class CountdownWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=60)
    target_date: date
    category: CountdownCategory = "event"
    note: str = Field(default="", max_length=200)
    pinned: StrictBool = False

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        return _clean(value)


class CountdownPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=60)
    target_date: date | None = None
    category: CountdownCategory | None = None
    note: str | None = Field(default=None, max_length=200)
    pinned: StrictBool | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        return None if value is None else _clean(value)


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


# -------------------------------------------------------------------- habits


class HabitWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=40)
    hue: StrictInt = Field(default=1, ge=1, le=6)
    weekly_target: StrictInt = Field(default=7, ge=1, le=7)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        return _clean(value)


class HabitPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=40)
    hue: StrictInt | None = Field(default=None, ge=1, le=6)
    weekly_target: StrictInt | None = Field(default=None, ge=1, le=7)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        return None if value is None else _clean(value)


class CheckinWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    done: StrictBool


class Habit(BaseModel):
    habit_id: str
    title: str
    hue: int
    weekly_target: int
    done_today: bool
    streak: int
    best_streak: int
    week_done: int
    total_done: int
    recent: list[date] = Field(description="Check-in days within the visible window.")
    created_at: str


class HabitBoard(BaseModel):
    today: date
    window_start: date
    habits: list[Habit]


# -------------------------------------------------------------------- grades


class GradeWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    semester: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=60)
    credit: float = Field(gt=0, le=30, allow_inf_nan=False)
    score: float = Field(ge=0, le=100, allow_inf_nan=False)
    counted: StrictBool = True

    @field_validator("semester", "title")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return _clean(value)


class GradePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    semester: str | None = Field(default=None, min_length=1, max_length=40)
    title: str | None = Field(default=None, min_length=1, max_length=60)
    credit: float | None = Field(default=None, gt=0, le=30, allow_inf_nan=False)
    score: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    counted: StrictBool | None = None

    @field_validator("semester", "title")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return None if value is None else _clean(value)


class GradeCourse(BaseModel):
    grade_id: str
    semester: str
    title: str
    credit: float
    score: float
    counted: bool
    grade_point: float
    created_at: str


class GradeTotals(BaseModel):
    gpa: float | None
    average: float | None
    credits: float
    courses: int


class SemesterTotals(GradeTotals):
    semester: str


class GradeBook(BaseModel):
    scale: GradeScale
    courses: list[GradeCourse]
    overall: GradeTotals
    semesters: list[SemesterTotals]


_PKU4 = ((90, 4.0), (85, 3.7), (82, 3.3), (78, 3.0), (75, 2.7), (72, 2.3), (68, 2.0),
         (64, 1.5), (60, 1.0))


def grade_point(score: float, scale: GradeScale) -> float:
    """Common Chinese university conversions. Below 60 is always 0."""
    if score < 60:
        return 0.0
    if scale == "five":
        return round(min(5.0, (score - 50) / 10), 2)
    if scale == "standard4":
        return 4.0 if score >= 90 else 3.0 if score >= 80 else 2.0 if score >= 70 else 1.0
    return next(point for threshold, point in _PKU4 if score >= threshold)


def _totals(courses: list[GradeCourse]) -> GradeTotals:
    counted = [course for course in courses if course.counted]
    credits = sum(course.credit for course in counted)
    if not credits:
        return GradeTotals(gpa=None, average=None, credits=0, courses=len(courses))
    gpa = sum(course.grade_point * course.credit for course in counted) / credits
    average = sum(course.score * course.credit for course in counted) / credits
    return GradeTotals(gpa=round(gpa, 3), average=round(average, 2),
                       credits=round(credits, 2), courses=len(courses))


# --------------------------------------------------------------------- store


class ToolkitStore:
    """Shares the account connection and lock so ownership and :memory: tests stay consistent."""

    def __init__(self, accounts: AccountStore) -> None:
        self.accounts = accounts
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
                CREATE TABLE IF NOT EXISTS toolkit_habits (
                    habit_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    hue INTEGER NOT NULL,
                    weekly_target INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS toolkit_habits_user ON toolkit_habits(user_id);
                CREATE TABLE IF NOT EXISTS toolkit_habit_checkins (
                    habit_id TEXT NOT NULL REFERENCES toolkit_habits(habit_id) ON DELETE CASCADE,
                    day TEXT NOT NULL,
                    PRIMARY KEY(habit_id, day)
                );
                CREATE TABLE IF NOT EXISTS toolkit_grades (
                    grade_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    semester TEXT NOT NULL,
                    title TEXT NOT NULL,
                    credit REAL NOT NULL,
                    score REAL NOT NULL,
                    counted INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS toolkit_grades_user ON toolkit_grades(user_id);
            """)

    @property
    def _db(self):
        return self.accounts._connection

    def _count(self, table: str, user_id: str) -> int:
        return self._db.execute(
            f"SELECT COUNT(*) FROM {table} WHERE user_id = ?", (user_id,)
        ).fetchone()[0]

    # countdowns -------------------------------------------------------------

    @staticmethod
    def _countdown(row, today: date) -> Countdown:
        target = date.fromisoformat(row["target_date"])
        return Countdown(
            countdown_id=row["countdown_id"], title=row["title"], target_date=target,
            category=row["category"], note=row["note"], pinned=bool(row["pinned"]),
            days_left=(target - today).days, created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_countdowns(self, user_id: str, today: date | None = None) -> list[Countdown]:
        today = today or shanghai_today()
        with self.accounts._lock:
            rows = self._db.execute(
                "SELECT * FROM toolkit_countdowns WHERE user_id = ?", (user_id,)
            ).fetchall()
        items = [self._countdown(row, today) for row in rows]
        # Pinned first, then upcoming (soonest first), then past events (most recent first).
        return sorted(items, key=lambda item: (
            not item.pinned, item.days_left < 0, abs(item.days_left), item.title,
        ))

    def create_countdown(self, user_id: str, payload: CountdownWrite) -> Countdown:
        now = _now()
        with self.accounts._lock, self._db:
            if self._count("toolkit_countdowns", user_id) >= MAX_COUNTDOWNS:
                raise ToolkitError(409, "COUNTDOWN_LIMIT", f"最多保存 {MAX_COUNTDOWNS} 个倒数日。")
            countdown_id = f"cd-{uuid4().hex[:16]}"
            self._db.execute(
                "INSERT INTO toolkit_countdowns VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (countdown_id, user_id, payload.title, payload.target_date.isoformat(),
                 payload.category, payload.note.strip(), int(payload.pinned), now, now),
            )
            row = self._db.execute(
                "SELECT * FROM toolkit_countdowns WHERE countdown_id = ?", (countdown_id,)
            ).fetchone()
        return self._countdown(row, shanghai_today())

    def _owned(self, table: str, key: str, item_id: str, user_id: str):
        row = self._db.execute(
            f"SELECT * FROM {table} WHERE {key} = ? AND user_id = ?", (item_id, user_id)
        ).fetchone()
        if row is None:
            raise ToolkitError(404, "NOT_FOUND", "记录不存在或已删除。")
        return row

    def update_countdown(self, user_id: str, countdown_id: str, patch: CountdownPatch) -> Countdown:
        changes = patch.model_dump(exclude_unset=True, exclude_none=True)
        with self.accounts._lock, self._db:
            self._owned("toolkit_countdowns", "countdown_id", countdown_id, user_id)
            if changes:
                if "target_date" in changes:
                    changes["target_date"] = changes["target_date"].isoformat()
                if "pinned" in changes:
                    changes["pinned"] = int(changes["pinned"])
                if "note" in changes:
                    changes["note"] = changes["note"].strip()
                assignments = ", ".join(f"{column} = ?" for column in changes)
                self._db.execute(
                    f"UPDATE toolkit_countdowns SET {assignments}, updated_at = ? "
                    "WHERE countdown_id = ?", (*changes.values(), _now(), countdown_id),
                )
            row = self._owned("toolkit_countdowns", "countdown_id", countdown_id, user_id)
        return self._countdown(row, shanghai_today())

    def delete_countdown(self, user_id: str, countdown_id: str) -> None:
        with self.accounts._lock, self._db:
            self._owned("toolkit_countdowns", "countdown_id", countdown_id, user_id)
            self._db.execute(
                "DELETE FROM toolkit_countdowns WHERE countdown_id = ?", (countdown_id,)
            )

    # habits -----------------------------------------------------------------

    def _habit(self, row, today: date) -> Habit:
        days = {
            date.fromisoformat(item["day"]) for item in self._db.execute(
                "SELECT day FROM toolkit_habit_checkins WHERE habit_id = ?", (row["habit_id"],)
            ).fetchall()
        }
        # A streak survives until the end of today: an unchecked today continues yesterday's run.
        cursor = today if today in days else today - timedelta(days=1)
        streak = 0
        while cursor in days:
            streak += 1
            cursor -= timedelta(days=1)
        best = run = 0
        previous: date | None = None
        for day in sorted(days):
            run = run + 1 if previous and day - previous == timedelta(days=1) else 1
            best = max(best, run)
            previous = day
        monday = today - timedelta(days=today.weekday())
        window_start = today - timedelta(days=HABIT_WINDOW_DAYS - 1)
        return Habit(
            habit_id=row["habit_id"], title=row["title"], hue=row["hue"],
            weekly_target=row["weekly_target"], done_today=today in days, streak=streak,
            best_streak=best, week_done=sum(monday <= day <= today for day in days),
            total_done=len(days), recent=sorted(day for day in days if day >= window_start),
            created_at=row["created_at"],
        )

    def habit_board(self, user_id: str, today: date | None = None) -> HabitBoard:
        today = today or shanghai_today()
        with self.accounts._lock:
            rows = self._db.execute(
                "SELECT * FROM toolkit_habits WHERE user_id = ? ORDER BY created_at, habit_id",
                (user_id,),
            ).fetchall()
            habits = [self._habit(row, today) for row in rows]
        return HabitBoard(today=today, window_start=today - timedelta(days=HABIT_WINDOW_DAYS - 1),
                          habits=habits)

    def create_habit(self, user_id: str, payload: HabitWrite) -> Habit:
        with self.accounts._lock, self._db:
            if self._count("toolkit_habits", user_id) >= MAX_HABITS:
                raise ToolkitError(409, "HABIT_LIMIT", f"最多保存 {MAX_HABITS} 个习惯。")
            habit_id = f"hb-{uuid4().hex[:16]}"
            self._db.execute(
                "INSERT INTO toolkit_habits VALUES (?, ?, ?, ?, ?, ?)",
                (habit_id, user_id, payload.title, payload.hue, payload.weekly_target, _now()),
            )
            row = self._owned("toolkit_habits", "habit_id", habit_id, user_id)
            return self._habit(row, shanghai_today())

    def update_habit(self, user_id: str, habit_id: str, patch: HabitPatch) -> Habit:
        changes = patch.model_dump(exclude_unset=True, exclude_none=True)
        with self.accounts._lock, self._db:
            self._owned("toolkit_habits", "habit_id", habit_id, user_id)
            if changes:
                assignments = ", ".join(f"{column} = ?" for column in changes)
                self._db.execute(
                    f"UPDATE toolkit_habits SET {assignments} WHERE habit_id = ?",
                    (*changes.values(), habit_id),
                )
            row = self._owned("toolkit_habits", "habit_id", habit_id, user_id)
            return self._habit(row, shanghai_today())

    def delete_habit(self, user_id: str, habit_id: str) -> None:
        with self.accounts._lock, self._db:
            self._owned("toolkit_habits", "habit_id", habit_id, user_id)
            self._db.execute("DELETE FROM toolkit_habit_checkins WHERE habit_id = ?", (habit_id,))
            self._db.execute("DELETE FROM toolkit_habits WHERE habit_id = ?", (habit_id,))

    def set_checkin(self, user_id: str, habit_id: str, day: date, done: bool,
                    today: date | None = None) -> Habit:
        today = today or shanghai_today()
        if day > today:
            raise ToolkitError(422, "CHECKIN_FUTURE", "不能为未来的日期打卡。")
        if day < today - timedelta(days=HABIT_WINDOW_DAYS - 1):
            raise ToolkitError(422, "CHECKIN_TOO_OLD", f"只能补记最近 {HABIT_WINDOW_DAYS} 天。")
        with self.accounts._lock, self._db:
            row = self._owned("toolkit_habits", "habit_id", habit_id, user_id)
            if done:
                self._db.execute(
                    "INSERT OR IGNORE INTO toolkit_habit_checkins VALUES (?, ?)",
                    (habit_id, day.isoformat()),
                )
            else:
                self._db.execute(
                    "DELETE FROM toolkit_habit_checkins WHERE habit_id = ? AND day = ?",
                    (habit_id, day.isoformat()),
                )
            return self._habit(row, today)

    # agent context ----------------------------------------------------------

    def prompt_context(self, user_id: str, today: date | None = None) -> str:
        """A short, read-only summary for the assistant. Empty when there is nothing to say."""
        today = today or shanghai_today()
        upcoming = [item for item in self.list_countdowns(user_id, today)
                    if 0 <= item.days_left <= 60][:5]
        habits = self.habit_board(user_id, today).habits[:8]
        if not upcoming and not habits:
            return ""
        lines = ["用户在「学习工具」中手动记录的信息（只读参考，助手不能修改）："]
        for item in upcoming:
            when = "今天" if item.days_left == 0 else f"还有 {item.days_left} 天"
            lines.append(f"- 倒数日：{item.title}（{item.target_date.isoformat()}，{when}）")
        for habit in habits:
            state = "今天已打卡" if habit.done_today else "今天未打卡"
            lines.append(f"- 习惯：{habit.title}（{state}，连续 {habit.streak} 天）")
        lines.append("安排计划时可优先照顾临近的考试和截止日；用户当轮要求优先。")
        return "\n".join(lines)

    # grades -----------------------------------------------------------------

    @staticmethod
    def _grade(row, scale: GradeScale) -> GradeCourse:
        return GradeCourse(
            grade_id=row["grade_id"], semester=row["semester"], title=row["title"],
            credit=row["credit"], score=row["score"], counted=bool(row["counted"]),
            grade_point=grade_point(row["score"], scale), created_at=row["created_at"],
        )

    def grade_book(self, user_id: str, scale: GradeScale = "five") -> GradeBook:
        with self.accounts._lock:
            rows = self._db.execute(
                "SELECT * FROM toolkit_grades WHERE user_id = ? ORDER BY semester DESC, created_at",
                (user_id,),
            ).fetchall()
        courses = [self._grade(row, scale) for row in rows]
        semesters: dict[str, list[GradeCourse]] = {}
        for course in courses:
            semesters.setdefault(course.semester, []).append(course)
        return GradeBook(
            scale=scale, courses=courses, overall=_totals(courses),
            semesters=[SemesterTotals(semester=name, **_totals(items).model_dump())
                       for name, items in semesters.items()],
        )

    def create_grade(self, user_id: str, payload: GradeWrite, scale: GradeScale) -> GradeCourse:
        with self.accounts._lock, self._db:
            if self._count("toolkit_grades", user_id) >= MAX_GRADES:
                raise ToolkitError(409, "GRADE_LIMIT", f"最多保存 {MAX_GRADES} 门课程成绩。")
            grade_id = f"gr-{uuid4().hex[:16]}"
            self._db.execute(
                "INSERT INTO toolkit_grades VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (grade_id, user_id, payload.semester, payload.title, payload.credit,
                 payload.score, int(payload.counted), _now()),
            )
            return self._grade(self._owned("toolkit_grades", "grade_id", grade_id, user_id), scale)

    def update_grade(self, user_id: str, grade_id: str, patch: GradePatch,
                     scale: GradeScale) -> GradeCourse:
        changes = patch.model_dump(exclude_unset=True, exclude_none=True)
        with self.accounts._lock, self._db:
            self._owned("toolkit_grades", "grade_id", grade_id, user_id)
            if changes:
                if "counted" in changes:
                    changes["counted"] = int(changes["counted"])
                assignments = ", ".join(f"{column} = ?" for column in changes)
                self._db.execute(
                    f"UPDATE toolkit_grades SET {assignments} WHERE grade_id = ?",
                    (*changes.values(), grade_id),
                )
            return self._grade(self._owned("toolkit_grades", "grade_id", grade_id, user_id), scale)

    def delete_grade(self, user_id: str, grade_id: str) -> None:
        with self.accounts._lock, self._db:
            self._owned("toolkit_grades", "grade_id", grade_id, user_id)
            self._db.execute("DELETE FROM toolkit_grades WHERE grade_id = ?", (grade_id,))


# -------------------------------------------------------------------- routes


def register_toolkit(app, accounts: AccountStore, current_user_dependency) -> ToolkitStore:
    """Mount account-protected toolkit routes using the application's auth dependency."""
    require_user = Depends(current_user_dependency)
    toolkit = ToolkitStore(accounts)
    app.state.toolkit = toolkit
    scale_query = Query(default="five")

    @app.exception_handler(ToolkitError)
    async def toolkit_error_handler(request: Request, exc: ToolkitError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code,
                            content={"detail": exc.detail, "code": exc.code})

    @app.get("/api/v1/toolkit/countdowns", response_model=list[Countdown])
    async def list_countdowns(user: UserRecord = require_user):
        return toolkit.list_countdowns(user.user_id)

    @app.post("/api/v1/toolkit/countdowns", response_model=Countdown,
              status_code=status.HTTP_201_CREATED)
    async def create_countdown(payload: CountdownWrite, user: UserRecord = require_user):
        return toolkit.create_countdown(user.user_id, payload)

    @app.patch("/api/v1/toolkit/countdowns/{countdown_id}", response_model=Countdown)
    async def update_countdown(countdown_id: str, payload: CountdownPatch,
                               user: UserRecord = require_user):
        return toolkit.update_countdown(user.user_id, countdown_id, payload)

    @app.delete("/api/v1/toolkit/countdowns/{countdown_id}", status_code=204)
    async def delete_countdown(countdown_id: str, user: UserRecord = require_user):
        toolkit.delete_countdown(user.user_id, countdown_id)
        return Response(status_code=204)

    @app.get("/api/v1/toolkit/habits", response_model=HabitBoard)
    async def habit_board(user: UserRecord = require_user):
        return toolkit.habit_board(user.user_id)

    @app.post("/api/v1/toolkit/habits", response_model=Habit, status_code=status.HTTP_201_CREATED)
    async def create_habit(payload: HabitWrite, user: UserRecord = require_user):
        return toolkit.create_habit(user.user_id, payload)

    @app.patch("/api/v1/toolkit/habits/{habit_id}", response_model=Habit)
    async def update_habit(habit_id: str, payload: HabitPatch, user: UserRecord = require_user):
        return toolkit.update_habit(user.user_id, habit_id, payload)

    @app.delete("/api/v1/toolkit/habits/{habit_id}", status_code=204)
    async def delete_habit(habit_id: str, user: UserRecord = require_user):
        toolkit.delete_habit(user.user_id, habit_id)
        return Response(status_code=204)

    @app.put("/api/v1/toolkit/habits/{habit_id}/checkins/{day}", response_model=Habit)
    async def set_checkin(habit_id: str, day: date, payload: CheckinWrite,
                          user: UserRecord = require_user):
        return toolkit.set_checkin(user.user_id, habit_id, day, payload.done)

    @app.get("/api/v1/toolkit/grades", response_model=GradeBook)
    async def grade_book(scale: GradeScale = scale_query, user: UserRecord = require_user):
        return toolkit.grade_book(user.user_id, scale)

    @app.post("/api/v1/toolkit/grades", response_model=GradeCourse,
              status_code=status.HTTP_201_CREATED)
    async def create_grade(payload: GradeWrite, scale: GradeScale = scale_query,
                           user: UserRecord = require_user):
        return toolkit.create_grade(user.user_id, payload, scale)

    @app.patch("/api/v1/toolkit/grades/{grade_id}", response_model=GradeCourse)
    async def update_grade(grade_id: str, payload: GradePatch, scale: GradeScale = scale_query,
                           user: UserRecord = require_user):
        return toolkit.update_grade(user.user_id, grade_id, payload, scale)

    @app.delete("/api/v1/toolkit/grades/{grade_id}", status_code=204)
    async def delete_grade(grade_id: str, user: UserRecord = require_user):
        toolkit.delete_grade(user.user_id, grade_id)
        return Response(status_code=204)

    # After-class recall cards share the toolkit's error handler and account scoping.
    from .recall import register_recall
    register_recall(app, accounts, current_user_dependency)
    return toolkit
