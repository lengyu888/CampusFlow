"""Copy a read-only SQLite database into an empty, versioned MySQL schema."""

from __future__ import annotations

import argparse
import hashlib
import json
import runpy
import sqlite3
from pathlib import Path
from typing import Any

from campusflow_agent.config import Settings
from campusflow_agent.database import connect_database, run_database_migrations


def _sqlite_connection(path: Path) -> sqlite3.Connection:
    uri = path.resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    connection.execute("BEGIN")
    return connection


def _sqlite_tables(connection: sqlite3.Connection) -> list[str]:
    return [
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
            "ORDER BY name"
        )
    ]


def _columns(connection: sqlite3.Connection, table: str) -> list[str]:
    escaped = table.replace('"', '""')
    return [row[1] for row in connection.execute(f'PRAGMA table_info("{escaped}")')]


def _mysql_primary_key(connection: Any, table: str) -> list[str]:
    return [
        row[0]
        for row in connection.execute(
            "SELECT column_name FROM information_schema.key_column_usage "
            "WHERE table_schema=DATABASE() AND table_name=? AND constraint_name='PRIMARY' "
            "ORDER BY ordinal_position",
            (table,),
        ).fetchall()
    ]


def _primary_key(connection: sqlite3.Connection, table: str) -> list[str]:
    escaped = table.replace('"', '""')
    rows = connection.execute(f'PRAGMA table_info("{escaped}")').fetchall()
    return [row[1] for row in sorted(rows, key=lambda row: row[5]) if row[5]]


def _row_key_hash(values: tuple[Any, ...]) -> str:
    encoded = "\x1f".join(str(value) for value in values).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _digest_rows(rows: Any) -> tuple[int, str]:
    digest = hashlib.sha256()
    count = 0
    for row in rows:
        values = row.values() if isinstance(row, dict) else row
        encoded = json.dumps(
            [value.hex() if isinstance(value, bytes) else value for value in values],
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
        count += 1
    return count, digest.hexdigest()


def _read_source_digest(
    connection: sqlite3.Connection,
    table: str,
    columns: list[str],
    primary_key: list[str],
) -> tuple[int, str]:
    quoted_table = '"' + table.replace('"', '""') + '"'
    selected = ", ".join('"' + column.replace('"', '""') + '"' for column in columns)
    order = ", ".join('"' + column.replace('"', '""') + '"' for column in primary_key)
    query = (
        f"SELECT {selected} FROM {quoted_table} ORDER BY {order}"
        if order
        else (f"SELECT {selected} FROM {quoted_table}")
    )
    return _digest_rows(connection.execute(query))


def _read_mysql_digest(connection: Any, table: str, columns: list[str]) -> tuple[int, str]:
    quoted_table = "`" + table.replace("`", "``") + "`"
    selected = ", ".join("`" + column.replace("`", "``") + "`" for column in columns)
    primary = _mysql_primary_key(connection, table)
    order = ", ".join("`" + name.replace("`", "``") + "`" for name in primary)
    query = (
        f"SELECT {selected} FROM {quoted_table} ORDER BY {order}"
        if order
        else (f"SELECT {selected} FROM {quoted_table}")
    )
    return _digest_rows(connection.execute(query))


def _validate_empty_target(connection: Any, table_names: list[str]) -> None:
    for table in table_names:
        row = connection.execute(f"SELECT COUNT(*) FROM `{table}`").fetchone()
        if row and row[0]:
            raise RuntimeError(f"目标表 {table} 已有数据，本工具只允许导入到空表。")


def _validate_text_lengths(
    source: sqlite3.Connection,
    target: Any,
    table: str,
    source_columns: list[str],
) -> None:
    columns = target.execute(
        "SELECT column_name, data_type, character_maximum_length "
        "FROM information_schema.columns "
        "WHERE table_schema=DATABASE() AND table_name=?",
        (table,),
    ).fetchall()
    source_names = set(source_columns)
    for row in columns:
        name, data_type, max_length = row
        if name not in source_names or data_type.lower() != "varchar" or max_length is None:
            continue
        quoted_table = '"' + table.replace('"', '""') + '"'
        quoted_column = '"' + name.replace('"', '""') + '"'
        length = source.execute(
            f"SELECT MAX(length({quoted_column})) FROM {quoted_table} "
            f"WHERE {quoted_column} IS NOT NULL"
        ).fetchone()[0]
        if length is not None and length > max_length:
            raise RuntimeError(f"{table}.{name} 中存在超过 MySQL 字段长度的数据，尚未导入。")


def _sqlite_sequences(source: sqlite3.Connection) -> list[tuple[str, int]]:
    exists = source.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
    ).fetchone()
    if exists is None:
        return []
    return [(row[0], int(row[1])) for row in source.execute("SELECT name,seq FROM sqlite_sequence")]


