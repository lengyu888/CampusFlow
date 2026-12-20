from datetime import date

import pytest
from httpx import AsyncClient

from campusflow_agent import countdowns
from campusflow_agent.accounts import AccountStore
from campusflow_agent.countdowns import CountdownStore, CountdownWrite

ROUTE = "/api/v1/toolkit/countdowns"


async def _login(client: AsyncClient, name: str) -> dict[str, str]:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"{name}@example.invalid",
            "password": "synthetic-only",
            "display_name": "合成账号",
        },
    )
    assert response.status_code == 201, response.text
    client.cookies.clear()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _create(client: AsyncClient, headers: dict[str, str], **fields) -> dict:
    payload = {"title": "合成倒数日", "target_date": "2026-12-15", **fields}
    response = await client.post(ROUTE, headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize("update_method", ["PATCH", "PUT"])
async def test_countdowns_round_trip_and_calendar_offsets(client, monkeypatch, update_method):
    monkeypatch.setattr(countdowns, "shanghai_today", lambda: date(2026, 12, 10))
    assert (await client.get(ROUTE)).status_code == 401
    assert (await client.post(ROUTE, json={
        "title": "未登录", "target_date": "2026-12-10",
    })).status_code == 401

    headers = await _login(client, "countdowns")
    assert (await client.get(ROUTE, headers=headers)).json() == []
    future = await _create(
        client, headers, title="  期末   考试  ", category="exam", note="  带证件  ",
    )
    current = await _create(
        client, headers, title="今天截止", target_date="2026-12-10", category="deadline",
    )
    past = await _create(
        client, headers, title="已办活动", target_date="2026-12-08", category="event",
    )
    pinned = await _create(
        client, headers, title="假期", target_date="2026-12-30", category="holiday", pinned=True,
    )
    response = await client.get(ROUTE, headers=headers)
    assert response.status_code == 200
    assert response.json() == [pinned, current, future, past]
    assert [item["days_left"] for item in response.json()] == [20, 0, 5, -2]
    assert future["title"] == "期末 考试"
    assert future["note"] == "带证件"

    path = f"{ROUTE}/{future['countdown_id']}"
    edited = await client.request(
        update_method,
        path,
        headers=headers,
        json={"title": "期末考试改期", "target_date": "2026-12-20", "note": "", "pinned": True},
    )
    assert edited.status_code == 200, edited.text
    updated = edited.json()
    assert updated["title"] == "期末考试改期"
    assert updated["note"] == ""
    assert updated["category"] == "exam"
    assert updated["days_left"] == 10
    assert updated["pinned"] is True
    unpinned = await client.request(update_method, path, headers=headers, json={"pinned": False})
    assert unpinned.status_code == 200, unpinned.text
    record = unpinned.json()
    assert record == {**updated, "pinned": False, "updated_at": record["updated_at"]}
    assert (await client.delete(path, headers=headers)).status_code == 204
    assert (await client.get(ROUTE, headers=headers)).json() == [pinned, current, past]
    assert (await client.delete(path, headers=headers)).status_code == 404


@pytest.mark.parametrize("update_method", ["PATCH", "PUT"])
async def test_owner_bound_api_and_capacity(client, monkeypatch, update_method):
    monkeypatch.setattr(countdowns, "shanghai_today", lambda: date(2026, 12, 10))
    monkeypatch.setattr(countdowns, "MAX_COUNTDOWNS", 1)
    headers = await _login(client, "countdowns-first")
    other_headers = await _login(client, "countdowns-other")
    first = await _create(client, headers)
    path = f"{ROUTE}/{first['countdown_id']}"
    assert (await client.get(ROUTE, headers=other_headers)).json() == []
    assert (await client.request(update_method, path, json={"pinned": True})).status_code == 401
    assert (await client.delete(path)).status_code == 401
    rejected = await client.request(
        update_method, path, headers=other_headers, json={"pinned": True}
    )
    assert rejected.status_code == 404 and rejected.json()["code"] == "NOT_FOUND"
    assert (await client.delete(path, headers=other_headers)).status_code == 404
    overflow = await client.post(
        ROUTE, headers=headers, json={"title": "第二个", "target_date": "2026-12-10"},
    )
    assert overflow.status_code == 409 and overflow.json()["code"] == "COUNTDOWN_LIMIT"
    other = await _create(client, other_headers)
    assert (await client.get(ROUTE, headers=headers)).json() == [first]
    assert (await client.get(ROUTE, headers=other_headers)).json() == [other]


@pytest.mark.parametrize(
    "invalid",
    [
        {"title": "  "},
        {"title": "长" * 61},
        {"target_date": "2026-02-29"},
        {"target_date": "2026-12-10T00:00:00"},
        {"target_date": 0},
        {"note": "长" * 201},
        {"category": "unsupported"},
        {"pinned": "false"},
    ],
)
async def test_rejected_input_never_creates_records(client, invalid):
    headers = await _login(client, "countdowns-invalid")
    body = {"title": "合成", "target_date": "2028-02-29", **invalid}
    assert (await client.post(ROUTE, headers=headers, json=body)).status_code == 422
    assert (await client.get(ROUTE, headers=headers)).json() == []


def test_reopens_countdowns_and_preserves_account_cascade(tmp_path):
    db = str(tmp_path / "existing.db")
    accounts = AccountStore(db)
    user = accounts.register(
        email="stored-countdown@example.invalid",
        password="synthetic-only",
        display_name="合成",
        api_key_encrypted="",
        api_key_hint="",
    )
    try:
        # The existing toolkit branch uses this table and field layout.
        with accounts._connection:
            accounts._connection.executescript("""
                CREATE TABLE toolkit_countdowns (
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
            """)
            accounts._connection.execute(
                "INSERT INTO toolkit_countdowns VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("cd-existing", user.user_id, "已有", "2026-12-10", "exam", "历史备注", 1,
                 "2026-12-01T00:00:00+00:00", "2026-12-01T00:00:00+00:00"),
            )
        store = CountdownStore(accounts)
        old = store.list(user.user_id)[0]
        assert old.countdown_id == "cd-existing" and old.pinned and old.note == "历史备注"
        created = store.create(user.user_id, CountdownWrite(
            title="新建", target_date=date(2028, 2, 29),
        ))
    finally:
        accounts._connection.close()

    reopened = AccountStore(db)
    try:
        store = CountdownStore(reopened)
        assert [item.countdown_id for item in store.list(user.user_id)] == [
            old.countdown_id, created.countdown_id,
        ]
        with reopened._connection:
            reopened._connection.execute("DELETE FROM users WHERE user_id = ?", (user.user_id,))
        assert store.list(user.user_id) == []
    finally:
        reopened._connection.close()
