"""Frozen context is recoverable, transactionally checked, and forgettable in SQLite."""

import json
import sqlite3
from datetime import UTC, date, datetime, timedelta
from threading import RLock
from uuid import uuid4

import pytest

from campusflow_agent import memory_lifecycle
from campusflow_agent.memory_conversation import build_conversation, contextual_write
from campusflow_agent.memory_store import MemoryError, MemoryStore
from campusflow_agent.memory_types import MemoryCandidate, MemoryOperation
from campusflow_agent.schemas import HistoryMessage


@pytest.fixture
def scene(tmp_path, monkeypatch):
    clock = [datetime(2026, 12, 3, 8, tzinfo=UTC)]
    monkeypatch.setattr(memory_lifecycle, "utc_now", lambda: clock[0])
    connection = sqlite3.connect(tmp_path / "memory.sqlite3")
    store = MemoryStore(connection, RLock())
    yield store, connection, clock
    connection.close()


def operate(store, **fields):
    return store.operate("u", MemoryOperation(
        operation_id=uuid4(), base_revision=store.snapshot("u").revision, **fields))


def enqueue(store, connection, context="frozen context", source="run:turn"):
    with connection:
        return store.enqueue_inner("u", source, "s", "对，之后都这么安排", "model",
                                   store.capture("u"), context_json=context)


