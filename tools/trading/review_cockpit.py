# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IR06: the investment review cockpit - one composed view over the existing review modules.

This module adds no analysis and no scoring of its own.  Every block is the result of an existing function:

* ``investment_review.decision_sequences``      - reconstructed historical investment decisions (IR02)
* ``investment_review.thesis_development``      - development of the investment theses (IR03)
* ``investment_review.performance_attribution`` - performance and result contributions (IR04)
* ``investment_review.decision_quality_review`` - decision quality and recurring observations (IR05)

The decision sequences are computed once per call and handed to the blocks that need them, so no block recomputes them.
Scoping (single depot vs. whole book) runs through ``portfolio_scope``; the cockpit decides nothing about the visibility of data.
The link into the original intelligence analysis uses the case IDs of the cases that already exist.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any, Optional


def _rows(value: Any) -> list:
    return list(value or [])


def decisions(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
              until: Optional[str] = None, limit: int = 500) -> list[dict[str, Any]]:
    """Block 1: the reconstructed decision sequences of one depot or of the whole book (IR02)."""
    import investment_review

    return _rows(investment_review.decision_sequences(conn, portfolio_id, since=since, until=until, limit=limit))


def theses(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
           until: Optional[str] = None, limit: int = 500) -> list[dict[str, Any]]:
    """Block 2: original thesis, revaluations and the status of each assumption (IR03)."""
    import investment_review

    return _rows(investment_review.thesis_development(conn, portfolio_id, since=since, until=until, limit=limit))


