from campusflow_agent.config import Settings
from campusflow_agent.database import (
    MySQLConnection,
    _adapt_create_table,
    _mysql_column_type,
    _replace_placeholders,
)


def test_database_target_prefers_mysql_url_and_keeps_sqlite_default():
    sqlite_settings = Settings(_env_file=None)
    mysql_settings = Settings(
        _env_file=None,
        database_path="data/legacy.db",
        database_url="mysql+mysqlconnector://user:password@localhost/campusflow",
    )

    assert sqlite_settings.database_target == "data/campusflow.db"
    assert mysql_settings.database_target.startswith("mysql+mysqlconnector://")


def test_non_test_backend_requires_mysql_database_url():
    import pytest

    from campusflow_agent.api import create_app

    with pytest.raises(ValueError, match="必须配置 DATABASE_URL"):
        create_app(
            settings=Settings(
                _env_file=None,
                app_env="development",
                database_path=":memory:",
                database_url=None,
            )
        )


def test_mysql_table_ddl_preserves_primary_keys_and_text_defaults():
    ddl = """
    CREATE TABLE users (
        user_id TEXT PRIMARY KEY,
        timetable_json TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL,
        enabled INTEGER NOT NULL DEFAULT 0
    )
    """

    adapted = _adapt_create_table(ddl)

    assert "user_id VARCHAR(191) PRIMARY KEY" in adapted
    assert "timetable_json LONGTEXT NOT NULL DEFAULT ('[]')" in adapted
    assert "created_at VARCHAR(64) NOT NULL" in adapted
    assert "enabled INT NOT NULL DEFAULT 0" in adapted


def test_mysql_table_ddl_retains_autoincrement_and_composite_primary_keys():
    ddl = """
    CREATE TABLE entries (
        entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        operation_id TEXT NOT NULL,
        PRIMARY KEY (user_id, operation_id)
    )
    """

    adapted = _adapt_create_table(ddl)

    assert "entry_id INT PRIMARY KEY AUTO_INCREMENT" in adapted
    assert "user_id VARCHAR(191) NOT NULL" in adapted
    assert "operation_id VARCHAR(191) NOT NULL" in adapted
    assert "PRIMARY KEY (user_id, operation_id)" in adapted
    assert _mysql_column_type("package_version", "TEXT", "NOT NULL") == "VARCHAR(64)"


def test_mysql_parameter_conversion_leaves_question_marks_inside_literals():
    assert _replace_placeholders("SELECT '?', \"?\", value FROM t WHERE id=?") == (
        "SELECT '?', \"?\", value FROM t WHERE id=%s"
    )


def test_mysql_upsert_and_sqlite_index_hint_are_translated():
    connection = object.__new__(MySQLConnection)

    upsert = connection._adapt_sql(
        "INSERT INTO settings (user_id,value) VALUES (?,?) "
        "ON CONFLICT(user_id) DO UPDATE SET value=excluded.value"
    )
    query = connection._adapt_sql(
        "SELECT * FROM focus_intervals INDEXED BY focus_review_time WHERE user_id=?"
    )

    assert "ON DUPLICATE KEY UPDATE value=VALUES(value)" in upsert
    assert "VALUES (%s,%s)" in upsert
    assert "USE INDEX (focus_review_time)" in query

    recent_runs = connection._adapt_sql(
        "SELECT snapshot FROM agent_runs WHERE user_id=? ORDER BY rowid DESC LIMIT ?"
    )
    assert "campusflow_row_order" in recent_runs
    assert "ORDER BY (SELECT row_order.sequence" in recent_runs


def test_versioned_schema_includes_current_tables_and_course_triggers():
    import runpy
    from pathlib import Path

    migration = Path(__file__).resolve().parents[1] / "migrations/versions/0001_mysql_schema.py"
    schema = runpy.run_path(str(migration))

    assert len(schema["TABLE_NAMES"]) == 41
    assert len(schema["TRIGGER_STATEMENTS"]) == 14
    assert "users" in schema["TABLE_NAMES"]
    assert "planning_tasks" in schema["TABLE_NAMES"]
    assert schema["SUPPORT_TABLE_NAMES"] == ["campusflow_row_order"]


def test_second_schema_revision_adds_the_remaining_sqlite_tables_and_rules():
    import runpy
    from pathlib import Path

    migration = Path(__file__).resolve().parents[1] / (
        "migrations/versions/0002_experience_memory_schema.py"
    )
    schema = runpy.run_path(str(migration))

    assert schema["revision"] == "0002_experience_memory_schema"
    assert schema["down_revision"] == "0001_mysql_schema"
    assert len(schema["TABLE_NAMES"]) == 17
    assert len(schema["INDEX_STATEMENTS"]) == 5
    assert len(schema["TRIGGER_STATEMENTS"]) == 11
    assert "memory_items" in schema["TABLE_NAMES"]
    assert "experience_observations" in schema["TABLE_NAMES"]
    assert any("CREATE UNIQUE INDEX idx_memory_preference_slot" in index
               for index in schema["INDEX_STATEMENTS"])
