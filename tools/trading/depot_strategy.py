# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The investment strategy of a depot (v1.8.0): the parameters of ``strategy_config.py`` per portfolio, plus the depot's goal and principles as text.

There is no second strategy engine here.  A depot strategy is the existing :class:`strategy_config.StrategyConfig` with some values replaced, and every
existing rule (planner, sizing, risk guards, allocation bands, decision engine, construction, monitoring) keeps reading that object:

* table ``depot_strategy`` (``Migrate-TradingDepotStrategy.py``): at most one row per portfolio; a NULL column = the standard value of ``strategy_config``,
  so a depot without a row behaves exactly as before the migration;
* :func:`config_for` answers the ``StrategyConfig`` of the connection's portfolio context (``portfolio_scope.current``) or of a given portfolio;
* the total (``Gesamt``) never overwrites the depots with one global strategy.  As long as no depot has its own values it is the standard configuration,
  exactly as before.  Otherwise it is consolidated from the active depots: the cash reserve is the sum of the depots' reserves, every share and
  threshold is the average of the depots' values weighted by their market value (EUR), the number of additions is the smallest, and external funding
  counts only when every depot allows it.  :func:`describe` lists the depots with their own values next to the consolidated ones;
* the strategy assignment of a single security (Long-Term / Swing, ``strategy_assignment``) stays what it is: the depot strategy sets the frame
  (bands, limits, reserve), the assignment says which band a position belongs to.

