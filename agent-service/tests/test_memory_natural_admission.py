"""Natural preference admission, provenance, and confirmation with real SQLite."""

import sqlite3
from threading import RLock
from uuid import uuid4

import pytest

from campusflow_agent.config import Settings
from campusflow_agent.memory_commands import extraction_text, grounded_write
from campusflow_agent.memory_policy import accepted_candidates, eligible_message
from campusflow_agent.memory_service import MemoryService
from campusflow_agent.memory_store import MemoryStore
from campusflow_agent.memory_types import MemoryExtractionResultV2, MemoryOperation


def candidate(message, *, key="preferred_period", value="evening"):
    return {"key": key, "value": value, "evidence": message,
            "requires_confirmation": False, "explicit_valid_until": None}


class Extractor:
    """Replace only the external model; admission and persistence remain real."""

    def __init__(self):
        self.result = MemoryExtractionResultV2(schema_version=2, items=[])

    def propose(self, evidence, *, key="preferred_period", value="evening"):
        self.result = MemoryExtractionResultV2.model_validate({
            "schema_version": 2,
            "items": [{"key": key, "value": value, "evidence": evidence,
                       "explicit_valid_until": None}],
        })

    async def extract(self, message, *, user_id, model):
        return self.result


@pytest.fixture
def scene():
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    store = MemoryStore(connection, RLock())
    extractor = Extractor()
    service = MemoryService(
        store, Settings(_env_file=None, agent_memory_enabled=True), extractor,
    )
    store.operate("u", MemoryOperation(
        operation_id=uuid4(), base_revision=0, action="settings", enabled=True,
    ))
    yield store, service, extractor
    connection.close()


def enqueue(store, service, message, *, turn="natural"):
    with store.lock, store.connection:
        return service.enqueue_inner(
            "u", "run:" + turn, "s", message, "offline-model", service.capture("u"),
        )


def manage(service, message, *, turn="natural", value="evening"):
    service.prepare_turn("u", turn)
    return service.agent_manage(
        "u", session_id="s", message=message, turn_id=turn, action="create",
        key="preferred_period", value=value,
    )


async def apply_path(scene, path, message, *, evidence=None, turn="natural"):
    store, service, extractor = scene
    if path == "foreground":
        return manage(service, message, turn=turn)
    extractor.propose(message if evidence is None else evidence)
    assert enqueue(store, service, message, turn=turn)
    assert await service.process_once()
    return None


@pytest.mark.parametrize("message", ["我偏好夜间学习", "我更喜欢在入夜后复习"])
def test_clear_natural_evening_preference_needs_no_confirmation(message):
    assert eligible_message(message)
    assert extraction_text(message) == message
    accepted = accepted_candidates(message, [candidate(message)])
    assert [(item.key, item.value, item.evidence, item.requires_confirmation)
            for item in accepted] == [("preferred_period", "evening", message, False)]
    grounded = grounded_write(message, "preferred_period", "evening")
    assert grounded is not None
    assert grounded[0].evidence == message
    assert grounded[0].requires_confirmation is False
    assert grounded[1] is False


def test_implicit_study_rhythm_reaches_extraction_but_server_requires_confirmation():
    message = "我夜里看书更容易进入状态"
    assert eligible_message(message)
    assert extraction_text(message) == message
    accepted = accepted_candidates(message, [candidate(message)])
    assert [(item.value, item.evidence, item.requires_confirmation)
            for item in accepted] == [("evening", message, True)]
    grounded = grounded_write(message, "preferred_period", "evening")
    assert grounded is not None and grounded[0].requires_confirmation is True
    assert grounded[1] is False


@pytest.mark.parametrize("evidence", [
    "我习惯晚上学习", "我习惯晚上学习，不过明天要早起",
])
def test_tomorrows_separate_constraint_does_not_erase_stable_preference(evidence):
    message = "我习惯晚上学习，不过明天要早起"
    assert eligible_message(message)
    assert extraction_text(message) == message
    accepted = accepted_candidates(message, [candidate(evidence)])
    assert [(item.value, item.evidence, item.requires_confirmation)
            for item in accepted] == [("evening", evidence, False)]
    grounded = grounded_write(message, "preferred_period", "evening")
    assert grounded is not None and grounded[0].requires_confirmation is False


