# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM02: what changed in the fundamentals and the valuation of one security since the last finished analysis.

Deterministic and read-only.  Two stands of the same security are put side by side:

* **reference** - ``analysis_engine.build_analysis_snapshot`` as it was on the ``data_as_of`` date of the newest
  **finished** ``analysis_case`` (``analysis_store.latest_per_security`` / ``list_cases``), i.e. the data the last
  investment decision was made on;
* **current** - the same snapshot built for today.

Both stands come from the engine, so the definitions of margins, growth rates, net debt, shares and multiples are the
ones ``analysis_engine`` already uses - nothing is recomputed here.  A metric is reported as ``before`` / ``after`` /
``delta`` / ``delta_pct`` / ``changed`` / ``comparable``; a delta is only marked ``comparable`` when both stands share the
same reporting currency and the same period basis (``period_type`` + ``period_end`` for the fundamentals, ``ttm_period_end``
for the multiples), otherwise the change of basis is listed in ``basis_notes`` and the row is flagged.  The publication date,
the retrieval time and the engine's data quality travel with the comparison.

No new table, no score, no LLM call, no write.
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any, Optional

import analysis_engine
import analysis_store
import runtime_paths
import thesis_monitor
import valuation_metrics
import viper_reasoning

# The fundamental metrics that are reported - all of them fields of analysis_contracts.FundamentalAnalysis, i.e. the
# engine's own definitions.  Basis fields decide whether two stands are comparable at all.
FUNDAMENTAL_METRICS = (
    "revenue",
    "net_income",
    "operating_cash_flow",
    "free_cash_flow",
    "cash",
    "total_debt",
    "net_debt",
    "gross_margin_pct",
    "net_margin_pct",
    "operating_margin_pct",
    "fcf_margin_pct",
    "cash_conversion_pct",
    "roe_pct",
    "revenue_yoy_growth_pct",
    "net_income_yoy_growth_pct",
    "shares_outstanding",
    "shares_change_pct",
)
FUNDAMENTAL_BASIS = ("currency", "period_type", "period_end")
# The valuation metrics: the engine's multiples (valuation_metrics.MULTIPLES) plus the two size measures.
VALUATION_METRICS = tuple(valuation_metrics.MULTIPLES) + ("market_cap", "enterprise_value")
VALUATION_BASIS = ("currency", "ttm_period_end")


