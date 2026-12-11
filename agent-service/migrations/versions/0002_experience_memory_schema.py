"""Add the experience and memory tables present in the current SQLite schema."""

# ruff: noqa: E501

import re

from alembic import context, op
from sqlalchemy import text

revision = "0002_experience_memory_schema"
down_revision = "0001_mysql_schema"
branch_labels = None
depends_on = None

TABLE_STATEMENTS = [
    "CREATE TABLE experience_environment (singleton INT PRIMARY KEY CHECK(singleton=1), enabled INT NOT NULL, revision INT NOT NULL, boundary VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE experience_excluded_records (user_id VARCHAR(191) NOT NULL, record_id VARCHAR(191) NOT NULL, PRIMARY KEY(user_id,record_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE experience_items (user_id VARCHAR(191) NOT NULL, experience_id VARCHAR(191) NOT NULL, scope_id VARCHAR(191) NOT NULL, target_minutes INT NOT NULL, evidence_digest VARCHAR(191) NOT NULL DEFAULT '', confirmed_digest VARCHAR(191), was_confirmed INT NOT NULL DEFAULT 0, updated_at VARCHAR(64) NOT NULL, PRIMARY KEY(user_id,experience_id), UNIQUE KEY uq_experience_scope_target(user_id,scope_id,target_minutes)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE experience_observations (user_id VARCHAR(191) NOT NULL, observation_id VARCHAR(191) NOT NULL, experience_id VARCHAR(191) NOT NULL, record_id VARCHAR(191) NOT NULL, task_id VARCHAR(191) NOT NULL, record_revision INT NOT NULL, task_version INT NOT NULL, source_digest VARCHAR(191) NOT NULL, feedback VARCHAR(255) NOT NULL, session_id VARCHAR(191), observed_at VARCHAR(64) NOT NULL, vote_seq INT NOT NULL, PRIMARY KEY(user_id,observation_id), UNIQUE KEY uq_experience_observation_record(user_id,record_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE experience_operations (user_id VARCHAR(191) NOT NULL, operation_id VARCHAR(191) NOT NULL, fingerprint VARCHAR(191) NOT NULL, PRIMARY KEY(user_id,operation_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE experience_state (user_id VARCHAR(191) PRIMARY KEY, enabled INT NOT NULL DEFAULT 0, revision INT NOT NULL DEFAULT 0, cutoff VARCHAR(64), parent_paused INT NOT NULL DEFAULT 0, feature_revision INT NOT NULL DEFAULT 0) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_agent_operations (user_id VARCHAR(191) NOT NULL, operation_id VARCHAR(191) NOT NULL, fingerprint VARCHAR(191) NOT NULL, receipt LONGTEXT NOT NULL, PRIMARY KEY(user_id,operation_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_deleted_sessions (user_id VARCHAR(191) NOT NULL, session_id VARCHAR(191) NOT NULL, PRIMARY KEY(user_id,session_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_items (memory_id VARCHAR(191) PRIMARY KEY, user_id VARCHAR(191) NOT NULL, `key` VARCHAR(191) NOT NULL, value LONGTEXT NOT NULL, status VARCHAR(191) NOT NULL, source_excerpt LONGTEXT NOT NULL, source_session_id VARCHAR(191), origin VARCHAR(191) NOT NULL, updated_at VARCHAR(64) NOT NULL, schema_version INT NOT NULL DEFAULT 2, created_at VARCHAR(64), last_evidenced_at VARCHAR(64), last_confirmed_at VARCHAR(64), review_at VARCHAR(64), expires_at VARCHAR(64), policy_version INT NOT NULL DEFAULT 1, timestamp_source VARCHAR(191) NOT NULL DEFAULT 'legacy_updated_at', evidence_chain_json LONGTEXT) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_jobs (seq INT PRIMARY KEY AUTO_INCREMENT, id VARCHAR(191) NOT NULL UNIQUE, user_id VARCHAR(191) NOT NULL, source_id VARCHAR(191) NOT NULL, session_id VARCHAR(191) NOT NULL, generation INT NOT NULL, model VARCHAR(191) NOT NULL, message LONGTEXT NOT NULL, status VARCHAR(191) NOT NULL DEFAULT 'queued', attempts INT NOT NULL DEFAULT 0, lease_until DOUBLE NOT NULL DEFAULT 0, lease_token VARCHAR(191) NOT NULL DEFAULT '', turn_seq INT DEFAULT 0, evidenced_at VARCHAR(64), outcome VARCHAR(191), context_json LONGTEXT, UNIQUE KEY uq_memory_job_source(user_id,source_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_key_versions (user_id VARCHAR(191) NOT NULL, target VARCHAR(191) NOT NULL, seq INT NOT NULL, PRIMARY KEY(user_id,target)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_operations (user_id VARCHAR(191) NOT NULL, operation_id VARCHAR(191) NOT NULL, fingerprint VARCHAR(191) NOT NULL, PRIMARY KEY(user_id,operation_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_proposals (proposal_id VARCHAR(191) PRIMARY KEY, user_id VARCHAR(191) NOT NULL, action VARCHAR(191) NOT NULL, memory_id VARCHAR(191), `key` VARCHAR(191), before_value LONGTEXT, after_value LONGTEXT, reason LONGTEXT NOT NULL, source_session_id VARCHAR(191), target_digest VARCHAR(191) NOT NULL, pending_memory_id VARCHAR(191), created_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_run_context (user_id VARCHAR(191) NOT NULL, run_id VARCHAR(191) NOT NULL, generation INT NOT NULL, created_at DOUBLE NOT NULL, context_json LONGTEXT, session_id VARCHAR(191), PRIMARY KEY(user_id,run_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_schema_versions (component VARCHAR(191) PRIMARY KEY, version INT NOT NULL, applied_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_state (user_id VARCHAR(191) PRIMARY KEY, enabled INT NOT NULL DEFAULT 0, revision INT NOT NULL DEFAULT 0, generation INT NOT NULL DEFAULT 0, context_after VARCHAR(64)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE memory_turns (seq INT PRIMARY KEY AUTO_INCREMENT, user_id VARCHAR(191) NOT NULL, turn_id VARCHAR(191) NOT NULL, generation INT NOT NULL, handled LONGTEXT NOT NULL DEFAULT ('[]'), evidenced_at VARCHAR(64), UNIQUE KEY uq_memory_turn(user_id,turn_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
]

