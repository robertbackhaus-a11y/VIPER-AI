# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM05: fachlich relevante Veränderungen als Anlass für eine Neubewertung kennzeichnen.

Ein Trigger ist eine festgestellte, fachlich relevante Veränderung gegenüber dem letzten
abgeschlossenen Analysestand.  Die Veränderung selbst wird von den bestehenden Monitor-Modulen
(IM01 thesis_monitor, IM02 fundamental_monitor, IM03 portfolio_monitor, IM04 event_monitor)
berechnet; dieses Modul entscheidet nur, ob eine Veränderung einen Anlass bildet, und weist ihr
einen Schwellwert aus :mod:`strategy_config` zu.

Keine neue Bewertungs- oder Reasoning-Engine, keine Hintergrund-Schleife, kein Scheduler:
Trigger werden nur auf Wunsch (CLI, Web-Endpunkt, Orchestrator-Lauf) berechnet.  Eine reine
tägliche Kurs-/Marktdatenaktualisierung erzeugt bewusst keinen Trigger.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from typing import Any, Iterable, Optional, Sequence

import event_monitor
import fundamental_monitor
import portfolio_monitor
import strategy_config
import thesis_monitor

#: Triggerarten und ihre Bedeutung.
KINDS: tuple[str, ...] = ("fundamental", "valuation", "thesis", "event", "exposure")

#: Thesis-Änderungen, die fachlich sind; ``market_data``/``news``/``events`` sind es hier nicht
#: (reine Marktdaten und Nachrichtenlage lösen keine Neubewertung aus).
SUBSTANTIVE_THESIS_KEYS: frozenset[str] = frozenset({"shares", "engine_action", "fundamentals", "valuation"})

_IMPORTANCE_RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}


def _rank(importance: Any) -> int:
    return _IMPORTANCE_RANK.get(str(importance or "").upper(), 0)


def _metric_trigger(row: dict[str, Any], threshold_pct: float, kind: str) -> Optional[dict[str, Any]]:
    """One changed fundamental/valuation metric above the relative threshold, or ``None``."""
    # Ein Anlass setzt einen dokumentierten Vorher-Wert voraus: ohne Vergleichsbasis ist eine
    # Veraenderung "neu bekannt", keine Veraenderung gegen den letzten Stand.
    if not row.get("changed"):
        return None
    before, after = row.get("before"), row.get("after")
    if before is None or after is None:
        return None
    delta_pct = row.get("delta_pct")
    relative = True if delta_pct is None else abs(float(delta_pct)) >= threshold_pct
    if not relative:
        return None
    return {
        "kind": kind,
        "subject": row.get("metric"),
        "before": before,
        "after": after,
        "delta": row.get("delta"),
        "delta_pct": delta_pct,
        "threshold_pct": threshold_pct,
        "note": f"{row.get('metric')} {before} -> {after}",
    }


