# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""RS03 stress scenarios: freely configurable price, sector, single-name and FX shocks.

A scenario is a pure simulation.  It never writes holdings, transactions, cash or any database
row: the shocks are applied to an in-memory copy of the portfolio context and the resulting
state is valued with the existing composition machinery (``portfolio_construction``), so the
findings, the strategy limits and the sector overview are the same calculations the rest of the
application uses -- there is no second risk or valuation engine here.

Shock kinds

* ``market_pct``    -- every equity position moves by this percentage (e.g. -20 for the whole market).
* ``sector_pct``    -- ``{sector label: pct}``, applied to the positions (and ETF constituents) of that sector.
                       Labels are matched exactly (case-insensitive): the sector labels of the held
                       securities and the GICS sectors of the ETF look-through data (``available_sectors``).
* ``symbol_pct``    -- ``{symbol: pct}``, a single name, held directly or inside an ETF.
* ``fx_pct``        -- ``{currency: pct}``, e.g. ``{"USD": -10}`` = the US dollar loses 10 % against the EUR.

The price shocks of one security multiply: ``(1 + market) * (1 + sector) * (1 + single name)``; the FX
shock multiplies on top for a position quoted in that currency (quote currency of the position).

ETF look-through: an ETF with holdings data moves by the weighted shocks of its equity constituents,
``1 + sum_c w_c * (f_c - 1)``; its non-equity part is not shocked.  A constituent is matched to a sector
by its GICS sector and, where it is a security VIPER knows, by that security's own sector label; to a
single-name shock by its ticker or the matched security's symbol.  The constituents are *not* added as
extra positions and a directly held company keeps its own position, so every euro is shocked exactly
once.  An ETF without holdings data stays one block (market shock in full, sector shock by its own label)
and the result says so.
"""
from __future__ import annotations

import sqlite3
from dataclasses import replace
from typing import Any, Iterable, Mapping, Optional, Sequence

import analysis_engine
import depot_strategy
import effective_exposure
import portfolio_construction
import portfolio_scope
from engine_i18n import T

SIMULATION = True  # a scenario changes nothing that is stored
MAX_SCENARIOS = 12
MIN_PCT, MAX_PCT = -99.0, 500.0

_TECH = {"SEMICONDUCTORS": -30.0, "TECH_HARDWARE": -30.0, "SOFTWARE_AI": -30.0, "INFORMATION TECHNOLOGY": -30.0}

# Named examples from the milestone description; the user may pass any subset or own shocks.
PRESETS: dict[str, dict[str, Any]] = {
    "MARKET_EQUITY_-20": {"name": "Gesamtaktienmarkt -20 %", "market_pct": -20.0},
    "TECH_SECTOR_-30": {"name": "Technologiesektor -30 %", "sector_pct": dict(_TECH)},
    "SINGLE_NAME_-40": {"name": "Einzelwert NVDA -40 %", "symbol_pct": {"NVDA": -40.0}},
    "USD_-10": {"name": "USD -10 % gegenüber EUR", "fx_pct": {"USD": -10.0}},
    "COMBINED": {"name": "Kombiniert: Markt -20 %, Tech -30 %, USD -10 %",
                 "market_pct": -20.0, "sector_pct": dict(_TECH), "fx_pct": {"USD": -10.0}},
}


def _num(value: Any) -> Optional[float]:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out and out not in (float("inf"), float("-inf")) else None


def _checked(value: Any, what: str) -> Optional[float]:
    number = _num(value)
    if number is None:
        return None
    if not MIN_PCT <= number <= MAX_PCT:
        raise ValueError(T("{0}: {1} % liegt außerhalb von {2} bis {3} %", what, number, f"{MIN_PCT:g}", f"{MAX_PCT:g}"))
    return number


def normalize_shock(scenario: Mapping[str, Any]) -> dict[str, Any]:
    """Clean one user scenario: percentages as floats in ``MIN_PCT..MAX_PCT``, mappings keyed by upper-case label/symbol/currency."""
    out: dict[str, Any] = {"name": T(str(scenario.get("name") or "Szenario"))[:80]}
    market = _checked(scenario.get("market_pct"), "Gesamtmarkt")
    if market is not None:
        out["market_pct"] = market
    for key in ("sector_pct", "symbol_pct", "fx_pct"):
        cleaned = {}
        for k, v in dict(scenario.get(key) or {}).items():
            number = _checked(v, str(k))
            if number is not None and str(k).strip():
                cleaned[str(k).strip().upper()] = number
        if cleaned:
            out[key] = cleaned
    return out


def _sector_labels(base_composition: Mapping[str, Any]) -> dict[int, str]:
    """security_id -> sector label of the composition's own holdings, so a sector shock matches the real labels."""
    labels: dict[int, str] = {}
    for row in base_composition.get("holdings", []) or []:
        sid = row.get("security_id")
        label = row.get("sector")
        if sid is not None and label:
            labels[int(sid)] = str(label)
    return labels


