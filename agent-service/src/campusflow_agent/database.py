"""Database connection helpers for the existing SQLite and MySQL stores.

The stores still issue their existing SQL and retain their current business
transactions. This module adapts the small DB-API surface they use.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector import IntegrityError as MySQLIntegrityError


class MySQLRow(dict[str, Any]):
    """Mapping row that also preserves sqlite3.Row-style integer indexing."""

    def __init__(self, names: Sequence[str], values: Sequence[Any]) -> None:
        super().__init__(zip(names, values, strict=True))
        self._values = tuple(values)

    def __getitem__(self, key: str | int) -> Any:
        if isinstance(key, int):
            return self._values[key]
        return super().__getitem__(key)


class MySQLCursor:
    def __init__(self, cursor: Any) -> None:
        self._cursor = cursor
        self._names = tuple(item[0] for item in (cursor.description or ()))

    @property
    def rowcount(self) -> int:
        return self._cursor.rowcount

    @property
    def lastrowid(self) -> int | None:
        return self._cursor.lastrowid

    def fetchone(self) -> MySQLRow | None:
        row = self._cursor.fetchone()
        return MySQLRow(self._names, row) if row is not None else None

    def fetchall(self) -> list[MySQLRow]:
        return [MySQLRow(self._names, row) for row in self._cursor.fetchall()]

    def __iter__(self):
        for row in self._cursor:
            yield MySQLRow(self._names, row)


def _replace_placeholders(sql: str) -> str:
    """Convert qmark parameters while leaving quoted question marks intact."""
    result: list[str] = []
    quote: str | None = None
    index = 0
    while index < len(sql):
        char = sql[index]
        if quote:
            result.append(char)
            if char == quote:
                if index + 1 < len(sql) and sql[index + 1] == quote:
                    result.append(sql[index + 1])
                    index += 1
                else:
                    quote = None
        elif char in "'\"`":
            quote = char
            result.append(char)
        elif char == "?":
            result.append("%s")
        else:
            result.append(char)
        index += 1
    return "".join(result)


def _mysql_column_type(name: str, declaration: str, constraints: str) -> str:
    """Choose MySQL string types that retain SQLite text capacity where possible."""
    if "TEXT" not in declaration.upper():
        return declaration
    normalized_name = name.strip('`"[]').lower()
    normalized_constraints = constraints.upper()
    indexed_text = (
        "PRIMARY KEY" in normalized_constraints
        or "UNIQUE" in normalized_constraints
        or "REFERENCES" in normalized_constraints
    )
    compact_fields = normalized_name.endswith(
        ("_id", "_hash", "_at", "_date", "_time", "_version")
    ) or normalized_name in {
        "email",
        "role",
        "kind",
        "status",
        "source",
        "provider",
        "category",
        "field",
        "action",
        "event",
        "version",
        "school",
        "campus",
        "semester",
        "package_id",
        "resource",
        "title",
        "name",
        "origin_id",
        "destination_id",
    }
    if indexed_text or compact_fields:
        short_text = normalized_name.endswith(("_at", "_date", "_time", "_version"))
        if short_text or normalized_name == "version":
            return "VARCHAR(64)"
        if normalized_name.endswith(("_id", "_hash")):
            return "VARCHAR(191)"
        return "VARCHAR(255)"
    return "LONGTEXT"


def _adapt_create_table(sql: str) -> str:
    """Translate the SQLite table DDL while leaving columns and constraints intact."""
    sql = re.sub(r"\bAUTOINCREMENT\b", "AUTO_INCREMENT", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\bINTEGER\b", "INT", sql, flags=re.IGNORECASE)
    body_start = sql.find("(")
    body_end = sql.rfind(")")
    if body_start < 0 or body_end <= body_start:
        return sql

    body = sql[body_start + 1 : body_end]
    items: list[str] = []
    current: list[str] = []
    depth = 0
    quote: str | None = None
    for char in body:
        if quote:
            current.append(char)
            if char == quote:
                quote = None
        elif char in "'\"`":
            quote = char
            current.append(char)
        elif char == "(":
            depth += 1
            current.append(char)
        elif char == ")":
            depth -= 1
            current.append(char)
        elif char == "," and depth == 0:
            items.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    if current:
        items.append("".join(current).strip())

    adapted: list[str] = []
    for item in items:
        match = re.match(
            r"(?P<name>[`\"\[]?[\w]+[`\"\]]?)\s+(?P<type>TEXT)\b(?P<rest>.*)$",
            item,
            re.I | re.S,
        )
        if match:
            name, rest = match.group("name"), match.group("rest")
            mysql_type = _mysql_column_type(name, "TEXT", rest)
            if mysql_type == "LONGTEXT" and re.search(r"\bDEFAULT\b", rest, re.I):
                rest = re.sub(r"\bDEFAULT\s+('(?:''|[^'])*')", r"DEFAULT (\1)", rest, flags=re.I)
            item = f"{name} {mysql_type}{rest}"
        adapted.append(item)
    statement = sql[: body_start + 1] + ",\n".join(adapted) + sql[body_end:]
    statement = statement.rstrip().removesuffix(";")
    return statement + " DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin"


class MySQLConnection:
    """Small connection facade for the SQL operations used by current stores."""

    def __init__(self, url: str) -> None:
        parsed = urlsplit(url)
        if parsed.scheme not in {"mysql", "mysql+mysqlconnector"}:
            raise ValueError("MySQL URL must use mysql:// or mysql+mysqlconnector://")
        if not parsed.hostname or not parsed.path.strip("/"):
            raise ValueError("MySQL URL must include a host and database name")
        self.database_name = unquote(parsed.path.strip("/").split("/", 1)[0])
        self.identity = f"mysql://{parsed.hostname}:{parsed.port or 3306}/{self.database_name}"
        self._raw = mysql.connector.connect(
            host=parsed.hostname,
            port=parsed.port or 3306,
            user=unquote(parsed.username or ""),
            password=unquote(parsed.password or ""),
            database=self.database_name,
            charset="utf8mb4",
            collation="utf8mb4_0900_bin",
            connection_timeout=10,
            autocommit=False,
        )
        self._write_lock_name = (
            "campusflow:" + hashlib.sha256(self.database_name.encode("utf-8")).hexdigest()[:32]
        )
        self._has_write_lock = False

    @property
    def row_factory(self) -> Any:
        return None

    @row_factory.setter
    def row_factory(self, _value: Any) -> None:
        pass

    @property
    def in_transaction(self) -> bool:
        return self._raw.in_transaction

    def _metadata_query(self, sql: str) -> str | None:
        table_list = re.fullmatch(
            r"\s*SELECT\s+name\s+FROM\s+sqlite_master\s+WHERE\s+type\s*=\s*'table'\s*;?\s*",
            sql,
            re.I,
        )
        if table_list:
            return (
                "SELECT table_name AS name FROM information_schema.tables "
                "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE'"
            )
        table_info = re.fullmatch(r"\s*PRAGMA\s+table_info\(([^)]+)\)\s*;?\s*", sql, re.I)
        if table_info:
            return (
                "SELECT ordinal_position - 1 AS cid, column_name AS name, column_type AS type, "
                "(is_nullable = 'NO') AS notnull, column_default AS dflt_value, "
                "(column_key = 'PRI') AS pk FROM information_schema.columns "
                "WHERE table_schema = DATABASE() AND table_name = %s "
                "ORDER BY ordinal_position"
            )
        if re.fullmatch(r"\s*PRAGMA\s+database_list\s*;?\s*", sql, re.I):
            return "SELECT 0 AS seq, DATABASE() AS name, DATABASE() AS file"
        if "sqlite_master" in sql.lower():
            return re.sub(
                r"SELECT\s+1\s+FROM\s+sqlite_master\s+WHERE\s+type\s*=\s*'table'\s+AND\s+name\s*=\s*'([^']+)'",
                "SELECT 1 FROM information_schema.tables WHERE table_schema = DATABASE() "
                "AND table_name = '\\1'",
                sql,
                flags=re.I,
            )
        return None

    def _adapt_sql(self, sql: str) -> str:
        sql = sql.strip()
        if re.match(r"CREATE\s+TRIGGER\b|DROP\s+TRIGGER\b", sql, re.I):
            # The equivalent MySQL triggers are installed by the versioned schema migration.
            return "SELECT 1 WHERE 1 = 0"
        if re.match(r"CREATE\s+UNIQUE\s+INDEX\s+IF\s+NOT\s+EXISTS\s+focus_one_active\b", sql, re.I):
            # The conditional uniqueness is preserved by serialized focus transactions.
            return "SELECT 1 WHERE 1 = 0"
        if re.match(r"CREATE\s+INDEX\s+IF\s+NOT\s+EXISTS\s+focus_review_time\b", sql, re.I):
            sql = "CREATE INDEX IF NOT EXISTS focus_review_time ON focus_intervals(user_id,kind)"
        if re.match(r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+IF\s+NOT\s+EXISTS\b", sql, re.I):
            sql = re.sub(r"\s+IF\s+NOT\s+EXISTS", "", sql, count=1, flags=re.I)
        if re.match(r"CREATE\s+TABLE\b", sql, re.I):
            sql = _adapt_create_table(sql)
        sql = re.sub(r"\bINSERT\s+OR\s+REPLACE\s+INTO\b", "REPLACE INTO", sql, flags=re.I)
        sql = re.sub(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT IGNORE INTO", sql, flags=re.I)
        sql = re.sub(r"\bexcluded\.([A-Za-z_][\w]*)", r"VALUES(\1)", sql, flags=re.I)
        sql = re.sub(
            r"\s+ON\s+CONFLICT\s*\([^)]*\)\s+DO\s+UPDATE\s+SET\s+",
            " ON DUPLICATE KEY UPDATE ",
            sql,
            flags=re.I,
        )
        sql = re.sub(r"\s+ON\s+CONFLICT\s+DO\s+NOTHING\b", "", sql, flags=re.I)
        sql = re.sub(r"\s+INDEXED\s+BY\s+([\w`]+)", r" USE INDEX (\1)", sql, flags=re.I)
        if "rowid" in sql.lower():
            row_order = None
            if re.search(r"\bFROM\s+agent_runs\b", sql, re.I):
                row_order = (
                    "(SELECT row_order.sequence FROM campusflow_row_order AS row_order "
                    "WHERE row_order.table_name='agent_runs' "
                    "AND row_order.row_key=SHA2(run_id,256))"
                )
            elif re.search(r"\bFROM\s+focus_intervals\b", sql, re.I):
                has_alias = re.search(r"\bFROM\s+focus_intervals\s+AS\s+f\b", sql, re.I)
                alias = "f" if has_alias else "focus_intervals"
                row_order = (
                    "(SELECT row_order.sequence FROM campusflow_row_order AS row_order "
                    "WHERE row_order.table_name='focus_intervals' AND row_order.row_key="
                    f"SHA2(CONCAT({alias}.user_id,CHAR(31),{alias}.fragment_id),256))"
                )
            elif re.search(r"\bFROM\s+skill_audit\b", sql, re.I):
                row_order = (
                    "(SELECT row_order.sequence FROM campusflow_row_order AS row_order "
                    "WHERE row_order.table_name='skill_audit' "
                    "AND row_order.row_key=SHA2(audit_id,256))"
                )
            elif re.search(r"\bFROM\s+users\b", sql, re.I):
                row_order = (
                    "(SELECT row_order.sequence FROM campusflow_row_order AS row_order "
                    "WHERE row_order.table_name='users' "
                    "AND row_order.row_key=SHA2(user_id,256))"
                )
            if row_order:
                sql = re.sub(r"\browid\b", row_order, sql, flags=re.I)
        return _replace_placeholders(sql)

    def execute(self, sql: str, params: Sequence[Any] | Mapping[str, Any] = ()) -> MySQLCursor:
        table_info = re.fullmatch(r"\s*PRAGMA\s+table_info\(([^)]+)\)\s*;?\s*", sql, re.I)
        if table_info:
            params = (table_info.group(1).strip('`"[]'),)
        metadata_sql = self._metadata_query(sql)
        if metadata_sql is not None:
            sql = metadata_sql
        index_match = re.match(
            r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+IF\s+NOT\s+EXISTS\s+[`\"]?(\w+)[`\"]?\s+ON\s+[`\"]?(\w+)",
            sql,
            re.I,
        )
        sql = self._adapt_sql(sql)
        try:
            if index_match:
                check = self._raw.cursor(buffered=True)
                check.execute(
                    "SELECT 1 FROM information_schema.statistics WHERE table_schema = DATABASE() "
                    "AND index_name = %s AND table_name = %s LIMIT 1",
                    (index_match.group(1), index_match.group(2)),
                )
                exists = check.fetchone() is not None
                check.close()
                if exists:
                    return MySQLCursor(self._raw.cursor(buffered=True))
            if sql in {"BEGIN", "BEGIN IMMEDIATE"}:
                if sql == "BEGIN IMMEDIATE":
                    lock_cursor = self._raw.cursor(buffered=True)
                    lock_cursor.execute("SELECT GET_LOCK(%s, 30)", (self._write_lock_name,))
                    acquired = lock_cursor.fetchone()[0]
                    lock_cursor.close()
                    if acquired != 1:
                        raise sqlite3.OperationalError(
                            "Timed out acquiring the database write lock"
                        )
                    self._has_write_lock = True
                    self._raw.commit()
                self._raw.start_transaction()
                return MySQLCursor(self._raw.cursor(buffered=True))
            cursor = self._raw.cursor(buffered=True)
            cursor.execute(sql, params)
            return MySQLCursor(cursor)
        except MySQLError as exc:
            self._release_write_lock()
            if isinstance(exc, MySQLIntegrityError):
                raise sqlite3.IntegrityError(str(exc)) from exc
            raise sqlite3.OperationalError(str(exc)) from exc

    def executemany(self, sql: str, params: Iterable[Sequence[Any]]) -> MySQLCursor:
        cursor = self._raw.cursor(buffered=True)
        try:
            cursor.executemany(self._adapt_sql(sql), params)
            return MySQLCursor(cursor)
        except MySQLError as exc:
            cursor.close()
            if isinstance(exc, MySQLIntegrityError):
                raise sqlite3.IntegrityError(str(exc)) from exc
            raise sqlite3.OperationalError(str(exc)) from exc

    def executescript(self, script: str) -> None:
        for statement in (part.strip() for part in script.split(";")):
            if statement:
                self.execute(statement)

    def _release_write_lock(self) -> None:
        if self._has_write_lock:
            cursor = self._raw.cursor(buffered=True)
            cursor.execute("SELECT RELEASE_LOCK(%s)", (self._write_lock_name,))
            cursor.close()
            self._raw.commit()
            self._has_write_lock = False

    def ensure_course_triggers(self) -> None:
        """Install MySQL equivalents of the existing SQLite version triggers."""
        triggers = {
            "course_version_update": """
                CREATE TRIGGER course_version_update BEFORE UPDATE ON users
                FOR EACH ROW
                BEGIN
                    IF NOT (NEW.timetable_json <=> OLD.timetable_json)
                       OR NOT (NEW.school <=> OLD.school)
                       OR NOT (NEW.campus <=> OLD.campus)
                       OR NOT (NEW.semester <=> OLD.semester) THEN
                        SET NEW.timetable_version = OLD.timetable_version + 1;
                    END IF;
                END
            """,
        }
        tracked_fields = {
            "planning_tasks": (
                "title",
                "start_at",
                "end_at",
                "reminder_minutes",
                "location",
                "plan_id",
                "milestone_id",
                "status",
                "completed_at",
                "completion_operation_id",
                "allow_during_course",
            ),
            "plans": ("title", "summary", "target_date", "status"),
            "plan_milestones": ("plan_id", "title", "due_at", "sort_order"),
        }
        for table, fields in tracked_fields.items():
            condition = " OR ".join(f"NOT (NEW.{field} <=> OLD.{field})" for field in fields)
            if table == "planning_tasks":
                triggers[f"course_{table}_update"] = f"""
                    CREATE TRIGGER course_{table}_update BEFORE UPDATE ON {table}
                    FOR EACH ROW
                    BEGIN
                        IF {condition} THEN
                            SET NEW.task_version = OLD.task_version + 1;
                            INSERT INTO planning_versions(user_id,version)
                            VALUES(NEW.user_id,1)
                            ON DUPLICATE KEY UPDATE version=version+1;
                        END IF;
                    END
                """
            else:
                triggers[f"course_{table}_update"] = f"""
                    CREATE TRIGGER course_{table}_update AFTER UPDATE ON {table}
                    FOR EACH ROW
                    BEGIN
                        IF {condition} THEN
                            INSERT INTO planning_versions(user_id,version)
                            VALUES(NEW.user_id,1)
                            ON DUPLICATE KEY UPDATE version=version+1;
                        END IF;
                    END
                """
            for event, owner in (("insert", "NEW"), ("delete", "OLD")):
                triggers[f"course_{table}_{event}"] = f"""
                    CREATE TRIGGER course_{table}_{event} AFTER {event.upper()} ON {table}
                    FOR EACH ROW
                    BEGIN
                        INSERT INTO planning_versions(user_id,version)
                        VALUES({owner}.user_id,1)
                        ON DUPLICATE KEY UPDATE version=version+1;
                    END
                """

        ordered_tables = {
            "users": "SHA2(NEW.user_id,256)",
            "agent_runs": "SHA2(NEW.run_id,256)",
            "focus_intervals": "SHA2(CONCAT(NEW.user_id,CHAR(31),NEW.fragment_id),256)",
            "skill_audit": "SHA2(NEW.audit_id,256)",
        }
        for table, row_key in ordered_tables.items():
            triggers[f"campusflow_row_order_{table}"] = f"""
                CREATE TRIGGER campusflow_row_order_{table} AFTER INSERT ON {table}
                FOR EACH ROW
                INSERT INTO campusflow_row_order(table_name,row_key)
                VALUES('{table}',{row_key})
                ON DUPLICATE KEY UPDATE row_key=VALUES(row_key)
            """

        cursor = self._raw.cursor(buffered=True)
        try:
            for name, ddl in triggers.items():
                cursor.execute(
                    "SELECT 1 FROM information_schema.triggers WHERE trigger_schema = DATABASE() "
                    "AND trigger_name = %s LIMIT 1",
                    (name,),
                )
                if cursor.fetchone() is None:
                    cursor.execute(ddl)
        except MySQLError as exc:
            raise sqlite3.OperationalError(str(exc)) from exc
        finally:
            cursor.close()
        self._raw.commit()

    def drop_triggers(self, names: Iterable[str]) -> None:
        cursor = self._raw.cursor(buffered=True)
        try:
            for name in names:
                if not re.fullmatch(r"[A-Za-z0-9_]+", name):
                    raise ValueError("Trigger name contains unsupported characters")
                cursor.execute(f"DROP TRIGGER IF EXISTS `{name}`")
        except MySQLError as exc:
            raise sqlite3.OperationalError(str(exc)) from exc
        finally:
            cursor.close()
        self._raw.commit()

    def commit(self) -> None:
        try:
            self._raw.commit()
            self._release_write_lock()
        except MySQLError as exc:
            self._release_write_lock()
            raise sqlite3.OperationalError(str(exc)) from exc

    def rollback(self) -> None:
        try:
            self._raw.rollback()
            self._release_write_lock()
        except MySQLError as exc:
            self._release_write_lock()
            raise sqlite3.OperationalError(str(exc)) from exc

    def close(self) -> None:
        self.rollback()
        self._raw.close()

    def __enter__(self) -> MySQLConnection:
        return self

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        if exc_type is None:
            self.commit()
        else:
            self.rollback()


def connect_database(database_path: str):
    """Open a legacy SQLite path or a MySQL URL."""
    if database_path.startswith(("mysql://", "mysql+mysqlconnector://")):
        return MySQLConnection(database_path)
    if database_path != ":memory:":
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def run_database_migrations(database_url: str) -> None:
    """Apply the versioned MySQL schema before opening application repositories."""
    from alembic import command
    from alembic.config import Config

    config_path = Path(__file__).resolve().parents[2] / "alembic.ini"
    config = Config(str(config_path))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.upgrade(config, "head")
