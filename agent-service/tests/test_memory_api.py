"""Authenticated memory routes without loading the chatbot/provider runtime."""

import sqlite3
from threading import RLock
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient

from campusflow_agent.config import Settings
from campusflow_agent.memory_api import register_memories
from campusflow_agent.memory_service import MemoryService
from campusflow_agent.memory_store import MemoryStore


@pytest.fixture
async def client():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    store = MemoryStore(connection, RLock())
    app = FastAPI()

    def user(authorization: str | None = Header(default=None)):
        if not authorization:
            raise HTTPException(401, "请先登录")
        return SimpleNamespace(user_id=authorization)

    register_memories(app, store, user)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http
    connection.close()


async def test_lifecycle_api_keeps_legacy_value_and_review_is_versioned(client):
    headers = {"Authorization": "alice"}
    saved = await client.post("/api/v1/memories/operations", headers=headers, json={
        "operation_id": str(uuid4()), "base_revision": 0, "action": "save",
        "key": "session_minutes", "value": "25", "explicit_valid_until": "2099-01-01"})
    assert saved.status_code == 200
    data = saved.json()
    item = data["items"][0]
    assert item["value"] == "25"
    assert item["approval_status"] == "accepted"
    assert item["lifecycle_status"] == "active"
    assert item["expires_at"] == "2099-01-02T00:00:00+08:00"
    body = {"operation_id": str(uuid4()), "base_revision": data["revision"],
            "action": "review", "memory_id": item["memory_id"]}
    reviewed = await client.post("/api/v1/memories/operations", headers=headers, json=body)
    assert reviewed.status_code == 200
    assert reviewed.json()["items"][0]["last_confirmed_at"]
    retry = await client.post("/api/v1/memories/operations", headers=headers, json=body)
    assert retry.json() == reviewed.json()
    stale = await client.post("/api/v1/memories/operations", headers=headers,
                              json={**body, "operation_id": str(uuid4())})
    assert stale.status_code == 409
    other = await client.get("/api/v1/memories", headers={"Authorization": "bob"})
    assert other.json()["items"] == []


async def test_api_uses_authenticated_owner_and_returns_public_snapshot(client):
    assert (await client.get("/api/v1/memories")).status_code == 401
    first = await client.get("/api/v1/memories", headers={"Authorization": "alice"})
    assert first.json() == {"enabled": False, "revision": 0, "items": [], "proposals": []}
    request = {
        "operation_id": str(uuid4()),
        "base_revision": 0,
        "action": "save",
        "key": "response_style",
        "value": "concise",
    }
    saved = await client.post(
        "/api/v1/memories/operations", json=request, headers={"Authorization": "alice"}
    )
    assert saved.status_code == 200
    assert set(saved.json()["items"][0]) == {
        "memory_id",
        "key",
        "value",
        "status",
        "source_excerpt",
        "source_session_id",
        "origin",
        "updated_at",
        "schema_version",
        "approval_status",
        "lifecycle_status",
        "created_at",
        "last_evidenced_at",
        "last_confirmed_at",
        "review_at",
        "expires_at",
        "policy_version",
        "timestamp_source",
    }
    other = await client.get("/api/v1/memories", headers={"Authorization": "bob"})
    assert other.json()["items"] == []
    forged = await client.post(
        "/api/v1/memories/operations",
        json={**request, "user_id": "bob"},
        headers={"Authorization": "alice"},
    )
    assert forged.status_code == 422


async def test_api_conflict_is_fixed_public_error_and_retry_is_idempotent(client):
    request = {
        "operation_id": str(uuid4()),
        "base_revision": 0,
        "action": "settings",
        "enabled": True,
    }
    headers = {"Authorization": "alice"}
    initial = await client.post("/api/v1/memories/operations", json=request, headers=headers)
    retried = await client.post("/api/v1/memories/operations", json=request, headers=headers)
    assert initial.json() == retried.json()
    stale = await client.post(
        "/api/v1/memories/operations",
        headers=headers,
        json={"operation_id": str(uuid4()), "base_revision": 0, "action": "clear"},
    )
    assert stale.status_code == 409
    assert stale.json()["code"] == "MEMORY_REVISION_CONFLICT"
    assert isinstance(stale.json()["detail"], str)


async def test_resolution_route_authenticates_validates_revision_and_retries(tmp_path):
    connection = sqlite3.connect(tmp_path / "proposal.sqlite", check_same_thread=False)
    store = MemoryStore(connection, RLock())
    service = MemoryService(store, Settings(_env_file=None), None)
    app = FastAPI()

    def user(authorization: str | None = Header(default=None)):
        if not authorization:
            raise HTTPException(401)
        return SimpleNamespace(user_id=authorization)

    register_memories(app, store, user, service)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        headers = {"Authorization": "u"}
        await http.post("/api/v1/memories/operations", headers=headers, json={
            "operation_id": str(uuid4()), "base_revision": 0,
            "action": "settings", "enabled": True})
        result = service.agent_manage("u", session_id="s", message="请记住我有长期失眠",
            turn_id="health", action="create", key="health", value="长期失眠")
        url = f"/api/v1/memories/proposals/{result['proposal_id']}/resolve"
        body = {"operation_id": str(uuid4()), "base_revision": result["revision"],
                "decision": "accept"}
        assert (await http.post(url, json=body)).status_code == 401
        other = await http.post(url, headers={"Authorization": "other"}, json=body)
        assert other.status_code == 404
        invalid = await http.post(url, headers=headers, json={**body, "decision": "maybe"})
        assert invalid.status_code == 422
        stale = await http.post(url, headers=headers, json={**body, "base_revision": 0})
        assert stale.status_code == 409
        accepted = await http.post(url, headers=headers, json=body)
        assert accepted.status_code == 200 and accepted.json()["proposals"] == []
        assert accepted.json()["items"][0]["origin"] == "manual"
        assert (await http.post(url, headers=headers, json=body)).json() == accepted.json()
    connection.close()
