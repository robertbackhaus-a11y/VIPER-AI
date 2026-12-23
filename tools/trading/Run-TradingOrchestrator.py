# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Run the read-only portfolio-level trading orchestrator."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
import runtime_paths  # sibling module: the runtime root (VIPER_TRADING_ROOT) and its default paths

from trading_orchestrator import run_trading_orchestrator
import revaluation_trigger


DB_PATH = runtime_paths.default_db_path()


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only trading orchestration")
    parser.add_argument("--db-path", type=Path, default=DB_PATH)
    parser.add_argument("--as-of")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    conn = sqlite3.connect(f"file:///{args.db_path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    try:
        result = run_trading_orchestrator(conn, as_of=args.as_of).primitive()
    finally:
        conn.close()
    if args.json:
        result["revaluation_triggers"] = _trigger_summary(args.db_path)
        print(json.dumps(result, sort_keys=True, indent=2))
    else:
        print("PORTFOLIO STATUS")
        print(f"Evaluation: {result['evaluation_as_of']} | status: {result['global_status']}")
        print("Actions:", result["action_summary"])
        print("Next review:")
        for item in result["next_review_items"]:
            print(f"- {item['priority']} {item.get('symbol') or item.get('code')}: {item.get('kind') or item.get('code')}")
        summary = _trigger_summary(args.db_path)
        print("Revaluation triggers:", summary["by_kind"])
        for row in summary["rows"]:
            print(f"- {row['symbol']}: {row['kinds']} {row['note']}")


def _trigger_summary(db_path: Path) -> dict:
    """IM05: on-demand trigger listing for this run; no background loop, no scheduler task."""
    import viper_reasoning
    conn = viper_reasoning.readonly(str(db_path), None)
    try:
        counts = revaluation_trigger.summary(conn)
        rows = [{"symbol": r["symbol"], "security_id": r["security_id"],
                 "kinds": "+".join(r["kinds"]), "note": r["note"],
                 "triggers": r["triggers"]} for r in revaluation_trigger.triggers(conn)]
    finally:
        conn.close()
    return {**counts, "rows": rows}


if __name__ == "__main__":
    main()
