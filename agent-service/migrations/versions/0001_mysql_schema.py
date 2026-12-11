"""Create the existing CampusFlow schema in MySQL."""

# ruff: noqa: E501

import re

from alembic import context, op
from sqlalchemy import text

revision = "0001_mysql_schema"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA_STATEMENTS = [
    "CREATE TABLE users (user_id VARCHAR(191) PRIMARY KEY,\nemail VARCHAR(255) NOT NULL UNIQUE,\npassword_hash VARCHAR(191) NOT NULL,\ndisplay_name LONGTEXT NOT NULL,\nschool VARCHAR(255),\ncampus VARCHAR(255),\nsemester VARCHAR(255),\ntimetable_json LONGTEXT NOT NULL DEFAULT ('[]'),\ncampus_map_json LONGTEXT NOT NULL DEFAULT ('{}'),\nonboarding_complete INT NOT NULL DEFAULT 0,\nrole VARCHAR(255) NOT NULL DEFAULT 'user',\napi_key_encrypted LONGTEXT,\napi_key_hint LONGTEXT,\ncreated_at VARCHAR(64) NOT NULL,\ntimetable_updated_at VARCHAR(64),\ntimetable_source LONGTEXT,\ntimetable_version INT NOT NULL DEFAULT 0) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE action_proposals (proposal_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL,\npayload_json LONGTEXT NOT NULL,\nstatus VARCHAR(255) NOT NULL,\ncreated_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE action_snapshots (proposal_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL,\nsnapshot_hash VARCHAR(191) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE agent_run_events (run_id VARCHAR(191) NOT NULL,\nseq INT NOT NULL,\npayload LONGTEXT NOT NULL,\nPRIMARY KEY(run_id, seq)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE agent_run_tombstones (run_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE agent_run_worker (singleton INT PRIMARY KEY CHECK(singleton=1),\nowner LONGTEXT NOT NULL,\nexpires_at REAL NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE agent_runs (run_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL,\nsession_id VARCHAR(191) NOT NULL,\nfingerprint LONGTEXT NOT NULL,\nsnapshot LONGTEXT NOT NULL,\nstatus VARCHAR(255) NOT NULL,\ncancel_requested INT NOT NULL DEFAULT 0) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE baidu_map_credentials (user_id VARCHAR(191) NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,\nkind VARCHAR(255) NOT NULL CHECK (kind IN ('browser', 'server')),\nencrypted_ak LONGTEXT NOT NULL,\nhint LONGTEXT NOT NULL,\nPRIMARY KEY (user_id, kind)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE campus_corrections (correction_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL,\npackage_id VARCHAR(191) NOT NULL,\ntarget_type LONGTEXT NOT NULL,\ntarget_id VARCHAR(191) NOT NULL,\nfield VARCHAR(255) NOT NULL,\nsuggested_value LONGTEXT NOT NULL,\nreason LONGTEXT NOT NULL DEFAULT (''),\nstatus VARCHAR(255) NOT NULL DEFAULT 'pending',\ncreated_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE campus_data_packages (package_id VARCHAR(191) PRIMARY KEY,\nschool VARCHAR(255) NOT NULL,\ncampus VARCHAR(255) NOT NULL,\nversion VARCHAR(64) NOT NULL,\npublished_at VARCHAR(64) NOT NULL,\ndescription LONGTEXT NOT NULL DEFAULT ('')) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE campus_data_places (place_id VARCHAR(191) PRIMARY KEY,\npackage_id VARCHAR(191) NOT NULL,\nname VARCHAR(255) NOT NULL,\ncategory VARCHAR(255) NOT NULL,\nzone LONGTEXT NOT NULL,\naliases_json LONGTEXT NOT NULL DEFAULT ('[]'),\nopen_time VARCHAR(64) NOT NULL,\nclose_time VARCHAR(64) NOT NULL,\nalways_open INT NOT NULL DEFAULT 0) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE campus_notices (notice_id VARCHAR(191) PRIMARY KEY,\npackage_id VARCHAR(191) NOT NULL,\ntitle VARCHAR(255) NOT NULL,\ncontent LONGTEXT NOT NULL,\ncategory VARCHAR(255) NOT NULL,\npublished_at VARCHAR(64) NOT NULL,\neffective_from LONGTEXT,\neffective_to LONGTEXT,\nsource VARCHAR(255) NOT NULL DEFAULT 'CampusFlow 校园数据包') DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE campus_place_selections (user_id VARCHAR(191) NOT NULL,\npackage_id VARCHAR(191) NOT NULL,\npackage_version VARCHAR(64) NOT NULL,\nplace_id VARCHAR(191) NOT NULL,\nselection_json LONGTEXT NOT NULL,\ntoken_digest LONGTEXT NOT NULL,\nPRIMARY KEY (user_id, package_id, package_version, place_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE campus_selection_receipts (token_digest VARCHAR(255) PRIMARY KEY,\nused_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE campus_walk_edges (package_id VARCHAR(191) NOT NULL,\norigin_id VARCHAR(191) NOT NULL,\ndestination_id VARCHAR(191) NOT NULL,\nwalk_minutes INT NOT NULL,\nPRIMARY KEY (package_id, origin_id, destination_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE conversation_messages (message_id INT PRIMARY KEY AUTO_INCREMENT,\nuser_id VARCHAR(191) NOT NULL,\nsession_id VARCHAR(191) NOT NULL,\nrole VARCHAR(255) NOT NULL CHECK (role IN ('user', 'assistant')),\ncontent LONGTEXT NOT NULL,\ncreated_at VARCHAR(64) NOT NULL,\ntool_summaries_json LONGTEXT) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE conversation_sessions (user_id VARCHAR(191) NOT NULL,\nsession_id VARCHAR(191) NOT NULL,\ntitle VARCHAR(255) NOT NULL,\nmodel_name LONGTEXT NOT NULL DEFAULT ('deepseek-v4-pro'),\nlast_message LONGTEXT NOT NULL DEFAULT (''),\ncreated_at VARCHAR(64) NOT NULL,\nupdated_at VARCHAR(64) NOT NULL,\nstatus VARCHAR(255) NOT NULL DEFAULT 'active',\nPRIMARY KEY (user_id, session_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE conversation_tombstones (user_id VARCHAR(191) NOT NULL,\nsession_id VARCHAR(191) NOT NULL,\nPRIMARY KEY(user_id,session_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE course_permission_replacements(proposal_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL,\nchoices_hash VARCHAR(191) NOT NULL,\nreplacement_id VARCHAR(191) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE focus_intervals (user_id VARCHAR(191) NOT NULL,\nfragment_id VARCHAR(191) NOT NULL,\nrecord_id VARCHAR(191) NOT NULL,\nkind VARCHAR(255) NOT NULL,\npayload_digest LONGTEXT NOT NULL,\npayload_json LONGTEXT,\nPRIMARY KEY(user_id,fragment_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE focus_operations (user_id VARCHAR(191) NOT NULL,\noperation_id VARCHAR(191) NOT NULL,\nrecord_id VARCHAR(191) NOT NULL,\nrequest_digest LONGTEXT NOT NULL,\npayload_json LONGTEXT NOT NULL,\nPRIMARY KEY(user_id,operation_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE focus_records (user_id VARCHAR(191) NOT NULL,\nrecord_id VARCHAR(191) NOT NULL,\ntask_id VARCHAR(191) NOT NULL,\nstate LONGTEXT NOT NULL CHECK(state IN ('running','paused','ended')),\nrevision INT NOT NULL,\ncreated_at VARCHAR(64) NOT NULL,\npayload_json LONGTEXT NOT NULL,\nPRIMARY KEY(user_id,record_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE focus_tombstones (user_id VARCHAR(191) NOT NULL,\nrecord_id VARCHAR(191) NOT NULL,\nrevision INT NOT NULL,\noperation_id VARCHAR(191) NOT NULL,\ndeleted_at VARCHAR(64) NOT NULL,\nPRIMARY KEY(user_id,record_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE hduhelp_connections (user_id VARCHAR(191) PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,\naccess_token_encrypted LONGTEXT NOT NULL,\nrefresh_token_encrypted LONGTEXT,\ntoken_type LONGTEXT NOT NULL DEFAULT ('Bearer'),\nauth_mode LONGTEXT NOT NULL DEFAULT ('oauth'),\ntoken_hint LONGTEXT,\nscopes_json LONGTEXT NOT NULL DEFAULT ('[]'),\nexpires_at VARCHAR(64) NOT NULL,\nexternal_user_id VARCHAR(191),\nexternal_name LONGTEXT,\nidentity_type LONGTEXT,\nconnected_at VARCHAR(64) NOT NULL,\nupdated_at VARCHAR(64) NOT NULL,\nlast_synced_at VARCHAR(64),\nlast_error LONGTEXT,\nsync_errors_json LONGTEXT NOT NULL DEFAULT ('{}'),\nsync_issue_codes_json LONGTEXT NOT NULL DEFAULT ('{}'),\nauth_invalid INT NOT NULL DEFAULT 0) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE hduhelp_oauth_states (state_hash VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,\nverifier_encrypted LONGTEXT NOT NULL,\nexpires_at VARCHAR(64) NOT NULL,\ncreated_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE hduhelp_resource_cache (user_id VARCHAR(191) NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,\nresource VARCHAR(255) NOT NULL,\npayload_json LONGTEXT NOT NULL,\nsynced_at VARCHAR(64) NOT NULL,\nPRIMARY KEY (user_id, resource)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE installed_skills (user_id VARCHAR(191) NOT NULL,\nskill_id VARCHAR(191) NOT NULL,\nversion VARCHAR(64) NOT NULL,\nenabled INT NOT NULL DEFAULT 1,\naccepted_permissions_json LONGTEXT NOT NULL,\ninstalled_at VARCHAR(64) NOT NULL,\nupdated_at VARCHAR(64) NOT NULL,\nPRIMARY KEY (user_id, skill_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE learning_preference_receipts (user_id VARCHAR(191) NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,\noperation_id VARCHAR(191) NOT NULL,\nfingerprint LONGTEXT,\napplied_revision INT NOT NULL,\nPRIMARY KEY(user_id, operation_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE learning_preferences (user_id VARCHAR(191) PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,\nrevision INT NOT NULL,\nvalues_json LONGTEXT NOT NULL,\nupdated_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE onboarding_operations (user_id VARCHAR(191) NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,\noperation_id VARCHAR(191) NOT NULL,\nrequest_hash VARCHAR(191) NOT NULL,\nreceipt_json LONGTEXT NOT NULL,\nPRIMARY KEY (user_id, operation_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE plan_milestones (milestone_id VARCHAR(191) PRIMARY KEY,\nplan_id VARCHAR(191) NOT NULL,\nuser_id VARCHAR(191) NOT NULL,\ntitle VARCHAR(255) NOT NULL,\ndue_at VARCHAR(64),\nsort_order INT NOT NULL DEFAULT 0) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE planning_replans (replan_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL,\npayload_json LONGTEXT NOT NULL,\nsnapshot_hash VARCHAR(191) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE planning_tasks (task_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL,\nplan_id VARCHAR(191),\nmilestone_id VARCHAR(191),\ntitle VARCHAR(255) NOT NULL,\nstart_at VARCHAR(64),\nend_at VARCHAR(64),\nreminder_minutes INT,\nlocation LONGTEXT,\nstatus VARCHAR(255) NOT NULL DEFAULT 'pending',\nsource VARCHAR(255) NOT NULL DEFAULT 'agent',\ncreated_at VARCHAR(64) NOT NULL,\ncompleted_at VARCHAR(64),\nallow_during_course INT NOT NULL DEFAULT 0 CHECK(allow_during_course IN (0,1)),\ntask_version INT NOT NULL DEFAULT 1,\ncompletion_operation_id VARCHAR(191)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE planning_versions(user_id VARCHAR(191) PRIMARY KEY,\nversion INT NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE plans (plan_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL,\ntitle VARCHAR(255) NOT NULL,\nsummary LONGTEXT NOT NULL DEFAULT (''),\ntarget_date VARCHAR(64),\nstatus VARCHAR(255) NOT NULL DEFAULT 'active',\ncreated_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE schedule_subscriptions (user_id VARCHAR(191) PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,\nprovider VARCHAR(255) NOT NULL,\nsource_host LONGTEXT NOT NULL,\nencrypted_url LONGTEXT NOT NULL,\nevent_count INT NOT NULL DEFAULT 0,\nlast_synced_at VARCHAR(64) NOT NULL,\ncreated_at VARCHAR(64) NOT NULL,\nupdated_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE sessions (token_hash VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,\nexpires_at VARCHAR(64) NOT NULL,\ncreated_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE skill_audit (audit_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL,\nskill_id VARCHAR(191) NOT NULL,\naction VARCHAR(255) NOT NULL,\ndetails_json LONGTEXT NOT NULL DEFAULT ('{}'),\ncreated_at VARCHAR(64) NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE task_course_acknowledgements(acknowledgement_id VARCHAR(191) PRIMARY KEY,\nuser_id VARCHAR(191) NOT NULL,\ntask_id VARCHAR(191) NOT NULL,\ntask_version INT NOT NULL,\ntimetable_version INT NOT NULL,\npayload_json LONGTEXT NOT NULL) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE task_status_operations (user_id VARCHAR(191) NOT NULL,\noperation_id VARCHAR(191) NOT NULL,\ntask_id VARCHAR(191) NOT NULL,\nkind VARCHAR(255) NOT NULL,\nstate LONGTEXT NOT NULL,\nrequest_hash VARCHAR(191) NOT NULL,\nsnapshot_hash VARCHAR(191),\npayload_json LONGTEXT NOT NULL,\ncreated_at VARCHAR(64) NOT NULL,\nexpires_at VARCHAR(64),\nPRIMARY KEY(user_id,operation_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE TABLE timetable_operations (user_id VARCHAR(191) NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,\noperation_id VARCHAR(191) NOT NULL,\nrequest_hash VARCHAR(191) NOT NULL,\nreceipt_json LONGTEXT NOT NULL,\nPRIMARY KEY (user_id, operation_id)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
    "CREATE INDEX focus_owner_history ON focus_records(user_id,created_at,record_id)",
    "CREATE INDEX focus_record_intervals ON focus_intervals(user_id,record_id)",
    "CREATE INDEX focus_review_time ON focus_intervals(user_id,kind)",
    "CREATE INDEX idx_agent_runs_user ON agent_runs(user_id, session_id)",
    "CREATE INDEX idx_campus_corrections_user\n                ON campus_corrections(user_id, created_at DESC)",
    "CREATE INDEX idx_campus_data_places_package\n                ON campus_data_places(package_id, category, name)",
    "CREATE INDEX idx_campus_notices_package\n                ON campus_notices(package_id, published_at DESC)",
    "CREATE INDEX idx_conversation_messages_thread\n                ON conversation_messages(user_id, session_id, message_id)",
    "CREATE INDEX idx_conversation_sessions_updated\n                ON conversation_sessions(user_id, updated_at DESC)",
    "CREATE INDEX idx_course_ack_owner ON task_course_acknowledgements(user_id,task_id)",
    "CREATE INDEX idx_hduhelp_oauth_states_expiry\n                ON hduhelp_oauth_states(expires_at)",
    "CREATE INDEX idx_planning_tasks_user\n                ON planning_tasks(user_id, status, start_at)",
    "CREATE INDEX idx_plans_user\n                ON plans(user_id, created_at DESC)",
    "CREATE INDEX idx_skill_audit_user\n                ON skill_audit(user_id, created_at DESC)",
    "CREATE TABLE campusflow_row_order (sequence BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,\ntable_name VARCHAR(64) NOT NULL,\nrow_key CHAR(64) NOT NULL,\nUNIQUE KEY uq_campusflow_row_order (table_name,row_key)) DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin",
]

