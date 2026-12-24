# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM06: the monitoring cockpit — one composed view over the five monitoring modules.

This module adds no analysis of its own.  Every block is the result of an existing function:

* ``thesis_monitor.compare_all``      – Investmentthesen und deren Veränderung gegen den letzten Analysestand (IM01)
* ``fundamental_monitor.compare_all`` – Fundamental- und Bewertungsbefund (IM02)
* ``portfolio_monitor.compare_all``   – Exposure-Veränderung, Konzentration, Sektoren, Cluster (IM03)
* ``event_monitor.event_rows``        – Unternehmensereignisse mit ihren Rollen (IM04)
* ``revaluation_trigger.triggers``    – offene Neubewertungen mit Auslöser (IM05)

Scoping (Einzeldepot vs. Gesamtportfolio) läuft über ``portfolio_scope``; das Cockpit entscheidet nichts über die Sichtbarkeit von Daten.
Die Verlinkung in die bestehende Intelligence-Analyse erfolgt über die Fall-IDs der bereits vorhandenen Fälle.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any, Optional


def _rows(value: Any) -> list:
    return list(value or [])


def theses(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, limit: int = 500) -> list[dict[str, Any]]:
    """Block 1/2: current theses and what changed since the last finished case (IM01)."""
    import thesis_monitor

    return _rows(thesis_monitor.compare_all(conn, portfolio_id=portfolio_id, limit=limit))


def fundamentals(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, limit: int = 500) -> list[dict[str, Any]]:
    """Block 3: fundamental and valuation findings against the last analysed stand (IM02)."""
    import fundamental_monitor

    return _rows(fundamental_monitor.compare_all(conn, portfolio_id=portfolio_id, limit=limit))


def exposure(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, reference_as_of: Optional[str] = None) -> dict[str, Any]:
    """Block 4: exposure change of one depot or of the whole book (IM03)."""
    import portfolio_monitor

    return portfolio_monitor.compare_all(conn, reference_as_of=reference_as_of, portfolio_id=portfolio_id)


def events(conn: sqlite3.Connection, *, since: Optional[str] = None, until: Optional[str] = None,
           portfolio_id: Optional[int] = None) -> dict[str, Any]:
    """Block 5: corporate events, deduplicated, with the roles they play (IM04)."""
    import event_monitor

    return event_monitor.summary(conn, since=since, until=until, portfolio_id=portfolio_id)


def revaluations(conn: sqlite3.Connection, *, portfolio_id: Optional[int] = None, since: Optional[str] = None,
                 thesis_rows: Optional[list[dict[str, Any]]] = None,
                 fundamental_rows: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Block 6: securities that a relevant change asks for a revaluation, with the trigger (IM05).

    The IM01/IM02 rows of blocks 1-3 are passed on, and the summary is counted from the trigger rows (no second run)."""
    import revaluation_trigger

    rows = _rows(revaluation_trigger.triggers(conn, portfolio_id=portfolio_id, since=since,
                                              thesis_rows=thesis_rows, fundamental_rows=fundamental_rows))
    open_rows = [r for r in rows if r.get("revaluate")]
    return {
        "securities": len(rows),
        "open": len(open_rows),
        "rows": open_rows,
        "summary": revaluation_trigger.summarize(rows),
    }


def intelligence_links(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Block 7: the entry point into the existing intelligence analysis of each security.

    Only identifiers of cases that already exist are passed on; the cockpit starts nothing.
    """
    links = []
    for row in rows:
        case = row.get("last_case") or {}
        sid = row.get("security_id")
        if sid is None:
            continue
        links.append({
            "security_id": sid,
            "symbol": row.get("symbol"),
            "name": row.get("name"),
            "case_id": case.get("id"),
            "status": case.get("status"),
            "as_of": case.get("as_of"),
            # the route #/analysis/<id> opens a CASE; without a case the intelligence overview is the entry point
            "analysis": f"#/analysis/{case['id']}" if case.get("id") is not None else "#/intelligence",
        })
    return links


def strategy(conn: sqlite3.Connection, portfolio_id: Optional[int] = None) -> dict[str, Any]:
    """v1.8.0: the depot strategy as the standard of the monitoring - its text and values and how the depot (each depot in the total) stands
    against it today (``depot_strategy.conformity``); an error is reported in the block, never raised."""
    import depot_strategy

    try:
        return {"strategy": depot_strategy.describe(conn, portfolio_id), "conformity": depot_strategy.conformity(conn, portfolio_id)}
    except Exception as exc:  # noqa: BLE001 - one block must not break the cockpit
        return {"error": f"{type(exc).__name__}: {exc}"[:300]}


def cockpit(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
            until: Optional[str] = None, reference_as_of: Optional[str] = None) -> dict[str, Any]:
    """The seven blocks of the monitoring view, composed from the existing modules.

    All blocks run inside one ``viper_reasoning.run_memo`` context, so the portfolio-wide engine results (orchestrator run,
    holdings, sector view, composition, per-security snapshot) are computed once per run and reused instead of being
    recomputed for every security; the thesis and fundamental comparisons are handed to the revaluation block.
    """
    import viper_reasoning

    with viper_reasoning.run_memo():
        thesis_rows = theses(conn, portfolio_id)
        fundamental_rows = fundamentals(conn, portfolio_id)
        exposure_block = exposure(conn, portfolio_id, reference_as_of=reference_as_of)
        event_block = events(conn, since=since, until=until, portfolio_id=portfolio_id)
        reval_block = revaluations(conn, portfolio_id=portfolio_id, since=since,
                                   thesis_rows=thesis_rows, fundamental_rows=fundamental_rows)
        strategy_block = strategy(conn, portfolio_id)
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "portfolio_id": portfolio_id,
        "thesises": thesis_rows,
        "changes": thesis_rows,
        "fundamentals": fundamental_rows,
        "exposure": exposure_block,
        "events": event_block,
        "revaluations": reval_block,
        "links": intelligence_links(thesis_rows),
        "strategy": strategy_block,
    }


def _default_db() -> str:
    import runtime_paths

    return str(runtime_paths.default_db_path())


def main() -> int:
    import argparse
    import json

    parser = argparse.ArgumentParser(description="IM06 monitoring cockpit: composed view over the monitoring modules")
    parser.add_argument("--db-path", default=_default_db())
    parser.add_argument("--portfolio-id", type=int, default=None)
    parser.add_argument("--since", default=None)
    parser.add_argument("--until", default=None)
    args = parser.parse_args()

    conn = sqlite3.connect(f"file:///{args.db_path}?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    try:
        import portfolio_scope

        portfolio_scope.scope(conn, args.portfolio_id)
        result = cockpit(conn, args.portfolio_id, since=args.since, until=args.until)
    finally:
        conn.close()
    print(json.dumps({"thesises": len(result["thesises"]), "fundamentals": len(result["fundamentals"]),
                      "open_revaluations": result["revaluations"]["open"],
                      "events": len(result["events"].get("rows") or []),
                      "links": len(result["links"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
