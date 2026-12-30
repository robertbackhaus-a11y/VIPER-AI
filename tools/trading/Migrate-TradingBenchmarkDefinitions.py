# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Add the benchmark management of v1.13.1 (``benchmarking.py``).  Dry run unless ``--write``.

Two additive tables: ``benchmark_definition`` (a named benchmark: one index, one ETF or a weighted combination) and
``benchmark_default`` (the standard benchmark of one depot, scope 0 = the total).  The stored depot assignments in
``benchmark_assignment`` and their history are never touched, and the shipped MSCI World standard is only offered
where no individual assignment or standard benchmark exists yet.  Records ``metadata.benchmark_schema_version = 1``.
"""

from __future__ import annotations

import argparse
import importlib.util
import sqlite3
import sys
from pathlib import Path

import runtime_paths  # sibling module: the runtime root (VIPER_TRADING_ROOT) and its default paths

DB_PATH = runtime_paths.default_db_path()
FEATURE_VERSION_KEY = "benchmark_schema_version"
FEATURE_VERSION = "1"

MIGRATION_SQL = """
CREATE TABLE IF NOT EXISTS benchmark_definition (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    components  TEXT NOT NULL,
    substitute  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS benchmark_default (
    scope         INTEGER PRIMARY KEY,
    benchmark_id  INTEGER NOT NULL,
    updated_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def _benchmarking():
    """``benchmarking.py`` next to this script, loaded the way the facade loads its helpers."""
    path = Path(__file__).with_name("benchmarking.py")
    spec = importlib.util.spec_from_file_location("benchmarking", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["benchmarking"] = module
    spec.loader.exec_module(module)
    return module


def inspect_migration(conn: sqlite3.Connection) -> dict:
    module = _benchmarking()
    definitions = module.definitions(conn) if conn.execute(
        "SELECT 1 FROM sqlite_master WHERE name='benchmark_definition'").fetchone() else []
    version = conn.execute("SELECT value FROM metadata WHERE key = ?", (FEATURE_VERSION_KEY,)).fetchone()
    return {
        "definitions": len(definitions),
        "defaults": conn.execute("SELECT COUNT(*) FROM benchmark_default").fetchone()[0] if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name='benchmark_default'").fetchone() else None,
        "assignments_kept": conn.execute("SELECT COUNT(*) FROM benchmark_assignment").fetchone()[0] if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name='benchmark_assignment'").fetchone() else None,
        "feature_version": version[0] if version else None,
        "target_feature_version": FEATURE_VERSION,
    }


def apply_migration(conn: sqlite3.Connection) -> dict:
    before = inspect_migration(conn)
    module = _benchmarking()
    try:
        conn.executescript(
            "BEGIN IMMEDIATE;\n"
            + MIGRATION_SQL
            + f"""
        INSERT INTO metadata(key, value, updated_at)
        VALUES ('{FEATURE_VERSION_KEY}', '{FEATURE_VERSION}', CURRENT_TIMESTAMP)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at;
        COMMIT;
        """
        )
    except Exception:
        conn.rollback()
        raise
    # The shipped MSCI World standard: offered as a named benchmark, never as an assignment.
    standard = module.seed_standard(conn)
    return {"before": before, "after": inspect_migration(conn), "standard_benchmark": standard}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Add benchmark_definition / benchmark_default and offer MSCI World as the standard benchmark "
                    "(dry run by default)")
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--write", action="store_true", help="apply the migration")
    args = parser.parse_args()
    if not args.db_path.is_file():
        raise FileNotFoundError(f"Trading DB not found: {args.db_path}")
    if args.write:
        conn = sqlite3.connect(args.db_path, isolation_level=None)
        conn.execute("PRAGMA foreign_keys = ON")
    else:
        conn = sqlite3.connect(f"file:///{args.db_path.as_posix()}?mode=ro", uri=True)
        conn.execute("PRAGMA query_only = ON")
    try:
        print(apply_migration(conn) if args.write else {"dry_run": True, **inspect_migration(conn)})
    finally:
        conn.close()


if __name__ == "__main__":
    main()
