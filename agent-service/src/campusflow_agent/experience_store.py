"""Hash-only experience persistence and transactional source invalidation.

Titles and summaries are projected from live sources, never copied into receipts or
derived tables. SQLite triggers erase dependent observations in the source transaction.
"""

from __future__ import annotations

from datetime import UTC, datetime


def table_exists(connection, name):
    return (
        connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
        is not None
    )


def ensure_schema(connection):
    statements = (
        "CREATE TABLE IF NOT EXISTS experience_state (user_id TEXT PRIMARY KEY,"
        "enabled INTEGER NOT NULL DEFAULT 0,revision INTEGER NOT NULL DEFAULT 0,cutoff TEXT,"
        "parent_paused INTEGER NOT NULL DEFAULT 0,feature_revision INTEGER NOT NULL DEFAULT 0)",
        "CREATE TABLE IF NOT EXISTS experience_environment (singleton INTEGER PRIMARY KEY "
        "CHECK(singleton=1),enabled INTEGER NOT NULL,revision INTEGER NOT NULL,"
        "boundary TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS experience_items (user_id TEXT NOT NULL,"
        "experience_id TEXT NOT NULL,scope_id TEXT NOT NULL,target_minutes INTEGER NOT NULL,"
        "evidence_digest TEXT NOT NULL DEFAULT '',confirmed_digest TEXT,"
        "was_confirmed INTEGER NOT NULL DEFAULT 0,updated_at TEXT NOT NULL,"
        "PRIMARY KEY(user_id,experience_id),UNIQUE(user_id,scope_id,target_minutes))",
        "CREATE TABLE IF NOT EXISTS experience_observations (user_id TEXT NOT NULL,"
        "observation_id TEXT NOT NULL,experience_id TEXT NOT NULL,record_id TEXT NOT NULL,"
        "task_id TEXT NOT NULL,record_revision INTEGER NOT NULL,task_version INTEGER NOT NULL,"
        "source_digest TEXT NOT NULL,feedback TEXT NOT NULL,session_id TEXT,"
        "observed_at TEXT NOT NULL,vote_seq INTEGER NOT NULL,"
        "PRIMARY KEY(user_id,observation_id),UNIQUE(user_id,record_id))",
        "CREATE INDEX IF NOT EXISTS experience_evidence_group ON experience_observations"
        "(user_id,experience_id,task_id)",
        "CREATE TABLE IF NOT EXISTS experience_excluded_records (user_id TEXT NOT NULL,"
        "record_id TEXT NOT NULL,PRIMARY KEY(user_id,record_id))",
        "CREATE TABLE IF NOT EXISTS experience_operations (user_id TEXT NOT NULL,"
        "operation_id TEXT NOT NULL,fingerprint TEXT NOT NULL,PRIMARY KEY(user_id,operation_id))",
        "CREATE TRIGGER IF NOT EXISTS experience_observation_removed AFTER DELETE ON "
        "experience_observations BEGIN UPDATE experience_items SET confirmed_digest=NULL "
        "WHERE user_id=OLD.user_id AND experience_id=OLD.experience_id;"
        "DELETE FROM experience_items WHERE user_id=OLD.user_id "
        "AND experience_id=OLD.experience_id AND NOT EXISTS (SELECT 1 FROM "
        "experience_observations o WHERE o.user_id=OLD.user_id "
        "AND o.experience_id=OLD.experience_id);"
        "UPDATE experience_state SET revision=revision+1 WHERE user_id=OLD.user_id;END",
    )
    for sql in statements:
        connection.execute(sql)
    if "parent_paused" not in {
        row[1] for row in connection.execute("PRAGMA table_info(experience_state)")
    }:
        connection.execute(
            "ALTER TABLE experience_state ADD COLUMN parent_paused INTEGER NOT NULL DEFAULT 0"
        )
    if "feature_revision" not in {
        row[1] for row in connection.execute("PRAGMA table_info(experience_state)")
    }:
        connection.execute(
            "ALTER TABLE experience_state ADD COLUMN feature_revision INTEGER NOT NULL DEFAULT 0"
        )
    for table, identity, field in (
        ("planning_tasks", "task_id", "task_id"),
        ("focus_records", "record_id", "record_id"),
        ("conversation_sessions", "session_id", "session_id"),
    ):
        if not table_exists(connection, table):
            continue
        for event in ("UPDATE", "DELETE"):
            # Updating a session title does not change evidence; deletion/status does.
            when = (
                " WHEN NEW.status='deleted' AND OLD.status<>'deleted'"
                if table == "conversation_sessions" and event == "UPDATE"
                else ""
            )
            connection.execute(
                f"CREATE TRIGGER IF NOT EXISTS experience_{table}_{event.lower()} "
                f"AFTER {event} ON {table}{when} BEGIN DELETE FROM experience_observations "
                f"WHERE user_id=OLD.user_id AND {field}=OLD.{identity}; END"
            )
    for table, identity in (("plans", "plan_id"), ("plan_milestones", "milestone_id")):
        if not table_exists(connection, table) or not table_exists(connection, "planning_tasks"):
            continue
        for event in ("UPDATE", "DELETE"):
            connection.execute(
                f"CREATE TRIGGER IF NOT EXISTS experience_{table}_{event.lower()} "
                f"AFTER {event} ON {table} BEGIN DELETE FROM experience_observations "
                "WHERE user_id=OLD.user_id AND task_id IN (SELECT task_id FROM planning_tasks "
                f"WHERE user_id=OLD.user_id AND {identity}=OLD.{identity});END"
            )