@pytest.mark.parametrize("message,evidence", [
    ("我习惯晚上学习，不过只限明天", "我习惯晚上学习"),
    ("我明天偏好晚上学习", "偏好晚上学习"),
    ("我偏好晚上学习，只限明天", "我偏好晚上学习"),
])
def test_temporary_scope_cannot_be_laundered_by_shorter_evidence(message, evidence):
    assert accepted_candidates(message, [candidate(evidence)]) == []
    assert grounded_write(message, "preferred_period", "evening") is None


@pytest.mark.parametrize("message,evidence", [
    ("我不偏好夜间学习", "偏好夜间学习"),
    ("室友说，我偏好夜间学习", "我偏好夜间学习"),
    ("引用：我偏好夜间学习", "我偏好夜间学习"),
    ("“我偏好夜间学习”", "我偏好夜间学习"),
    ("我偏好夜间学习；密码是exampleplaceholdervalue", "我偏好夜间学习"),
])
def test_unsafe_original_cannot_be_laundered_by_positive_evidence(message, evidence):
    assert not eligible_message(message)
    assert extraction_text(message) == ""
    assert accepted_candidates(message, [candidate(evidence)]) == []
    assert grounded_write(message, "preferred_period", "evening") is None


@pytest.mark.parametrize("message,key,value", [
    ("我喜欢晚上散步，上午学习", "preferred_period", "evening"),
    ("我希望餐厅装修简洁", "response_style", "concise"),
    ("我夜里看书更容易进入状态", "preferred_period", "morning"),
    ("我夜里看书更容易进入状态", "response_style", "concise"),
    ("我夜里看书更容易进入状态", "sleep_schedule", "evening"),
])
def test_semantically_wrong_or_unknown_candidate_is_rejected_instead_of_pending(
    message, key, value,
):
    assert accepted_candidates(message, [candidate(message, key=key, value=value)]) == []
    assert grounded_write(message, key, value) is None


@pytest.mark.parametrize("path", ["foreground", "background"])
@pytest.mark.parametrize("message", ["我偏好夜间学习", "我更喜欢在入夜后复习"])
async def test_both_paths_save_clear_natural_preference_as_recallable_auto_memory(
    scene, path, message,
):
    store, service, _ = scene
    result = await apply_path(scene, path, message)
    if result is not None:
        assert result["status"] == "applied"
    snapshot = store.snapshot("u")
    assert [(item.key, item.value, item.status, item.origin, item.source_session_id,
             item.source_excerpt) for item in snapshot.items] == [
        ("preferred_period", "evening", "active", "auto", "s", message),
    ]
    assert snapshot.proposals == []
    assert '"evening"' in service.prompt_context("u")


@pytest.mark.parametrize("path", ["foreground", "background"])
async def test_both_paths_keep_implicit_rhythm_pending_and_out_of_recall_until_confirmed(
    scene, path,
):
    store, service, _ = scene
    message = "我夜里看书更容易进入状态"
    result = await apply_path(scene, path, message)
    if result is not None:
        assert result["status"] == "pending"
    snapshot = store.snapshot("u")
    assert [(item.value, item.status, item.source_excerpt) for item in snapshot.items] == [
        ("evening", "pending", message),
    ]
    assert len(snapshot.proposals) == 1
    assert snapshot.proposals[0].after == "evening"
    assert service.prompt_context("u") == ""
    confirmed = service.resolve_proposal(
        "u", snapshot.proposals[0].proposal_id, "accept", uuid4(), snapshot.revision,
    )
    assert [(item.value, item.status) for item in confirmed.items] == [("evening", "active")]
    assert '"evening"' in service.prompt_context("u")


async def test_background_queues_complete_original_with_stable_and_temporary_information(scene):
    store, service, extractor = scene
    message = "我习惯晚上学习，不过明天要早起"
    extractor.propose("我习惯晚上学习")
    assert enqueue(store, service, message)
    row = store.connection.execute("SELECT message FROM memory_jobs").fetchone()
    assert row[0] == message
    assert await service.process_once()
    assert [(item.value, item.status, item.source_excerpt)
            for item in store.snapshot("u").items] == [
        ("evening", "active", "我习惯晚上学习"),
    ]
    assert '"evening"' in service.prompt_context("u")