def _thesis_triggers(row: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for change in row.get("changes") or []:
        if str(change.get("key")) not in SUBSTANTIVE_THESIS_KEYS:
            continue
        if change.get("before") is None:
            # kein dokumentierter Vorher-Wert (erster Analysestand): keine Veraenderung
            continue
        out.append({
            "kind": "thesis",
            "subject": change.get("key"),
            "before": change.get("before"),
            "after": change.get("after"),
            "delta": None,
            "delta_pct": None,
            "threshold_pct": None,
            "note": f"{change.get('key')}: {change.get('before')} -> {change.get('after')}",
        })
    return out


def _event_triggers(row: dict[str, Any], min_importance: str) -> list[dict[str, Any]]:
    if _rank(row.get("importance")) < _rank(min_importance):
        return []
    return [{
        "kind": "event",
        "subject": row.get("category") or row.get("event_id"),
        "before": None,
        "after": row.get("published_at") or row.get("event_date"),
        "delta": None,
        "delta_pct": None,
        "threshold_pct": None,
        "note": f"{row.get('importance')} {row.get('source_type')}: {row.get('headline')}",
    }]


def _weight_triggers(scope: dict[str, Any], threshold_pct: float) -> list[dict[str, Any]]:
    """Position weights that moved by at least ``threshold_pct`` percentage points."""
    out: list[dict[str, Any]] = []
    for row in scope.get("weights") or []:
        delta = row.get("delta")
        if not row.get("changed") or delta is None or abs(float(delta)) < threshold_pct:
            continue
        out.append({
            "kind": "exposure",
            "subject": row.get("key"),
            "before": row.get("before"),
            "after": row.get("after"),
            "delta": delta,
            "delta_pct": row.get("delta_pct"),
            "threshold_pct": threshold_pct,
            "note": f"{row.get('key')} Gewicht {row.get('before')} -> {row.get('after')}",
        })
    return out


def security_triggers(conn: sqlite3.Connection, security_id: int, *, since: Optional[str] = None,
                      until: Optional[str] = None, portfolio_id: Optional[int] = None,
                      config: Optional[strategy_config.StrategyConfig] = None,
                      thesis: Optional[dict[str, Any]] = None, fundamental: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """The triggers of one security against its last finished analysis (read-only).

    ``revaluate`` is true when at least one fachlich relevante Veränderung festgestellt wurde; eine
    reine Kurs-/Marktdatenaktualisierung bleibt ``revaluate: false``.  ``thesis`` / ``fundamental`` are the
    already computed IM01/IM02 comparisons of this security (the monitoring cockpit passes them on instead of
    having them computed a second time).
    """
    cfg = config or strategy_config.StrategyConfig()
    sid = int(security_id)
    triggers: list[dict[str, Any]] = []

    thesis = thesis if thesis is not None else thesis_monitor.compare_security(conn, sid)
    triggers.extend(_thesis_triggers(thesis))

    fundamental = fundamental if fundamental is not None else fundamental_monitor.compare_security(conn, sid)
    for row in fundamental.get("fundamental") or []:
        trigger = _metric_trigger(row, cfg.revaluation.fundamental_change_pct, "fundamental")
        if trigger:
            triggers.append(trigger)
    for row in fundamental.get("valuation") or []:
        trigger = _metric_trigger(row, cfg.revaluation.valuation_change_pct, "valuation")
        if trigger:
            triggers.append(trigger)

    for event in event_monitor.for_security(conn, sid, since=since, until=until):
        triggers.extend(_event_triggers(event, cfg.revaluation.event_min_importance))

    kinds = sorted({t["kind"] for t in triggers})
    return {
        "security_id": sid,
        "symbol": thesis.get("symbol") or fundamental.get("symbol"),
        "name": thesis.get("name") or fundamental.get("name"),
        "thesis_comparison": thesis.get("comparison"),
        "fundamental_comparison": fundamental.get("comparison"),
        "last_case": thesis.get("last_case"),
        "triggers": triggers,
        "kinds": kinds,
        "revaluate": bool(triggers),
        "note": ("fachlich relevante Veränderung: Neubewertung empfohlen" if triggers
                 else "keine fachlich relevante Veränderung (reine Daten-/Kursaktualisierung)"),
    }


def triggers(conn: sqlite3.Connection, *, portfolio_id: Optional[int] = None, since: Optional[str] = None,
             until: Optional[str] = None, config: Optional[strategy_config.StrategyConfig] = None,
             limit: int = 500, thesis_rows: Optional[Sequence[dict[str, Any]]] = None,
             fundamental_rows: Optional[Sequence[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """All securities with a revaluation trigger, ordered by symbol.

    ``thesis_rows`` / ``fundamental_rows`` are already computed results of ``thesis_monitor.compare_all`` /
    ``fundamental_monitor.compare_all`` for the same portfolio context; a security found there is not compared again."""
    theses = {int(r["security_id"]): r for r in thesis_rows or () if r.get("security_id") is not None}
    fundamentals = {int(r["security_id"]): r for r in fundamental_rows or () if r.get("security_id") is not None}
    cases = __import__("analysis_store").latest_per_security(conn, portfolio_id)
    rows = [security_triggers(conn, int(c["security_id"]), since=since, until=until, portfolio_id=portfolio_id, config=config,
                              thesis=theses.get(int(c["security_id"])), fundamental=fundamentals.get(int(c["security_id"])))
            for c in cases[: int(limit)]]
    return sorted([r for r in rows if r["revaluate"]], key=lambda r: (r["symbol"] or ""))


def exposure_triggers(conn: sqlite3.Connection, *, portfolio_id: Optional[int] = None,
                      reference_as_of: Optional[str] = None,
                      config: Optional[strategy_config.StrategyConfig] = None) -> list[dict[str, Any]]:
    """Position-weight changes above the configured threshold, per scope (IM03 comparison reused)."""
    cfg = config or strategy_config.StrategyConfig()
    comparison = portfolio_monitor.compare_all(conn, reference_as_of=reference_as_of, portfolio_id=portfolio_id)
    out: list[dict[str, Any]] = []
    for scope in comparison.get("scopes") or []:
        if not scope.get("has_reference"):
            continue
        for trigger in _weight_triggers(scope, cfg.revaluation.weight_change_pp):
            trigger["scope"] = scope.get("scope")
            trigger["scope_label"] = scope.get("scope_label")
            out.append(trigger)
    return out


def summary(conn: sqlite3.Connection, *, portfolio_id: Optional[int] = None, since: Optional[str] = None,
            until: Optional[str] = None, config: Optional[strategy_config.StrategyConfig] = None) -> dict[str, Any]:
    """Counts per trigger kind for the monitoring view."""
    return summarize(triggers(conn, portfolio_id=portfolio_id, since=since, until=until, config=config))


def summarize(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The counts of :func:`summary`, taken from already computed :func:`triggers` rows."""
    by_kind = {kind: 0 for kind in KINDS}
    for row in rows:
        for kind in row["kinds"]:
            by_kind[kind] = by_kind.get(kind, 0) + 1
    return {"securities": len(rows), "triggers": sum(len(r["triggers"]) for r in rows), "by_kind": by_kind}


def trigger_text(conn: sqlite3.Connection, security_id: int, *, since: Optional[str] = None,
                 until: Optional[str] = None, portfolio_id: Optional[int] = None,
                 config: Optional[strategy_config.StrategyConfig] = None) -> str:
    """The trigger label stored in ``analysis_case.trigger`` for a new case of this security."""
    found = security_triggers(conn, security_id, since=since, until=until, portfolio_id=portfolio_id, config=config)
    if not found["revaluate"]:
        return "manual"
    kinds = "+".join(found["kinds"])
    first = found["triggers"][0]["note"]
    return f"revaluation:{kinds} ({first})"


def _default_db() -> str:
    import runtime_paths
    return runtime_paths.default_db_path()


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="IM05: Neubewertungs-Trigger je Wertpapier (read-only)")
    parser.add_argument("--db-path", default=_default_db())
    parser.add_argument("--portfolio-id", type=int)
    parser.add_argument("--since")
    parser.add_argument("--until")
    parser.add_argument("--symbol", action="append")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args(list(argv) if argv is not None else None)
    import viper_reasoning
    conn = viper_reasoning.readonly(args.db_path, args.portfolio_id)
    try:
        rows = triggers(conn, portfolio_id=args.portfolio_id, since=args.since, until=args.until, limit=args.limit)
        if args.symbol:
            wanted = {str(s).upper() for s in args.symbol}
            rows = [r for r in rows if str(r["symbol"] or "").upper() in wanted]
        if args.json:
            print(json.dumps(rows, sort_keys=True, indent=2, default=str))
            return 0
        print(f"Neubewertungs-Trigger: {len(rows)} Wertpapiere")
        for row in rows:
            print(f"- {row['symbol'] or row['security_id']}: {row['note']} [{'+'.join(row['kinds'])}]")
            for trigger in row["triggers"][:10]:
                print(f"    {trigger['kind']} {trigger['subject']}: {trigger['note']}")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
