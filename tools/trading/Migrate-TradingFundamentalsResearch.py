# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Add the nullable direct source reference for newly imported fundamentals.

Historical rows are not reconstructed. ``source_id``, ``filing_date`` and
``fetched_at`` stay authoritative; the additive pointer is populated only
when an importer can name its concrete filing or report.
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import runtime_paths

DB_PATH = runtime_paths.default_db_path()
FEATURE_VERSION_KEY = "fundamentals_research_schema_version"
FEATURE_VERSION = "1"


def _has_column(conn: sqlite3.Connection) -> bool:
    return any(row[1] == "source_reference" for row in conn.execute("PRAGMA table_info(fundamentals)"))


def inspect_migration(conn: sqlite3.Connection) -> dict:
    schema = conn.execute("SELECT value FROM metadata WHERE key = 'schema_version'").fetchone()
    if schema is None or schema[0] != "2.0":
        raise RuntimeError("fundamentals research migration requires schema_version 2.0")
    version = conn.execute("SELECT value FROM metadata WHERE key = ?", (FEATURE_VERSION_KEY,)).fetchone()
    return {"source_reference_exists": _has_column(conn), "feature_version": version[0] if version else None,
            "target_feature_version": FEATURE_VERSION}


def apply_migration(conn: sqlite3.Connection) -> dict:
    before = inspect_migration(conn)
    try:
        conn.execute("BEGIN IMMEDIATE")
        if not before["source_reference_exists"]:
            conn.execute("ALTER TABLE fundamentals ADD COLUMN source_reference TEXT")
        conn.execute("INSERT INTO metadata(key, value, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP) "
                     "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                     (FEATURE_VERSION_KEY, FEATURE_VERSION))
        conn.execute("COMMIT")
    except Exception:
        conn.rollback()
        raise
    return {"before": before, "after": inspect_migration(conn)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Add direct source references to fundamentals (dry-run by default)")
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not args.db_path.is_file():
        raise FileNotFoundError(f"Trading DB not found: {args.db_path}")
    if args.write:
        conn = sqlite3.connect(args.db_path, isolation_level=None)
    else:
        conn = sqlite3.connect(f"file:///{args.db_path.as_posix()}?mode=ro", uri=True)
        conn.execute("PRAGMA query_only=ON")
    try:
        print(apply_migration(conn) if args.write else {"dry_run": True, **inspect_migration(conn)})
    finally:
        conn.close()


if __name__ == "__main__":
    main()