Reading never writes; :func:`save` and :func:`reset` are the only writers (one short transaction each).
"""

from __future__ import annotations

import sqlite3
from dataclasses import fields, replace
from datetime import date
from typing import Any, Optional

import fx_resolver
import portfolio_scope
from strategy_config import FXConfig, StrategyConfig
from engine_i18n import T, Texts

FEATURE_VERSION_KEY = "depot_strategy_schema_version"
FEATURE_VERSION = "1"
TABLE = "depot_strategy"
_FROM_CONNECTION: Any = object()

TEXT_FIELDS = ("investment_goal", "orientation", "principles")
TEXT_MAX = 4000
# (column, section of StrategyConfig, attribute, kind, group); kind: share = fraction 0..1, eur = amount, count = integer, flag = bool, gain = fraction 0..5
PARAMETERS: tuple[tuple[str, str, str, str, str], ...] = (
    ("long_term_min_pct", "portfolio", "long_term_min_pct", "share", "allocation"),
    ("long_term_max_pct", "portfolio", "long_term_max_pct", "share", "allocation"),
    ("swing_min_pct", "portfolio", "swing_min_pct", "share", "allocation"),
    ("swing_max_pct", "portfolio", "swing_max_pct", "share", "allocation"),
    ("minimum_cash_reserve", "sizing", "minimum_cash_reserve", "eur", "capital"),
    ("external_funding_available", "", "", "flag", "capital"),
    ("max_security_weight", "sizing", "max_security_weight", "share", "limits"),
    ("max_initial_swing_weight", "sizing", "max_initial_swing_weight", "share", "limits"),
    ("max_sector_weight", "risk", "max_sector_weight", "share", "limits"),
    ("correlation_threshold", "risk", "correlation_threshold", "share", "limits"),
    ("max_add_pct_of_original", "sizing", "max_add_pct_of_original", "share", "swing"),
    ("max_add_count", "sizing", "max_add_count", "count", "swing"),
    ("hard_stop_loss_pct", "swing", "hard_stop_loss_pct", "share", "swing"),
    ("tp1_gain_pct", "swing", "tp1_gain_pct", "gain", "swing"),
    ("tp2_gain_pct", "swing", "tp2_gain_pct", "gain", "swing"),
)
_NAMES = tuple(p[0] for p in PARAMETERS)
_COLUMNS = TEXT_FIELDS + ("horizon_years",) + _NAMES


LABELS = Texts({
    "investment_goal": "Anlageziel", "orientation": "Investmentausrichtung", "principles": "Strategiegrundsätze", "horizon_years": "Anlagehorizont",
    "long_term_min_pct": "Long-Term mindestens", "long_term_max_pct": "Long-Term höchstens", "swing_min_pct": "Swing mindestens", "swing_max_pct": "Swing höchstens",
    "minimum_cash_reserve": "Cash-Reserve", "external_funding_available": "Externe Finanzierung", "max_security_weight": "Einzelwertgrenze",
    "max_initial_swing_weight": "Erstposition Swing", "max_sector_weight": "Sektorgrenze", "correlation_threshold": "Korrelationsschwelle",
    "max_add_pct_of_original": "Nachkauf höchstens", "max_add_count": "Anzahl Nachkäufe", "hard_stop_loss_pct": "Stop-Loss Swing",
    "tp1_gain_pct": "Gewinnziel 1 (TP1)", "tp2_gain_pct": "Gewinnziel 2 (TP2)",
})  # the names of the page (error messages)


def _label(name: str) -> str:
    return LABELS.get(name, name)


class DepotStrategyError(ValueError):
    """An invalid value or an unknown depot; nothing was written."""


def available(conn: sqlite3.Connection) -> bool:
    """True when the database has the table (``Migrate-TradingDepotStrategy.py --write``)."""
    return conn.execute("SELECT 1 FROM main.sqlite_master WHERE type = 'table' AND name = ?", (TABLE,)).fetchone() is not None


def _global_external_funding(conn: sqlite3.Connection) -> bool:
    try:
        row = conn.execute("SELECT value FROM main.metadata WHERE key = 'external_funding_available'").fetchone()
    except sqlite3.Error:
        return False
    return row is not None and str(row[0]).strip().lower() in {"1", "true", "yes"}


def standard_values(conn: Optional[sqlite3.Connection] = None) -> dict[str, Any]:
    """The value of every parameter in the standard configuration (``strategy_config.py``; external funding: the standing flag of the database)."""
    base = StrategyConfig()
    out: dict[str, Any] = {}
    for name, section, attribute, _, _ in PARAMETERS:
        out[name] = (_global_external_funding(conn) if conn is not None else False) if name == "external_funding_available" else getattr(getattr(base, section), attribute)
    return out


def stored(conn: sqlite3.Connection, portfolio_id: int) -> dict[str, Any]:
    """The row of one depot as stored (``{}`` without a row or without the table); NULL columns are left out."""
    if not available(conn):
        return {}
    conn_factory = conn.row_factory
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(f"SELECT {', '.join(_COLUMNS)}, updated_at FROM main.{TABLE} WHERE portfolio_id = ?", (int(portfolio_id),)).fetchone()
    finally:
        conn.row_factory = conn_factory
    if row is None:
        return {}
    out = {key: row[key] for key in (*_COLUMNS, "updated_at") if row[key] is not None}
    if "external_funding_available" in out:
        out["external_funding_available"] = bool(out["external_funding_available"])
    return out


def _with_values(values: dict[str, Any]) -> StrategyConfig:
    """``StrategyConfig()`` with the given parameter values (other keys are ignored)."""
    base = StrategyConfig()
    sections: dict[str, dict[str, Any]] = {}
    for name, section, attribute, kind, _ in PARAMETERS:
        if section and values.get(name) is not None:
            sections.setdefault(section, {})[attribute] = int(values[name]) if kind == "count" else float(values[name])
    return replace(base, **{section: replace(getattr(base, section), **changes) for section, changes in sections.items()})


def _active_depots(conn: sqlite3.Connection) -> list[tuple[int, str]]:
    if not portfolio_scope.available(conn):
        return []
    return [(int(r[0]), str(r[1])) for r in conn.execute("SELECT id, name FROM main.portfolio WHERE active = 1 ORDER BY id")]


def _effective(conn: sqlite3.Connection, portfolio_id: int) -> dict[str, Any]:
    """Every parameter of one depot: its own value, else the standard."""
    return {**standard_values(conn), **{k: v for k, v in stored(conn, portfolio_id).items() if k in _NAMES}}


def depot_values_eur(conn: sqlite3.Connection, day: Optional[str] = None) -> dict[int, float]:
    """Market value (EUR) of the open positions of each active depot: shares x latest snapshot price x ECB rate; a position without a price counts with its
    cost basis (EUR positions) so that it is not left out.  Only the weights of the consolidated strategy use it; the figures of the pages come from the engine."""
    day = (day or date.today().isoformat())[:10]
    out: dict[int, float] = {pid: 0.0 for pid, _ in _active_depots(conn)}
    if not out:
        return out
    fx_cfg, cache, table_cache = FXConfig(), {}, {}
    rows = conn.execute(
        """SELECT pp.portfolio_id, pp.shares, pp.remaining_cost_basis, pp.currency, ms.price, ms.currency
             FROM main.portfolio_position pp JOIN main.portfolio p ON p.id = pp.portfolio_id AND p.active = 1
             LEFT JOIN main.market_snapshot ms ON ms.security_id = pp.security_id
            WHERE pp.shares > 0""").fetchall()
    for pid, shares, cost, cost_currency, price, currency in rows:
        if price is not None and float(price) > 0:
            amount, code = float(shares) * float(price), str(currency or "EUR")
        elif cost is not None:
            amount, code = float(cost), str(cost_currency or "EUR")
        else:
            continue
        if code.upper() != "EUR":
            if code not in cache:
                cache[code] = fx_resolver.resolve_fx_rate(conn, code, "EUR", day, fx_cfg, table_exists_cache=table_cache).conversion_factor
            if cache[code] is None:
                continue
            amount *= cache[code]
        out[int(pid)] = out.get(int(pid), 0.0) + amount
    return out


def _weights(conn: sqlite3.Connection, depots: list[int]) -> dict[int, float]:
    values = depot_values_eur(conn)
    total = sum(values.get(pid, 0.0) for pid in depots)
    if total <= 0:
        return {pid: 1.0 / len(depots) for pid in depots}
    return {pid: values.get(pid, 0.0) / total for pid in depots}


def consolidated_values(conn: sqlite3.Connection) -> tuple[dict[str, Any], dict[int, float], bool]:
    """``(values, weights, any depot configured)`` of the total; see the module docstring for the rules."""
    depots = [pid for pid, _ in _active_depots(conn)]
    if not depots or not any(stored(conn, pid) for pid in depots):
        return standard_values(conn), {}, False
    weights = _weights(conn, depots)
    per_depot = {pid: _effective(conn, pid) for pid in depots}
    out: dict[str, Any] = {}
    for name, _, _, kind, _ in PARAMETERS:
        values = [per_depot[pid][name] for pid in depots]
        if kind == "eur":
            out[name] = None if any(v is None for v in values) else float(sum(values))
        elif kind == "count":
            out[name] = None if any(v is None for v in values) else int(min(values))
        elif kind == "flag":
            out[name] = all(bool(v) for v in values)
        else:
            out[name] = None if any(v is None for v in values) else round(sum(float(per_depot[pid][name]) * weights[pid] for pid in depots), 6)
    return out, weights, True


def config_for(conn: sqlite3.Connection, portfolio_id: Optional[int] = _FROM_CONNECTION) -> StrategyConfig:
    """The ``StrategyConfig`` of one depot or of the total (default: the portfolio context of ``conn``).  Without the table: the standard configuration."""
    if portfolio_id is _FROM_CONNECTION:
        portfolio_id = portfolio_scope.current(conn)
    if not available(conn):
        return StrategyConfig()
    if portfolio_id is None:
        values, _, configured = consolidated_values(conn)
        return _with_values(values) if configured else StrategyConfig()
    return _with_values(stored(conn, int(portfolio_id)))


def external_funding(conn: sqlite3.Connection, portfolio_id: Optional[int] = _FROM_CONNECTION) -> bool:
    """Whether external funding may be planned: the depot's own setting, else the standing flag ``metadata.external_funding_available``; the total
    only when every active depot allows it (as soon as one depot has its own values)."""
    if portfolio_id is _FROM_CONNECTION:
        portfolio_id = portfolio_scope.current(conn)
    if not available(conn):
        return _global_external_funding(conn)
    if portfolio_id is None:
        values, _, configured = consolidated_values(conn)
        return bool(values["external_funding_available"]) if configured else _global_external_funding(conn)
    own = stored(conn, int(portfolio_id)).get("external_funding_available")
    return _global_external_funding(conn) if own is None else bool(own)


def describe(conn: sqlite3.Connection, portfolio_id: Optional[int] = _FROM_CONNECTION) -> dict[str, Any]:
    """The strategy as the pages, the chat and the analyses show it: text, every parameter with value, standard value and origin, and for the total
    each depot with its own values and its weight."""
    if portfolio_id is _FROM_CONNECTION:
        portfolio_id = portfolio_scope.current(conn)
    standard = standard_values(conn)
    out: dict[str, Any] = {"available": available(conn), "portfolio_id": portfolio_id, "portfolio": portfolio_scope.label(conn, portfolio_id)}
    if portfolio_id is not None:
        own = stored(conn, int(portfolio_id))
        out.update({"configured": bool(own), "updated_at": own.get("updated_at"), "text": {k: own.get(k) for k in (*TEXT_FIELDS, "horizon_years")},
                    "parameters": [{"name": name, "group": group, "kind": kind, "value": own.get(name, standard[name]), "standard": standard[name],
                                    "origin": "depot" if name in own else "standard"} for name, _, _, kind, group in PARAMETERS]})
        return out
    values, weights, configured = consolidated_values(conn)
    depots = []
    for pid, name in _active_depots(conn):
        own = stored(conn, pid)
        depots.append({"portfolio_id": pid, "portfolio": name, "configured": bool(own), "weight_pct": round(weights[pid] * 100.0, 2) if pid in weights else None,
                       "text": {k: own.get(k) for k in (*TEXT_FIELDS, "horizon_years")},
                       "values": {n: own.get(n, standard[n]) for n in _NAMES}, "own": sorted(k for k in own if k in _NAMES)})
    out.update({"configured": configured, "text": None, "depots": depots,
                "rule": "standard" if not configured else "consolidated: reserve = sum, shares and thresholds = weighted by depot market value, additions = minimum, "
                                                          "external funding = only if every depot allows it",
                "parameters": [{"name": name, "group": group, "kind": kind, "value": values[name], "standard": standard[name],
                                "origin": "consolidated" if configured else "standard"} for name, _, _, kind, group in PARAMETERS]})
    return out


def brief(conn: sqlite3.Connection, portfolio_id: Optional[int] = _FROM_CONNECTION) -> dict[str, Any]:
    """A compact form of :func:`describe` for the LLM context of an analysis and for the chat (text and the values only)."""
    full = describe(conn, portfolio_id)
    values = {p["name"]: p["value"] for p in full["parameters"]}
    if full["portfolio_id"] is not None:
        return {"portfolio": full["portfolio"], "configured": full["configured"], **{k: v for k, v in (full["text"] or {}).items() if v not in (None, "")}, "limits": values}
    return {"portfolio": full["portfolio"], "configured": full["configured"], "limits": values,
            "depots": [{"portfolio": d["portfolio"], "weight_pct": d["weight_pct"], **{k: v for k, v in d["text"].items() if v not in (None, "")}} for d in full["depots"]]}


def _conformity_of(conn: sqlite3.Connection, portfolio_id: Optional[int]) -> dict[str, Any]:
    import portfolio_construction

    with portfolio_scope.scoped(conn, portfolio_id):
        comp = portfolio_construction.build_composition(conn)
    allocation, totals = comp["allocation"], comp["totals"]
    return {"portfolio_id": portfolio_id, "portfolio": comp["portfolio"]["name"], "as_of": comp["as_of"],
            "long_term_weight_pct": allocation["long_term_weight_pct"], "swing_weight_pct": allocation["swing_weight_pct"], "targets_pct": allocation["targets_pct"],
            "allocation_quality": allocation["quality"], "cash_eur": totals["cash_available_eur"], "minimum_cash_reserve_eur": totals["minimum_cash_reserve_eur"],
            "single_name_limit_pct": comp["concentration"]["single_name_limit_pct"], "sector_limit_pct": comp["sectors"]["limit_pct"],
            "correlation_limit_pct": comp["correlation"].get("limit_pct"), "findings": comp["findings"], "within_strategy": not comp["findings"]}


def conformity(conn: sqlite3.Connection, portfolio_id: Optional[int] = _FROM_CONNECTION) -> dict[str, Any]:
    """How the depot stands against its own strategy today: the composition of ``portfolio_construction`` (allocation against the bands, cash against the
    reserve, the findings with limit and value), computed with the depot's configuration.  The total lists every active depot against its own strategy as
    well, so a depot outside its frame is visible in the consolidated view.  Read-only; the existing composition, no second evaluation."""
    if portfolio_id is _FROM_CONNECTION:
        portfolio_id = portfolio_scope.current(conn)
    out = _conformity_of(conn, portfolio_id)
    if portfolio_id is None and portfolio_scope.strategies_available(conn):
        out["depots"] = [_conformity_of(conn, pid) for pid, _ in _active_depots(conn)]
    return out


def _number(name: str, kind: str, value: Any) -> Any:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if kind == "flag":
        if isinstance(value, bool):
            return int(value)
        text = str(value).strip().lower()
        if text in ("1", "true", "ja", "yes"):
            return 1
        if text in ("0", "false", "nein", "no"):
            return 0
        raise DepotStrategyError(T("{0}: erwartet ja/nein", _label(name)))
    try:
        number = float(str(value).replace(",", ".")) if isinstance(value, str) else float(value)
    except (TypeError, ValueError) as exc:
        raise DepotStrategyError(T("{0}: keine Zahl ({1})", _label(name), f"{value!r}")) from exc
    if kind == "count":
        if number != int(number) or not 0 <= number <= 10:
            raise DepotStrategyError(T("{0}: ganze Zahl 0..10 erwartet", _label(name)))
        return int(number)
    if kind == "eur":
        if number < 0:
            raise DepotStrategyError(T("{0}: darf nicht negativ sein", _label(name)))
        return round(number, 2)
    upper = 5.0 if kind == "gain" else 1.0
    if not 0.0 <= number <= upper:
        raise DepotStrategyError(T("{0}: Anteil 0..{1} % erwartet", _label(name), f"{upper * 100:g}"))
    return number


def validate(values: dict[str, Any]) -> dict[str, Any]:
    """The cleaned row values (None = standard) or :class:`DepotStrategyError` naming the first problem."""
    unknown = sorted(set(values) - set(_COLUMNS))
    if unknown:
        raise DepotStrategyError(T("unbekannte Felder: {0}", ', '.join(unknown)))
    clean: dict[str, Any] = {}
    for key in TEXT_FIELDS:
        text = str(values.get(key) or "").strip()
        if len(text) > TEXT_MAX:
            raise DepotStrategyError(T("{0}: höchstens {1} Zeichen", _label(key), TEXT_MAX))
        clean[key] = text or None
    horizon = values.get("horizon_years")
    if horizon in (None, ""):
        clean["horizon_years"] = None
    else:
        try:
            clean["horizon_years"] = int(horizon)
        except (TypeError, ValueError) as exc:
            raise DepotStrategyError(T("Anlagehorizont: ganze Zahl in Jahren erwartet")) from exc
        if not 1 <= clean["horizon_years"] <= 99:
            raise DepotStrategyError(T("Anlagehorizont: 1 bis 99 Jahre"))
    for name, _, _, kind, _ in PARAMETERS:
        clean[name] = _number(name, kind, values.get(name))
    effective = {**standard_values(), **{k: clean[k] for k in _NAMES if clean[k] is not None}}
    for low, high in (("long_term_min_pct", "long_term_max_pct"), ("swing_min_pct", "swing_max_pct"), ("tp1_gain_pct", "tp2_gain_pct")):
        if effective[low] > effective[high]:
            raise DepotStrategyError(T("{0} ({1} %) ist größer als {2} ({3} %)", _label(low), f"{effective[low] * 100:g}", _label(high), f"{effective[high] * 100:g}"))
    if effective["long_term_min_pct"] + effective["swing_min_pct"] > 1.0 + 1e-9:
        raise DepotStrategyError(T("Die Untergrenzen von Long-Term und Swing ergeben zusammen mehr als 100 %"))
    if effective["long_term_max_pct"] + effective["swing_max_pct"] < 1.0 - 1e-9:
        raise DepotStrategyError(T("Die Obergrenzen von Long-Term und Swing ergeben zusammen weniger als 100 %: kein Depot könnte die Korridore einhalten"))
    if effective["max_initial_swing_weight"] > effective["max_security_weight"]:
        raise DepotStrategyError(T("Die Erstposition Swing darf nicht größer sein als die Einzelwertgrenze"))
    if effective["correlation_threshold"] <= 0:
        raise DepotStrategyError(T("Die Korrelationsschwelle muss größer als 0 sein"))
    if effective["max_sector_weight"] <= 0:
        raise DepotStrategyError(T("Die Sektorgrenze muss größer als 0 sein"))
    return clean


def save(conn: sqlite3.Connection, portfolio_id: int, values: dict[str, Any]) -> dict[str, Any]:
    """Write the strategy of one depot (a missing or empty value = the standard).  A row with nothing but standard values is removed."""
    if not available(conn):
        raise DepotStrategyError(T("Die Datenbank hat noch keine Depotstrategien: einmalig viper-ai run Migrate-TradingDepotStrategy.py --write ausführen"))
    try:
        portfolio_id = portfolio_scope.require_portfolio(conn, portfolio_id)
    except ValueError as exc:
        raise DepotStrategyError(str(exc)) from exc
    if portfolio_id is None:
        raise DepotStrategyError(T("Die Strategie gilt je Depot: bitte ein Depot wählen (Gesamt wird aus den Depots zusammengesetzt)"))
    clean = validate(values)
    conn.execute("BEGIN IMMEDIATE")
    try:
        if all(v is None for v in clean.values()):
            conn.execute(f"DELETE FROM main.{TABLE} WHERE portfolio_id = ?", (portfolio_id,))
        else:
            columns = ", ".join(_COLUMNS)
            marks = ", ".join("?" for _ in _COLUMNS)
            updates = ", ".join(f"{c} = excluded.{c}" for c in _COLUMNS)
            conn.execute(f"INSERT INTO main.{TABLE}(portfolio_id, {columns}) VALUES (?, {marks}) "
                         f"ON CONFLICT(portfolio_id) DO UPDATE SET {updates}, updated_at = CURRENT_TIMESTAMP",
                         (portfolio_id, *(clean[c] for c in _COLUMNS)))
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return describe(conn, portfolio_id)


def reset(conn: sqlite3.Connection, portfolio_id: int) -> dict[str, Any]:
    """Back to the standard values (the row is removed)."""
    return save(conn, portfolio_id, {})


def known_fields() -> tuple[str, ...]:
    """All fields of the form, in order."""
    return _COLUMNS


assert {f.name for f in fields(StrategyConfig)} >= {p[1] for p in PARAMETERS if p[1]}