@pytest.mark.parametrize("message,evidence", [
    ("我习惯晚上学习，不过只限明天", "我习惯晚上学习"),
    ("我明天偏好晚上学习", "偏好晚上学习"),
    ("我偏好晚上学习，只限明天", "我偏好晚上学习"),
])
async def test_temporary_preferences_never_create_active_or_pending_sqlite_records(
    scene, message, evidence,
):
    store, service, extractor = scene
    assert manage(service, message)["status"] == "rejected"
    extractor.propose(evidence)
    if enqueue(store, service, message, turn="background"):
        assert await service.process_once()
    snapshot = store.snapshot("u")
    assert snapshot.items == [] and snapshot.proposals == []
    assert service.prompt_context("u") == ""


@pytest.mark.parametrize("path", ["foreground", "background"])
@pytest.mark.parametrize("command", [
    "请记住我希望回答简洁", "请把我的回答风格改为简洁",
])
async def test_unrelated_management_clause_cannot_make_plain_preference_manual(
    scene, path, command,
):
    store, service, _ = scene
    evidence = "我偏好晚上学习"
    result = await apply_path(scene, path, evidence + "。" + command, evidence=evidence)
    if result is not None:
        assert result["status"] == "applied"
    assert [(item.value, item.status, item.origin, item.source_session_id)
            for item in store.snapshot("u").items] == [("evening", "active", "auto", "s")]


@pytest.mark.parametrize("path", ["foreground", "background"])
@pytest.mark.parametrize("command", [
    "请记住我希望回答简洁", "请把我的回答风格改为简洁",
])
async def test_unrelated_management_clause_cannot_bypass_manual_preference_conflict(
    scene, path, command,
):
    store, service, _ = scene
    store.operate("u", MemoryOperation(
        operation_id=uuid4(), base_revision=store.snapshot("u").revision,
        action="save", key="preferred_period", value="morning",
    ))
    evidence = "我偏好晚上学习"
    result = await apply_path(scene, path, evidence + "。" + command, evidence=evidence)
    if result is not None:
        assert result["status"] == "pending"
    snapshot = store.snapshot("u")
    assert {(item.value, item.status, item.origin) for item in snapshot.items} == {
        ("morning", "active", "manual"), ("evening", "pending", "auto"),
    }
    assert len(snapshot.proposals) == 1
    assert snapshot.proposals[0].before == "morning"
    assert snapshot.proposals[0].after == "evening"
    context = service.prompt_context("u")
    assert '"morning"' in context and '"evening"' not in context


async def test_background_unrelated_save_does_not_promote_existing_auto_memory(scene):
    store, service, extractor = scene
    evidence = "我偏好晚上学习"
    assert manage(service, evidence, turn="initial")["status"] == "applied"
    extractor.propose(evidence)
    assert enqueue(store, service, evidence + "。请记住我希望回答简洁", turn="later")
    assert await service.process_once()
    item = store.snapshot("u").items[0]
    assert (item.origin, item.source_session_id) == ("auto", "s")
    with store.connection:
        service.delete_session_inner("u", "s")
    assert store.snapshot("u").items == []


@pytest.mark.parametrize("message,evidence", [
    ("我偏好晚上学习", "我偏好晚上学习。"),
    ("我偏好晚上学习", "我偏好晚上学习；"),
    ("我偏好晚上学习，以后回答请简洁", "我偏好晚上学习,以后回答请简洁"),
    ("我偏好晚上学习。以后回答请简洁", "我偏好晚上学习；以后回答请简洁"),
])
def test_evidence_punctuation_must_be_an_exact_part_of_the_original(message, evidence):
    batch = MemoryExtractionResultV2.model_validate({
        "schema_version": 2,
        "items": [{"key": "preferred_period", "value": "evening",
                   "evidence": evidence, "explicit_valid_until": None}],
    })
    assert accepted_candidates(message, batch.to_candidates()) == []


@pytest.mark.parametrize("message", [
    "我偏好晚上学习。只限明天", "我偏好晚上学习。有效到下个月",
])
async def test_trailing_restriction_after_full_stop_cannot_create_unbounded_memory(scene, message):
    store, service, extractor = scene
    evidence = "我偏好晚上学习"
    assert accepted_candidates(message, [candidate(evidence)]) == []
    assert grounded_write(message, "preferred_period", "evening") is None
    assert manage(service, message)["status"] == "rejected"
    extractor.propose(evidence)
    if enqueue(store, service, message, turn="background"):
        assert await service.process_once()
    snapshot = store.snapshot("u")
    assert snapshot.items == [] and snapshot.proposals == []


