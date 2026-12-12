"""Real SQLite contracts for owner-scoped, forgettable long-term memory."""

import sqlite3
from threading import RLock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from campusflow_agent.memory_store import MemoryError, MemoryStore
from campusflow_agent.memory_types import MemoryCandidate, MemoryOperation


@pytest.fixture
def scene(tmp_path):
    connection = sqlite3.connect(tmp_path / "memories.sqlite", check_same_thread=False)
    store = MemoryStore(connection, RLock())
    yield store, connection
    connection.close()


def operation(store, user="alice", **fields):
    return store.operate(
        user,
        MemoryOperation(
            operation_id=uuid4(),
            base_revision=store.snapshot(user).revision,
            **fields,
        ),
    )


def enable(store, user="alice"):
    return operation(store, user, action="settings", enabled=True)


def enqueue(store, connection, source="source", session="session", user="alice"):
    generation = store.capture(user)
    with connection:
        return store.enqueue_inner(user, source, session, "我通常每次学45分钟", "model", generation)


def candidate(key="session_minutes", value="45", **changes):
    return MemoryCandidate(key=key, value=value, evidence="我通常每次学45分钟", **changes)


def test_default_disabled_and_persistence_without_users_or_row_factory(scene):
    store, connection = scene
    assert store.snapshot("alice").model_dump() == {
        "enabled": False, "revision": 0, "items": [], "proposals": []}
    assert store.capture("alice") is None
    enable(store)
    saved = operation(store, action="save", key="response_style", value="concise")
    restored = MemoryStore(connection, RLock()).snapshot("alice")
    assert restored == saved
    assert restored.items[0].origin == "manual" and restored.items[0].status == "active"
    assert connection.row_factory is None
    assert store.snapshot("bob").items == []


def test_operation_retry_returns_current_snapshot_and_never_replays_deleted_content(scene):
    store, _ = scene
    request = MemoryOperation(
        operation_id=uuid4(), base_revision=0, action="save", key="response_style", value="concise"
    )
    first = store.operate("alice", request)
    operation(store, action="clear")
    retried = store.operate("alice", request)
    assert retried.items == [] and retried.revision == first.revision + 1
    with pytest.raises(MemoryError) as failure:
        store.operate("alice", request.model_copy(update={"value": "detailed"}))
    assert failure.value.code == "MEMORY_OPERATION_REUSED"


def test_revision_conflict_and_cross_owner_ids_do_not_change_memory(scene):
    store, _ = scene
    saved = operation(store, action="save", key="response_style", value="concise")
    with pytest.raises(MemoryError) as stale:
        store.operate(
            "alice", MemoryOperation(operation_id=uuid4(), base_revision=0, action="clear")
        )
    assert stale.value.status_code == 409 and stale.value.code == "MEMORY_REVISION_CONFLICT"
    with pytest.raises(MemoryError) as owner:
        operation(store, "bob", action="delete", memory_id=saved.items[0].memory_id)
    assert owner.value.status_code == 404
    assert store.snapshot("alice") == saved


@pytest.mark.parametrize(
    "fields",
    [
        {"action": "settings"},
        {"action": "clear", "enabled": False},
        {"action": "save", "key": "response_style"},
        {"action": "delete"},
        {"action": "confirm", "memory_id": "id", "value": "bad"},
        {"action": "save", "key": "unknown", "value": "bad"},
        {"action": "save", "key": "session_minutes", "value": "0"},
        {"action": "save", "key": "daily_minutes", "value": "1441"},
        {"action": "save", "key": "preferred_period", "value": "night"},
        {"action": "save", "key": "long_term_goal", "value": "x" * 241},
        {"action": "save", "key": "health", "value": " "},
        {"action": "clear", "user_id": "someone_else"},
    ],
)
def test_operation_rejects_unknown_or_action_inappropriate_values(scene, fields):
    with pytest.raises(ValidationError):
        MemoryOperation(operation_id=uuid4(), base_revision=0, **fields)


def test_manual_edit_preserves_single_preference_slot_and_confirms_health(scene):
    store, _ = scene
    first = operation(store, action="save", key="session_minutes", value="25")
    second = operation(store, action="save", key="session_minutes", value="45")
    assert len(second.items) == 1 and second.items[0].memory_id == first.items[0].memory_id
    health = operation(store, action="save", key="health", value="膝盖需要减少负担")
    assert [item for item in health.items if item.key == "health"][0].status == "active"


