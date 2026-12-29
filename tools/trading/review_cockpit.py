# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IR06: the investment review cockpit - one composed view over the existing review modules.

This module adds no analysis and no scoring of its own.  Every block is the result of an existing function:

* ``investment_review.decision_sequences``      - reconstructed historical investment decisions (IR02)
* ``investment_review.thesis_development``      - development of the investment theses (IR03)
* ``investment_review.performance_attribution`` - performance and result contributions (IR04)
* ``investment_review.decision_quality_review`` - decision quality and recurring observations (IR05)

The decision sequences and the thesis development are computed once per call and handed to the blocks that need them, and the
whole call runs in one ``viper_reasoning.run_memo`` (one orchestrator run per portfolio context for today's engine actions).
Blocks refer to the decisions instead of copying them: block 6 holds one flat row per decision, the criteria and patterns stay in
block 4.  Scoping (single depot vs. whole book) runs through ``portfolio_scope``; the cockpit decides nothing about the visibility of
data.  The link into the original intelligence analysis is ``#/analysis/<case id>`` of a case that already exists.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any, Optional
from engine_i18n import T


def _rows(value: Any) -> list:
    return list(value or [])


def decisions(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
              until: Optional[str] = None, limit: Optional[int] = 500, security_id: Optional[int] = None) -> list[dict[str, Any]]:
    """Block 1: the reconstructed decision sequences of one depot or of the whole book (IR02)."""
    import investment_review

    return _rows(investment_review.decision_sequences(conn, portfolio_id, since=since, until=until, limit=limit, security_id=security_id))


def theses(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
           until: Optional[str] = None, limit: Optional[int] = 500, security_id: Optional[int] = None) -> list[dict[str, Any]]:
    """Block 2: original thesis, revaluations and the assumptions with their stored evidence (IR03)."""
    import investment_review

    return _rows(investment_review.thesis_development(conn, portfolio_id, since=since, until=until, limit=limit, security_id=security_id))


def performance(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                until: Optional[str] = None, limit: Optional[int] = 500,
                sequences: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Block 3: performance and result contributions per position, sector and strategy (IR04)."""
    import investment_review

    return investment_review.performance_attribution(conn, portfolio_id, since=since, until=until, limit=limit,
                                                      sequences=sequences)


def quality(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
            until: Optional[str] = None, limit: Optional[int] = 500,
            sequences: Optional[list[dict[str, Any]]] = None, theses: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Block 4: decision quality per decision and the recurring observations (IR05).

    The cockpit keeps the criterion and its status per decision; the evidence behind a criterion (case, valuation stand, strategy)
    is the decision event of block ``decisions`` with the same ``transaction_id`` and is not copied a second time."""
    import investment_review

    block = investment_review.decision_quality_review(conn, portfolio_id, since=since, until=until, limit=limit,
                                                      sequences=sequences, theses=theses)
    for row in block.get("decisions") or []:
        row["criteria"] = [{"criterion": c["criterion"], "status": c["status"]} for c in row.get("criteria") or []]
    return block


def open_positions(sequence_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Block 5: which reconstructed investments are closed and which are still held.

    Only the state that ``decision_sequences`` already classified is grouped; nothing is valued here.
    """
    open_rows, closed_rows, other_rows = [], [], []
    for row in sequence_rows:
        state = row.get("state")
        entry = {"security_id": row.get("security_id"), "symbol": row.get("symbol"), "name": row.get("name"),
                 "portfolio": row.get("portfolio"), "portfolio_id": row.get("portfolio_id"), "state": state,
                 "shares": row.get("shares"), "first_decision": row.get("first_decision"), "opening_takeover": row.get("opening_takeover"),
                 "case_id": (row.get("thesis") or {}).get("case_id"), "data_gaps": row.get("data_gaps") or []}
        if state == "offen":
            open_rows.append(entry)
        elif state == "abgeschlossen":
            closed_rows.append(entry)
        else:
            other_rows.append(entry)
    return {"open": open_rows, "closed": closed_rows, "ohne_position": other_rows,
            "counts": {"offen": len(open_rows), "abgeschlossen": len(closed_rows), "ohne_position": len(other_rows)}}


def deviations(sequence_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Block 6: recommendation vs. actual transaction, counted for every decision, listed for the decisions with an assignable case.

    The analysis, the engine recommendation and the transaction stay separate; the cockpit adds no judgement.  A decision without an
    assignable case is only counted (``nicht zuordenbar``): it has nothing to compare, and it is listed in ``decisions`` and
    ``quality`` already.  The criteria counts and patterns are part of block 4 (``quality``) and are not repeated here.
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
            if not recommendation.get("assignable"):
                continue
            case = recommendation.get("case") or {}
            rows.append({"security_id": row.get("security_id"), "symbol": row.get("symbol"),
                         "portfolio": row.get("portfolio"), "date": event.get("date"), "kind": event.get("kind"),
                         "transaction_id": event.get("transaction_id"), "deviation": deviation,
                         "engine_action": case.get("engine_action"), "case_id": case.get("id"),
                         "assignable": bool(recommendation.get("assignable")), "reason": recommendation.get("reason")})
    rows.sort(key=lambda r: (str(r.get("date") or ""), str(r.get("symbol") or "")))
    return {"counts": counts, "rows": rows}


def intelligence_links(sequence_rows: list[dict[str, Any]], thesis_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Block 7: the entry point into the intelligence analysis each decision was based on.

    Only identifiers of cases that already exist are passed on; the cockpit starts nothing and invents no case.  ``analysis`` opens
    the newest of them (the route ``#/analysis/<id>`` expects a case id), without any case the intelligence overview.
    """
    links: dict[Any, dict[str, Any]] = {}
    for row in sequence_rows:
        sid = row.get("security_id")
        if sid is None:
            continue
        case_id = (row.get("thesis") or {}).get("case_id")
        entry = links.setdefault(sid, {"security_id": sid, "symbol": row.get("symbol"), "name": row.get("name"), "case_ids": []})
        if case_id is not None and case_id not in entry["case_ids"]:
            entry["case_ids"].append(case_id)
    for row in thesis_rows:
        sid = row.get("security_id")
        if sid is None:
            continue
        entry = links.setdefault(sid, {"security_id": sid, "symbol": row.get("symbol"), "name": row.get("name"), "case_ids": []})
        original = row.get("original") or {}
        for case_id in [original.get("case_id")] + [r.get("case_id") for r in (row.get("revaluations") or [])]:
            if case_id is not None and case_id not in entry["case_ids"]:
                entry["case_ids"].append(case_id)
    for entry in links.values():
        entry["case_ids"].sort()
        entry["case_id"] = entry["case_ids"][-1] if entry["case_ids"] else None
        entry["analysis"] = f"#/analysis/{entry['case_id']}" if entry["case_id"] is not None else "#/intelligence"
    return sorted(links.values(), key=lambda e: str(e.get("symbol") or ""))


def cockpit(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
            until: Optional[str] = None, limit: Optional[int] = 500, security_id: Optional[int] = None) -> dict[str, Any]:
    """The blocks of the review view, composed from the existing modules (read-only, no LLM run).

    ``limit`` is the maximum number of securities per block; ``security_id`` restricts every block to one security."""
    import investment_review
    import viper_reasoning

    with viper_reasoning.run_memo():
        sequence_rows = decisions(conn, portfolio_id, since=since, until=until, limit=limit, security_id=security_id)
        thesis_rows = theses(conn, portfolio_id, since=since, until=until, limit=limit, security_id=security_id)
        perf_block = performance(conn, portfolio_id, since=since, until=until, limit=limit, sequences=sequence_rows)
        quality_block = quality(conn, portfolio_id, since=since, until=until, limit=limit, sequences=sequence_rows, theses=thesis_rows)
    deviation_block = deviations(sequence_rows)
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "portfolio_id": portfolio_id,
        "security_id": security_id,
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
        # v1.8.0: the depot strategy the decisions are reviewed against, and how the depot stands against it today (not for a single security)
        "strategy": _strategy(conn, portfolio_id) if security_id is None else None,
        "note": T("Der Review zeigt vorhandene Befunde; Performance, Kostenbasis und Cashflows stammen aus der Depot-Historie, Annahmen werden nicht automatisch bestätigt oder widerlegt."),
    }


def _strategy(conn: sqlite3.Connection, portfolio_id: Optional[int]) -> dict[str, Any]:
    import depot_strategy

    try:
        return {"strategy": depot_strategy.describe(conn, portfolio_id), "conformity": depot_strategy.conformity(conn, portfolio_id)}
    except Exception as exc:  # noqa: BLE001 - one block must not break the review
        return {"error": f"{type(exc).__name__}: {exc}"[:300]}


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
    parser.add_argument("--security-id", type=int, default=None)
    parser.add_argument("--limit", type=int, default=500, help="maximale Anzahl Wertpapiere je Block")
    args = parser.parse_args()

    import viper_reasoning

    conn = viper_reasoning.readonly(args.db_path, args.portfolio_id)  # the same read-only connection as investment_review.main
    try:
        result = cockpit(conn, args.portfolio_id, since=args.since, until=args.until, limit=args.limit, security_id=args.security_id)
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