TRIGGER_STATEMENTS = [
    "CREATE TRIGGER course_version_update BEFORE UPDATE ON users FOR EACH ROW BEGIN IF NOT (NEW.timetable_json <=> OLD.timetable_json) OR NOT (NEW.school <=> OLD.school) OR NOT (NEW.campus <=> OLD.campus) OR NOT (NEW.semester <=> OLD.semester) THEN SET NEW.timetable_version = OLD.timetable_version + 1; END IF; END",
    "CREATE TRIGGER course_planning_tasks_insert AFTER INSERT ON planning_tasks FOR EACH ROW BEGIN INSERT INTO planning_versions(user_id,version) VALUES(NEW.user_id,1) ON DUPLICATE KEY UPDATE version=version+1; END",
    "CREATE TRIGGER course_planning_tasks_delete AFTER DELETE ON planning_tasks FOR EACH ROW BEGIN INSERT INTO planning_versions(user_id,version) VALUES(OLD.user_id,1) ON DUPLICATE KEY UPDATE version=version+1; END",
    "CREATE TRIGGER course_planning_tasks_update BEFORE UPDATE ON planning_tasks FOR EACH ROW BEGIN IF NOT (NEW.title <=> OLD.title) OR NOT (NEW.start_at <=> OLD.start_at) OR NOT (NEW.end_at <=> OLD.end_at) OR NOT (NEW.reminder_minutes <=> OLD.reminder_minutes) OR NOT (NEW.location <=> OLD.location) OR NOT (NEW.allow_during_course <=> OLD.allow_during_course) OR NOT (NEW.plan_id <=> OLD.plan_id) OR NOT (NEW.milestone_id <=> OLD.milestone_id) OR NOT (NEW.status <=> OLD.status) OR NOT (NEW.completed_at <=> OLD.completed_at) OR NOT (NEW.completion_operation_id <=> OLD.completion_operation_id) THEN SET NEW.task_version = OLD.task_version + 1; INSERT INTO planning_versions(user_id,version) VALUES(NEW.user_id,1) ON DUPLICATE KEY UPDATE version=version+1; END IF; END",
    "CREATE TRIGGER course_plans_insert AFTER INSERT ON plans FOR EACH ROW BEGIN INSERT INTO planning_versions(user_id,version) VALUES(NEW.user_id,1) ON DUPLICATE KEY UPDATE version=version+1; END",
    "CREATE TRIGGER course_plans_delete AFTER DELETE ON plans FOR EACH ROW BEGIN INSERT INTO planning_versions(user_id,version) VALUES(OLD.user_id,1) ON DUPLICATE KEY UPDATE version=version+1; END",
    "CREATE TRIGGER course_plans_update AFTER UPDATE ON plans FOR EACH ROW BEGIN IF NOT (NEW.title <=> OLD.title) OR NOT (NEW.summary <=> OLD.summary) OR NOT (NEW.target_date <=> OLD.target_date) OR NOT (NEW.status <=> OLD.status) THEN INSERT INTO planning_versions(user_id,version) VALUES(NEW.user_id,1) ON DUPLICATE KEY UPDATE version=version+1; END IF; END",
    "CREATE TRIGGER course_plan_milestones_insert AFTER INSERT ON plan_milestones FOR EACH ROW BEGIN INSERT INTO planning_versions(user_id,version) VALUES(NEW.user_id,1) ON DUPLICATE KEY UPDATE version=version+1; END",
    "CREATE TRIGGER course_plan_milestones_delete AFTER DELETE ON plan_milestones FOR EACH ROW BEGIN INSERT INTO planning_versions(user_id,version) VALUES(OLD.user_id,1) ON DUPLICATE KEY UPDATE version=version+1; END",
    "CREATE TRIGGER course_plan_milestones_update AFTER UPDATE ON plan_milestones FOR EACH ROW BEGIN IF NOT (NEW.plan_id <=> OLD.plan_id) OR NOT (NEW.title <=> OLD.title) OR NOT (NEW.due_at <=> OLD.due_at) OR NOT (NEW.sort_order <=> OLD.sort_order) THEN INSERT INTO planning_versions(user_id,version) VALUES(NEW.user_id,1) ON DUPLICATE KEY UPDATE version=version+1; END IF; END",
    "CREATE TRIGGER campusflow_row_order_users AFTER INSERT ON users FOR EACH ROW INSERT INTO campusflow_row_order(table_name,row_key) VALUES('users',SHA2(NEW.user_id,256)) ON DUPLICATE KEY UPDATE row_key=VALUES(row_key)",
    "CREATE TRIGGER campusflow_row_order_agent_runs AFTER INSERT ON agent_runs FOR EACH ROW INSERT INTO campusflow_row_order(table_name,row_key) VALUES('agent_runs',SHA2(NEW.run_id,256)) ON DUPLICATE KEY UPDATE row_key=VALUES(row_key)",
    "CREATE TRIGGER campusflow_row_order_focus_intervals AFTER INSERT ON focus_intervals FOR EACH ROW INSERT INTO campusflow_row_order(table_name,row_key) VALUES('focus_intervals',SHA2(CONCAT(NEW.user_id,CHAR(31),NEW.fragment_id),256)) ON DUPLICATE KEY UPDATE row_key=VALUES(row_key)",
    "CREATE TRIGGER campusflow_row_order_skill_audit AFTER INSERT ON skill_audit FOR EACH ROW INSERT INTO campusflow_row_order(table_name,row_key) VALUES('skill_audit',SHA2(NEW.audit_id,256)) ON DUPLICATE KEY UPDATE row_key=VALUES(row_key)",
]

