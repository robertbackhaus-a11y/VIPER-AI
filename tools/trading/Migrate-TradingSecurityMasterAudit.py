# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Add the audit relation of the master-data changes (``security_master_edit.py``): one row per changed field of a security, written in the same
transaction as the change itself (manual changes of the page "Stammdaten" / ``update_security_master`` and the automatic fill of empty fields by the
market-data run).  Additive only: no existing table or row is touched."""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path
import runtime_paths  # sibling module: the runtime root (VIPER_TRADING_ROOT) and its default paths


DB_PATH = runtime_paths.default_db_path()
FEATURE_VERSION_KEY = "security_master_audit_schema_version"
FEATURE_VERSION = "1"

MIGRATION_SQL = """
CREATE TABLE IF NOT EXISTS security_master_change (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    change_set      TEXT NOT NULL,
    security_id     INTEGER NOT NULL,
    field           TEXT NOT NULL,
    old_value       TEXT,
    new_value       TEXT,
    source          TEXT NOT NULL CHECK (length(trim(source)) > 0),
    origin          TEXT NOT NULL,
    mode            TEXT NOT NULL CHECK (mode IN ('manual', 'automatic')),
    detail          TEXT,
    changed_at      TEXT NOT NULL,
    FOREIGN KEY (security_id) REFERENCES security(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_security_master_change_security
ON security_master_change(security_id, changed_at DESC, id DESC);
"""
EXPECTED_COLUMNS = ("id", "change_set", "security_id", "field", "old_value", "new_value", "source", "origin", "mode", "detail", "changed_at")


def inspect_migration(conn: sqlite3.Connection) -> dict:
    schema = conn.execute("SELECT value FROM metadata WHERE key = 'schema_version'").fetchone()
    if schema is None or schema[0] != "2.0":
        raise RuntimeError("security master audit migration requires schema_version 2.0")
    table = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='security_master_change'").fetchone()
    version = conn.execute("SELECT value FROM metadata WHERE key=?", (FEATURE_VERSION_KEY,)).fetchone()
    columns = tuple(r[1] for r in conn.execute("PRAGMA table_info(security_master_change)")) if table else ()
    return {
        "table_exists": table is not None,
        "schema_ok": table is None or columns == EXPECTED_COLUMNS,
        "rows": conn.execute("SELECT COUNT(*) FROM security_master_change").fetchone()[0] if table else None,
        "feature_version": version[0] if version else None,
        "target_feature_version": FEATURE_VERSION,
    }


def apply_migration(conn: sqlite3.Connection) -> dict:
    before = inspect_migration(conn)
    if not before["schema_ok"]:  # an existing table of another shape is never adopted: nothing is written
        raise RuntimeError(f"security_master_change exists with unexpected columns; expected {', '.join(EXPECTED_COLUMNS)}")
    try:
        conn.executescript(
            "BEGIN IMMEDIATE;\n"
            + MIGRATION_SQL
            + f"""
        INSERT INTO metadata(key, value, updated_at)
        VALUES ('{FEATURE_VERSION_KEY}', '{FEATURE_VERSION}', CURRENT_TIMESTAMP)
        ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at;
        COMMIT;
        """
        )
    except Exception:
        conn.rollback()
        raise
    return {"before": before, "after": inspect_migration(conn)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate the security master audit relation (dry-run by default)")
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not args.db_path.is_file():
        raise FileNotFoundError(f"Trading DB not found: {args.db_path}")
    if args.write:
        conn = sqlite3.connect(args.db_path, isolation_level=None)
        conn.execute("PRAGMA foreign_keys=ON")
    else:
        conn = sqlite3.connect(f"file:///{args.db_path.as_posix()}?mode=ro", uri=True)
        conn.execute("PRAGMA query_only=ON")
    try:
        print(apply_migration(conn) if args.write else {"dry_run": True, **inspect_migration(conn)})
    except sqlite3.OperationalError as exc:  # e.g. "database is locked": VIPER or a task is writing; nothing was changed
        raise SystemExit(f"Migration not applied ({exc}); nothing was changed. Stop VIPER and running tasks, then run it again.") from None
    finally:
        conn.close()


if __name__ == "__main__":
    main()
