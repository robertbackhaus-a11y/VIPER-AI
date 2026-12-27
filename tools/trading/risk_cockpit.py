# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""RS05: the payload of the risk cockpit in one read-only call.

Composes the three existing modules -- :mod:`portfolio_risk_profile` (risk profile, risk contributions, currency, strategy),
:mod:`portfolio_stress` (preset and freely configured scenarios, simulation only) and :mod:`historical_stress_phases` (the
preset phases and one free window) -- for one depot or the total.  Nothing is computed here; :func:`compact` only selects and
rounds, so the answer of the MCP tool stays well below the size limit of a chat tool result.  ``detail=True`` returns every
row (the web page uses it).
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any, Iterable, Optional

import historical_stress_phases
import portfolio_risk_profile
import portfolio_scope
import portfolio_stress

TOP = 5


def parse_scenarios(value: Any) -> list[dict[str, Any]]:
    """Own scenarios as a JSON text or a list of mappings (``name``, ``market_pct``, ``sector_pct``, ``symbol_pct``, ``fx_pct``)."""
    if value in (None, "", []):
        return []
    items = json.loads(value) if isinstance(value, str) else value
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValueError("scenarios: eine Liste von Szenarien erwartet")
    out = [portfolio_stress.normalize_shock(item) for item in items]
    return [s for s in out if any(k in s for k in ("market_pct", "sector_pct", "symbol_pct", "fx_pct"))]


def build(conn: sqlite3.Connection, portfolio_id: Any = None, *, preset_names: Optional[Iterable[str]] = None,
          scenarios: Any = None, phase_start: Optional[str] = None, phase_end: Optional[str] = None,
          as_of: Optional[str] = None, detail: bool = False) -> dict[str, Any]:
    pid = portfolio_scope.parse_portfolio_id(portfolio_id)
    names = [n for n in (preset_names or []) if n]
    chosen = portfolio_stress.preset_scenarios(conn, names or None) + parse_scenarios(scenarios)
    if len(chosen) > portfolio_stress.MAX_SCENARIOS:
        raise ValueError(f"höchstens {portfolio_stress.MAX_SCENARIOS} Szenarien (Vorlagen und eigene zusammen)")
    phases = [dict(p) for p in historical_stress_phases.PHASE_PRESETS]
    if phase_start or phase_end:
        window = historical_stress_phases.phase_window(str(phase_start or ""), str(phase_end or ""))
        phases.append({"key": "frei", "label": "Freier Zeitraum", **window})
    payload = {
        "ok": True, "operation": "get_risk_scenarios", "simulation": True, "detail": bool(detail),
        "portfolio_id": pid, "scope": portfolio_scope.label(conn, pid), "preset_keys": list(portfolio_stress.PRESETS),
        "profile": portfolio_risk_profile.build_risk_profile(conn, pid, as_of=as_of),
        "scenarios": portfolio_stress.stress_scenarios(conn, chosen, portfolio_id=pid, as_of=as_of),
        "phases": historical_stress_phases.stress_phases(conn, pid, phases=phases),
    }
    return payload if detail else compact(payload)


def _r(value: Any, digits: int = 2) -> Any:
    return round(value, digits) if isinstance(value, float) else value


def _pick(row: Optional[dict[str, Any]], keys: Iterable[str]) -> dict[str, Any]:
    row = row or {}
    return {k: _r(row.get(k)) for k in keys if row.get(k) is not None}