def _lookthrough(conn: sqlite3.Connection, *, as_of: Optional[str], universe_dir: Optional[Any], context: Any,
                 sector_of: Mapping[int, str]) -> tuple[dict[int, dict[str, Any]], list[str]]:
    """security_id of an ETF -> its equity constituents (weight 0..1, sector labels, symbols), from the existing look-through data."""
    try:
        exposure = effective_exposure.build_effective_exposure(conn, as_of=as_of, universe_dir=universe_dir,
                                                               context=context, with_companies=True)
    except Exception as exc:  # noqa: BLE001 - the scenario still runs, the ETFs stay blocks, and the result says why
        return {}, [T("LOOKTHROUGH_UNAVAILABLE: {0}: {1}; ETFs bleiben ein Block", type(exc).__name__, exc)]
    warnings = [str(w) for w in exposure.get("warnings") or [] if str(w).startswith("HOLDINGS_")]
    symbols = {int(r[0]): str(r[1] or "").upper() for r in conn.execute("SELECT id, symbol FROM security")}
    out: dict[int, dict[str, Any]] = {}
    for report in exposure.get("etfs") or []:
        if report.get("security_id") is not None and _num(report.get("equity_weight_pct")) is not None:
            out[int(report["security_id"])] = {"equity_weight": _num(report["equity_weight_pct"]) / 100.0, "constituents": [], "gics": set()}
    for company in exposure.get("companies") or []:
        ids = [int(s) for s in company.get("security_ids") or []]
        names = {str(company.get("ticker") or "").upper()} | {symbols.get(s, "") for s in ids}
        own_labels = {str(sector_of[s]).upper() for s in ids if s in sector_of}
        for contributor in company.get("contributors") or []:
            etf = out.get(int(contributor.get("etf_security_id") or -1))
            weight = _num(contributor.get("weight_in_etf_pct"))
            if etf is None or weight is None:
                continue
            labels = set(own_labels)
            if contributor.get("gics_sector"):
                labels.add(str(contributor["gics_sector"]).upper())
                etf["gics"].add(str(contributor["gics_sector"]))
            etf["constituents"].append({"weight": weight / 100.0, "labels": labels - {""}, "symbols": names - {"", "-"}})
    return out, warnings


def _hit(patterns: Mapping[str, float], keys: Iterable[str]) -> Optional[float]:
    """The shock percentage for the first-matching keys (exact, case-insensitive); the strongest one when several match."""
    hits = [float(patterns[k]) for k in {str(k).upper() for k in keys} if k in patterns]
    return max(hits, key=abs) if hits else None


def _price_factor(scenario: Mapping[str, Any], labels: Iterable[str], symbols: Iterable[str]) -> float:
    factor = 1.0
    market = _num(scenario.get("market_pct"))
    if market is not None:
        factor *= 1.0 + market / 100.0
    for key, keys in (("sector_pct", labels), ("symbol_pct", symbols)):
        hit = _hit(scenario.get(key) or {}, keys)
        if hit is not None:
            factor *= 1.0 + hit / 100.0
    return factor


def _etf_factor(scenario: Mapping[str, Any], etf: Mapping[str, Any]) -> float:
    """``1 + sum_c w_c * (f_c - 1)`` over the equity constituents; the rest of the fund is not shocked."""
    return 1.0 + sum(c["weight"] * (_price_factor(scenario, c["labels"], c["symbols"]) - 1.0) for c in etf["constituents"])