def has_experiences(connection, user_id):
    return (
        table_exists(connection, "experience_observations")
        and connection.execute(
            "SELECT 1 FROM experience_observations WHERE user_id=? LIMIT 1", (user_id,)
        ).fetchone()
        is not None
    )


def environment_inner(connection, enabled, boundary):
    """Persist configuration changes even when no account reads while globally paused."""
    connection.execute(
        "INSERT OR IGNORE INTO experience_environment VALUES(1,?,0,?)", (enabled, boundary)
    )
    connection.execute(
        "UPDATE experience_environment SET enabled=?,revision=revision+1,boundary=? "
        "WHERE singleton=1 AND enabled<>?",
        (enabled, boundary, enabled),
    )


def consume_environment_inner(connection, user_id):
    row = connection.execute(
        "SELECT e.revision,e.boundary,s.cutoff FROM experience_environment e "
        "JOIN experience_state s ON s.user_id=? WHERE e.singleton=1 "
        "AND e.revision<>s.feature_revision",
        (user_id,),
    ).fetchone()
    if row is None:
        return
    if table_exists(connection, "focus_records"):
        # A later first GET must not exclude records created after the actual resume.
        # Equal server timestamps conservatively stay on the excluded side of the boundary.
        connection.execute(
            "INSERT OR IGNORE INTO experience_excluded_records(user_id,record_id) "
            "SELECT r.user_id,r.record_id FROM focus_records r WHERE r.user_id=? "
            "AND r.created_at<=? AND NOT EXISTS (SELECT 1 FROM experience_observations o "
            "WHERE o.user_id=r.user_id AND o.record_id=r.record_id) LIMIT 10000",
            (user_id, row[1]),
        )
    cutoff = datetime.fromisoformat(row[1]).astimezone(UTC)
    if row[2]:
        cutoff = max(cutoff, datetime.fromisoformat(row[2]).astimezone(UTC))
    connection.execute(
        "UPDATE experience_state SET feature_revision=?,cutoff=?,revision=revision+1 "
        "WHERE user_id=?",
        (row[0], cutoff.isoformat(), user_id),
    )


def reset_inner(connection, user_id, *, disable=False, cutoff=None):
    """Called inside the owner's existing transaction; never clears operation hashes."""
    if not table_exists(connection, "experience_state"):
        return
    connection.execute("DELETE FROM experience_observations WHERE user_id=?", (user_id,))
    connection.execute("DELETE FROM experience_items WHERE user_id=?", (user_id,))
    admission_inner(connection, user_id, cutoff=cutoff)
    connection.execute(
        "UPDATE experience_state SET revision=revision+1,"
        "enabled=CASE WHEN ? THEN 0 ELSE enabled END,cutoff=COALESCE(?,cutoff) "
        "WHERE user_id=?",
        (disable, cutoff, user_id),
    )


def admission_inner(connection, user_id, *, cutoff=None):
    """Fresh opt-in/resume admits no unobserved record already present at that point."""
    if not table_exists(connection, "experience_state"):
        return
    connection.execute("DELETE FROM experience_excluded_records WHERE user_id=?", (user_id,))
    if table_exists(connection, "focus_records"):
        connection.execute(
            "INSERT INTO experience_excluded_records(user_id,record_id) "
            "SELECT r.user_id,r.record_id FROM focus_records r WHERE r.user_id=? "
            "AND NOT EXISTS (SELECT 1 FROM experience_observations o "
            "WHERE o.user_id=r.user_id AND o.record_id=r.record_id)",
            (user_id,),
        )
    connection.execute(
        "UPDATE experience_state SET cutoff=COALESCE(?,cutoff) WHERE user_id=?", (cutoff, user_id)
    )


def parent_settings_inner(connection, user_id, enabled, *, cutoff=None):
    if not table_exists(connection, "experience_state"):
        return
    row = connection.execute(
        "SELECT parent_paused FROM experience_state WHERE user_id=?", (user_id,)
    ).fetchone()
    if row is None or (enabled and not row[0]):
        return
    admission_inner(connection, user_id, cutoff=cutoff)
    connection.execute(
        "UPDATE experience_state SET parent_paused=?,revision=revision+1 WHERE user_id=?",
        (not enabled, user_id),
    )


def delete_session_inner(connection, user_id, session_id):
    if table_exists(connection, "experience_observations"):
        connection.execute(
            "DELETE FROM experience_observations WHERE user_id=? AND session_id=?",
            (user_id, session_id),
        )


def clear_digest(connection, user_id):
    if not table_exists(connection, "experience_state"):
        return None
    row = connection.execute(
        "SELECT revision FROM experience_state WHERE user_id=?", (user_id,)
    ).fetchone()
    return row[0] if row else None
