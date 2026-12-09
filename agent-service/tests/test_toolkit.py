from datetime import date, timedelta

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from test_api import register

from campusflow_agent.accounts import AccountStore
from campusflow_agent.toolkit import (
    CountdownPatch,
    CountdownWrite,
    GradeWrite,
    HabitWrite,
    ToolkitError,
    ToolkitStore,
    grade_point,
)


def user(accounts, name="first"):
    return accounts.register(email=f"{name}@example.invalid", password="synthetic-only",
                             display_name="合成", api_key_encrypted="", api_key_hint="").user_id


def test_grade_point_scales():
    assert grade_point(59.9, "five") == 0
    assert grade_point(60, "five") == 1.0
    assert grade_point(87, "five") == 3.7
    assert grade_point(100, "five") == 5.0
    assert [grade_point(s, "standard4") for s in (95, 85, 75, 65, 50)] == [4, 3, 2, 1, 0]
    assert [grade_point(s, "pku4") for s in (90, 86, 83, 80, 76, 73, 70, 65, 61)] == [
        4.0, 3.7, 3.3, 3.0, 2.7, 2.3, 2.0, 1.5, 1.0]


def test_countdowns_sort_pinned_then_upcoming_then_past_and_are_owner_scoped():
    accounts = AccountStore(":memory:")
    first, second = user(accounts), user(accounts, "second")
    toolkit = ToolkitStore(accounts)
    today = date.today()
    later = toolkit.create_countdown(first, CountdownWrite(
        title="  期末  考试 ", target_date=today + timedelta(days=30), category="exam"))
    assert later.title == "期末 考试"
    soon = toolkit.create_countdown(first, CountdownWrite(
        title="实验报告", target_date=today + timedelta(days=2), category="deadline"))
    past = toolkit.create_countdown(first, CountdownWrite(
        title="开学", target_date=today - timedelta(days=3)))
    pinned = toolkit.create_countdown(first, CountdownWrite(
        title="寒假", target_date=today + timedelta(days=60), category="holiday", pinned=True))
    order = [item.countdown_id for item in toolkit.list_countdowns(first, today)]
    assert order == [pinned.countdown_id, soon.countdown_id, later.countdown_id, past.countdown_id]
    assert toolkit.list_countdowns(second) == []
    with pytest.raises(ToolkitError) as error:
        toolkit.delete_countdown(second, soon.countdown_id)
    assert error.value.status_code == 404
    updated = toolkit.update_countdown(first, soon.countdown_id, CountdownPatch(pinned=True))
    assert updated.pinned and updated.title == "实验报告"
    toolkit.delete_countdown(first, past.countdown_id)
    assert len(toolkit.list_countdowns(first)) == 3


def test_countdown_title_cannot_be_blank():
    with pytest.raises(ValidationError):
        CountdownWrite(title="   ", target_date=date.today())


def test_habit_streaks_week_counts_and_checkin_bounds():
    accounts = AccountStore(":memory:")
    uid = user(accounts)
    toolkit = ToolkitStore(accounts)
    today = date(2026, 12, 9)  # Wednesday
    habit = toolkit.create_habit(uid, HabitWrite(title="背单词", hue=2, weekly_target=5))
    for offset in (1, 2, 3, 6, 7):
        habit = toolkit.set_checkin(uid, habit.habit_id, today - timedelta(days=offset), True,
                                    today=today)
    assert habit.done_today is False
    assert habit.streak == 3  # yesterday's run still counts until today ends
    assert habit.best_streak == 3
    assert habit.week_done == 2  # Monday and Tuesday of this week
    habit = toolkit.set_checkin(uid, habit.habit_id, today, True, today=today)
    assert habit.done_today and habit.streak == 4 and habit.best_streak == 4
    habit = toolkit.set_checkin(uid, habit.habit_id, today, True, today=today)
    assert habit.total_done == 6  # idempotent
    habit = toolkit.set_checkin(uid, habit.habit_id, today - timedelta(days=2), False, today=today)
    assert habit.streak == 2 and habit.best_streak == 2
    with pytest.raises(ToolkitError) as future:
        toolkit.set_checkin(uid, habit.habit_id, today + timedelta(days=1), True, today=today)
    assert future.value.code == "CHECKIN_FUTURE"
    with pytest.raises(ToolkitError) as old:
        toolkit.set_checkin(uid, habit.habit_id, today - timedelta(days=40), True, today=today)
    assert old.value.code == "CHECKIN_TOO_OLD"
    toolkit.delete_habit(uid, habit.habit_id)
    assert toolkit.habit_board(uid, today).habits == []


