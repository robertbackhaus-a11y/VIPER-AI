# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM01: what changed since the last finished analysis of one security - deterministic, read-only.

The reference stand is the newest **finished** ``analysis_case`` of the security (``analysis_store.list_cases``): its stored input
fingerprint says what the analysis was based on.  :func:`viper_reasoning.fingerprint` computes the same fingerprint of the current
data, and :func:`viper_reasoning.staleness` names the reasons a case should be re-evaluated.  This module only puts both side by side:

* ``unchanged``   - the fingerprint of today equals the one of the last case;
* ``new_data``    - only market/news/event counters moved (a daily price update, no substantive change);
* ``relevant``    - position, engine action, fundamentals or valuation differ: the thesis was made on other data;
* ``no_reference``- there is no finished case yet, so nothing can be compared.

No new table, no score, no LLM call: everything below is a comparison of values that are already stored.
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any, Optional

import analysis_store
import runtime_paths
import viper_reasoning

# The fingerprint keys, in the order they are reported.  SUBSTANTIVE are the ones that make a change a matter for the thesis.
KEYS = ("market_data", "news", "events", "shares", "engine_action", "fundamentals", "valuation")
SUBSTANTIVE = ("shares", "engine_action", "fundamentals", "valuation")
FINISHED = ("DONE", "INSUFFICIENT_DATA")


def _value(value: Any) -> Any:
    """A comparable, printable form: numbers as numbers, everything else as text or ``None``."""
    if value is None:
        return None
    if isinstance(value, float):
        return round(value, 6)
    return value


def changes(before: Optional[dict], after: dict) -> list[dict[str, Any]]:
    """Per fingerprint key: ``before`` (the last case) and ``after`` (today), with ``kind``.

    ``kind`` is ``substantive`` for the thesis-relevant keys, ``new_data`` for the market/news/event counters and ``missing`` when the
    reference stand has no value at all (nothing was stored, or an older case without a fingerprint).
    """
    before = before or {}
    out: list[dict[str, Any]] = []
    for key in KEYS:
        old, new = _value(before.get(key)), _value(after.get(key))
        if old == new:
            kind = "missing" if key not in before else "unchanged"
        else:
            kind = "substantive" if key in SUBSTANTIVE else "new_data"
        out.append({"key": key, "before": old, "after": new, "kind": kind})
    return out


def classify(before: Optional[dict], after: dict) -> str:
    """``no_reference`` / ``unchanged`` / ``new_data`` / ``relevant`` for the comparison of two fingerprints."""
    if not before:
        return "no_reference"
    rows = changes(before, after)
    if any(r["kind"] == "substantive" for r in rows):
        return "relevant"
    if any(r["before"] != r["after"] for r in rows):
        return "new_data"
    return "unchanged"


def _last_case(conn: sqlite3.Connection, security_id: int) -> Optional[dict[str, Any]]:
    """The newest finished case of the security (the reference stand), or ``None``."""
    for case in analysis_store.list_cases(conn, security_id, limit=50):
        if case.get("status") in FINISHED:
            return case
    return None


def compare_security(conn: sqlite3.Connection, security_id: int, today: Optional[date] = None,
                     observation: Optional[dict] = None) -> dict[str, Any]:
    """Today's data against the last finished analysis of one security (read-only).

    ``observation`` may be the already gathered observation (``viper_reasoning.gather``); without it the engine is asked for it.
    """
    sid = int(security_id)
    case = _last_case(conn, sid)
    if observation is None:
        try:
            observation = viper_reasoning.gather(conn, sid)[0]
        except Exception:  # a security the engine cannot assess has no observation; the fingerprint is still comparable
            observation = {}
    current = viper_reasoning.fingerprint(conn, sid, observation or {})
    before = (case or {}).get("fingerprint") or {}
    comparison = classify(before, current)
    row = conn.execute("SELECT symbol, name FROM security WHERE id = ?", (sid,)).fetchone()
    out: dict[str, Any] = {
        "security_id": sid,
        "symbol": (row["symbol"] if row is not None else None),
        "name": (row["name"] if row is not None else None),
        "comparison": comparison,
        "last_case": None,
        "changes": changes(before, current),
        "staleness": [],
    }
    if case is None:
        out["note"] = "kein abgeschlossener Analysefall: Vergleich zum letzten Stand nicht möglich"
        return out
    out["last_case"] = {"id": case["id"], "status": case["status"], "created_at": case.get("created_at"),
                        "finished_at": case.get("finished_at"), "as_of": case.get("as_of"),
                        "data_as_of": case.get("data_as_of"), "valid_until": case.get("valid_until"),
                        "action": case.get("action"), "engine_action": case.get("engine_action"),
                        "confidence": case.get("confidence"), "question": case.get("question"),
                        "portfolio_id": case.get("portfolio_id"), "portfolio_name": case.get("portfolio_name")}
    out["staleness"] = viper_reasoning.staleness(conn, case, today)
    out["note"] = ("fachlich relevante Veränderung seit dem letzten Analysestand" if comparison == "relevant"
                   else "nur neue Daten (keine inhaltliche Veränderung des Eingangsstands)" if comparison == "new_data"
                   else "unverändert gegenüber dem letzten Analysestand")
    return out


def compare_all(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, today: Optional[date] = None,
                limit: int = 500) -> list[dict[str, Any]]:
    """Every security with a finished case, ordered by symbol; ``portfolio_id`` restricts the reference stand to that context."""
    cases = analysis_store.latest_per_security(conn, portfolio_id)
    out = [compare_security(conn, int(c["security_id"]), today) for c in cases[: int(limit)]]
    return sorted(out, key=lambda r: (r["symbol"] or ""))


def main() -> int:
    parser = argparse.ArgumentParser(description="IM01: Veränderung je Wertpapier gegen den letzten abgeschlossenen Analysefall (read-only)")
    parser.add_argument("--db-path", "--db", dest="db_path", type=Path, default=runtime_paths.default_db_path())
    parser.add_argument("--portfolio-id", type=int, default=None, help="Portfolio-Kontext des Vergleichs (ohne = Gesamt)")
    parser.add_argument("--symbol", action="append", default=None, help="nur dieses Wertpapier (mehrfach möglich)")
    parser.add_argument("--limit", type=int, default=500)
    args = parser.parse_args()
    if not Path(args.db_path).exists():
        raise FileNotFoundError(f"Trading DB not found: {args.db_path}")
    conn = viper_reasoning.readonly(str(args.db_path), args.portfolio_id)
    try:
        rows = compare_all(conn, args.portfolio_id, date.today(), args.limit)
    finally:
        conn.close()
    if args.symbol:
        wanted = {str(s).upper() for s in args.symbol}
        rows = [r for r in rows if (r["symbol"] or "").upper() in wanted]
    for r in rows:
        last = r["last_case"] or {}
        print(f"{r['symbol'] or '?'}\t{r['comparison']}\t"
              f"letzter Fall {last.get('id', '—')} ({last.get('status', '—')}) vom {str(last.get('created_at', '—'))[:19]}\t"
              f"Stand {last.get('data_as_of') or '—'}\t{r['note']}")
        for c in r["changes"]:
            if c["before"] != c["after"]:
                print(f"    {c['key']}: {c['before']} -> {c['after']} ({c['kind']})")
        for reason in r["staleness"]:
            print(f"    Staleness: {reason}")
    print(f"{len(rows)} Wertpapiere")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