def performance(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                until: Optional[str] = None, limit: int = 500,
                sequences: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Block 3: performance and result contributions per position, sector and strategy (IR04)."""
    import investment_review

    return investment_review.performance_attribution(conn, portfolio_id, since=since, until=until, limit=limit,
                                                      sequences=sequences)


def quality(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
            until: Optional[str] = None, limit: int = 500,
            sequences: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Block 4: decision quality per decision and the recurring observations (IR05)."""
    import investment_review

    return investment_review.decision_quality_review(conn, portfolio_id, since=since, until=until, limit=limit,
                                                     sequences=sequences)


def open_positions(sequence_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Block 5: which reconstructed investments are closed and which are still held.

    Only the state that ``decision_sequences`` already classified is grouped; nothing is valued here.
    """
    open_rows, closed_rows, other_rows = [], [], []
    for row in sequence_rows:
        state = row.get("state")
        entry = {"security_id": row.get("security_id"), "symbol": row.get("symbol"), "name": row.get("name"),
                 "portfolio": row.get("portfolio"), "portfolio_id": row.get("portfolio_id"), "state": state,
                 "shares": row.get("shares"), "first_decision": row.get("first_decision"),
                 "case_id": (row.get("thesis") or {}).get("case_id"), "data_gaps": row.get("data_gaps") or []}
        if state == "offen":
            open_rows.append(entry)
        elif state == "abgeschlossen":
            closed_rows.append(entry)
        else:
            other_rows.append(entry)
    return {"open": open_rows, "closed": closed_rows, "ohne_position": other_rows,
            "counts": {"offen": len(open_rows), "abgeschlossen": len(closed_rows), "ohne_position": len(other_rows)}}


def deviations(sequence_rows: list[dict[str, Any]], quality_block: dict[str, Any]) -> dict[str, Any]:
    """Block 6: recommendation vs. actual transaction, per decision and counted.

    The analysis, the engine recommendation and the transaction stay separate; the cockpit adds no judgement.
    """
    counts: dict[str, int] = {}
    rows: list[dict[str, Any]] = []
    for row in sequence_rows:
        for event in row.get("events") or []:
            deviation = event.get("deviation")
            if not deviation:
                continue
            counts[deviation] = counts.get(deviation, 0) + 1
            recommendation = event.get("recommendation") or {}
            case = recommendation.get("case") or {}
            rows.append({"security_id": row.get("security_id"), "symbol": row.get("symbol"),
                         "portfolio": row.get("portfolio"), "date": event.get("date"), "kind": event.get("kind"),
                         "transaction_id": event.get("transaction_id"), "deviation": deviation,
                         "engine_action": case.get("engine_action"), "case_id": case.get("id"),
                         "assignable": bool(recommendation.get("assignable")), "reason": recommendation.get("reason")})
    rows.sort(key=lambda r: (str(r.get("date") or ""), str(r.get("symbol") or "")))
    return {"counts": counts, "rows": rows,
            "quality_deviations": quality_block.get("deviations") or {},
            "criteria_counts": quality_block.get("criteria_counts") or {},
            "patterns": quality_block.get("patterns") or []}


def intelligence_links(sequence_rows: list[dict[str, Any]], thesis_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Block 7: the entry point into the intelligence analysis each decision was based on.

    Only identifiers of cases that already exist are passed on; the cockpit starts nothing and invents no case.
    """
    links: dict[Any, dict[str, Any]] = {}
    for row in sequence_rows:
        sid = row.get("security_id")
        if sid is None:
            continue
        case_id = (row.get("thesis") or {}).get("case_id")
        entry = links.setdefault(sid, {"security_id": sid, "symbol": row.get("symbol"), "name": row.get("name"),
                                       "case_ids": [], "analysis": f"#/analysis/{sid}"})
        if case_id is not None and case_id not in entry["case_ids"]:
            entry["case_ids"].append(case_id)
    for row in thesis_rows:
        sid = row.get("security_id")
        if sid is None:
            continue
        entry = links.setdefault(sid, {"security_id": sid, "symbol": row.get("symbol"), "name": row.get("name"),
                                       "case_ids": [], "analysis": f"#/analysis/{sid}"})
        original = row.get("original") or {}
        for case_id in [original.get("case_id")] + [r.get("case_id") for r in (row.get("revaluations") or [])]:
            if case_id is not None and case_id not in entry["case_ids"]:
                entry["case_ids"].append(case_id)
    return sorted(links.values(), key=lambda e: str(e.get("symbol") or ""))


def cockpit(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
            until: Optional[str] = None, limit: int = 500) -> dict[str, Any]:
    """The blocks of the review view, composed from the existing modules (read-only, no LLM run)."""
    import investment_review

    sequence_rows = decisions(conn, portfolio_id, since=since, until=until, limit=limit)
    thesis_rows = theses(conn, portfolio_id, since=since, until=until, limit=limit)
    perf_block = performance(conn, portfolio_id, since=since, until=until, limit=limit, sequences=sequence_rows)
    quality_block = quality(conn, portfolio_id, since=since, until=until, limit=limit, sequences=sequence_rows)
    deviation_block = deviations(sequence_rows, quality_block)
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "portfolio_id": portfolio_id,
        "portfolio": investment_review.portfolio_scope.label(conn, portfolio_id)
        if investment_review.portfolio_scope.available(conn) else None,
        "decisions": sequence_rows,
        "thesis_development": thesis_rows,
        "performance": perf_block,
        "quality": quality_block,
        "deviations": deviation_block,
        "positions": open_positions(sequence_rows),
        "links": intelligence_links(sequence_rows, thesis_rows),
        "data_gaps": sorted({g for row in sequence_rows for g in (row.get("data_gaps") or [])}),
        "note": "Der Review zeigt vorhandene Befunde; es wird keine zweite Bewertungs-, Performance- oder Risiko-Engine gebildet.",
    }


def _default_db() -> str:
    import runtime_paths

    return str(runtime_paths.default_db_path())


def main() -> int:
    import argparse
    import json

    parser = argparse.ArgumentParser(description="IR06 investment review cockpit: composed view over the review modules")
    parser.add_argument("--db-path", default=_default_db())
    parser.add_argument("--portfolio-id", type=int, default=None)
    parser.add_argument("--since", default=None)
    parser.add_argument("--until", default=None)
    parser.add_argument("--limit", type=int, default=500)
    args = parser.parse_args()

    conn = sqlite3.connect(f"file:///{args.db_path}?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    try:
        import portfolio_scope

        portfolio_scope.scope(conn, args.portfolio_id)
        result = cockpit(conn, args.portfolio_id, since=args.since, until=args.until, limit=args.limit)
    finally:
        conn.close()
    print(json.dumps({"decisions": len(result["decisions"]), "theses": len(result["thesis_development"]),
                      "positions": len(result["performance"].get("positions") or []),
                      "deviations": len(result["deviations"]["rows"]),
                      "patterns": len(result["quality"].get("patterns") or []),
                      "links": len(result["links"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
