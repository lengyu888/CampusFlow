"""Planning experience evidence uses real task/focus SQLite state, never model output."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from focus_fixtures import CLOCK, NOW, make_scene, request
from pydantic import ValidationError

from campusflow_agent.experience_service import ExperienceError, ExperienceService
from campusflow_agent.experience_types import ExperienceOperation
from campusflow_agent.memory_store import MemoryStore
from campusflow_agent.memory_types import MemoryOperation


@pytest.fixture
def scene(tmp_path):
    value = make_scene(str(tmp_path / "experience.db"))
    value.now = [NOW]
    value.focus.clock = lambda: value.now[0]
    value.memory = MemoryStore(value.store._connection, value.store._lock)
    value.experiences = ExperienceService(value.memory, value.focus, clock=lambda: value.now[0])
    with value.store._connection:
        value.store._connection.execute(
            "INSERT INTO plans(plan_id,user_id,title,created_at) VALUES(?,?,?,?)",
            ("plan-a", value.user_id, "线性代数复习", NOW.isoformat()),
        )
    memory_op(value, "settings", enabled=True)
    return value


def memory_op(scene, action, **values):
    return scene.memory.operate(
        scene.user_id,
        MemoryOperation(
            operation_id=uuid4(),
            base_revision=scene.memory.snapshot(scene.user_id).revision,
            action=action,
            **values,
        ),
    )


def op(scene, action, **values):
    body = ExperienceOperation(
        operation_id=uuid4(),
        base_revision=scene.experiences.snapshot(scene.user_id).revision,
        action=action,
        **values,
    )
    return scene.experiences.operate(scene.user_id, body)


def end(scene, task=None, *, days=0, plan="plan-a", target=25 * 60_000):
    scene.now[0] = NOW + timedelta(days=days, minutes=5)
    task = task or scene.store.create_task(scene.user_id, title="合成证据任务", plan_id=plan)
    identity, start, _ = scene.start(
        task.task_id, target_ms=target, occurred_at=scene.now[0].isoformat()
    )
    scene.focus.submit(
        scene.user_id,
        identity,
        request(
            "end",
            1,
            segment_id=start.operation_id,
            clock_session_id=CLOCK,
            occurred_at=scene.now[0].isoformat(),
        ),
    )
    return task, identity


def feedback(scene, record, feedback="suitable", **values):
    source = next(
        item
        for item in scene.experiences.snapshot(scene.user_id).sources
        if item.record_id == record
    )
    return op(
        scene,
        "feedback",
        record_id=record,
        expected_record_revision=source.record_revision,
        expected_task_version=source.task_version,
        feedback=feedback,
        **values,
    )


def candidate(scene):
    op(scene, "settings", enabled=True)
    records = []
    for index in range(3):
        _, record = end(scene, days=index)
        records.append(record)
        snapshot = feedback(scene, record)
    return snapshot.items[0], records


def test_default_off_explicit_opt_in_does_not_backfill_existing_records(scene):
    _, old = end(scene)
    assert not scene.experiences.snapshot(scene.user_id).enabled
    assert scene.experiences.snapshot(scene.user_id).sources == []
    op(scene, "settings", enabled=True)
    assert scene.experiences.snapshot(scene.user_id).sources == []
    _, fresh = end(scene)
    assert [item.record_id for item in scene.experiences.snapshot(scene.user_id).sources] == [fresh]
    with pytest.raises(ExperienceError) as failure:
        op(
            scene,
            "feedback",
            record_id=old,
            expected_record_revision=2,
            expected_task_version=1,
            feedback="suitable",
        )
    assert failure.value.status_code == 404


def test_three_independent_tasks_two_shanghai_days_and_confirmation(scene):
    item, _ = candidate(scene)
    assert item.status == "candidate"
    assert item.sample_count == item.suitable_count == 3
    assert item.day_count == 3
    assert scene.experiences.context(scene.user_id, "线性代数复习的计划") == ""
    snapshot = op(scene, "confirm", experience_id=item.experience_id)
    assert snapshot.items[0].status == "confirmed"
    assert "25" in scene.experiences.context(scene.user_id, "安排线性代数复习")
    assert scene.experiences.context(scene.user_id, "帮我安排今天的学习") == ""


def test_same_task_fragments_and_unknown_do_not_become_extra_votes(scene):
    op(scene, "settings", enabled=True)
    task = None
    for index in range(4):
        task, record = end(scene, task, days=index)
        snapshot = feedback(scene, record, "unknown" if index == 3 else "too_long")
    item = snapshot.items[0]
    assert item.sample_count == item.unknown_count == 1
    assert item.too_long_count == 0 and item.status == "observing"


def test_unknown_samples_do_not_satisfy_candidate_or_confirmation_threshold(scene):
    op(scene, "settings", enabled=True)
    for index in range(3):
        _, record = end(scene, days=index)
        snapshot = feedback(scene, record, "suitable" if index == 0 else "unknown")
    item = snapshot.items[0]
    assert item.sample_count == 3 and item.unknown_count == 2
    assert item.status == "observing"
    with pytest.raises(ExperienceError) as failure:
        op(scene, "confirm", experience_id=item.experience_id)
    assert failure.value.status_code == 409


def test_unknown_only_second_day_does_not_satisfy_known_feedback_day_threshold(scene):
    op(scene, "settings", enabled=True)
    for index in range(4):
        _, record = end(scene, days=1 if index == 3 else 0)
        snapshot = feedback(scene, record, "unknown" if index == 3 else "suitable")
    assert snapshot.items[0].day_count == 2
    assert snapshot.items[0].status == "observing"


def test_same_day_tasks_and_unplanned_same_titles_never_pool(scene):
    op(scene, "settings", enabled=True)
    for _ in range(3):
        _, record = end(scene)
        snapshot = feedback(scene, record)
    assert snapshot.items[0].sample_count == 3
    assert snapshot.items[0].day_count == 1 and snapshot.items[0].status == "observing"
    for index in range(3):
        _, record = end(scene, days=index, plan=None)
        snapshot = feedback(scene, record)
    assert len(snapshot.items) == 4
    assert all(
        item.sample_count == 1 for item in snapshot.items if item.scope_id.startswith("task:")
    )


def test_feedback_owner_versions_and_session_are_authoritative(scene):
    op(scene, "settings", enabled=True)
    _, record = end(scene)
    with pytest.raises(ExperienceError) as stale:
        op(
            scene,
            "feedback",
            record_id=record,
            expected_record_revision=1,
            expected_task_version=1,
            feedback="suitable",
        )
    assert stale.value.status_code == 409
    with pytest.raises(ExperienceError) as wrong_owner:
        scene.experiences.operate(
            scene.other_user_id,
            ExperienceOperation(
                operation_id=uuid4(),
                base_revision=0,
                action="feedback",
                record_id=record,
                expected_record_revision=2,
                expected_task_version=1,
                feedback="suitable",
            ),
        )
    assert wrong_owner.value.status_code == 404
    with pytest.raises(ExperienceError) as wrong_session:
        feedback(scene, record, session_id="not-owned")
    assert wrong_session.value.status_code == 404
    assert scene.experiences.snapshot(scene.user_id).observations == []


def test_correction_withdraws_confirmation_and_retry_returns_current_snapshot(scene):
    item, records = candidate(scene)
    op(scene, "confirm", experience_id=item.experience_id)
    source = next(
        source
        for source in scene.experiences.snapshot(scene.user_id).sources
        if source.record_id == records[0]
    )
    body = ExperienceOperation(
        operation_id=uuid4(),
        base_revision=scene.experiences.snapshot(scene.user_id).revision,
        action="feedback",
        record_id=source.record_id,
        expected_record_revision=source.record_revision,
        expected_task_version=source.task_version,
        feedback="too_long",
    )
    changed = scene.experiences.operate(scene.user_id, body)
    assert changed.items[0].status == "needs_review"
    assert changed.items[0].too_long_count == 1 and len(changed.observations) == 3
    assert scene.experiences.context(scene.user_id, "线性代数复习") == ""
    op(scene, "clear")
    assert scene.experiences.operate(scene.user_id, body).items == []


def test_source_version_update_and_delete_immediately_erase_derivatives(scene):
    item, records = candidate(scene)
    op(scene, "confirm", experience_id=item.experience_id)
    task_id = next(
        source.task_id
        for source in scene.experiences.snapshot(scene.user_id).sources
        if source.record_id == records[0]
    )
    with scene.store._connection:
        scene.store._connection.execute(
            "UPDATE planning_tasks SET title=? WHERE task_id=?", ("修正后的标题", task_id)
        )
    assert (
        scene.store._connection.execute(
            "SELECT COUNT(*) FROM experience_observations WHERE task_id=?", (task_id,)
        ).fetchone()[0]
        == 0
    )
    assert scene.experiences.context(scene.user_id, "线性代数复习") == ""
    scene.focus.submit(scene.user_id, records[1], request("delete", 2))
    assert len(scene.experiences.snapshot(scene.user_id).observations) == 1
    stored = []
    for table in ("experience_items", "experience_observations", "experience_operations"):
        stored.extend(
            tuple(row) for row in scene.store._connection.execute(f"SELECT * FROM {table}")
        )
    text = json.dumps(stored, ensure_ascii=False)
    assert "合成证据任务" not in text and "线性代数复习" not in text


def test_general_memory_clear_erases_experiences_and_excludes_old_records(scene):
    candidate(scene)
    memory_op(scene, "clear")
    snapshot = scene.experiences.snapshot(scene.user_id)
    assert snapshot.items == snapshot.observations == []
    assert scene.experiences.snapshot(scene.user_id).sources == []


@pytest.mark.parametrize("parent", [True, False])
def test_pausing_preserves_confirmations_but_excludes_paused_records(scene, parent):
    item, records = candidate(scene)
    op(scene, "confirm", experience_id=item.experience_id)
    if parent:
        memory_op(scene, "settings", enabled=False)
    else:
        op(scene, "settings", enabled=False)
    paused = scene.experiences.snapshot(scene.user_id)
    assert len(paused.observations) == 3 and paused.items[0].status == "confirmed"
    assert paused.enabled is parent and paused.memory_enabled is not parent
    assert paused.sources == []
    assert scene.experiences.context(scene.user_id, "线性代数复习") == ""
    _, unseen = end(scene, days=3)
    if parent:
        memory_op(scene, "settings", enabled=True)
    else:
        op(scene, "settings", enabled=True)
    resumed = scene.experiences.snapshot(scene.user_id)
    assert resumed.items[0].status == "confirmed"
    assert {source.record_id for source in resumed.sources} == set(records)
    with pytest.raises(ExperienceError):
        op(
            scene,
            "feedback",
            record_id=unseen,
            expected_record_revision=2,
            expected_task_version=1,
            feedback="suitable",
        )
    feedback(scene, records[0], "too_long")
    assert scene.experiences.snapshot(scene.user_id).items[0].status == "needs_review"


def test_delete_suppresses_reconstruction_and_expiry_withdraws_context(scene):
    item, _ = candidate(scene)
    op(scene, "confirm", experience_id=item.experience_id)
    scene.now[0] += timedelta(days=31)
    assert scene.experiences.context(scene.user_id, "线性代数复习") == ""
    assert not scene.experiences.snapshot(scene.user_id).items
    scene.now[0] = NOW + timedelta(days=3)
    assert not scene.experiences.snapshot(scene.user_id).items
    item, _ = candidate(scene)
    op(scene, "delete", experience_id=item.experience_id)
    assert scene.experiences.snapshot(scene.user_id).items == []


def test_feature_gate_preserves_management_but_blocks_recording_and_context(scene):
    candidate(scene)
    blocked = ExperienceService(
        scene.memory, scene.focus, clock=lambda: scene.now[0], feature_enabled=False
    )
    snapshot = blocked.snapshot(scene.user_id)
    assert not snapshot.memory_enabled and len(snapshot.items) == 1
    assert len(snapshot.observations) == 3 and snapshot.sources == []
    assert blocked.context(scene.user_id, "线性代数复习") == ""
    with pytest.raises(ExperienceError):
        blocked.operate(
            scene.user_id,
            ExperienceOperation(
                operation_id=uuid4(),
                base_revision=snapshot.revision,
                action="settings",
                enabled=True,
            ),
        )
    assert (
        blocked.operate(
            scene.user_id,
            ExperienceOperation(
                operation_id=uuid4(), base_revision=snapshot.revision, action="clear"
            ),
        ).items
        == []
    )


def test_strict_action_specific_contract_and_stale_revision(scene):
    for extra in ({"user_id": "forged"}, {"record_id": "unrelated"}, {"enabled": 1}):
        with pytest.raises(ValidationError):
            ExperienceOperation(operation_id=uuid4(), base_revision=0, action="settings", **extra)
    old = ExperienceOperation(
        operation_id=uuid4(), base_revision=0, action="settings", enabled=True
    )
    op(scene, "settings", enabled=True)
    with pytest.raises(ExperienceError) as stale:
        scene.experiences.operate(scene.user_id, old)
    assert stale.value.status_code == 409


def test_capacity_still_allows_clear_disable_and_delete(scene, monkeypatch):
    item, _ = candidate(scene)
    monkeypatch.setattr("campusflow_agent.experience_service.MAX_OPERATIONS", 1)
    assert op(scene, "delete", experience_id=item.experience_id).items == []
    assert op(scene, "clear").items == []
    assert not op(scene, "settings", enabled=False).enabled


def test_live_owned_session_deletion_erases_even_confirmed_observations(scene):
    op(scene, "settings", enabled=True)
    session = "owned-live-session"
    scene.store.append_history(scene.user_id, session, "user", "合成会话")
    for index in range(3):
        _, record = end(scene, days=index)
        snapshot = feedback(scene, record, session_id=session)
    op(scene, "confirm", experience_id=snapshot.items[0].experience_id)
    with scene.memory._transaction():
        scene.memory.delete_session_inner(scene.other_user_id, session)
    assert len(scene.experiences.snapshot(scene.user_id).observations) == 3
    with scene.memory._transaction():
        scene.memory.delete_session_inner(scene.user_id, session)
    assert scene.experiences.snapshot(scene.user_id).items == []


def test_agent_confirmed_clear_includes_experiences_without_profile_items(scene):
    candidate(scene)
    assert scene.memory.snapshot(scene.user_id).items == []
    result = scene.memory.agent_change(
        scene.user_id, session_id="conversation", turn_id="clear-turn", action="clear"
    )
    assert result["status"] == "pending"
    scene.memory.resolve_proposal(
        scene.user_id,
        result["proposal_id"],
        "accept",
        uuid4(),
        scene.memory.snapshot(scene.user_id).revision,
    )
    assert scene.experiences.snapshot(scene.user_id).items == []


def test_unrelated_profile_save_preserves_feedback_and_confirmations(scene):
    item, _ = candidate(scene)
    op(scene, "confirm", experience_id=item.experience_id)
    memory_op(scene, "save", key="session_minutes", value="40")
    assert scene.experiences.snapshot(scene.user_id).items[0].status == "confirmed"


def test_duplicate_plan_label_requires_unambiguous_scope_identity(scene):
    item, _ = candidate(scene)
    op(scene, "confirm", experience_id=item.experience_id)
    with scene.store._connection:
        scene.store._connection.execute(
            "INSERT INTO plans(plan_id,user_id,title,created_at) VALUES(?,?,?,?)",
            ("another-plan", scene.user_id, "线性代数复习", NOW.isoformat()),
        )
    assert scene.experiences.context(scene.user_id, "线性代数复习") == ""
    assert "25" in scene.experiences.context(scene.user_id, "plan:plan-a")


def test_scope_label_ambiguity_uses_same_normalization_as_context_matching(scene):
    with scene.store._connection:
        scene.store._connection.execute(
            "UPDATE plans SET title=? WHERE plan_id='plan-a'", ("Final exam prep",)
        )
    item, _ = candidate(scene)
    op(scene, "confirm", experience_id=item.experience_id)
    with scene.store._connection:
        scene.store._connection.execute(
            "INSERT INTO plans(plan_id,user_id,title,created_at) VALUES(?,?,?,?)",
            ("other-plan", scene.user_id, "  FINAL EXAM PREP  ", NOW.isoformat()),
        )
    assert scene.experiences.context(scene.user_id, "FINAL EXAM PREP") == ""
    assert "25" in scene.experiences.context(scene.user_id, "plan:plan-a")


def test_independent_connections_cas_and_retry_are_serialized(scene):
    other_focus = scene.second()
    other_memory = MemoryStore(other_focus.store._connection, other_focus.store._lock)
    other = ExperienceService(other_memory, other_focus, clock=lambda: scene.now[0])
    base = scene.experiences.snapshot(scene.user_id).revision
    barrier = Barrier(2)

    def submit(service):
        body = ExperienceOperation(
            operation_id=uuid4(), base_revision=base, action="settings", enabled=True
        )
        barrier.wait(timeout=5)
        try:
            return service.operate(scene.user_id, body), body
        except ExperienceError as failure:
            return failure, body

    with ThreadPoolExecutor(max_workers=2) as executor:
        first, second = list(executor.map(submit, [scene.experiences, other]))
    successful = [
        result for result in (first, second) if not isinstance(result[0], ExperienceError)
    ]
    failures = [result for result in (first, second) if isinstance(result[0], ExperienceError)]
    assert len(successful) == len(failures) == 1
    assert failures[0][0].code == "EXPERIENCE_REVISION_CONFLICT"
    assert other.operate(scene.user_id, successful[0][1]) == successful[0][0]


def test_milestone_and_target_duration_groups_are_exact(scene):
    op(scene, "settings", enabled=True)
    with scene.store._connection:
        for identity in ("milestone-one", "milestone-two"):
            scene.store._connection.execute(
                "INSERT INTO plan_milestones(milestone_id,plan_id,user_id,title) VALUES(?,?,?,?)",
                (identity, "plan-a", scene.user_id, identity),
            )
    for index in range(3):
        task = scene.store.create_task(
            scene.user_id,
            title="同名任务",
            plan_id="plan-a",
            milestone_id="milestone-one" if index < 2 else "milestone-two",
        )
        _, record = end(scene, task, days=index)
        feedback(scene, record)
    _, record = end(scene, days=3, target=50 * 60_000)
    feedback(scene, record)
    snapshot = scene.experiences.snapshot(scene.user_id)
    assert len(snapshot.items) == 3
    assert sorted(item.sample_count for item in snapshot.items) == [1, 1, 2]
    assert all(item.status == "observing" for item in snapshot.items)


def test_missing_target_and_active_records_are_not_feedback_sources(scene):
    op(scene, "settings", enabled=True)
    _, record = end(scene, target=None)
    active, _, _ = scene.start(target_ms=25 * 60_000)
    assert scene.experiences.snapshot(scene.user_id).sources == []
    for identity in (record, active):
        with pytest.raises(ExperienceError) as failure:
            op(
                scene,
                "feedback",
                record_id=identity,
                expected_record_revision=2,
                expected_task_version=1,
                feedback="suitable",
            )
        assert failure.value.status_code == 404


def test_global_disable_restart_without_user_reads_excludes_paused_records(scene):
    item, saved_records = candidate(scene)
    op(scene, "confirm", experience_id=item.experience_id)
    scene.now[0] += timedelta(hours=1)
    ExperienceService(scene.memory, scene.focus, clock=lambda: scene.now[0], feature_enabled=False)
    _, unseen = end(scene, days=3)
    scene.now[0] += timedelta(hours=1)
    restarted = ExperienceService(
        scene.memory, scene.focus, clock=lambda: scene.now[0], feature_enabled=True
    )
    snapshot = restarted.snapshot(scene.user_id)
    assert snapshot.items[0].status == "confirmed"
    assert {source.record_id for source in snapshot.sources} == set(saved_records)
    assert unseen not in {source.record_id for source in snapshot.sources}


def test_global_resume_admits_later_sources_created_before_first_user_read(scene):
    candidate(scene)
    ExperienceService(scene.memory, scene.focus, clock=lambda: scene.now[0], feature_enabled=False)
    _, paused = end(scene, days=3)
    scene.now[0] += timedelta(minutes=1)
    restarted = ExperienceService(scene.memory, scene.focus, clock=lambda: scene.now[0])
    _, fresh = end(scene, days=4)
    sources = {source.record_id for source in restarted.snapshot(scene.user_id).sources}
    assert paused not in sources and fresh in sources


def test_pending_global_epoch_cannot_roll_back_later_personal_pause_cutoff(scene):
    candidate(scene)
    ExperienceService(scene.memory, scene.focus, clock=lambda: scene.now[0], feature_enabled=False)
    scene.now[0] = NOW + timedelta(days=3)
    restarted = ExperienceService(scene.memory, scene.focus, clock=lambda: scene.now[0])
    memory_op(scene, "settings", enabled=False)
    scene.now[0] = NOW + timedelta(days=4)
    memory_op(scene, "settings", enabled=True)
    scene.now[0] = NOW + timedelta(days=5)
    task = scene.task()
    record, start, _ = scene.start(
        task.task_id,
        target_ms=25 * 60_000,
        occurred_at=(NOW + timedelta(days=3, hours=12)).isoformat(),
    )
    scene.focus.submit(
        scene.user_id,
        record,
        request(
            "end",
            1,
            segment_id=start.operation_id,
            clock_session_id=CLOCK,
            occurred_at=scene.now[0].isoformat(),
        ),
    )
    assert record not in {source.record_id for source in restarted.snapshot(scene.user_id).sources}