def shock_context(context: Any, scenario: Mapping[str, Any], *, sector_of: Optional[Mapping[int, str]] = None,
                  lookthrough: Optional[Mapping[int, Mapping[str, Any]]] = None,
                  etf_equity: Optional[Mapping[int, float]] = None) -> Any:
    """An in-memory copy of ``context`` whose exposures carry the shocked values.  Nothing is stored.

    ``lookthrough`` (see :func:`_lookthrough`) moves an ETF by its constituents; ``etf_equity`` (security_id -> equity
    share) is the simpler form without constituents: the ETF's own shock scaled by its equity share."""
    scenario = normalize_shock(scenario)
    sector_of = dict(sector_of or {})
    lookthrough = dict(lookthrough or {})
    etf_equity = dict(etf_equity or {})
    fx_pct: Mapping[str, float] = scenario.get("fx_pct") or {}
    if all(scenario.get(k) is None for k in ("market_pct", "sector_pct", "symbol_pct", "fx_pct")):
        return context

    exposures = []
    for exposure in context.exposures:
        quantity = _num(exposure.quantity)
        value = _num(exposure.market_value_eur)
        if quantity is None or quantity <= 0 or value is None:
            exposures.append(exposure)
            continue
        sid = int(exposure.security_id)
        etf = lookthrough.get(sid)
        if etf is not None and etf["constituents"]:
            price_factor = _etf_factor(scenario, etf)
        else:
            price_factor = _price_factor(scenario, [sector_of.get(sid, "")], [str(exposure.symbol or "")])
            if price_factor != 1.0 and sid in etf_equity:
                price_factor = 1.0 + (price_factor - 1.0) * etf_equity[sid]
        currency = str(exposure.market_price_currency or "").upper()
        fx_factor = 1.0 + float(fx_pct[currency]) / 100.0 if currency in fx_pct else 1.0
        factor = price_factor * fx_factor
        if factor == 1.0:
            exposures.append(exposure)
            continue
        exposures.append(replace(exposure, market_value_eur=value * factor,
                                 market_price_eur=(exposure.market_price_eur * factor
                                                   if _num(exposure.market_price_eur) is not None else None),
                                 market_price_native=(exposure.market_price_native * price_factor
                                                      if _num(exposure.market_price_native) is not None else None)))
    total = sum(float(e.market_value_eur or 0.0) for e in exposures if _num(e.quantity) and float(e.quantity) > 0)
    swing = sum(float(e.market_value_eur or 0.0) for e in exposures
                if _num(e.quantity) and float(e.quantity) > 0 and str(getattr(e.strategy, "value", e.strategy)) == "swing")
    long_term = total - swing
    return replace(context, exposures=tuple(exposures), total_market_value=total,
                   swing_market_value=swing, long_term_market_value=long_term,
                   swing_weight_pct=(swing / total * 100.0 if total else None),
                   long_term_weight_pct=(long_term / total * 100.0 if total else None))


def _positions(base: Mapping[str, Any], scenario: Mapping[str, Any], currency_of: Mapping[int, str],
               method_of: Mapping[int, str]) -> list[dict[str, Any]]:
    """Per position: value before/after the shock, the change and its share of the total change."""
    base_rows = {int(r["security_id"]): r for r in base.get("holdings", []) or [] if r.get("security_id") is not None}
    rows: list[dict[str, Any]] = []
    for row in scenario.get("holdings", []) or []:
        sid = int(row["security_id"])
        before = base_rows.get(sid, {})
        value = _num(row.get("market_value_eur")) or 0.0
        previous = _num(before.get("market_value_eur")) or 0.0
        rows.append({"security_id": sid, "symbol": row.get("symbol"), "name": row.get("name"),
                     "currency": currency_of.get(sid), "method": method_of.get(sid, "direkt"),
                     "strategy": row.get("strategy"), "sector": row.get("sector"),
                     "base_value_eur": previous, "scenario_value_eur": value,
                     "change_eur": value - previous,
                     "change_pct": ((value - previous) / previous * 100.0 if previous else None),
                     "base_weight_pct": before.get("weight_pct"), "scenario_weight_pct": row.get("weight_pct"),
                     "weight_change_pp": ((row.get("weight_pct") or 0.0) - (before.get("weight_pct") or 0.0))
                     if before.get("weight_pct") is not None and row.get("weight_pct") is not None else None})
    total_change = sum(r["change_eur"] for r in rows)
    for row in rows:
        row["contribution_to_change_pct"] = (row["change_eur"] / total_change * 100.0 if total_change else None)
    rows.sort(key=lambda r: r["change_eur"])
    return rows


