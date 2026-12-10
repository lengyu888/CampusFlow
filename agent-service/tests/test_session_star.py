import sqlite3

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from test_api import ONBOARDING_PAYLOAD, register

from campusflow_agent.schemas import SessionStarRequest
from campusflow_agent.session_service import SessionService
from campusflow_agent.store import CampusStore


def test_star_persists_is_owner_scoped_and_keeps_recency_order(tmp_path) -> None:
    database_path = str(tmp_path / "campusflow.db")
    store = CampusStore(database_path)
    store.append_history("user-1", "older", "user", "期末复习安排", "deepseek-flash")
    store.append_history("user-1", "newer", "user", "本周课表", "deepseek-flash")
    store.append_history("user-2", "older", "user", "别人的会话", "deepseek-flash")

    starred = store.star_session("user-1", "older", True)
    assert starred.starred is True and starred.session_id == "older"
    assert [item.session_id for item in store.list_sessions("user-1")] == ["newer", "older"]
    assert store.list_sessions("user-2")[0].starred is False
    with pytest.raises(KeyError):
        store.star_session("user-2", "newer", True)

    reopened = CampusStore(database_path)
    assert {item.session_id: item.starred for item in reopened.list_sessions("user-1")} == {
        "newer": False, "older": True}
    assert reopened.rename_session("user-1", "older", "期末").starred is True
    context = SessionService(reopened, reopened._connection).context("user-1", "older")
    assert context.summary is not None and context.summary.starred is True
    assert reopened.star_session("user-1", "older", False).starred is False


def test_existing_database_gains_the_star_column(tmp_path) -> None:
    database_path = str(tmp_path / "legacy.db")
    with sqlite3.connect(database_path) as legacy:
        legacy.execute("""
            CREATE TABLE conversation_sessions (
                user_id TEXT NOT NULL, session_id TEXT NOT NULL, title TEXT NOT NULL,
                model_name TEXT NOT NULL DEFAULT 'deepseek-v4-pro',
                last_message TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
                PRIMARY KEY (user_id, session_id))
        """)
    store = CampusStore(database_path)
    store.append_history("user-1", "thread", "user", "旧库里的会话", "deepseek-flash")
    assert store.list_sessions("user-1")[0].starred is False
    assert store.star_session("user-1", "thread", True).starred is True


def test_memory_store_stars_and_forgets_on_delete() -> None:
    store = CampusStore()
    store.append_history("user-1", "thread", "user", "帮我规划期末复习")
    store.append_history("user-1", "thread", "assistant", "好的。")
    assert store.star_session("user-1", "thread", True).starred is True
    assert store.list_sessions("user-1")[0].starred is True
    store.delete_session("user-1", "thread")
    assert ("user-1", "thread") not in store._session_stars
    assert store.list_sessions("user-1") == []
    with pytest.raises(KeyError):
        store.star_session("user-1", "missing", True)


def test_star_request_accepts_only_a_boolean() -> None:
    assert SessionStarRequest(starred=True).starred is True
    with pytest.raises(ValidationError):
        SessionStarRequest(starred="yes")
    with pytest.raises(ValidationError):
        SessionStarRequest(starred=True, title="x")


@pytest.mark.asyncio
async def test_star_route_requires_login_and_round_trips(client: AsyncClient) -> None:
    anonymous = await client.put("/api/v1/sessions/s-1/star", json={"starred": True})
    assert anonymous.status_code == 401
    await register(client)
    assert (await client.put("/api/v1/onboarding", json=ONBOARDING_PAYLOAD)).status_code == 200
    chat = await client.post("/api/v1/chat", json={
        "session_id": "s-1", "model": "deepseek-v4-pro", "message": "安排复习"})
    assert chat.status_code == 200
    starred = await client.put("/api/v1/sessions/s-1/star", json={"starred": True})
    assert starred.status_code == 200 and starred.json()["starred"] is True
    sessions = (await client.get("/api/v1/sessions")).json()
    assert [(item["session_id"], item["starred"]) for item in sessions] == [("s-1", True)]
    assert (await client.put("/api/v1/sessions/s-1/star", json={"starred": 1})).status_code == 422
    missing = await client.put("/api/v1/sessions/none/star", json={"starred": True})
    assert missing.status_code == 404
