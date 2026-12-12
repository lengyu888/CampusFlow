"""A rejected attempt is not the final outcome of a turn's automatic memory work."""

from uuid import uuid4

from test_memory_service import operation, scene


async def goal_scene(tmp_path, values):
    store, _, service = scene(tmp_path)
    operation(store, "settings", enabled=True)

    class Extractor:
        async def extract(self, message, **kwargs):
            return [{"key": "long_term_goal", "value": values.pop(0), "evidence": message}]

    service.extractor = Extractor()
    return store, service


async def test_rejected_rewording_then_background_write_has_truthful_turn_receipt(tmp_path):
    store, service = await goal_scene(tmp_path, ["考研"])
    turn = str(uuid4())
    message = "我想要考研"
    service.prepare_turn("u", turn)
    result = service.agent_manage("u", session_id="s", message=message, turn_id=turn,
                                  action="create", key="long_term_goal", value="准备考研")
    assert result["status"] == "rejected"
    assert result["reason_code"] == "VALUE_NOT_SUPPORTED"
    assert result["final_for_turn"] is False
    with store.lock, store.connection:
        service.finish_run_inner("u", turn, "s", message, "deepseek-flash", True)
    assert store.turn_receipt("u", turn).state == "processing"
    assert await service.process_once()
    receipt = store.turn_receipt("u", turn)
    assert receipt.state == "completed"
    saved = [item for item in receipt.outcomes if not item.attempt]
    assert len(saved) == 1 and saved[0].state == "applied"
    assert saved[0].memory_id == store.snapshot("u").items[0].memory_id
    assert store.snapshot("u").items[0].value == "考研"
    assert store.turn_receipt("other", turn).state == "unavailable"


async def test_confirmation_reuses_goal_and_reports_no_new_item(tmp_path):
    second = "我确定要考研，以后按考研备考安排学习"
    store, service = await goal_scene(tmp_path, ["考研", second])
    ids = []
    for text in ("我想要考研", second):
        turn = str(uuid4())
        service.prepare_turn("u", turn)
        with store.lock, store.connection:
            service.finish_run_inner("u", turn, "s", text, "deepseek-flash", True)
        assert await service.process_once()
        items = store.snapshot("u").items
        assert len(items) == 1
        ids.append(items[0].memory_id)
    assert ids[0] == ids[1]
    result = store.turn_receipt("u", turn)
    assert result.state == "completed"
    assert [item.state for item in result.outcomes if not item.attempt] == ["unchanged"]


async def test_accepted_extraction_with_no_apply_is_not_a_saved_receipt(tmp_path):
    store, service = await goal_scene(tmp_path, ["考研"])
    turn = str(uuid4())
    service.prepare_turn("u", turn)
    result = service.agent_manage("u", session_id="s", message="我想要考研", turn_id=turn,
                                  action="create", key="long_term_goal", value="考研")
    assert result["status"] == "applied"
    with store.lock, store.connection:
        service.finish_run_inner("u", turn, "s", "我想要考研", "deepseek-flash", True)
    assert await service.process_once()
    assert len(store.snapshot("u").items) == 1
    outcomes = [item for item in store.turn_receipt("u", turn).outcomes if not item.attempt]
    assert len(outcomes) == 1 and outcomes[0].state == "applied"


async def test_disabled_during_processing_cannot_report_a_late_success(tmp_path):
    store, service = await goal_scene(tmp_path, ["考研"])
    turn = str(uuid4())
    service.prepare_turn("u", turn)
    with store.lock, store.connection:
        service.finish_run_inner("u", turn, "s", "我想要考研", "deepseek-flash", True)
    operation(store, "settings", enabled=False)
    assert not await service.process_once()
    assert store.turn_receipt("u", turn).state == "blocked"
    assert not store.snapshot("u").items