TABLE_NAMES = [
    "action_proposals",
    "action_snapshots",
    "agent_run_events",
    "agent_run_tombstones",
    "agent_run_worker",
    "agent_runs",
    "baidu_map_credentials",
    "campus_corrections",
    "campus_data_packages",
    "campus_data_places",
    "campus_notices",
    "campus_place_selections",
    "campus_selection_receipts",
    "campus_walk_edges",
    "conversation_messages",
    "conversation_sessions",
    "conversation_tombstones",
    "course_permission_replacements",
    "focus_intervals",
    "focus_operations",
    "focus_records",
    "focus_tombstones",
    "hduhelp_connections",
    "hduhelp_oauth_states",
    "hduhelp_resource_cache",
    "installed_skills",
    "learning_preference_receipts",
    "learning_preferences",
    "onboarding_operations",
    "plan_milestones",
    "planning_replans",
    "planning_tasks",
    "planning_versions",
    "plans",
    "schedule_subscriptions",
    "sessions",
    "skill_audit",
    "task_course_acknowledgements",
    "task_status_operations",
    "timetable_operations",
    "users",
]

SUPPORT_TABLE_NAMES = ["campusflow_row_order"]


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "mysql":
        raise RuntimeError("The initial schema migration targets MySQL.")
    if context.is_offline_mode():
        for statement in SCHEMA_STATEMENTS + TRIGGER_STATEMENTS:
            op.execute(statement)
        return
    for statement in SCHEMA_STATEMENTS:
        table = re.match(r"CREATE TABLE (\w+)", statement)
        index = re.match(r"CREATE (?:UNIQUE )?INDEX (\w+)", statement)
        if (
            table
            and bind.execute(
                text(
                    "SELECT 1 FROM information_schema.tables WHERE table_schema = DATABASE() "
                    "AND table_name = :name LIMIT 1"
                ),
                {"name": table.group(1)},
            ).first()
        ):
            continue
        if (
            index
            and bind.execute(
                text(
                    "SELECT 1 FROM information_schema.statistics WHERE table_schema = DATABASE() "
                    "AND index_name = :name LIMIT 1"
                ),
                {"name": index.group(1)},
            ).first()
        ):
            continue
        op.execute(statement)
    for statement in TRIGGER_STATEMENTS:
        name = re.match(r"CREATE TRIGGER (\w+)", statement).group(1)
        if bind.execute(
            text(
                "SELECT 1 FROM information_schema.triggers WHERE trigger_schema = DATABASE() "
                "AND trigger_name = :name LIMIT 1"
            ),
            {"name": name},
        ).first():
            continue
        op.execute(statement)


def downgrade() -> None:
    raise RuntimeError(
        "The initial schema migration is irreversible because it contains user data."
    )