def _allocation(base: Mapping[str, Any], scenario: Mapping[str, Any]) -> dict[str, Any]:
    """How the weights of the invested value change: strategy split and sectors."""
    def strategy_split(composition: Mapping[str, Any]) -> dict[str, float]:
        block = composition.get("allocation") or {}
        return {k: _num(block.get(f"{k}_weight_pct")) for k in ("long_term", "swing")
                if _num(block.get(f"{k}_weight_pct")) is not None}

    def by_label(composition: Mapping[str, Any]) -> dict[str, float]:
        out: dict[str, float] = {}
        for group in (composition.get("sectors") or {}).get("groups") or []:
            value = _num(group.get("weight_pct"))
            if value is not None:
                out[str(group.get("label") or "?")] = value
        return out

    result: dict[str, Any] = {}
    for name, fn in (("strategy", strategy_split), ("sectors", by_label)):
        before, after = fn(base), fn(scenario)
        result[name] = {"base": before, "scenario": after,
                        "difference_pp": {k: round(after.get(k, 0.0) - before.get(k, 0.0), 6)
                                          for k in sorted(set(before) | set(after))}}
    return result


def _finding_text(finding: Mapping[str, Any]) -> dict[str, Any]:
    return {k: finding.get(k) for k in ("code", "subject", "value_pct", "limit_pct", "severity") if k in finding}


def run_scenario(conn: sqlite3.Connection, scenario: Mapping[str, Any], *, portfolio_id: Optional[int] = None,
                 as_of: Optional[str] = None, config: Optional[Any] = None, universe_dir: Optional[Any] = None) -> dict[str, Any]:
    scenario = normalize_shock(scenario)
    resolved = portfolio_scope.parse_portfolio_id(portfolio_id)
    with portfolio_scope.scoped(conn, resolved):
        cfg = config or depot_strategy.config_for(conn)  # after scoping: the limits of the depot that is simulated
        context = analysis_engine.build_portfolio_context(as_of=as_of, connection=conn)
        base = portfolio_construction.build_composition(conn, as_of=as_of, context=context, config=cfg,
                                                         universe_dir=universe_dir)
        sector_of = _sector_labels(base)
        lookthrough, warnings = _lookthrough(conn, as_of=as_of, universe_dir=universe_dir, context=context, sector_of=sector_of)
        shocked = shock_context(context, scenario, sector_of=sector_of, lookthrough=lookthrough)
        # the existing scenario logic evaluates the shocked state and diffs the findings against the base
        evaluated = portfolio_construction.build_scenario(conn, [], as_of=as_of, config=cfg, base=base,
                                                          context=shocked, name=str(scenario.get("name") or T("Szenario")),
                                                          universe_dir=universe_dir)
        composition = evaluated["composition"]
        base_total = _num(base.get("totals", {}).get("invested_value_eur")) or 0.0
        scenario_total = _num(composition.get("totals", {}).get("invested_value_eur")) or 0.0
        currency_of = {int(e.security_id): str(getattr(e, "market_price_currency", "") or "").upper() for e in shocked.exposures}
        etf_ids = {int(r["security_id"]) for r in base.get("holdings", []) or []
                   if str(r.get("asset_type") or "").lower() == "etf" and r.get("security_id") is not None}
        method_of = {sid: (T("Look-through") if lookthrough.get(sid, {}).get("constituents") else T("ETF als Block")) for sid in etf_ids}
        blocks = sorted(str(r.get("symbol")) for r in base.get("holdings", []) or [] if method_of.get(int(r.get("security_id") or -1)) == T("ETF als Block"))
        if blocks:
            warnings.append(T("ETF ohne Look-through-Daten, als Block geschockt: ") + ", ".join(blocks))
        positions = _positions(base, composition, currency_of, method_of)
        change = scenario_total - base_total
        return {
            "simulation": SIMULATION, "name": scenario.get("name"), "shocks": scenario,
            "scope": {"portfolio_id": resolved, "label": portfolio_scope.label(conn, resolved)},
            "as_of": str(context.evaluation_as_of)[:10],
            "value_basis": T("investierter Marktwert ohne Cash"),
            "base": {"total_market_value_eur": base_total, "positions": len(base.get("holdings", []) or [])},
            "scenario": {"total_market_value_eur": scenario_total, "positions": len(composition.get("holdings", []) or [])},
            "value_change_eur": change, "value_change_pct": (change / base_total * 100.0 if base_total else None),
            "positions": positions, "allocation": _allocation(base, composition),
            "strategy_limits": {"base_findings": [_finding_text(f) for f in base.get("findings", []) or []],
                                "scenario_findings": [_finding_text(f) for f in composition.get("findings", []) or []],
                                "new_findings": [_finding_text(f) for f in evaluated.get("new_findings") or []],
                                "resolved_findings": [_finding_text(f) for f in evaluated.get("resolved_findings") or []]},
            "fx": _fx_rows(scenario, positions),
            "available_sectors": sorted(set(sector_of.values()) | {g for etf in lookthrough.values() for g in etf["gics"]}),
            "warnings": list(dict.fromkeys(warnings + [str(w) for w in composition.get("warnings", []) or []])),
        }