INDEX_STATEMENTS = [
    "CREATE INDEX experience_evidence_group ON experience_observations(user_id,experience_id,task_id)",
    "CREATE INDEX idx_memory_owner ON memory_items(user_id)",
    "CREATE INDEX idx_memory_job_claim ON memory_jobs(status,seq)",
    "CREATE INDEX idx_memory_proposal_owner ON memory_proposals(user_id)",
    "CREATE UNIQUE INDEX idx_memory_preference_slot ON memory_items ((CASE WHEN `key` <> 'long_term_goal' THEN user_id ELSE NULL END), (CASE WHEN `key` <> 'long_term_goal' THEN `key` ELSE NULL END), (CASE WHEN `key` <> 'long_term_goal' THEN status ELSE NULL END))",
]

TRIGGER_STATEMENTS = [
    "CREATE TRIGGER experience_conversation_sessions_delete AFTER DELETE ON conversation_sessions FOR EACH ROW BEGIN DELETE FROM experience_observations WHERE user_id=OLD.user_id AND session_id=OLD.session_id; END",
    "CREATE TRIGGER experience_conversation_sessions_update AFTER UPDATE ON conversation_sessions FOR EACH ROW BEGIN IF NEW.status='deleted' AND OLD.status<>'deleted' THEN DELETE FROM experience_observations WHERE user_id=OLD.user_id AND session_id=OLD.session_id; END IF; END",
    "CREATE TRIGGER experience_focus_records_delete AFTER DELETE ON focus_records FOR EACH ROW BEGIN DELETE FROM experience_observations WHERE user_id=OLD.user_id AND record_id=OLD.record_id; END",
    "CREATE TRIGGER experience_focus_records_update AFTER UPDATE ON focus_records FOR EACH ROW BEGIN DELETE FROM experience_observations WHERE user_id=OLD.user_id AND record_id=OLD.record_id; END",
    "CREATE TRIGGER experience_observation_removed AFTER DELETE ON experience_observations FOR EACH ROW BEGIN UPDATE experience_items SET confirmed_digest=NULL WHERE user_id=OLD.user_id AND experience_id=OLD.experience_id; DELETE FROM experience_items WHERE user_id=OLD.user_id AND experience_id=OLD.experience_id AND NOT EXISTS (SELECT 1 FROM experience_observations WHERE user_id=OLD.user_id AND experience_id=OLD.experience_id); UPDATE experience_state SET revision=revision+1 WHERE user_id=OLD.user_id; END",
    "CREATE TRIGGER experience_plan_milestones_delete AFTER DELETE ON plan_milestones FOR EACH ROW BEGIN DELETE FROM experience_observations WHERE user_id=OLD.user_id AND task_id IN (SELECT task_id FROM planning_tasks WHERE user_id=OLD.user_id AND milestone_id=OLD.milestone_id); END",
    "CREATE TRIGGER experience_plan_milestones_update AFTER UPDATE ON plan_milestones FOR EACH ROW BEGIN DELETE FROM experience_observations WHERE user_id=OLD.user_id AND task_id IN (SELECT task_id FROM planning_tasks WHERE user_id=OLD.user_id AND milestone_id=OLD.milestone_id); END",
    "CREATE TRIGGER experience_planning_tasks_delete AFTER DELETE ON planning_tasks FOR EACH ROW BEGIN DELETE FROM experience_observations WHERE user_id=OLD.user_id AND task_id=OLD.task_id; END",
    "CREATE TRIGGER experience_planning_tasks_update AFTER UPDATE ON planning_tasks FOR EACH ROW BEGIN DELETE FROM experience_observations WHERE user_id=OLD.user_id AND task_id=OLD.task_id; END",
    "CREATE TRIGGER experience_plans_delete AFTER DELETE ON plans FOR EACH ROW BEGIN DELETE FROM experience_observations WHERE user_id=OLD.user_id AND task_id IN (SELECT task_id FROM planning_tasks WHERE user_id=OLD.user_id AND plan_id=OLD.plan_id); END",
    "CREATE TRIGGER experience_plans_update AFTER UPDATE ON plans FOR EACH ROW BEGIN DELETE FROM experience_observations WHERE user_id=OLD.user_id AND task_id IN (SELECT task_id FROM planning_tasks WHERE user_id=OLD.user_id AND plan_id=OLD.plan_id); END",
]