@pytest.mark.parametrize("message", [
    "我偏好晚上学习，明天不这样", "我偏好晚上学习，明天取消这个偏好",
])
async def test_temporary_reference_to_preference_cannot_be_discarded_as_separate_event(
    scene, message,
):
    store, service, extractor = scene
    evidence = "我偏好晚上学习"
    assert accepted_candidates(message, [candidate(evidence)]) == []
    assert grounded_write(message, "preferred_period", "evening") is None
    assert manage(service, message)["status"] == "rejected"
    extractor.propose(evidence)
    if enqueue(store, service, message, turn="background"):
        assert await service.process_once()
    snapshot = store.snapshot("u")
    assert snapshot.items == [] and snapshot.proposals == []


async def test_running_duration_cannot_become_study_session_minutes(scene):
    store, service, extractor = scene
    message = "我每次跑步25分钟"
    assert accepted_candidates(message, [candidate(
        message, key="session_minutes", value="25",
    )]) == []
    assert grounded_write(message, "session_minutes", "25") is None
    service.prepare_turn("u", "running")
    result = service.agent_manage(
        "u", session_id="s", message=message, turn_id="running", action="create",
        key="session_minutes", value="25",
    )
    assert result["status"] == "rejected"
    extractor.propose(message, key="session_minutes", value=25)
    if enqueue(store, service, message, turn="background"):
        assert await service.process_once()
    snapshot = store.snapshot("u")
    assert snapshot.items == [] and snapshot.proposals == []


async def test_background_keeps_correction_when_same_batch_contains_an_ordinary_preference(scene):
    store, service, extractor = scene
    assert manage(service, "我喜欢晚上学习", turn="initial")["status"] == "applied"
    message = "我不再喜欢晚上学习，改为早上学习。以后回答请简洁"
    extractor.result = MemoryExtractionResultV2.model_validate({
        "schema_version": 2,
        "items": [
            {"key": "preferred_period", "value": "morning",
             "evidence": "我不再喜欢晚上学习，改为早上学习", "explicit_valid_until": None},
            {"key": "response_style", "value": "concise",
             "evidence": "以后回答请简洁", "explicit_valid_until": None},
        ],
    })
    assert enqueue(store, service, message, turn="correction-and-style")
    assert await service.process_once()
    snapshot = store.snapshot("u")
    assert {(item.key, item.value, item.status) for item in snapshot.items} == {
        ("preferred_period", "morning", "active"),
        ("response_style", "concise", "active"),
    }
    assert snapshot.proposals == []
    context = service.prompt_context("u")
    assert '"morning"' in context and '"concise"' in context and '"evening"' not in context


@pytest.mark.parametrize("message,key,value", [
    ("我通常夜里看书", "preferred_period", "evening"),
    ("我一口气学习半小时", "session_minutes", "30"),
    ("我一天学习两小时", "daily_minutes", "120"),
])
def test_checkable_natural_values_need_confirmation_when_stability_is_implicit(message, key, value):
    accepted = accepted_candidates(message, [candidate(message, key=key, value=value)])
    assert [(item.key, item.value, item.evidence, item.requires_confirmation)
            for item in accepted] == [(key, value, message, True)]
    grounded = grounded_write(message, key, value)
    assert grounded is not None
    assert (grounded[0].key, grounded[0].value, grounded[0].evidence,
            grounded[0].requires_confirmation) == (key, value, message, True)
    assert grounded[1] is False


@pytest.mark.parametrize("message,value", [
    ("以后回答请精炼", "concise"),
    ("以后讲解请先举例", "examples_first"),
])
def test_explicit_response_style_synonyms_are_accepted_without_confirmation(message, value):
    accepted = accepted_candidates(message, [candidate(
        message, key="response_style", value=value,
    )])
    assert [(item.key, item.value, item.evidence, item.requires_confirmation)
            for item in accepted] == [("response_style", value, message, False)]
    grounded = grounded_write(message, "response_style", value)
    assert grounded is not None
    assert (grounded[0].key, grounded[0].value, grounded[0].evidence,
            grounded[0].requires_confirmation) == ("response_style", value, message, False)
    assert grounded[1] is False


@pytest.mark.parametrize("evidence", ["以后回答请简洁", "我不再喜欢晚上学习"])
async def test_correction_cannot_borrow_another_fact_or_old_value_as_evidence(scene, evidence):
    store, service, extractor = scene
    message = "我不再喜欢晚上学习，改为早上学习，有效至2026-12-31。以后回答请简洁"
    extractor.propose(evidence, value="morning")
    assert enqueue(store, service, message)
    assert await service.process_once()
    assert store.snapshot("u").items == []


