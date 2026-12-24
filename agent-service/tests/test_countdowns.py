import json
from datetime import UTC, date, datetime, timedelta

import pytest
from httpx import AsyncClient

from campusflow_agent import countdowns
from campusflow_agent.accounts import AccountStore
from campusflow_agent.countdowns import CountdownStore, CountdownWrite
from campusflow_agent.hduhelp import RESOURCE_REQUESTS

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


async def test_countdowns_round_trip_and_calendar_offsets(client, monkeypatch):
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
    edited = await client.patch(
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
    unpinned = await client.patch(path, headers=headers, json={"pinned": False})
    assert unpinned.status_code == 200, unpinned.text
    record = unpinned.json()
    assert record == {**updated, "pinned": False, "updated_at": record["updated_at"]}
    assert (await client.delete(path, headers=headers)).status_code == 204
    assert (await client.get(ROUTE, headers=headers)).json() == [pinned, current, past]
    assert (await client.delete(path, headers=headers)).status_code == 404


async def test_owner_bound_api_and_capacity(client, monkeypatch):
    monkeypatch.setattr(countdowns, "shanghai_today", lambda: date(2026, 12, 10))
    monkeypatch.setattr(countdowns, "MAX_COUNTDOWNS", 1)
    headers = await _login(client, "countdowns-first")
    other_headers = await _login(client, "countdowns-other")
    first = await _create(client, headers)
    path = f"{ROUTE}/{first['countdown_id']}"
    assert (await client.get(ROUTE, headers=other_headers)).json() == []
    assert (await client.patch(path, json={"pinned": True})).status_code == 401
    assert (await client.delete(path)).status_code == 401
    rejected = await client.patch(path, headers=other_headers, json={"pinned": True})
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


OVERVIEW = ROUTE + "?include_exams=true"
SYNC = ROUTE + "/refresh-exams"


async def _with_exams(client, headers, rows):
    state = client._transport.app.state
    accounts = state.account_store
    vault = state.api_key_vault
    uid = (await client.get("/api/v1/me", headers=headers)).json()["user_id"]
    accounts.save_hduhelp_connection(
        user_id=uid, access_token_encrypted=vault.encrypt("test-credential"),
        refresh_token_encrypted=None, token_type="Bearer", scopes=[],
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    accounts.save_hduhelp_resources(
        user_id=uid, resources={"exams": vault.encrypt(json.dumps(rows))},
    )
    return uid


async def test_exam_overview_is_read_only_private_and_does_not_consume_quota(client, monkeypatch):
    monkeypatch.setattr(countdowns, "shanghai_today", lambda: date(2027, 1, 11))
    monkeypatch.setattr(countdowns, "MAX_COUNTDOWNS", 1)
    assert (await client.get(OVERVIEW)).status_code == 401
    assert (await client.post(SYNC)).status_code == 401
    headers = await _login(client, "exam-owner")
    morning = {"course": "软件工程", "examTime": "2027-01-11 09:00-11:00",
               "staffId": "private-staff", "selectCode": "secret-code",
               "classroom": "第九教室", "seat": "08"}
    uid = await _with_exams(client, headers, [
        {"course": "编译原理", "examTime": "2027-01-11 14:00-16:00", "seat": 0},
        morning, morning,
        {"courseName": "网络", "examDate": "2027-01-13", "time": "9:00~11:00"},
        {"course": "历史", "examTime": "2027-01-02"},
        {"course": "实验", "examTime": "2027-01-13T18:00:00Z"},
        {"course": "无效", "examTime": "2027-02-30"}, {"course": "待通知"},
    ])
    manual = await _create(client, headers, category="exam", pinned=True, title="手动考试")
    response = await client.get(OVERVIEW, headers=headers)
    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]
    assert "private-staff" not in response.text and "secret-code" not in response.text
    result = response.json()
    assert result["can_refresh_exams"]
    assert "5 场考试" in result["exam_message"] and "2 条" in result["exam_message"]
    first, *exams = result["items"]
    assert first == manual
    assert [e["days_left"] for e in exams] == [0, 0, 2, 3, -9]
    assert [e["exam_time"] for e in exams] == ["09:00–11:00", "14:00–16:00", "09:00–11:00",
                                              "02:00", ""]
    assert exams[0]["classroom"] == "第九教室" and exams[0]["seat"] == "08"
    assert exams[1]["seat"] == "0"
    assert all(e["source"] == "hduhelp" and e["category"] == "exam" for e in exams)
    path = ROUTE + "/" + exams[0]["countdown_id"]
    assert (await client.patch(path, headers=headers, json={"pinned": True})).status_code == 404
    assert (await client.delete(path, headers=headers)).status_code == 404
    assert (await client.get(ROUTE, headers=headers)).json() == [manual]
    assert (await client.get(OVERVIEW, headers=headers)).json()["items"] == result["items"]
    other = await _login(client, "exam-other")
    hidden = (await client.get(OVERVIEW, headers=other)).json()
    assert hidden["items"] == [] and not hidden["can_refresh_exams"]
    client._transport.app.state.account_store.delete_hduhelp_connection(uid)
    assert (await client.get(OVERVIEW, headers=headers)).json()["items"] == [manual]


async def test_exam_sync_reschedule_failure_and_empty_snapshot(client, monkeypatch):
    headers = await _login(client, "exam-refresh")
    state = client._transport.app.state
    uid = await _with_exams(client, headers, [{"course": "课程", "examTime": "2027-01-11"}])
    manual = await _create(client, headers, title="假期")
    calls = []
    rows = [{"course": "课程", "examTime": "2027-01-19 08:30-10:00", "seat": 4}]

    async def fetch(token, path, *, params):
        assert token == "test-credential"
        calls.append((path, params))
        if len(calls) == 2:
            raise TimeoutError("private-upstream-error")
        return rows

    monkeypatch.setattr(state.hduhelp_service, "resource_request", fetch)
    assert len((await client.get(OVERVIEW, headers=headers)).json()["items"]) == 2
    assert not calls
    updated = (await client.post(SYNC, headers=headers)).json()
    assert calls == [RESOURCE_REQUESTS["exams"]]
    exams = [e for e in updated["items"] if e.get("source")]
    assert len(exams) == 1 and exams[0]["target_date"] == "2027-01-19"
    assert (await client.get(OVERVIEW, headers=headers)).json() == updated
    failed = (await client.post(SYNC, headers=headers)).json()
    assert "上次" in failed["exam_message"] and "private" not in failed["exam_message"]
    assert failed["items"] == updated["items"]
    rows.clear()
    cleared = (await client.post(SYNC, headers=headers)).json()
    assert cleared["items"] == [manual] and "暂无考试安排" in cleared["exam_message"]
    state.account_store.save_hduhelp_resources(user_id=uid, resources={"exams": "invalid"})
    broken = (await client.get(OVERVIEW, headers=headers)).json()
    assert broken["items"] == [manual] and "无法读取" in broken["exam_message"]


async def test_shared_exam_refresh_and_stale_warning(client, monkeypatch):
    headers = await _login(client, "exam-shared-snapshot")
    state = client._transport.app.state
    uid = await _with_exams(client, headers, [])
    calls = []

    async def fetch(token, path, *, params):
        calls.append((path, params))
        return {"exams": [
            {"course": "实验", "examTime": "2027-01-10 14:00-16:00"},
            {"course": "实验", "examTime": "2027-01-10 08:00-10:00"},
        ]}

    monkeypatch.setattr(state.hduhelp_service, "resource_request", fetch)
    result = await client.post("/api/v1/hduhelp/resources/exams/refresh", headers=headers)
    assert result.status_code == 200
    overview = (await client.get(OVERVIEW, headers=headers)).json()
    assert [item["exam_time"] for item in overview["items"]] == ["08:00–10:00", "14:00–16:00"]
    assert len({item["countdown_id"] for item in overview["items"]}) == 2
    connection = state.account_store._connection
    with connection:
        connection.execute(
            "UPDATE hduhelp_resource_cache SET synced_at=? WHERE user_id=? AND resource='exams'",
            ((datetime.now(UTC) - timedelta(days=3)).isoformat(), uid),
        )
    old = (await client.get(OVERVIEW, headers=headers)).json()
    assert len(old["items"]) == 2 and "重新同步" in old["exam_message"]
    assert calls == [RESOURCE_REQUESTS["exams"]]