def migrate(source_path: Path, database_url: str) -> dict[str, tuple[int, str]]:
    if not source_path.is_file():
        raise FileNotFoundError(f"SQLite 文件不存在：{source_path}")

    revision_file = (
        Path(__file__).resolve().parents[1] / "migrations" / "versions" / "0001_mysql_schema.py"
    )
    revision = runpy.run_path(str(revision_file))
    target_tables = list(revision["TABLE_NAMES"])
    support_tables = list(revision["SUPPORT_TABLE_NAMES"])
    if "users" in target_tables:
        target_tables.remove("users")
        target_tables.insert(0, "users")

    run_database_migrations(database_url)
    source = _sqlite_connection(source_path)
    target = connect_database(database_url)
    try:
        source_tables = _sqlite_tables(source)
        violations = source.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(f"SQLite 源库存在 {len(violations)} 条外键不一致记录，尚未导入。")
        unknown = sorted(set(source_tables) - set(target_tables))
        if unknown:
            raise RuntimeError(
                "SQLite 中存在当前迁移版本未定义的表，尚未导入数据：" + ", ".join(unknown)
            )
        _validate_empty_target(target, target_tables + support_tables)

        source_layout: dict[str, tuple[list[str], list[str]]] = {}
        for table in source_tables:
            columns = _columns(source, table)
            primary_key = _primary_key(source, table)
            target_column_rows = target.execute(
                "SELECT column_name, is_nullable, column_default, extra "
                "FROM information_schema.columns "
                "WHERE table_schema=DATABASE() AND table_name=?",
                (table,),
            ).fetchall()
            target_columns = {row[0] for row in target_column_rows}
            missing = sorted(set(columns) - target_columns)
            if missing:
                raise RuntimeError(
                    f"目标表 {table} 缺少 SQLite 字段，尚未导入数据：" + ", ".join(missing)
                )
            required_extras = [
                row[0]
                for row in target_column_rows
                if row[0] not in columns
                and row[1] == "NO"
                and row[2] is None
                and "auto_increment" not in str(row[3]).lower()
                and "generated" not in str(row[3]).lower()
            ]
            if required_extras:
                raise RuntimeError(
                    f"目标表 {table} 含无默认值的新必填字段，尚未导入："
                    + ", ".join(sorted(required_extras))
                )
            target_primary_key = _mysql_primary_key(target, table)
            if primary_key != target_primary_key:
                raise RuntimeError(f"目标表 {table} 的主键与 SQLite 不一致，尚未导入数据。")
            _validate_text_lengths(source, target, table, columns)
            source_layout[table] = (columns, primary_key)

        expected: dict[str, tuple[int, str]] = {}
        for table in source_tables:
            columns, primary_key = source_layout[table]
            expected[table] = _read_source_digest(source, table, columns, primary_key)

        sequence_values = _sqlite_sequences(source)
        for table, sequence in sequence_values:
            if table in target_tables:
                target.execute(f"ALTER TABLE `{table}` AUTO_INCREMENT={sequence + 1}")
        trigger_names = [
            "course_version_update",
            *[
                f"course_{table}_{event}"
                for table in ("planning_tasks", "plans", "plan_milestones")
                for event in ("insert", "delete", "update")
            ],
            *[
                f"campusflow_row_order_{table}"
                for table in ("users", "agent_runs", "focus_intervals", "skill_audit")
            ],
        ]
        target.drop_triggers(trigger_names)
        target.execute("BEGIN IMMEDIATE")
        try:
            for table in target_tables:
                if table not in source_layout:
                    continue
                columns, primary_key = source_layout[table]
                quoted_table = "`" + table.replace("`", "``") + "`"
                selected = ", ".join("`" + column.replace("`", "``") + "`" for column in columns)
                order = ", ".join("`" + column.replace("`", "``") + "`" for column in primary_key)
                query = (
                    f"SELECT {selected} FROM {quoted_table} ORDER BY {order}"
                    if order
                    else (f"SELECT {selected} FROM {quoted_table}")
                )
                placeholders = ", ".join("?" for _ in columns)
                insert = f"INSERT INTO {quoted_table} ({selected}) VALUES ({placeholders})"
                cursor = source.execute(query)
                while batch := cursor.fetchmany(500):
                    target.executemany(insert, [tuple(row) for row in batch])

            for table in ("users", "agent_runs", "focus_intervals", "skill_audit"):
                if table not in source_layout:
                    continue
                primary_key = source_layout[table][1]
                quoted_table = '"' + table.replace('"', '""') + '"'
                selected = ", ".join('"' + name.replace('"', '""') + '"' for name in primary_key)
                cursor = source.execute(f"SELECT {selected} FROM {quoted_table} ORDER BY rowid")
                while batch := cursor.fetchmany(500):
                    target.executemany(
                        "INSERT INTO campusflow_row_order(table_name,row_key) VALUES (?,?)",
                        [(table, _row_key_hash(tuple(row))) for row in batch],
                    )

            actual = {
                table: _read_mysql_digest(target, table, source_layout[table][0])
                for table in source_tables
            }
            mismatches = [table for table in source_tables if actual[table] != expected[table]]
            if mismatches:
                raise RuntimeError("导入校验未通过，事务已回滚：" + ", ".join(mismatches))
            for table in ("users", "agent_runs", "focus_intervals", "skill_audit"):
                if table not in source_layout:
                    continue
                actual_order_rows = target.execute(
                    "SELECT COUNT(*) FROM campusflow_row_order WHERE table_name=?",
                    (table,),
                ).fetchone()[0]
                if actual_order_rows != expected[table][0]:
                    raise RuntimeError(f"{table} 的 SQLite 行顺序元数据不完整，数据事务已回滚。")
            target.commit()
            return actual
        except BaseException:
            target.rollback()
            raise
        finally:
            target.ensure_course_triggers()
    finally:
        source.close()
        target.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite-path", required=True, type=Path)
    arguments = parser.parse_args()
    database_url = Settings().database_url
    if not database_url:
        raise SystemExit("请先在 agent-service/.env 设置 DATABASE_URL。")
    result = migrate(arguments.sqlite_path, database_url)
    total_rows = sum(count for count, _digest in result.values())
    print(f"迁移完成：{len(result)} 张源表，{total_rows} 行，逐表 SHA-256 校验通过。")
    for table, (count, digest) in result.items():
        print(f"{table}: rows={count}, sha256={digest}")


if __name__ == "__main__":
    main()
