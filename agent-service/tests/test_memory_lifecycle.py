"""Lifecycle boundaries use a frozen server clock and isolated SQLite databases."""

import hashlib
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from threading import RLock
from uuid import uuid4

import pytest

from campusflow_agent import memory_lifecycle
from campusflow_agent.memory_store import MemoryError, MemoryStore
from campusflow_agent.memory_types import MemoryCandidate, MemoryOperation


@pytest.fixture
def scene(monkeypatch):
    clock = [datetime(2026, 12, 2, 8, tzinfo=UTC)]
    monkeypatch.setattr(memory_lifecycle, "utc_now", lambda: clock[0])
    connection = sqlite3.connect(":memory:")
    store = MemoryStore(connection, RLock())
    yield store, connection, clock
    connection.close()


def operate(store, **fields):
    return store.operate("u", MemoryOperation(
        operation_id=uuid4(), base_revision=store.snapshot("u").revision, **fields))


def test_lifecycle_read_does_not_extend_review_or_change_revision(scene):
    store, _, clock = scene
    saved = operate(store, action="save", key="response_style", value="concise")
    item = saved.items[0]
    assert item.last_confirmed_at == clock[0].isoformat()
    clock[0] += timedelta(days=90)
    later = store.snapshot("u")
    assert later.items[0].lifecycle_status == "needs_review"
    assert later.revision == saved.revision
    assert later.items[0].review_at == item.review_at


def test_expiry_uses_shanghai_day_end_and_review_cannot_extend_it(scene):
    store, _, clock = scene
    item = operate(store, action="save", key="preferred_period", value="morning",
                   explicit_valid_until="2026-12-02").items[0]
    assert item.expires_at == "2026-12-03T00:00:00+08:00"
    clock[0] = datetime(2026, 12, 2, 16, tzinfo=UTC)
    assert store.snapshot("u").items[0].lifecycle_status == "expired"
    with pytest.raises(MemoryError, match="期限"):
        operate(store, action="review", memory_id=item.memory_id)
    renewed = operate(store, action="review", memory_id=item.memory_id,
                      explicit_valid_until="2027-01-01")
    assert renewed.items[0].lifecycle_status == "active"
    assert renewed.items[0].last_confirmed_at == clock[0].isoformat()


def test_review_binds_revision_and_is_idempotent(scene):
    store, _, clock = scene
    item = operate(store, action="save", key="long_term_goal", value="考研").items[0]
    clock[0] += timedelta(days=30)
    request = MemoryOperation(operation_id=uuid4(), base_revision=store.snapshot("u").revision,
                              action="review", memory_id=item.memory_id)
    reviewed = store.operate("u", request)
    assert reviewed.items[0].lifecycle_status == "active"
    assert store.operate("u", request).revision == reviewed.revision
    with pytest.raises(MemoryError):
        store.operate("u", request.model_copy(update={"operation_id": uuid4()}))


def test_legacy_migration_is_repeatable_and_never_invents_confirmation():
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE memory_items (memory_id TEXT PRIMARY KEY,user_id TEXT,"
                       "key TEXT,value TEXT,status TEXT,source_excerpt TEXT,source_session_id TEXT,"
                       "origin TEXT,updated_at TEXT)")
    connection.execute("INSERT INTO memory_items VALUES(?,?,?,?,?,?,?,?,?)",
                       ("m", "u", "health", "我有过敏史", "active", "", None, "manual",
                        "2020-01-01T00:00:00+00:00"))
    connection.commit()
    first = MemoryStore(connection, RLock()).snapshot("u").items[0]
    second = MemoryStore(connection, RLock()).snapshot("u").items[0]
    assert first == second
    assert first.last_confirmed_at is None
    assert first.timestamp_source == "legacy_updated_at"
    assert first.lifecycle_status == "needs_review"
    connection.close()


def test_background_evidence_uses_enqueue_time_and_does_not_clear_expiry(scene):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    saved = operate(store, action="save", key="preferred_period", value="morning",
                    explicit_valid_until="2027-04-01").items[0]
    clock[0] += timedelta(days=1)
    evidence_at = clock[0].isoformat()
    message = "我偏好早上学习"
    with connection:
        assert store.enqueue_inner("u", "source", "s", message, "model", store.capture("u"))
    clock[0] += timedelta(days=2)
    job = store.claim_job()
    store.complete_job(job.job_id, [MemoryCandidate(key="preferred_period", value="morning",
                                                   evidence=message)])
    item = store.snapshot("u").items[0]
    assert item.last_evidenced_at == evidence_at
    assert item.expires_at == saved.expires_at
    assert item.last_confirmed_at == saved.last_confirmed_at


