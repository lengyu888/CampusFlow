"""Exercise V3 through the actual LangMem/SDK parser without external networking."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
from langchain_openai import ChatOpenAI

from campusflow_agent.config import Settings
from campusflow_agent.memory_conversation import build_conversation, contextual_candidates
from campusflow_agent.memory_extractor import LangMemExtractor
from campusflow_agent.schemas import HistoryMessage


def conversation():
    now = datetime.now(UTC)
    return build_conversation("private-user", "private-session", "private-turn", 7,
        "对，之后都这么安排", [
            HistoryMessage(role="user", content="我晚上经常有社团活动", created_at=now),
            HistoryMessage(role="assistant", content="以后学习安排尽量放上午？", created_at=now),
        ], evidenced_at=now + timedelta(seconds=1))


@pytest.mark.parametrize("empty", [False, True])
async def test_real_langmem_sdk_routes_frozen_context_to_v3_without_authority_fields(
    monkeypatch, empty,
):
    context = conversation()
    items = [] if empty else [{
        "key": "preferred_period", "value": "morning",
        "assertion": {"message_ref": "h1", "quote": "以后学习安排尽量放上午"},
        "acceptance": {"message_ref": "current", "quote": "对，之后都这么安排"},
        "context_refs": [], "explicit_valid_until": None,
    }]
    requests = []

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        assert body["tools"][0]["function"]["name"] == "MemoryExtractionResultV3"
        wrapped = next(message["content"] for message in body["messages"]
                       if message["role"] == "user")
        # LangMem wraps the original user material in its conversation envelope.
        start = wrapped.index('{"context_version"')
        data = json.JSONDecoder().raw_decode(wrapped[start:])[0]
        assert data["current_ref"] == "current"
        assert [(message["ref"], message["role"], message["text"])
                for message in data["messages"]] == [
            ("h0", "user", "我晚上经常有社团活动"),
            ("h1", "assistant", "以后学习安排尽量放上午？"),
            ("current", "user", "对，之后都这么安排"),
        ]
        assert not {"user_id", "session_id", "generation", "turn_id"} & data.keys()
        assert all("private-user" not in str(message["content"]) for message in body["messages"])
        return httpx.Response(200, json={
            "id": "offline", "object": "chat.completion", "created": 1,
            "model": "deepseek-v4-pro", "choices": [{"index": 0, "finish_reason": "tool_calls",
                "message": {"role": "assistant", "content": None, "tool_calls": [{
                    "id": "batch", "type": "function", "function": {
                        "name": "MemoryExtractionResultV3", "arguments": json.dumps({
                            "schema_version": 3, "items": items}, ensure_ascii=False)}}]}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as offline:
        def chat(**options):
            options["http_async_client"] = offline
            return ChatOpenAI(**options)

        monkeypatch.setattr("campusflow_agent.memory_extractor.ChatOpenAI", chat)
        result = await LangMemExtractor(Settings(_env_file=None), lambda *_: "offline-key").extract(
            "对，之后都这么安排", user_id="u", model="deepseek-v4-pro", context=context)
    assert len(requests) == 1
    assert result.model_dump(mode="json") == {"schema_version": 3, "items": items}
    assert [candidate.value for candidate, _ in contextual_candidates(context, result)] == (
        [] if empty else ["morning"])


async def test_v3_structural_retry_reuses_the_same_frozen_context(monkeypatch):
    payloads = []

    class Manager:
        async def ainvoke(self, payload, config):
            payloads.append(payload)
            return [SimpleNamespace(content={"schema_version": 2, "items": []})]

    monkeypatch.setattr("campusflow_agent.memory_extractor.create_memory_manager",
                        lambda *args, **kwargs: Manager())
    with pytest.raises(ValueError, match="MEMORY_EXTRACTION_INVALID"):
        await LangMemExtractor(Settings(_env_file=None), lambda *_: "offline-key").extract(
            "对，之后都这么安排", user_id="u", model="deepseek-v4-pro", context=conversation())
    assert len(payloads) == 2
    assert payloads[0]["messages"][0] == payloads[1]["messages"][0]