def _number(value: Any) -> Optional[float]:
    """A comparable number: a real value rounded, everything else ``None``."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 6)
    return None


def _text(value: Any) -> Optional[str]:
    return None if value is None else str(value)


def _basis(block: dict[str, Any], fields: tuple[str, ...]) -> dict[str, Optional[str]]:
    return {field: _text(block.get(field)) for field in fields}


def _basis_notes(before: dict[str, Any], after: dict[str, Any], fields: tuple[str, ...],
                 labels: dict[str, str]) -> list[str]:
    """Why the two stands are not on the same basis (empty when they are)."""
    old, new = _basis(before, fields), _basis(after, fields)
    out: list[str] = []
    for field in fields:
        if old.get(field) and new.get(field) and old[field] != new[field]:
            out.append(f"{labels.get(field, field)} gewechselt: {old[field]} -> {new[field]}")
    return out


def _comparable(before: dict[str, Any], after: dict[str, Any], fields: tuple[str, ...]) -> bool:
    old, new = _basis(before, fields), _basis(after, fields)
    return bool(before) and all(old.get(field) is not None and old[field] == new[field] for field in fields)


def compare_metrics(before: Optional[dict[str, Any]], after: dict[str, Any], keys: tuple[str, ...],
                    basis_fields: tuple[str, ...]) -> list[dict[str, Any]]:
    """Per metric: the value of the reference stand, of today, the difference and whether the two are comparable at all."""
    before = before or {}
    basis_ok = _comparable(before, after, basis_fields)
    rows: list[dict[str, Any]] = []
    for key in keys:
        old, new = _number(before.get(key)), _number(after.get(key))
        delta = None if old is None or new is None else round(new - old, 6)
        delta_pct = None
        if delta is not None and old not in (None, 0.0):
            delta_pct = round(100.0 * delta / abs(old), 4)
        rows.append({
            "metric": key,
            "before": old,
            "after": new,
            "delta": delta,
            "delta_pct": delta_pct,
            "changed": old != new,
            "comparable": basis_ok and old is not None and new is not None,
        })
    return rows


def classify(rows: list[dict[str, Any]], basis_notes: list[str]) -> str:
    """``no_reference`` / ``not_comparable`` / ``changed`` / ``unchanged`` for one security."""
    if not rows:
        return "no_reference"
    if any(r["changed"] for r in rows):
        return "not_comparable" if basis_notes else "changed"
    return "unchanged"


def _reference_date(conn: sqlite3.Connection, security_id: int) -> Optional[str]:
    """The ``data_as_of`` date of the newest finished case of the security (``thesis_monitor.FINISHED``), or ``None``."""
    for case in analysis_store.list_cases(conn, security_id, limit=50):
        if case.get("status") in thesis_monitor.FINISHED:
            return _text(case.get("data_as_of"))
    return None


def _flat_fundamental(block: Any) -> dict[str, Any]:
    """The reported fundamental block as a plain dict (the engine's own numbers plus its basis)."""
    data = {key: getattr(block, key) for key in FUNDAMENTAL_METRICS}
    data.update(period_end=block.period_end, period_type=block.period_type, currency=block.currency,
                publication_date=block.publication_date, retrieved_at=block.retrieved_at, source=block.source)
    return data


def _flat_valuation(block: Any) -> dict[str, Any]:
    data = {key: getattr(block, key) for key in VALUATION_METRICS}
    data.update(currency=block.currency, ttm_period_end=block.ttm_period_end, metrics_as_of=block.metrics_as_of)
    return data


def compare_security(conn: sqlite3.Connection, security_id: int, today: Optional[date] = None) -> dict[str, Any]:
    """Today's fundamentals and valuation of one security against the last finished analysis (read-only)."""
    sid = int(security_id)
    reference_date = _reference_date(conn, sid)
    current_snapshot = analysis_engine.build_analysis_snapshot(sid, None if today is None else str(today), connection=conn)
    reference_snapshot = (analysis_engine.build_analysis_snapshot(sid, reference_date, connection=conn)
                         if reference_date else None)

    before_fundamental = _flat_fundamental(reference_snapshot.fundamental) if reference_snapshot else {}
    after_fundamental = _flat_fundamental(current_snapshot.fundamental)
    before_valuation = _flat_valuation(reference_snapshot.valuation) if reference_snapshot else {}
    after_valuation = _flat_valuation(current_snapshot.valuation)

    fundamental_rows = compare_metrics(before_fundamental, after_fundamental, FUNDAMENTAL_METRICS, FUNDAMENTAL_BASIS)
    valuation_rows = compare_metrics(before_valuation, after_valuation, VALUATION_METRICS, VALUATION_BASIS)
    notes = _basis_notes(before_fundamental, after_fundamental, FUNDAMENTAL_BASIS,
                         {"currency": "Waehrung", "period_type": "Periodenart", "period_end": "Periodenende"})
    notes += _basis_notes(before_valuation, after_valuation, VALUATION_BASIS,
                          {"currency": "Waehrung", "ttm_period_end": "TTM-Fenster"})
    comparison = classify(fundamental_rows + valuation_rows, notes)

    fundamentals_row = _fundamentals_row(conn, sid, None if today is None else str(today))
    return {
        "security_id": sid,
        "symbol": current_snapshot.symbol,
        "name": current_snapshot.name,
        "comparison": comparison,
        "reference": {"data_as_of": reference_date} if reference_date else None,
        "current": {
            "as_of": current_snapshot.as_of,
            "fundamental_period_end": current_snapshot.fundamental.period_end,
            "fundamental_period_type": current_snapshot.fundamental.period_type,
            "fundamental_currency": current_snapshot.fundamental.currency,
            "valuation_metrics_as_of": current_snapshot.valuation.metrics_as_of,
            "valuation_ttm_period_end": current_snapshot.valuation.ttm_period_end,
            "valuation_currency": current_snapshot.valuation.currency,
        },
        "fundamental": fundamental_rows,
        "valuation": valuation_rows,
        "basis_notes": notes,
        "quality": {
            "fundamental": current_snapshot.fundamental.quality.status.value if current_snapshot.fundamental.quality else None,
            "fundamental_details": list(current_snapshot.fundamental.quality.details) if current_snapshot.fundamental.quality else [],
            "valuation": current_snapshot.valuation.quality.status.value if current_snapshot.valuation.quality else None,
            "valuation_details": list(current_snapshot.valuation.quality.details) if current_snapshot.valuation.quality else [],
            "publication_date": current_snapshot.fundamental.publication_date,
            "retrieved_at": current_snapshot.fundamental.retrieved_at,
            "source": current_snapshot.fundamental.source,
            "shares_conflict": valuation_metrics.shares_conflict(fundamentals_row),
        },
        "note": ("Kennzahlen geaendert seit dem letzten Analysestand" if comparison == "changed"
                 else "Veranderung, aber nicht wie vergleichbar (Basis gewechselt)" if comparison == "not_comparable"
                 else "unverandert gegenueber dem letzten Analysestand" if comparison == "unchanged"
                 else "kein abgeschlossener Analysefall als Referenzstand"),
    }


def _fundamentals_row(conn: sqlite3.Connection, security_id: int, as_of: str) -> Optional[sqlite3.Row]:
    """The newest fundamentals row visible on ``as_of`` (the row ``valuation_metrics.shares_conflict`` judges)."""
    previous = conn.row_factory
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(
            "SELECT * FROM fundamentals WHERE security_id = ? AND period_end <= ?"
            " AND ((filing_date IS NOT NULL AND filing_date <= ?)"
            " OR (filing_date IS NULL AND fetched_at IS NOT NULL AND substr(fetched_at, 1, 10) <= ?))"
            " ORDER BY period_end DESC, filing_date DESC, id DESC LIMIT 1",
            (int(security_id), as_of, as_of, as_of),
        ).fetchone()
    finally:
        conn.row_factory = previous


def compare_all(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, today: Optional[date] = None,
                limit: int = 500) -> list[dict[str, Any]]:
    """Every security with a finished case, ordered by symbol; ``portfolio_id`` restricts the reference stand to that context."""
    cases = analysis_store.latest_per_security(conn, portfolio_id)
    rows = [compare_security(conn, int(c["security_id"]), today) for c in cases[: int(limit)]]
    return sorted(rows, key=lambda r: (r["symbol"] or ""))


def main() -> int:
    parser = argparse.ArgumentParser(description="IM02: Fundamental- und Bewertungswerte je Wertpapier gegen den letzten Analysestand (read-only)")
    parser.add_argument("--db-path", "--db", dest="db_path", type=Path, default=runtime_paths.default_db_path())
    parser.add_argument("--portfolio-id", type=int, default=None, help="Portfolio-Kontext des Referenzstands (ohne = Gesamt)")
    parser.add_argument("--symbol", action="append", default=None, help="nur dieses Wertpapier (mehrfach moeglich)")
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
        ref = r["reference"] or {}
        print(f"{r['symbol'] or '?'}\t{r['comparison']}\tReferenzstand {ref.get('data_as_of', '-')}\t"
              f"Periode {r['current']['fundamental_period_end'] or '-'} ({r['current']['fundamental_period_type'] or '-'})\t"
              f"{r['note']}")
        for note in r["basis_notes"]:
            print(f"    Hinweis: {note}")
        for group in ("fundamental", "valuation"):
            for row in r[group]:
                if row["changed"]:
                    flag = "" if row["comparable"] else " [nicht wie vergleichbar]"
                    delta = "" if row["delta"] is None else f" ({row['delta']:+g})"
                    print(f"    {row['metric']}: {row['before']} -> {row['after']}{delta}{flag}")
        quality = r["quality"]
        if quality["shares_conflict"]:
            print(f"    Aktienanzahl-Konflikt: {quality['shares_conflict']}")
    print(f"{len(rows)} Wertpapiere")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