def test_successful_job_applies_candidates_once_and_erases_body(scene):
    store, connection = scene
    enable(store)
    assert enqueue(store, connection)
    assert not enqueue(store, connection)
    job = store.claim_job()
    assert job.message == "我通常每次学45分钟" and job.user_id == "alice"
    store.complete_job(job.job_id, [candidate()])
    snapshot = store.snapshot("alice")
    assert snapshot.items[0].value == "45" and snapshot.items[0].source_session_id == "session"
    assert snapshot.items[0].origin == "auto"
    store.complete_job(job.job_id, [candidate(value="60")])
    assert store.snapshot("alice") == snapshot
    assert connection.execute("SELECT message FROM memory_jobs").fetchone()[0] == ""
    assert store.claim_job() is None


def test_auto_conflict_retains_confirmed_value_until_pending_is_confirmed(scene):
    store, connection = scene
    enable(store)
    operation(store, action="save", key="session_minutes", value="25")
    enqueue(store, connection)
    job = store.claim_job()
    store.complete_job(job.job_id, [candidate(), candidate(key="health", value="膝盖不适")])
    snapshot = store.snapshot("alice")
    assert [
        (item.value, item.status) for item in snapshot.items if item.key == "session_minutes"
    ] == [
        ("25", "active"),
        ("45", "pending"),
    ]
    assert [item for item in snapshot.items if item.key == "health"][0].status == "pending"
    pending = next(item for item in snapshot.items if item.value == "45")
    confirmed = operation(store, action="confirm", memory_id=pending.memory_id)
    minutes = [item for item in confirmed.items if item.key == "session_minutes"]
    assert len(minutes) == 1 and minutes[0].value == "45" and minutes[0].origin == "manual"
    assert minutes[0].source_session_id is None


@pytest.mark.parametrize(
    "action,extra",
    [
        ("clear", {}),
        ("settings", {"enabled": False}),
        ("save", {"key": "response_style", "value": "detailed"}),
    ],
)
def test_manual_changes_retire_queued_and_running_jobs(scene, action, extra):
    store, connection = scene
    enable(store)
    generation = store.capture("alice")
    enqueue(store, connection)
    job = store.claim_job()
    enqueue(store, connection, source="second")
    snapshot = operation(store, action=action, **extra)
    store.complete_job(job.job_id, [candidate()])
    assert store.snapshot("alice") == snapshot
    with connection:
        assert not store.enqueue_inner("alice", "late", "session", "old", "model", generation)
    assert store.claim_job() is None
    assert all(row[0] == "" for row in connection.execute("SELECT message FROM memory_jobs"))


def test_claim_serializes_per_user_but_allows_other_users_and_recovers_lease(scene):
    store, connection = scene
    enable(store)
    enable(store, "bob")
    enqueue(store, connection)
    enqueue(store, connection, source="second")
    enqueue(store, connection, user="bob")
    first = store.claim_job()
    other = store.claim_job()
    assert first.user_id == "alice" and other.user_id == "bob"
    assert store.claim_job() is None
    with connection:
        connection.execute("UPDATE memory_jobs SET lease_until=0 WHERE user_id='alice'")
    resumed = store.claim_job()
    assert resumed.source_id == first.source_id
    store.complete_job(first.job_id, [candidate(value="90")])
    assert store.snapshot("alice").items == []
    store.complete_job(resumed.job_id, [candidate()])
    assert store.snapshot("alice").items[0].value == "45"
    assert store.claim_job().source_id == "second"


def test_failed_jobs_retry_at_most_three_claims_and_erase_body(scene):
    store, connection = scene
    enable(store)
    enqueue(store, connection)
    for _ in range(3):
        job = store.claim_job()
        assert job is not None
        store.fail_job(job.job_id)
    assert store.claim_job() is None
    assert connection.execute("SELECT message FROM memory_jobs").fetchone()[0] == ""


def test_session_delete_retires_own_jobs_and_preserves_manual_memories(scene):
    store, connection = scene
    enable(store)
    operation(store, action="save", key="response_style", value="concise")
    enqueue(store, connection)
    job = store.claim_job()
    store.complete_job(job.job_id, [candidate()])
    enqueue(store, connection, source="second")
    late = store.claim_job()
    with connection:
        store.delete_session_inner("alice", "session")
    store.complete_job(late.job_id, [candidate(value="90")])
    assert [item.value for item in store.snapshot("alice").items] == ["concise"]
    assert not enqueue(store, connection, source="third")


def test_inner_enqueue_rolls_back_with_caller_transaction(scene):
    store, connection = scene
    enable(store)
    with pytest.raises(RuntimeError), connection:
        assert store.enqueue_inner(
            "alice", "source", "session", "hello", "model", store.capture("alice")
        )
        raise RuntimeError("history insert failed")
    assert store.claim_job() is None