def compact(payload: dict[str, Any]) -> dict[str, Any]:
    """The aggregates of :func:`build`: every headline figure, the risk contribution per position, the largest scenario effects
    per scenario and the coverage counts per phase.  Correlation pairs, all scenario rows and the coverage per position stay
    in ``detail=True``."""
    profile = payload.get("profile") or {}
    concentration = profile.get("concentration") or {}
    contributions = profile.get("risk_contributions") or {}
    strategy = profile.get("strategy") or {}
    finding = ("code", "subject", "value_pct", "limit_pct")
    out_profile = {
        **_pick(profile, ("as_of", "portfolio", "total_market_value_eur", "cash_eur", "position_count")),
        "volatility": _pick(profile.get("volatility"), ("annualized_pct", "window_days", "return_days", "basis", "reason")),
        "drawdown": _pick(profile.get("drawdown"), ("depth_pct", "peak_date", "trough_date", "recovery_date", "open",
                                                     "days_peak_to_trough", "days_trough_to_recovery", "basis", "reason")),
        "concentration": {**_pick(concentration, ("largest_position_weight_pct", "top_n_weight_pct", "herfindahl_index", "sector_limit_pct")),
                          "top_positions": [_pick(r, ("symbol", "weight_pct")) for r in (concentration.get("top_positions") or [])[:TOP]],
                          "sectors": [_pick(r, ("label", "weight_pct", "guard_status")) for r in concentration.get("sectors") or []],
                          "companies": [_pick(r, ("name", "effective_weight_pct")) for r in (concentration.get("companies") or [])[:TOP]]},
        "risk_contributions": {
            **_pick(contributions, ("portfolio_volatility_pct", "complete")),
            "basis": _pick(contributions.get("basis"), ("positions", "weight_of_total_pct")),
            "volatility_currency": (contributions.get("method") or {}).get("volatility_currency"),
            "positions": [_pick(r, ("symbol", "weight_pct", "volatility_pct", "risk_contribution_pct", "weight_vs_risk", "reason"))
                          for r in contributions.get("positions") or []],
            "by_sector": [_pick(r, ("sector", "weight_pct", "risk_contribution_pct")) for r in contributions.get("by_sector") or []],
            "by_strategy": [_pick(r, ("strategy", "weight_pct", "risk_contribution_pct")) for r in contributions.get("by_strategy") or []],
            "correlations": _pick(contributions.get("correlations"), ("pairs_assessed", "pairs_unavailable")),
        },
        "currency": {**_pick(profile.get("currency"), ("non_eur_weight_pct", "basis", "unresolved")),
                     "currencies": [_pick(r, ("currency", "positions", "weight_pct", "rate")) for r in (profile.get("currency") or {}).get("currencies") or []]},
        "strategy": {"within_strategy": strategy.get("within_strategy"),
                     "findings": [_pick(f, finding) for f in strategy.get("findings") or []],
                     "depots": [{"portfolio": d.get("portfolio"), "within_strategy": d.get("within_strategy"),
                                 "findings": [f.get("code") for f in d.get("findings") or []]} for d in strategy.get("depots") or []]},
    }
    scenarios = []
    for s in (payload.get("scenarios") or {}).get("scenarios") or []:
        rows = sorted(s.get("positions") or [], key=lambda r: abs(r.get("change_eur") or 0.0), reverse=True)
        scenarios.append({"name": s.get("name"), "shocks": s.get("shocks"), "value_basis": s.get("value_basis"),
                          "base_value_eur": _r((s.get("base") or {}).get("total_market_value_eur")),
                          "scenario_value_eur": _r((s.get("scenario") or {}).get("total_market_value_eur")),
                          "value_change_eur": _r(s.get("value_change_eur")), "value_change_pct": _r(s.get("value_change_pct")),
                          "largest_effects": [_pick(r, ("symbol", "change_eur", "change_pct", "method")) for r in rows[:TOP] if r.get("change_eur")],
                          "new_findings": [_pick(f, finding) for f in (s.get("strategy_limits") or {}).get("new_findings") or []],
                          "fx": [_pick(f, ("currency", "shock_pct", "positions", "value_change_eur")) for f in s.get("fx") or []],
                          "warnings": (s.get("warnings") or [])[:3]})
    phases = []
    for p in (payload.get("phases") or {}).get("phases") or []:
        coverage, actual, hypo = p.get("coverage") or {}, p.get("actual_development") or {}, p.get("hypothetical_on_current_holdings") or {}
        phases.append({**_pick(p, ("label", "start", "end", "reconstructable")),
                       "coverage": {**_pick(coverage, ("covered_positions", "partial_window_positions", "covered_value_pct")),
                                    "positions": len(coverage.get("positions") or [])},
                       "actual_development": _pick(actual, ("reconstructable", "twr_pct", "max_drawdown_pct", "reason")),
                       "hypothetical_on_current_holdings": _pick(hypo, ("usable_positions", "covered_value_pct", "hypothetical_change_pct"))})
    return {k: payload[k] for k in ("ok", "operation", "simulation", "portfolio_id", "scope", "preset_keys")} | {
        "detail": False, "note": "Kompakt; detail=True liefert alle Positionen, Korrelationspaare und die Abdeckung je Position.",
        "profile": out_profile,
        "scenarios": {"simulation": True, "scenarios": scenarios,
                      "available_sectors": next((s.get("available_sectors") for s in (payload.get("scenarios") or {}).get("scenarios") or []), [])},
        "phases": {"phases": phases},
    }


__all__ = ["build", "compact", "parse_scenarios"]