TABLE_NAMES = [
    "experience_environment",
    "experience_excluded_records",
    "experience_items",
    "experience_observations",
    "experience_operations",
    "experience_state",
    "memory_agent_operations",
    "memory_deleted_sessions",
    "memory_items",
    "memory_jobs",
    "memory_key_versions",
    "memory_operations",
    "memory_proposals",
    "memory_run_context",
    "memory_schema_versions",
    "memory_state",
    "memory_turns",
]


def _execute_if_missing(statement: str, *, object_type: str, object_name: str) -> None:
    bind = op.get_bind()
    if object_type == "table":
        query = text(
            "SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() "
            "AND table_name=:name LIMIT 1"
        )
    elif object_type == "index":
        query = text(
            "SELECT 1 FROM information_schema.statistics WHERE table_schema=DATABASE() "
            "AND index_name=:name LIMIT 1"
        )
    else:
        query = text(
            "SELECT 1 FROM information_schema.triggers WHERE trigger_schema=DATABASE() "
            "AND trigger_name=:name LIMIT 1"
        )
    if bind.execute(query, {"name": object_name}).first() is None:
        op.execute(statement)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "mysql":
        raise RuntimeError("This schema migration targets MySQL.")

    if context.is_offline_mode():
        for statement in TABLE_STATEMENTS + INDEX_STATEMENTS + TRIGGER_STATEMENTS:
            op.execute(statement)
        return

    for statement in TABLE_STATEMENTS:
        name = re.match(r"CREATE TABLE (\w+)", statement).group(1)
        _execute_if_missing(statement, object_type="table", object_name=name)

    for statement in INDEX_STATEMENTS:
        name = re.match(r"CREATE (?:UNIQUE )?INDEX (\w+)", statement).group(1)
        _execute_if_missing(statement, object_type="index", object_name=name)

    for statement in TRIGGER_STATEMENTS:
        name = re.match(r"CREATE TRIGGER (\w+)", statement).group(1)
        _execute_if_missing(statement, object_type="trigger", object_name=name)


def downgrade() -> None:
    raise RuntimeError(
        "This additive schema migration is irreversible to protect application data."
    )