def test_cross_connection_claims_and_generations_are_safe(scene):
    store, connection = scene
    path = connection.execute("PRAGMA database_list").fetchone()[2]
    second_connection = sqlite3.connect(path)
    second = MemoryStore(second_connection, RLock())
    try:
        enable(store)
        enqueue(store, connection)
        job = second.claim_job()
        assert store.claim_job() is None
        operation(store, action="clear")
        second.complete_job(job.job_id, [candidate()])
        assert store.snapshot("alice").items == []
    finally:
        second_connection.close()


def test_candidate_schema_rejects_model_ownership_deletion_or_out_of_bounds(scene):
    for extra in ({"user_id": "bob"}, {"memory_id": "id"}, {"action": "delete"}):
        with pytest.raises(ValidationError):
            candidate(**extra)
    for key, value in [
        ("session_minutes", "1.5"),
        ("health", "x" * 241),
        ("response_style", "aggressive"),
        ("long_term_goal", ""),
    ]:
        with pytest.raises(ValidationError):
            candidate(key=key, value=value)


def test_new_goal_does_not_conflict_with_distinct_manually_saved_goal(scene):
    store, connection = scene
    enable(store)
    operation(store, action="save", key="long_term_goal", value="考研")
    enqueue(store, connection)
    job = store.claim_job()
    store.complete_job(job.job_id, [candidate(key="long_term_goal", value="学好英语")])
    goals = store.snapshot("alice").items
    assert [(item.value, item.status) for item in goals] == [
        ("考研", "active"),
        ("学好英语", "active"),
    ]


def test_capture_and_snapshot_do_not_write_or_commit_outer_transaction(scene):
    store, connection = scene
    assert store.capture("new-user") is None
    assert not connection.in_transaction
    store.snapshot("new-user")
    assert not connection.in_transaction
    enable(store)
    connection.execute("BEGIN IMMEDIATE")
    connection.execute("CREATE TABLE caller_changes(value TEXT)")
    connection.execute("INSERT INTO caller_changes VALUES ('uncommitted')")
    assert store.capture("alice") is not None
    store.snapshot("alice")
    assert connection.in_transaction
    connection.rollback()
    assert not connection.execute(
        "SELECT 1 FROM sqlite_master WHERE name='caller_changes'",
    ).fetchone()


def test_invalid_or_unsupported_candidate_is_discarded_and_body_erased(scene):
    store, connection = scene
    enable(store)
    enqueue(store, connection)
    job = store.claim_job()
    invalid = MemoryCandidate.model_construct(key="session_minutes", value="9999", evidence="我")
    unsupported = MemoryCandidate(key="daily_minutes", value="45", evidence="没有出现在原文里")
    store.complete_job(job.job_id, [invalid, unsupported])
    assert store.snapshot("alice").items == []
    assert connection.execute("SELECT message FROM memory_jobs").fetchone()[0] == ""


def test_crashed_workers_exhaust_three_leases_without_unbounded_retries(scene):
    store, connection = scene
    enable(store)
    enqueue(store, connection)
    for _ in range(3):
        assert store.claim_job() is not None
        with connection:
            connection.execute("UPDATE memory_jobs SET lease_until=0")
    assert store.claim_job() is None
    assert connection.execute("SELECT message FROM memory_jobs").fetchone()[0] == ""


def test_auto_updates_one_preference_slot_and_explicit_confirmation_stays_pending(scene):
    store, connection = scene
    enable(store)
    enqueue(store, connection)
    store.complete_job(store.claim_job().job_id, [candidate()])
    enqueue(store, connection, source="second")
    store.complete_job(store.claim_job().job_id, [candidate(value="60")])
    assert [(item.value, item.status) for item in store.snapshot("alice").items] == [
        ("60", "active")
    ]
    enqueue(store, connection, source="third")
    store.complete_job(
        store.claim_job().job_id, [candidate(value="90", requires_confirmation=True)]
    )
    assert [(item.value, item.status) for item in store.snapshot("alice").items] == [
        ("60", "active"),
        ("90", "pending"),
    ]