def test_context_job_requires_proof_even_when_called_with_legacy_completion_signature(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    context, _, _ = frozen(scene)
    assert enqueue(store, connection, context.model_dump_json())
    job = store.claim_job()
    forged = MemoryCandidate(key="session_minutes", value="99", evidence="对，之后都这么安排")
    store.complete_job(job.job_id, [forged])
    assert store.snapshot("u").items == []


@pytest.mark.parametrize("path", ["foreground", "background"])
def test_context_expiry_change_requires_confirmation_on_both_paths(scene, path):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    store.agent_change("u", session_id="s", turn_id="old", action="create",
        key="session_minutes", value="25", evidence="我每次专注25分钟",
        explicit_valid_until=date(2027, 1, 31))
    clock[0] += timedelta(minutes=3)
    with connection:
        store.prepare_turn_inner("u", "turn")
    context = build_conversation("u", "s", "turn", store.capture("u"), "对，之后都这么安排", [
        HistoryMessage(role="user", content="我想每次学习45分钟，有效至2027-06-30",
                       created_at=clock[0] - timedelta(minutes=2)),
        HistoryMessage(role="assistant", content="以后每次学习45分钟，有效至2027-06-30？",
                       created_at=clock[0] - timedelta(minutes=1)),
    ], evidenced_at=clock[0])
    candidate, proof = contextual_write(context, "session_minutes", "45")
    if path == "foreground":
        with connection:
            connection.execute("CREATE TABLE memory_run_context "
                "(user_id TEXT,run_id TEXT,session_id TEXT,context_json TEXT)")
            connection.execute("INSERT INTO memory_run_context VALUES(?,?,?,?)",
                               ("u", "turn", "s", context.model_dump_json()))
        result = foreground_context(store, context, candidate, proof,
                                    explicit_valid_until=candidate.explicit_valid_until)
        assert result["status"] == "pending"
    else:
        finish_context(scene, context, candidate, proof)
    assert {(item.value, item.status) for item in store.snapshot("u").items} == {
        ("25", "active"), ("45", "pending")}


def test_context_schema_and_version_are_separate_from_lifecycle(scene):
    store, connection, _ = scene
    for table, field in [("memory_state", "context_after"),
                         ("memory_jobs", "context_json"),
                         ("memory_items", "evidence_chain_json")]:
        assert field in {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    assert dict(connection.execute("SELECT component,version FROM memory_schema_versions")) == {
            "long_term_memory": 2, "memory_context": 1, "memory_consistency": 1}
    assert store.context_floor("missing") is None
    assert not connection.in_transaction


def test_context_floor_uses_server_time_for_manual_changes(scene):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    assert store.context_floor("u") == "2026-12-03T08:00:00+00:00"
    clock[0] += timedelta(minutes=1)
    operate(store, action="clear")
    assert store.context_floor("u") == "2026-12-03T08:01:00+00:00"
    clock[0] += timedelta(minutes=1)
    with connection:
        store.delete_session_inner("u", "s")
    assert store.context_floor("u") == "2026-12-03T08:01:00+00:00"


def test_job_retry_and_reconnect_preserve_original_context_until_success(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    assert enqueue(store, connection)
    first = store.claim_job()
    assert first.context_json == "frozen context"
    store.fail_job(first.job_id)
    path = connection.execute("PRAGMA database_list").fetchone()[2]
    restored_connection = sqlite3.connect(path)
    try:
        restored = MemoryStore(restored_connection, RLock())
        resumed = restored.claim_job()
        assert resumed.context_json == "frozen context"
        restored.complete_job(resumed.job_id, [])
        assert connection.execute("SELECT message,context_json FROM memory_jobs").fetchone() == (
            "", None)
    finally:
        restored_connection.close()


@pytest.mark.parametrize("ending", ["clear", "disable", "save", "delete_session", "failed",
                                  "crashed", "legacy"])
def test_all_terminal_paths_erase_frozen_context(scene, ending):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    assert enqueue(store, connection)
    job = store.claim_job()
    if ending == "clear":
        operate(store, action="clear")
    elif ending == "disable":
        operate(store, action="settings", enabled=False)
    elif ending == "save":
        operate(store, action="save", key="response_style", value="concise")
    elif ending == "delete_session":
        with connection:
            store.delete_session_inner("u", "s")
    elif ending == "legacy":
        with connection:
            connection.execute("UPDATE memory_jobs SET evidenced_at=NULL")
        MemoryStore(connection, RLock())
    else:
        for attempt in range(3):
            if attempt:
                job = store.claim_job()
            if ending == "failed":
                store.fail_job(job.job_id)
            else:
                with connection:
                    connection.execute("UPDATE memory_jobs SET lease_until=0")
        assert store.claim_job() is None
    assert connection.execute("SELECT message,context_json FROM memory_jobs").fetchone() == (
        "", None)


def test_v2_disk_migration_has_one_recoverable_backup_and_is_idempotent(scene, tmp_path):
    store, connection, clock = scene
    operate(store, action="save", key="response_style", value="concise")
    with connection:
        for table, field in [("memory_state", "context_after"),
                             ("memory_jobs", "context_json"),
                             ("memory_items", "evidence_chain_json")]:
            columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
            if field in columns:
                connection.execute(f"ALTER TABLE {table} DROP COLUMN {field}")
        connection.execute("DELETE FROM memory_schema_versions WHERE component='memory_context'")
    clock[0] += timedelta(days=1)
    migrated = MemoryStore(connection, RLock())
    assert migrated.context_floor("u") == "2026-12-04T08:00:00+00:00"
    backups = list(tmp_path.glob("*.memory-context-v0-backup-*.sqlite3"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as backup:
        assert backup.execute("SELECT value FROM memory_items").fetchone()[0] == "concise"
        assert "context_json" not in {row[1] for row in backup.execute(
            "PRAGMA table_info(memory_jobs)")}
    MemoryStore(connection, RLock())
    assert list(tmp_path.glob("*.memory-context-v0-backup-*.sqlite3")) == backups
    clock[0] += timedelta(days=1)
    assert MemoryStore(connection, RLock()).context_floor("u") == "2026-12-04T08:00:00+00:00"


@pytest.mark.parametrize("version", [None, 0])
def test_missing_or_old_component_version_migrates_with_existing_columns(scene, tmp_path, version):
    _, connection, _ = scene
    with connection:
        connection.execute("DELETE FROM memory_schema_versions WHERE component='memory_context'")
        if version is not None:
            connection.execute("INSERT INTO memory_schema_versions "
                               "VALUES('memory_context',?,'old')", (version,))
    MemoryStore(connection, RLock())
    assert connection.execute("SELECT version FROM memory_schema_versions "
                              "WHERE component='memory_context'").fetchone()[0] == 1
    assert len(list(tmp_path.glob("*.memory-context-v0-backup-*.sqlite3"))) == 1


def test_future_context_version_refuses_before_schema_changes_or_backup(scene, tmp_path):
    _, connection, _ = scene
    with connection:
        connection.execute("INSERT OR REPLACE INTO memory_schema_versions VALUES "
                           "('memory_context',2,'future')")
    with pytest.raises(MemoryError) as error:
        MemoryStore(connection, RLock())
    assert error.value.code == "MEMORY_SCHEMA_UNSUPPORTED"
    assert list(tmp_path.glob("*backup*")) == []


def test_context_proof_failure_cannot_fall_back_to_current_message(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    message = "我以后每次学习45分钟"
    with connection:
        store.enqueue_inner("u", "run:turn", "s", message, "model", store.capture("u"),
                            context_json="invalid frozen context")
    candidate = MemoryCandidate(key="session_minutes", value="45", evidence=message)
    store.complete_job(store.claim_job().job_id, [candidate],
                       context_proofs={("session_minutes", "45"): "{}"})
    assert store.snapshot("u").items == []
    assert connection.execute("SELECT context_json FROM memory_jobs").fetchone()[0] is None


def test_foreground_invalid_context_cannot_grant_explicit_save(scene):
    store, _, _ = scene
    operate(store, action="settings", enabled=True)
    result = store.agent_change("u", session_id="s", turn_id="turn", action="create",
        key="session_minutes", value="45", evidence="对，之后都这么安排", explicit_save=True,
        context_json="invalid frozen context", context_proof="{}")
    assert result["status"] == "rejected"
    assert store.snapshot("u").items == []


def test_failed_context_migration_rolls_back_new_columns_and_component(scene, monkeypatch):
    _, connection, _ = scene
    with connection:
        connection.execute("ALTER TABLE memory_jobs DROP COLUMN context_json")
        connection.execute("DELETE FROM memory_schema_versions WHERE component='memory_context'")
    migrate = MemoryStore._migrate_context

    def interrupted(store):
        migrate(store)
        raise RuntimeError("context migration interrupted")

    monkeypatch.setattr(MemoryStore, "_migrate_context", interrupted)
    with pytest.raises(RuntimeError, match="context migration interrupted"):
        MemoryStore(connection, RLock())
    assert "context_json" not in {row[1] for row in connection.execute(
        "PRAGMA table_info(memory_jobs)")}
    assert connection.execute("SELECT version FROM memory_schema_versions "
                              "WHERE component='memory_context'").fetchone() is None


def frozen(scene, *, turn="turn", current="对，之后都这么安排", user="u", session="s",
           generation=None, assistant="以后每次学习45分钟？", foreground=False):
    store, connection, clock = scene
    with connection:
        store.prepare_turn_inner("u", turn)
    context = build_conversation(user, session, turn,
        store.capture("u") if generation is None else generation, current,
        [HistoryMessage(role="user", content="我想调整学习安排",
                        created_at=clock[0] - timedelta(minutes=2)),
         HistoryMessage(role="assistant", content=assistant,
                        created_at=clock[0] - timedelta(minutes=1))], evidenced_at=clock[0])
    assert context is not None
    candidate, proof = contextual_write(context, "session_minutes", "45")
    if foreground:
        with connection:
            connection.execute("CREATE TABLE IF NOT EXISTS memory_run_context "
                "(user_id TEXT,run_id TEXT,session_id TEXT,context_json TEXT)")
            connection.execute("INSERT INTO memory_run_context VALUES(?,?,?,?)",
                ("u", turn, "s", context.model_dump_json()))
    return context, candidate, proof


def finish_context(scene, context, candidate, proof):
    store, connection, _ = scene
    with connection:
        assert store.enqueue_inner("u", "run:turn", "s", "对，之后都这么安排", "model",
            store.capture("u"), context_json=context.model_dump_json())
    job = store.claim_job()
    store.complete_job(job.job_id, [candidate],
                       context_proofs={(candidate.key, candidate.value): proof})


def foreground_context(store, context, candidate, proof, **extra):
    return store.agent_change("u", session_id="s", turn_id="turn", action="create",
        key=candidate.key, value=candidate.value, evidence=candidate.evidence,
        context_json=context.model_dump_json(), context_proof=proof, **extra)


def test_valid_context_keeps_minimal_chain_and_prepared_evidence_time(scene):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    context, candidate, proof = frozen(scene)
    clock[0] += timedelta(days=2)
    finish_context(scene, context, candidate, proof)
    item = store.snapshot("u").items[0]
    assert (item.origin, item.last_evidenced_at, item.last_confirmed_at) == (
        "auto", "2026-12-03T08:00:00+00:00", None)
    chain = json.loads(connection.execute("SELECT evidence_chain_json FROM memory_items")
                       .fetchone()[0])
    assert chain["session_id"] == "s"
    assert [(part["role"], part["quote"]) for part in chain["references"]] == [
        ("assistant", "以后每次学习45分钟？"), ("user", "对，之后都这么安排")]
    assert "evidence_chain_json" not in item.model_dump()


@pytest.mark.parametrize("alter", ["user", "session", "turn", "generation", "message", "proof",
                                  "timestamp", "handled", "newer"])
def test_context_identity_proof_and_turn_protections_are_rechecked(scene, alter):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    options = {"user": {"user": "other"}, "session": {"session": "other"},
               "turn": {"turn": "other"}, "generation": {"generation": 999},
               "message": {"current": "对，以后都按这个安排"}}
    context, candidate, proof = frozen(scene, **options.get(alter, {}))
    if alter == "timestamp":
        with connection:
            connection.execute("UPDATE memory_turns SET evidenced_at='2026-12-03T07:59:00+00:00'")
    elif alter == "handled":
        with connection:
            connection.execute("UPDATE memory_turns SET handled='[\"session_minutes\"]'")
    elif alter == "newer":
        with connection:
            connection.execute("INSERT INTO memory_key_versions VALUES('u','session_minutes',999)")
    elif alter == "proof":
        data = json.loads(proof)
        data["assertion"]["quote"] = "从不存在的提议"
        proof = json.dumps(data, ensure_ascii=False)
    clock[0] += timedelta(days=2)
    finish_context(scene, context, candidate, proof)
    assert store.snapshot("u").items == []


def test_foreground_context_uses_frozen_message_and_cannot_grant_manual_authority(scene):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    context, candidate, proof = frozen(scene, foreground=True)
    clock[0] += timedelta(days=2)
    reply = foreground_context(store, context, candidate, proof, explicit_save=True)
    assert reply["status"] == "applied"
    item = store.snapshot("u").items[0]
    assert (item.origin, item.source_session_id, item.last_confirmed_at) == ("auto", "s", None)
    assert item.last_evidenced_at == "2026-12-03T08:00:00+00:00"
    assert connection.execute("SELECT evidence_chain_json FROM memory_items").fetchone()[0]


@pytest.mark.parametrize("prepared", [False, True])
def test_foreground_context_missing_or_changed_prepared_snapshot_is_rejected(scene, prepared):
    store, _, _ = scene
    operate(store, action="settings", enabled=True)
    frozen(scene, foreground=prepared)
    context, candidate, proof = frozen(scene, assistant="今后每次学习45分钟？")
    assert foreground_context(store, context, candidate, proof)["status"] == "rejected"
    assert store.snapshot("u").items == []


def test_context_cannot_override_manually_confirmed_value_even_with_explicit_flags(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    operate(store, action="save", key="session_minutes", value="25")
    context, candidate, proof = frozen(scene, foreground=True)
    result = foreground_context(store, context, candidate, proof,
                                explicit_save=True, explicit_update=True)
    assert result["status"] == "pending"
    assert [(item.value, item.status) for item in store.snapshot("u").items] == [
        ("25", "active"), ("45", "pending")]
    pending = next(item for item in store.snapshot("u").items if item.status == "pending")
    operate(store, action="confirm", memory_id=pending.memory_id)
    assert connection.execute("SELECT evidence_chain_json FROM memory_items").fetchone()[0] is None
    assert store.snapshot("u").items[0].source_session_id is None


def test_normal_rewrite_erases_old_chain_and_delete_session_preserves_independent_record(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    context, candidate, proof = frozen(scene)
    finish_context(scene, context, candidate, proof)
    operate(store, action="save", key="session_minutes", value="45")
    assert connection.execute("SELECT evidence_chain_json FROM memory_items").fetchone()[0] is None
    # Old independent rows may still carry a chain from an earlier implementation.
    with connection:
        connection.execute("UPDATE memory_items SET evidence_chain_json=?",
                           ('{"session_id":"s","references":[{"quote":"old private text"}]}',))
        store.delete_session_inner("u", "s")
    assert store.snapshot("u").items[0].value == "45"
    assert connection.execute("SELECT evidence_chain_json FROM memory_items").fetchone()[0] is None


def test_same_turn_generation_rebinding_uses_unchanged_prepared_snapshot(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    context, candidate, proof = frozen(scene, foreground=True)
    with connection:
        store._bump("u", "turn", ["response_style"])
    rebound = context.model_copy(update={"generation": store.capture("u")})
    assert foreground_context(store, rebound, candidate, proof)["status"] == "applied"
    assert store.snapshot("u").items[0].value == "45"


def test_external_generation_change_cannot_rebind_old_turn(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    context, candidate, proof = frozen(scene, foreground=True)
    operate(store, action="save", key="response_style", value="concise")
    rebound = context.model_copy(update={"generation": store.capture("u")})
    assert foreground_context(store, rebound, candidate, proof)["status"] == "conflict"
    with connection:
        assert not store.enqueue_inner("u", "run:turn", "s", candidate.evidence, "model",
            store.capture("u"), context_json=rebound.model_dump_json())
    assert [item.key for item in store.snapshot("u").items] == ["response_style"]


def test_deleting_one_session_preserves_other_session_job_and_generation(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    generation = store.capture("u")
    with connection:
        assert store.enqueue_inner("u", "other", "other", "我每次学习45分钟", "model", generation,
                                   context_json="other frozen context")
        store.delete_session_inner("u", "s")
    job = store.claim_job()
    assert job.session_id == "other" and job.context_json == "other frozen context"
    assert store.capture("u") == generation


def test_context_health_always_waits_for_independent_confirmation(scene):
    store, connection, clock = scene
    operate(store, action="settings", enabled=True)
    current = "对，以后记住这个健康情况"
    with connection:
        store.prepare_turn_inner("u", "turn")
    context = build_conversation("u", "s", "turn", store.capture("u"), current,
        [HistoryMessage(role="user", content="我有花粉过敏史",
                        created_at=clock[0] - timedelta(minutes=2)),
         HistoryMessage(role="assistant", content="以后记住这个健康情况？",
                        created_at=clock[0] - timedelta(minutes=1))], evidenced_at=clock[0])
    candidate, proof = contextual_write(context, "health", "花粉过敏史")
    with connection:
        assert store.enqueue_inner("u", "run:turn", "s", current, "model", store.capture("u"),
                                   context_json=context.model_dump_json())
    store.complete_job(store.claim_job().job_id, [candidate],
                       context_proofs={("health", "花粉过敏史"): proof})
    item = store.snapshot("u").items[0]
    assert item.status == "pending" and item.last_confirmed_at is None
    assert connection.execute("SELECT evidence_chain_json FROM memory_items").fetchone()[0]
    operate(store, action="confirm", memory_id=item.memory_id)
    assert store.snapshot("u").items[0].origin == "manual"
    assert connection.execute("SELECT evidence_chain_json FROM memory_items").fetchone()[0] is None


def test_expired_lease_cannot_apply_context_but_new_claim_keeps_original_snapshot(scene):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    context, candidate, proof = frozen(scene)
    assert enqueue(store, connection, context.model_dump_json())
    old = store.claim_job()
    with connection:
        connection.execute("UPDATE memory_jobs SET lease_until=0")
    store.complete_job(old.job_id, [candidate],
                       context_proofs={(candidate.key, candidate.value): proof})
    assert store.snapshot("u").items == []
    resumed = store.claim_job()
    assert resumed.context_json == context.model_dump_json()
    store.complete_job(resumed.job_id, [candidate],
                       context_proofs={(candidate.key, candidate.value): proof})
    assert store.snapshot("u").items[0].value == "45"


@pytest.mark.parametrize("stale", [False, True])
def test_v2_migration_preserves_only_previously_valid_proposal_authorization(scene, stale):
    store, connection, _ = scene
    operate(store, action="settings", enabled=True)
    active = operate(store, action="save", key="session_minutes", value="25").items[0]
    message = "我以后每次学习45分钟"
    with connection:
        store.enqueue_inner("u", "source", "s", message, "model", store.capture("u"))
    store.complete_job(store.claim_job().job_id,
                       [MemoryCandidate(key="session_minutes", value="45", evidence=message)])
    proposal = store.snapshot("u").proposals[0]
    with connection:
        connection.execute("ALTER TABLE memory_items DROP COLUMN evidence_chain_json")
        connection.execute("DELETE FROM memory_schema_versions WHERE component='memory_context'")
        digest = store._target_digest("u", "update", store._item("u", active.memory_id),
                                      "session_minutes")
        connection.execute("UPDATE memory_proposals SET target_digest=?", (digest,))
        if stale:
            connection.execute("UPDATE memory_items SET source_excerpt='changed after preview' "
                               "WHERE memory_id=?", (active.memory_id,))
    migrated = MemoryStore(connection, RLock())
    if stale:
        with pytest.raises(MemoryError) as error:
            migrated.resolve_proposal("u", proposal.proposal_id, "accept", uuid4(),
                                      migrated.snapshot("u").revision)
        assert error.value.code == "MEMORY_PROPOSAL_STALE"
    else:
        accepted = migrated.resolve_proposal("u", proposal.proposal_id, "accept", uuid4(),
                                             migrated.snapshot("u").revision)
        assert [(item.value, item.status) for item in accepted.items] == [("45", "active")]