def _fx_rows(scenario: Mapping[str, Any], positions: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The FX shocks that were applied, with the positions of the shocked quote currency."""
    rows = []
    for currency, pct in sorted((scenario.get("fx_pct") or {}).items()):
        affected = [r for r in positions if str(r.get("currency") or "").upper() == currency]
        rows.append({"currency": currency, "shock_pct": float(pct), "eur_factor": 1.0 + float(pct) / 100.0,
                     "positions": len(affected), "value_change_eur": sum(r["change_eur"] for r in affected)})
    return rows


def stress_scenarios(conn: sqlite3.Connection, scenarios: Sequence[Mapping[str, Any]], *,
                     portfolio_id: Optional[int] = None, as_of: Optional[str] = None,
                     config: Optional[Any] = None, universe_dir: Optional[Any] = None) -> dict[str, Any]:
    """Several scenarios side by side, in the given order.  No ranking, no persistence."""
    if len(scenarios) > MAX_SCENARIOS:
        raise ValueError(T("höchstens {0} Szenarien", MAX_SCENARIOS))
    resolved = portfolio_scope.parse_portfolio_id(portfolio_id)
    results = [run_scenario(conn, s, portfolio_id=resolved, as_of=as_of, config=config, universe_dir=universe_dir)
               for s in scenarios]
    return {"simulation": SIMULATION, "scenarios": results,
            "comparison": [{"name": r["name"], "total_market_value_eur": r["scenario"]["total_market_value_eur"],
                            "value_change_eur": r["value_change_eur"], "value_change_pct": r["value_change_pct"],
                            "new_findings": len(r["strategy_limits"]["new_findings"])} for r in results]}


def preset_scenarios(conn: Optional[sqlite3.Connection] = None, names: Optional[Iterable[str]] = None) -> list[dict[str, Any]]:
    """The named example scenarios; ``names`` selects them, ``None`` returns all of them."""
    keys = list(names) if names else list(PRESETS)
    unknown = [key for key in keys if key not in PRESETS]
    if unknown:
        raise ValueError(T("unbekannte Szenarien: {0} (vorhanden: {1})", ', '.join(unknown), ', '.join(PRESETS)))
    return [dict(PRESETS[key], key=key) for key in keys]


__all__ = ["PRESETS", "SIMULATION", "MAX_SCENARIOS", "normalize_shock", "shock_context", "run_scenario",
           "stress_scenarios", "preset_scenarios"]