def test_grade_book_weights_by_credit_and_skips_uncounted_courses():
    accounts = AccountStore(":memory:")
    uid = user(accounts)
    toolkit = ToolkitStore(accounts)
    toolkit.create_grade(uid, GradeWrite(semester="2025-2026-1", title="高数", credit=5,
                                         score=90), "five")
    toolkit.create_grade(uid, GradeWrite(semester="2025-2026-1", title="英语", credit=2,
                                         score=70), "five")
    toolkit.create_grade(uid, GradeWrite(semester="2025-2026-2", title="体育", credit=1,
                                         score=60, counted=False), "five")
    book = toolkit.grade_book(uid, "five")
    assert book.overall.credits == 7 and book.overall.courses == 3
    assert book.overall.gpa == round((4.0 * 5 + 2.0 * 2) / 7, 3)
    assert book.overall.average == round((90 * 5 + 70 * 2) / 7, 2)
    assert [item.semester for item in book.semesters] == ["2025-2026-2", "2025-2026-1"]
    assert book.semesters[0].gpa is None
    assert toolkit.grade_book(uid, "standard4").overall.gpa == round((4 * 5 + 2 * 2) / 7, 3)


async def test_toolkit_routes_require_login_and_round_trip(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/toolkit/countdowns")).status_code == 401
    await register(client)
    created = await client.post("/api/v1/toolkit/countdowns", json={
        "title": "四级考试", "target_date": "2027-06-12", "category": "exam"})
    assert created.status_code == 201
    countdown = created.json()
    assert countdown["days_left"] > 0
    listed = (await client.get("/api/v1/toolkit/countdowns")).json()
    assert [item["countdown_id"] for item in listed] == [countdown["countdown_id"]]
    assert (await client.post("/api/v1/toolkit/countdowns", json={
        "title": "x", "target_date": "2027-01-01", "category": "party"})).status_code == 422

    habit = (await client.post("/api/v1/toolkit/habits", json={"title": "晨跑"})).json()
    board = (await client.get("/api/v1/toolkit/habits")).json()
    checked = await client.put(
        f"/api/v1/toolkit/habits/{habit['habit_id']}/checkins/{board['today']}",
        json={"done": True})
    assert checked.status_code == 200 and checked.json()["done_today"] is True

    grade = await client.post("/api/v1/toolkit/grades?scale=pku4", json={
        "semester": "大一上", "title": "C 语言", "credit": 4, "score": 86})
    assert grade.status_code == 201 and grade.json()["grade_point"] == 3.7
    book = (await client.get("/api/v1/toolkit/grades?scale=pku4")).json()
    assert book["overall"]["gpa"] == 3.7
    assert (await client.get("/api/v1/toolkit/grades?scale=ten")).status_code == 422
    deleted = await client.delete(f"/api/v1/toolkit/grades/{grade.json()['grade_id']}")
    assert deleted.status_code == 204
    missing = await client.delete(f"/api/v1/toolkit/grades/{grade.json()['grade_id']}")
    assert missing.status_code == 404 and missing.json()["code"] == "NOT_FOUND"


def test_prompt_context_is_empty_without_data_and_lists_near_items():
    accounts = AccountStore(":memory:")
    uid = user(accounts)
    toolkit = ToolkitStore(accounts)
    today = date(2026, 12, 9)
    assert toolkit.prompt_context(uid, today) == ""
    soon, far = today + timedelta(days=9), today + timedelta(days=90)
    toolkit.create_countdown(uid, CountdownWrite(title="四级", target_date=soon, category="exam"))
    toolkit.create_countdown(uid, CountdownWrite(title="远期", target_date=far))
    habit = toolkit.create_habit(uid, HabitWrite(title="背单词"))
    toolkit.set_checkin(uid, habit.habit_id, today, True, today=today)
    context = toolkit.prompt_context(uid, today)
    assert "四级（2026-12-18，还有 9 天）" in context
    assert "远期" not in context
    assert "背单词（今天已打卡，连续 1 天）" in context
    assert "不能修改" in context