def test_changed_value_without_scope_does_not_remove_existing_expiry(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    operate(store, action="save", key="preferred_period", value="morning",
            explicit_valid_until="2027-04-01")
    message = "我偏好晚上学习"
    with connection:
        store.enqueue_inner("u", "source", "s", message, "model", store.capture("u"))
    job = store.claim_job()
    store.complete_job(job.job_id, [MemoryCandidate(key="preferred_period", value="evening",
                                                   evidence=message)])
    snapshot = store.snapshot("u")
    assert {item.value: item.status for item in snapshot.items} == {
        "morning": "active", "evening": "pending"}


def test_expired_same_value_background_cannot_renew_evidence(scene):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    item = operate(store, action="save", key="preferred_period", value="morning",
                   explicit_valid_until="2026-12-02").items[0]
    clock[0] += timedelta(days=1)
    message = "我偏好早上学习"
    with connection:
        store.enqueue_inner("u", "repeat", "s", message, "model", store.capture("u"))
    job = store.claim_job()
    store.complete_job(job.job_id, [MemoryCandidate(key="preferred_period", value="morning",
                                                   evidence=message)])
    after = store.snapshot("u").items[0]
    assert after.lifecycle_status == "expired"
    assert after.last_evidenced_at == item.last_evidenced_at


def test_health_repetition_cannot_renew_sensitive_confirmation(scene):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    item = operate(store, action="save", key="health", value="我有过敏史").items[0]
    clock[0] += timedelta(days=30)
    with connection:
        store.enqueue_inner("u", "health-repeat", "s", "我有过敏史", "model", store.capture("u"))
    job = store.claim_job()
    store.complete_job(job.job_id, [MemoryCandidate(key="health", value="我有过敏史",
        evidence="我有过敏史", requires_confirmation=True)])
    after = store.snapshot("u").items[0]
    assert after.lifecycle_status == "needs_review"
    assert after.last_confirmed_at == item.last_confirmed_at


def test_review_does_not_change_evidence_time_and_retires_old_jobs(scene):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    item = operate(store, action="save", key="response_style", value="concise").items[0]
    with connection:
        store.enqueue_inner("u", "old", "s", "以后回答请详细", "model", store.capture("u"))
    job = store.claim_job()
    clock[0] += timedelta(days=90)
    after = operate(store, action="review", memory_id=item.memory_id).items[0]
    assert after.last_evidenced_at == item.last_evidenced_at
    assert after.last_confirmed_at == clock[0].isoformat()
    store.complete_job(job.job_id, [MemoryCandidate(key="response_style", value="detailed",
                                                   evidence="以后回答请详细")])
    assert store.snapshot("u").items[0].value == "concise"


def test_pending_explicit_expiry_survives_confirmation(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    message = "我有过敏史，有效至2027-01-01"
    with connection:
        store.enqueue_inner("u", "health", "s", message, "model", store.capture("u"))
    job = store.claim_job()
    store.complete_job(job.job_id, [MemoryCandidate(key="health", value="我有过敏史",
        evidence=message, requires_confirmation=True, explicit_valid_until="2027-01-01")])
    snapshot = store.snapshot("u")
    confirmed = store.resolve_proposal("u", snapshot.proposals[0].proposal_id, "accept",
                                       uuid4(), snapshot.revision)
    assert confirmed.items[0].expires_at == "2027-01-02T00:00:00+08:00"
    assert confirmed.items[0].approval_status == "accepted"


def test_agent_review_checks_version_and_preserves_expiry(scene):
    store, _, clock = scene
    operate(store, action="settings", enabled=True)
    item = operate(store, action="save", key="preferred_period", value="morning",
                   explicit_valid_until="2027-12-01").items[0]
    clock[0] += timedelta(days=90)
    result = store.agent_change("u", session_id="s", turn_id="review", action="review",
                               memory_id=item.memory_id, base_revision=0)
    assert result["status"] == "conflict"
    result = store.agent_change("u", session_id="s", turn_id="review", action="review",
        memory_id=item.memory_id, base_revision=store.snapshot("u").revision)
    assert result["status"] == "applied"
    assert store.snapshot("u").items[0].expires_at == item.expires_at


def test_legacy_confirm_cannot_clear_bounded_active_scope(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    operate(store, action="save", key="preferred_period", value="morning",
            explicit_valid_until="2027-04-01")
    message = "我偏好晚上学习"
    with connection:
        store.enqueue_inner("u", "changed", "s", message, "model", store.capture("u"))
    job = store.claim_job()
    store.complete_job(job.job_id, [MemoryCandidate(key="preferred_period", value="evening",
                                                   evidence=message)])
    pending = next(item for item in store.snapshot("u").items if item.status == "pending")
    with pytest.raises(MemoryError, match="期限"):
        operate(store, action="confirm", memory_id=pending.memory_id)


def test_independent_goal_does_not_inherit_another_goals_expiry(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    first = operate(store, action="save", key="long_term_goal", value="考研",
                    explicit_valid_until="2027-04-01").items[0]
    message = "我准备学好英语"
    with connection:
        store.enqueue_inner("u", "independent", "s", message, "model", store.capture("u"))
    job = store.claim_job()
    store.complete_job(job.job_id, [MemoryCandidate(key="long_term_goal", value="学好英语",
                                                   evidence=message)])
    items = {item.value: item for item in store.snapshot("u").items}
    assert items["学好英语"].status == "active"
    assert items["学好英语"].expires_at is None
    assert items["考研"].expires_at == first.expires_at


def test_evidence_uses_prepared_turn_time_before_enqueue(scene):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    with connection:
        store.prepare_turn_inner("u", "prepared")
    prepared_at = clock[0].isoformat()
    clock[0] += timedelta(minutes=2)
    message = "我偏好早上学习"
    with connection:
        store.enqueue_inner("u", "run:prepared", "s", message, "model", store.capture("u"))
    clock[0] += timedelta(minutes=1)
    job = store.claim_job()
    store.complete_job(job.job_id, [MemoryCandidate(key="preferred_period", value="morning",
                                                   evidence=message)])
    assert store.snapshot("u").items[0].last_evidenced_at == prepared_at


@pytest.mark.parametrize("key,value,requires_confirmation", [
    ("health", "我有过敏史", False), ("preferred_period", "morning", True)])
def test_foreground_same_sensitive_or_uncertain_value_cannot_renew(
        scene, key, value, requires_confirmation):
    store, _, clock = scene
    operate(store, action="settings", enabled=True)
    before = operate(store, action="save", key=key, value=value).items[0]
    clock[0] += timedelta(days=91)
    result = store.agent_change("u", session_id="s", turn_id="same", action="create",
        key=key, value=value, evidence=value, requires_confirmation=requires_confirmation,
        base_revision=store.snapshot("u").revision)
    assert result["status"] == "unchanged"
    after = store.snapshot("u").items[0]
    assert after.lifecycle_status == "needs_review"
    assert after.last_evidenced_at == before.last_evidenced_at
    assert after.last_confirmed_at == before.last_confirmed_at


def legacy_file(path):
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE memory_items (memory_id TEXT PRIMARY KEY,user_id TEXT,"
                       "key TEXT,value TEXT,status TEXT,source_excerpt TEXT,source_session_id TEXT,"
                       "origin TEXT,updated_at TEXT)")
    connection.execute("INSERT INTO memory_items VALUES(?,?,?,?,?,?,?,?,?)",
                       ("m", "u", "response_style", "concise", "active", "", None, "manual",
                        "2020-01-01T00:00:00+00:00"))
    connection.commit()
    return connection


def test_file_migration_creates_recoverable_backup_and_version_once(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    connection = legacy_file(path)
    MemoryStore(connection, RLock())
    backups = list(tmp_path.glob("*.memory-v1-backup-*.sqlite3"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as backup:
        assert backup.execute("SELECT value FROM memory_items").fetchone()[0] == "concise"
        assert "review_at" not in {row[1] for row in backup.execute(
            "PRAGMA table_info(memory_items)")}
    version = connection.execute("SELECT version FROM memory_schema_versions "
                                 "WHERE component='long_term_memory'").fetchone()[0]
    assert version == 2
    MemoryStore(connection, RLock())
    assert list(tmp_path.glob("*.memory-v1-backup-*.sqlite3")) == backups
    connection.close()


def test_failed_migration_rolls_back_ddl_and_never_records_version(tmp_path, monkeypatch):
    connection = legacy_file(tmp_path / "rollback.sqlite3")
    migrate = MemoryStore._migrate_lifecycle

    def broken(store):
        migrate(store)
        raise RuntimeError("migration interrupted")

    monkeypatch.setattr(MemoryStore, "_migrate_lifecycle", broken)
    with pytest.raises(RuntimeError, match="migration interrupted"):
        MemoryStore(connection, RLock())
    assert "review_at" not in {row[1] for row in connection.execute(
        "PRAGMA table_info(memory_items)")}
    assert connection.execute("SELECT name FROM sqlite_master WHERE "
                               "name='memory_schema_versions'").fetchone() is None
    assert connection.execute("SELECT value FROM memory_items").fetchone()[0] == "concise"
    connection.close()


def test_migration_rejects_existing_transaction_without_committing_it(tmp_path):
    connection = legacy_file(tmp_path / "busy.sqlite3")
    connection.execute("UPDATE memory_items SET value='detailed'")
    with pytest.raises(MemoryError, match="事务"):
        MemoryStore(connection, RLock())
    assert connection.in_transaction
    assert list(tmp_path.glob("*.memory-v1-backup-*.sqlite3")) == []
    connection.rollback()
    assert connection.execute("SELECT value FROM memory_items").fetchone()[0] == "concise"
    connection.close()


def test_review_keeps_legacy_creation_estimate_marker(tmp_path):
    connection = legacy_file(tmp_path / "estimated.sqlite3")
    store = MemoryStore(connection, RLock())
    item = store.snapshot("u").items[0]
    reviewed = operate(store, action="review", memory_id=item.memory_id).items[0]
    assert reviewed.created_at == "2020-01-01T00:00:00+00:00"
    assert reviewed.timestamp_source == "legacy_updated_at"
    assert reviewed.last_confirmed_at is not None
    connection.close()


@pytest.mark.parametrize("outcome", ["no_memory", "rejected"])
def test_completed_jobs_keep_only_fixed_outcome(scene, outcome):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    with connection:
        store.enqueue_inner("u", "outcome", "s", "我偏好早上学习", "model", store.capture("u"))
    job = store.claim_job()
    store.complete_job(job.job_id, [], outcome=outcome)
    assert connection.execute("SELECT outcome,message FROM memory_jobs").fetchone() == (outcome, "")


def test_failed_jobs_reject_arbitrary_diagnostic_outcomes(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    with connection:
        store.enqueue_inner("u", "failure", "s", "我偏好早上学习", "model", store.capture("u"))
    job = store.claim_job()
    with pytest.raises(ValueError):
        store.fail_job(job.job_id, outcome="provider secret diagnostic")
    store.fail_job(job.job_id, outcome="validation_failed")
    result = connection.execute("SELECT outcome FROM memory_jobs").fetchone()[0]
    assert result == "validation_failed"


def legacy_proposal_file(path, *, action="update", stale=False):
    connection = legacy_file(path)
    connection.execute("CREATE TABLE memory_proposals (proposal_id TEXT PRIMARY KEY,"
        "user_id TEXT,action TEXT,memory_id TEXT,key TEXT,before_value TEXT,after_value TEXT,"
        "reason TEXT,source_session_id TEXT,target_digest TEXT,pending_memory_id TEXT,"
        "created_at TEXT)")
    cursor = connection.cursor()
    cursor.row_factory = sqlite3.Row
    row = dict(cursor.execute("SELECT * FROM memory_items").fetchone())
    digest = hashlib.sha256(json.dumps([row] if action == "clear" else row,
        sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
        .encode()).hexdigest()
    if stale:
        digest = "already-stale"
    connection.execute("INSERT INTO memory_proposals VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (
        "proposal", "u", action, None if action == "clear" else "m",
        None if action == "clear" else "response_style", "concise", "detailed",
        "待本人确认", "s", digest, None, "2020-01-01T00:00:00+00:00"))
    connection.commit()
    return connection


@pytest.mark.parametrize("action", ["update", "clear"])
def test_legacy_valid_proposal_remains_acceptable_after_migration(tmp_path, action):
    connection = legacy_proposal_file(tmp_path / "valid-proposal.sqlite3", action=action)
    store = MemoryStore(connection, RLock())
    snapshot = store.snapshot("u")
    resolved = store.resolve_proposal("u", "proposal", "accept", uuid4(), snapshot.revision)
    assert [item.value for item in resolved.items] == ([] if action == "clear" else ["detailed"])
    connection.close()


@pytest.mark.parametrize("action", ["update", "clear"])
def test_legacy_stale_proposal_stays_stale_but_can_be_rejected(tmp_path, action):
    connection = legacy_proposal_file(tmp_path / "stale-proposal.sqlite3",
                                      action=action, stale=True)
    store = MemoryStore(connection, RLock())
    snapshot = store.snapshot("u")
    with pytest.raises(MemoryError, match="目标记忆已变化"):
        store.resolve_proposal("u", "proposal", "accept", uuid4(), snapshot.revision)
    assert store.resolve_proposal("u", "proposal", "reject", uuid4(), snapshot.revision).items
    connection.close()