def test_reconnect_preserves_receipts_and_recovers_expired_job(scene):
    store, connection = scene
    enable(store)
    request = MemoryOperation(
        operation_id=uuid4(), base_revision=1, action="save", key="response_style", value="concise"
    )
    store.operate("alice", request)
    enqueue(store, connection)
    previous = store.claim_job()
    with connection:
        connection.execute("UPDATE memory_jobs SET lease_until=0")
    path = connection.execute("PRAGMA database_list").fetchone()[2]
    restored_connection = sqlite3.connect(path)
    restored = MemoryStore(restored_connection, RLock())
    try:
        resumed = restored.claim_job()
        assert resumed.source_id == previous.source_id and resumed.job_id != previous.job_id
        cleared = operation(restored, action="clear")
        assert restored.operate("alice", request) == cleared
        restored.complete_job(resumed.job_id, [candidate()])
        assert restored.snapshot("alice").items == []
    finally:
        restored_connection.close()


def test_snapshot_revision_and_items_are_atomic_when_other_connection_writes(scene):
    store, connection = scene
    first = operation(store, action="save", key="response_style", value="concise")
    path = connection.execute("PRAGMA database_list").fetchone()[2]
    other_connection = sqlite3.connect(path)
    other = MemoryStore(other_connection, RLock())
    reads = 0

    def concurrent_write(statement):
        nonlocal reads
        if statement.lstrip().upper().startswith("SELECT"):
            reads += 1
            if reads == 2:
                operation(other, action="clear")

    connection.set_trace_callback(concurrent_write)
    try:
        snapshot = store.snapshot("alice")
        assert (snapshot.revision, len(snapshot.items)) in {
            (first.revision, 1),
            (first.revision + 1, 0),
        }
    finally:
        connection.set_trace_callback(None)
        other_connection.close()


@pytest.mark.parametrize(
    "secret",
    [
        "API key: test-placeholder",
        "密码是test-placeholder",
        "token=test-placeholder",
        "Bearer test-placeholder",
        "sk-exampleplaceholdervalue",
        "ghp_exampleplaceholdervalue",
        "-----BEGIN PRIVATE KEY-----",
        "secret=test-placeholder",
        "我的token是test-placeholder",
        "ＡＰＩ Ｋｅｙ：test-placeholder",
    ],
)
def test_free_text_memory_never_accepts_obvious_credentials(scene, secret):
    for key in ("long_term_goal", "health"):
        with pytest.raises(ValidationError):
            MemoryOperation(
                operation_id=uuid4(), base_revision=0, action="save", key=key, value=secret
            )
        with pytest.raises(ValidationError):
            candidate(key=key, value=secret)
    with pytest.raises(ValidationError):
        MemoryCandidate(key="session_minutes", value="25", evidence=secret)


def test_manual_capacity_limit_preserves_existing_data_and_allows_editing(scene):
    store, _ = scene
    for index in range(100):
        operation(store, action="save", key="long_term_goal", value=f"学习目标{index}")
    full = store.snapshot("alice")
    with pytest.raises(MemoryError) as failure:
        operation(store, action="save", key="long_term_goal", value="超额目标")
    assert failure.value.code == "MEMORY_LIMIT_REACHED"
    assert store.snapshot("alice") == full
    edited = operation(
        store,
        action="save",
        memory_id=full.items[0].memory_id,
        key="long_term_goal",
        value="修改已有目标",
    )
    assert len(edited.items) == 100 and edited.items[0].value == "修改已有目标"
    operation(store, action="delete", memory_id=full.items[1].memory_id)
    restored = operation(store, action="save", key="long_term_goal", value="空位的新目标")
    assert len(restored.items) == 100


def test_full_store_discards_new_automatic_items_but_still_completes_and_erases_job(scene):
    store, connection = scene
    enable(store)
    for index in range(100):
        operation(store, action="save", key="long_term_goal", value=f"学习目标{index}")
    full = store.snapshot("alice")
    enqueue(store, connection)
    store.complete_job(store.claim_job().job_id, [candidate()])
    assert store.snapshot("alice") == full
    assert connection.execute("SELECT status,message FROM memory_jobs").fetchone() == ("done", "")


def test_noop_clear_and_settings_still_advance_revision_and_retire_old_jobs(scene):
    store, connection = scene
    empty = operation(store, action="clear")
    assert empty.revision == 1 and not empty.enabled
    first = enable(store)
    enqueue(store, connection)
    same_setting = enable(store)
    assert same_setting.revision == first.revision + 1
    assert store.claim_job() is None
    assert connection.execute("SELECT message FROM memory_jobs").fetchone()[0] == ""


def test_automatic_delete_payload_has_no_channel_to_remove_existing_memory(scene):
    store, connection = scene
    enable(store)
    saved = operation(store, action="save", key="response_style", value="concise")
    enqueue(store, connection)
    job = store.claim_job()
    store.complete_job(job.job_id, [{"action": "delete", "memory_id": saved.items[0].memory_id}])
    assert store.snapshot("alice") == saved
