import json
from types import SimpleNamespace

import httpx
import pytest
from langchain_openai import ChatOpenAI

from campusflow_agent.config import Settings
from campusflow_agent.memory_extractor import LangMemExtractor
from campusflow_agent.memory_types import MemoryExtractionResultV2


async def test_extractor_is_insert_only_and_disables_thinking_and_tracing(monkeypatch):
    captured = {}

    class Manager:
        async def ainvoke(self, payload, config):
            captured["payload"] = payload
            return [SimpleNamespace(content=MemoryExtractionResultV2.model_validate({
                "schema_version": 2, "items": [{"key": "session_minutes", "value": 25,
                                                "evidence": "我习惯每次专注25分钟"}]}))]

    def manager(model, **options):
        captured["model"] = model
        captured["options"] = options
        return Manager()

    monkeypatch.setattr("campusflow_agent.memory_extractor.create_memory_manager", manager)
    extractor = LangMemExtractor(Settings(_env_file=None), lambda user, model: "test-private-key")
    result = await extractor.extract("我习惯每次专注25分钟", user_id="u", model="deepseek-v4-pro")
    assert result.schema_version == 2 and result.items[0].value == 25
    assert captured["options"]["enable_updates"] is False
    assert captured["options"]["enable_deletes"] is False
    assert not captured["payload"].get("existing")
    assert captured["payload"]["max_steps"] == 1
    assert captured["model"].extra_body["thinking"] == {"type": "disabled"}
    assert captured["model"].extra_body["max_tokens"] <= 2048
    assert "items" in captured["options"]["instructions"]
    assert captured["options"]["schemas"] == [MemoryExtractionResultV2]


@pytest.mark.parametrize("raw", [[], [SimpleNamespace(content={"invalid": True})],
                                 [SimpleNamespace(content=" ")]])
async def test_missing_or_invalid_batch_is_retried_once_then_fails(monkeypatch, raw):
    calls = []

    class Manager:
        async def ainvoke(self, payload, config):
            calls.append(payload)
            return raw

    monkeypatch.setattr("campusflow_agent.memory_extractor.create_memory_manager",
                        lambda *args, **kwargs: Manager())
    extractor = LangMemExtractor(Settings(_env_file=None), lambda user, model: "offline-key")
    with pytest.raises(ValueError, match="MEMORY_EXTRACTION_INVALID"):
        await extractor.extract("我喜欢晚上学习", user_id="u", model="deepseek-v4-pro")
    assert len(calls) == 2


async def test_valid_empty_batch_is_not_retried(monkeypatch):
    calls = []

    class Manager:
        async def ainvoke(self, payload, config):
            calls.append(payload)
            return [SimpleNamespace(content=MemoryExtractionResultV2(schema_version=2, items=[]))]

    monkeypatch.setattr("campusflow_agent.memory_extractor.create_memory_manager",
                        lambda *args, **kwargs: Manager())
    result = await LangMemExtractor(Settings(_env_file=None), lambda *_: "offline-key").extract(
        "你好", user_id="u", model="deepseek-v4-pro")
    assert result.items == [] and len(calls) == 1


async def test_extractor_failure_does_not_echo_credentials(monkeypatch):
    extractor = LangMemExtractor(Settings(_env_file=None), lambda user, model: "")
    with pytest.raises(Exception) as error:
        await extractor.extract("我习惯晚上学习", user_id="u", model="deepseek-v4-pro")
    assert "test-private-key" not in str(error.value)


@pytest.mark.parametrize("items", [[], [{"key": "session_minutes", "value": 25,
                                       "evidence": "我习惯每次专注25分钟",
                                       "explicit_valid_until": None}]])
async def test_real_langmem_and_sdk_parse_v2_batch_with_offline_transport(monkeypatch, items):
    """Exercise the real LangMem/trustcall parser and SDK wire conversion without networking."""
    requests = []

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        assert body["tools"][0]["function"]["name"] == "MemoryExtractionResultV2"
        assert body["tools"][0]["function"]["parameters"]["properties"]["items"]["maxItems"] == 8
        return httpx.Response(200, json={
            "id": "offline-completion", "object": "chat.completion", "created": 1,
            "model": "deepseek-v4-pro", "choices": [{"index": 0, "finish_reason": "tool_calls",
                "message": {"role": "assistant", "content": None, "tool_calls": [{
                    "id": "batch-1", "type": "function", "function": {
                        "name": "MemoryExtractionResultV2",
                        "arguments": json.dumps({"schema_version": 2, "items": items},
                                                ensure_ascii=False)}}]}}],
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as offline_client:
        def offline_chat(**options):
            options["http_async_client"] = offline_client
            return ChatOpenAI(**options)

        monkeypatch.setattr("campusflow_agent.memory_extractor.ChatOpenAI", offline_chat)
        result = await LangMemExtractor(Settings(_env_file=None), lambda *_: "offline-key").extract(
            "我习惯每次专注25分钟", user_id="u", model="deepseek-v4-pro")
    assert len(requests) == 1
    assert result.model_dump(mode="json") == {"schema_version": 2, "items": items}
    assert [item.value for item in result.to_candidates()] == (["25"] if items else [])