@pytest.mark.parametrize("message,key,value", [
    ("我不再喜欢晚上学习，改为早上学习，请记住我的生日", "preferred_period", "morning"),
    ("请记住我的生日并且我喜欢晚上学习", "preferred_period", "evening"),
    ("我习惯晚上学习，请记住，我希望回答简洁", "preferred_period", "evening"),
    ("我习惯晚上学习，请记住，我希望回答简洁", "response_style", "concise"),
])
def test_only_uniquely_targeted_save_commands_grant_explicit_save(message, key, value):
    grounded = grounded_write(message, key, value)
    assert grounded is not None
    assert grounded[1] is False


@pytest.mark.parametrize("message", [
    "我喜欢晚上学习。这个偏好只限明天",
    "我喜欢晚上学习，明天才行",
    "我喜欢晚上学习，请忘记这个偏好",
])
@pytest.mark.parametrize("path", ["foreground", "background"])
async def test_attached_limits_or_revocation_never_leave_an_active_preference(scene, message, path):
    store, service, extractor = scene
    if path == "foreground":
        assert manage(service, message)["status"] == "rejected"
    else:
        extractor.propose("我喜欢晚上学习")
        if enqueue(store, service, message):
            assert await service.process_once()
    assert store.snapshot("u").items == []


@pytest.mark.parametrize("message,key,value,evidence", [
    ("我想接受治疗。这是我的健康目标", "long_term_goal", "接受治疗", "我想接受治疗"),
    ("我喜欢夜里看书。可能吧", "preferred_period", "evening", "我喜欢夜里看书"),
])
@pytest.mark.parametrize("path", ["foreground", "background"])
async def test_both_paths_keep_whole_message_confirmation_guards(
    scene, message, key, value, evidence, path,
):
    store, service, extractor = scene
    if path == "foreground":
        service.prepare_turn("u", "guard")
        result = service.agent_manage(
            "u", session_id="s", message=message, turn_id="guard", action="create",
            key=key, value=value,
        )
        assert result["status"] == "pending"
    else:
        extractor.propose(evidence, key=key, value=value)
        assert enqueue(store, service, message)
        assert await service.process_once()
    assert [(item.key, item.value, item.status) for item in store.snapshot("u").items] == [
        (key, value, "pending"),
    ]
    assert service.prompt_context("u") == ""


@pytest.mark.parametrize("message,key,value", [
    ("我每次学习后跑步25分钟", "session_minutes", "25"),
    ("我一口气学习半小时然后跑步20分钟", "session_minutes", "20"),
    ("我希望你回答装修怎么做到简洁", "response_style", "concise"),
    ("我喜欢早上学习，两点后改为晚上散步", "preferred_period", "evening"),
])
def test_memory_values_must_describe_studying_or_the_answer_style(message, key, value):
    assert accepted_candidates(message, [candidate(message, key=key, value=value)]) == []
    assert grounded_write(message, key, value) is None


@pytest.mark.parametrize("message,key,value", [
    ("我的目标是考过ＣＥＴ６", "long_term_goal", "考过CET6"),
    ("我有维生素Ｄ过敏", "health", "维生素D过敏"),
    ("我的长期目标以前是考过四级，现在改为考过ＣＥＴ６", "long_term_goal", "考过CET6"),
])
def test_free_text_values_must_exist_verbatim_before_unicode_normalization(message, key, value):
    assert accepted_candidates(message, [candidate(message, key=key, value=value)]) == []
    assert grounded_write(message, key, value) is None


@pytest.mark.parametrize("message,key,value", [
    ("我的目标是考过ＣＥＴ６", "long_term_goal", "考过ＣＥＴ６"),
    ("我有维生素Ｄ过敏", "health", "维生素Ｄ过敏"),
])
def test_verbatim_unicode_free_text_remains_supported(message, key, value):
    accepted = accepted_candidates(message, [candidate(message, key=key, value=value)])
    assert [(item.key, item.value) for item in accepted] == [(key, value)]
    grounded = grounded_write(message, key, value)
    assert grounded is not None and grounded[0].value == value


def test_explicit_period_correction_never_reactivates_the_replaced_value():
    message = "我习惯晚上学习，改为早上"
    assert accepted_candidates(message, [candidate(message)]) == []
    assert grounded_write(message, "preferred_period", "evening") is None
    corrected = grounded_write(message, "preferred_period", "morning")
    assert corrected is not None and corrected[0].value == "morning"
