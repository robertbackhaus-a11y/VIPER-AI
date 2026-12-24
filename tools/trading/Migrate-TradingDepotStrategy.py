# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Add the investment strategy of a depot (v1.8.0, ``portfolio_strategy.py``).  Dry run unless ``--write``.

One additive table ``depot_strategy``: at most one row per portfolio.  A column that is NULL keeps the standard value of ``strategy_config.py``, so a
depot without a row (every depot right after the migration) behaves exactly as before.  Nothing else is changed; ``Migrate-TradingPortfolios.py`` must
have run first (the row references ``portfolio``).  Records ``metadata.depot_strategy_schema_version = 1``.
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import runtime_paths  # sibling module: the runtime root (VIPER_TRADING_ROOT) and its default paths

DB_PATH = runtime_paths.default_db_path()
FEATURE_VERSION_KEY = "depot_strategy_schema_version"
FEATURE_VERSION = "1"

MIGRATION_SQL = """
CREATE TABLE IF NOT EXISTS depot_strategy (
    portfolio_id                INTEGER PRIMARY KEY REFERENCES portfolio(id) ON DELETE CASCADE,
    investment_goal             TEXT,
    horizon_years               INTEGER CHECK (horizon_years IS NULL OR horizon_years BETWEEN 1 AND 99),
    orientation                 TEXT,
    principles                  TEXT,
    long_term_min_pct           REAL CHECK (long_term_min_pct IS NULL OR long_term_min_pct BETWEEN 0 AND 1),
    long_term_max_pct           REAL CHECK (long_term_max_pct IS NULL OR long_term_max_pct BETWEEN 0 AND 1),
    swing_min_pct               REAL CHECK (swing_min_pct IS NULL OR swing_min_pct BETWEEN 0 AND 1),
    swing_max_pct               REAL CHECK (swing_max_pct IS NULL OR swing_max_pct BETWEEN 0 AND 1),
    minimum_cash_reserve        REAL CHECK (minimum_cash_reserve IS NULL OR minimum_cash_reserve >= 0),
    max_security_weight         REAL CHECK (max_security_weight IS NULL OR max_security_weight BETWEEN 0 AND 1),
    max_initial_swing_weight    REAL CHECK (max_initial_swing_weight IS NULL OR max_initial_swing_weight BETWEEN 0 AND 1),
    max_sector_weight           REAL CHECK (max_sector_weight IS NULL OR max_sector_weight BETWEEN 0 AND 1),
    correlation_threshold       REAL CHECK (correlation_threshold IS NULL OR correlation_threshold BETWEEN 0 AND 1),
    external_funding_available  INTEGER CHECK (external_funding_available IS NULL OR external_funding_available IN (0, 1)),
    max_add_pct_of_original     REAL CHECK (max_add_pct_of_original IS NULL OR max_add_pct_of_original BETWEEN 0 AND 1),
    max_add_count               INTEGER CHECK (max_add_count IS NULL OR max_add_count BETWEEN 0 AND 10),
    hard_stop_loss_pct          REAL CHECK (hard_stop_loss_pct IS NULL OR hard_stop_loss_pct BETWEEN 0 AND 1),
    tp1_gain_pct                REAL CHECK (tp1_gain_pct IS NULL OR tp1_gain_pct BETWEEN 0 AND 5),
    tp2_gain_pct                REAL CHECK (tp2_gain_pct IS NULL OR tp2_gain_pct BETWEEN 0 AND 5),
    updated_at                  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def inspect_migration(conn: sqlite3.Connection) -> dict:
    portfolio = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'portfolio'").fetchone()
    if portfolio is None:
        raise RuntimeError("depot strategy migration requires the portfolio schema (Migrate-TradingPortfolios.py --write)")
    table = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'depot_strategy'").fetchone()
    version = conn.execute("SELECT value FROM metadata WHERE key = ?", (FEATURE_VERSION_KEY,)).fetchone()
    return {
        "table_exists": table is not None,
        "rows": conn.execute("SELECT COUNT(*) FROM depot_strategy").fetchone()[0] if table is not None else None,
        "feature_version": version[0] if version else None,
        "target_feature_version": FEATURE_VERSION,
    }


def apply_migration(conn: sqlite3.Connection) -> dict:
    before = inspect_migration(conn)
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
    return {"before": before, "after": inspect_migration(conn)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Add the depot strategy table depot_strategy (dry run by default)")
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
