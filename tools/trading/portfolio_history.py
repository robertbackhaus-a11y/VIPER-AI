# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Read-only portfolio views that no other module offers: holdings with cost basis, the transaction list, the daily bars of one security and
the daily history of the portfolio rebuilt from the transactions (the web front end; ``ARCHITECTURE.md`` 2.3).

Nothing is computed a second way:

* the market value of a holding is the one of ``analysis_engine.build_portfolio_context`` (shares x EUR-normalised snapshot price); the daily
  change is ``sector_overview.day_changes`` / ``group_change_pct`` (the last two daily closes, native currency);
* the cost basis of a holding is ``positions.remaining_cost_basis`` (the average-cost model of ``transaction_import``); the history replays the
  transactions with the same step ``transaction_import.apply_cost_basis`` and the same split factors (``corporate_actions``);
* EUR values of the history use the daily ``close`` of ``market_data`` (Yahoo closes are split-adjusted, so quantities are taken on today's split
  basis) and ``fx_resolver.resolve_fx_rate`` at that day, with the age limits of ``DataQualityConfig`` / ``FXConfig``.  A day on which one held
  position has no price or no FX rate gets no market value (``None``) -- never a partial sum;
* a transaction amount in another currency is converted at the ECB rate of the transaction day (historical rate, never today's).  Without a rate
  the flow of that day, the dividends of that day or the cost basis of that position are unknown (``None``) and named, never added unconverted;
* an opening holding (a takeover without the earlier history: TRANSFERIN with ``opening_takeover`` in its notes) flows in at its market value of
  the takeover day, so the gain made before the takeover is no return of that day; its cost basis stays the stated one.  Without a price that
  day the flow is unknown.

Only SELECTs; no write, no network.
"""

from __future__ import annotations

import bisect
import json
import sqlite3
from datetime import date, timedelta
from typing import Any, Optional

import corporate_actions
import fx_resolver
import portfolio_scope
import sector_overview
from strategy_config import DataQualityConfig, FXConfig
from transaction_import import apply_cost_basis
from engine_i18n import T

BASE = "EUR"
TRANSACTION_LIMIT = 2000
OPENING_FLAG = "opening_takeover"  # notes key of an opening holding (manual_transactions.OPENING_FLAG)


def _notes_column(conn: sqlite3.Connection, prefix: str = "") -> str:
    """``notes`` of the transactions, or NULL where the table has no such column (old or minimal databases)."""
    return f"{prefix}notes" if "notes" in {r[1] for r in conn.execute("PRAGMA table_info(transactions)")} else "NULL AS notes"


def _opening(notes: Any) -> Optional[dict[str, Any]]:
    """The origin of an opening holding from a row's notes (``None`` for every other row)."""
    try:
        value = json.loads(notes or "{}")
    except (TypeError, ValueError):
        return None
    if not isinstance(value, dict) or not value.get(OPENING_FLAG):
        return None
    return {"takeover_date": value.get("takeover_date"), "original_purchase_date": value.get("original_purchase_date")}


def _num(value: Any) -> Optional[float]:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _security_rows(conn: sqlite3.Connection) -> dict[int, sqlite3.Row]:
    return {int(r["id"]): r for r in conn.execute("SELECT id, symbol, name, isin, wkn, currency, asset_type FROM security")}


def holdings(conn: sqlite3.Connection, as_of: Optional[str] = None) -> dict[str, Any]:
    """The open positions with market value, cost basis, unrealised result and daily change, and the portfolio totals."""
    import analysis_engine

    context = analysis_engine.build_portfolio_context(as_of=as_of, connection=conn)
    evaluation = str(context.evaluation_as_of)[:10]
    securities = _security_rows(conn)
    costs = {int(r["security_id"]): r for r in conn.execute("SELECT security_id, remaining_cost_basis, currency, realized_gain, first_transaction_at FROM positions")}
    exposures = [e for e in context.exposures if e.quantity is not None and float(e.quantity) > 0]
    changes = sector_overview.day_changes(conn, [int(e.security_id) for e in exposures], evaluation)
    total = _num(context.total_market_value)
    strategy_context = _strategy_context(conn, evaluation, [int(e.security_id) for e in exposures])
    rows: list[dict[str, Any]] = []
    for e in exposures:
        sid = int(e.security_id)
        parts = strategy_context["parts"].get(sid)
        sec, cost_row = securities.get(sid), costs.get(sid)
        value = _num(e.market_value_eur)
        cost = _num(cost_row["remaining_cost_basis"]) if cost_row is not None and (cost_row["currency"] or BASE) == BASE else None
        unrealized = value - cost if value is not None and cost is not None else None
        rows.append({
            "security_id": sid, "symbol": e.symbol, "name": sec["name"] if sec else None, "isin": sec["isin"] if sec else None,
            "asset_type": sec["asset_type"] if sec else None,
            "strategy": portfolio_scope.total_strategy(parts) if parts else getattr(e.strategy, "value", e.strategy),
            "strategy_by_portfolio": [{"portfolio_id": p["portfolio_id"], "portfolio": p["portfolio"], "strategy": p["strategy"], "shares": p["shares"]}
                                      for p in portfolio_scope.relevant_parts(parts)] if parts else None,
            "swing_campaign_id": strategy_context["campaigns"].get(sid), "quantity": float(e.quantity),
            "price_native": _num(e.market_price_native), "price_currency": e.market_price_currency, "price_eur": _num(e.market_price_eur),
            "market_value_eur": value, "cost_basis_eur": cost, "unrealized_eur": unrealized,
            "unrealized_pct": unrealized / cost * 100.0 if unrealized is not None and cost else None,
            "weight_pct": value / total * 100.0 if value is not None and total else None,
            "day_change_pct": changes.get(sid, {}).get("pct"), "day_change_date": changes.get(sid, {}).get("date"),
            "valuation_status": e.valuation_quality.status.value, "valuation_details": list(e.valuation_quality.details),
            "first_transaction_at": cost_row["first_transaction_at"] if cost_row is not None else None,
        })
    rows.sort(key=lambda r: -(r["market_value_eur"] or 0.0))
    valued = [r for r in rows if r["market_value_eur"] is not None]
    cost_total = sum(r["cost_basis_eur"] for r in rows if r["cost_basis_eur"] is not None) if all(r["cost_basis_eur"] is not None for r in rows) else None
    day_pct, day_coverage = sector_overview.group_change_pct([r for r in valued]) if valued else (None, None)
    day_eur = (sum(r["market_value_eur"] - r["market_value_eur"] / (1.0 + r["day_change_pct"] / 100.0) for r in valued if r["day_change_pct"] is not None)
               if day_pct is not None else None)
    # the stored realized gain is the broker's value in the position currency; a value in another currency has no historical EUR rate per sale,
    # so it is not converted with today's rate but excluded from the EUR total and named
    realized = conn.execute("SELECT SUM(realized_gain) FROM positions WHERE currency = ? OR currency IS NULL", (BASE,)).fetchone()[0]
    realized_excluded = [{"currency": r[0], "positions": int(r[1]), "realized_local": _num(r[2])} for r in conn.execute(
        "SELECT currency, COUNT(*), SUM(realized_gain) FROM positions WHERE currency IS NOT NULL AND currency <> ? AND COALESCE(realized_gain, 0) <> 0 "
        "GROUP BY currency ORDER BY currency", (BASE,))]
    dividends, dividends_unconverted = _dividends_eur(conn)
    unrealized_total = total - cost_total if total is not None and cost_total is not None else None
    return {
        "as_of": evaluation, "base_currency": BASE, "valuation_status": context.valuation_quality.status.value,
        "portfolio_id": strategy_context["portfolio_id"], "strategy_editable": strategy_context["editable"],
        "valuation_details": list(context.valuation_quality.details),
        "totals": {
            "market_value_eur": total, "cost_basis_eur": cost_total, "unrealized_eur": unrealized_total,
            "unrealized_pct": unrealized_total / cost_total * 100.0 if unrealized_total is not None and cost_total else None,
            "realized_eur": _num(realized), "realized_excluded": realized_excluded,
            "dividends_net_eur": dividends, "dividends_unconverted": dividends_unconverted,
            "day_change_pct": day_pct, "day_change_eur": day_eur, "day_coverage_pct": day_coverage,
            "cash_eur": _num(context.cash_available), "cash_as_of": context.capital_state_as_of,
            "swing_weight_pct": _num(context.swing_weight_pct), "long_term_weight_pct": _num(context.long_term_weight_pct),
            # Display-only allocation shares (dashboard), based on the valued part of the depot; never planner input.
            "display_swing_weight_pct": _num(context.display_swing_weight_pct),
            "display_long_term_weight_pct": _num(context.display_long_term_weight_pct),
            "display_tactical_weight_pct": _num(context.display_tactical_weight_pct),
            "display_unassigned_weight_pct": _num(context.display_unassigned_weight_pct),
            "display_base_value_eur": _num(context.display_base_value),
            "display_unvalued_positions": context.display_unvalued_positions,
            "display_unassigned_positions": context.display_unassigned_positions,
        },
        "positions": rows,
    }


def _eur_factor(conn: sqlite3.Connection, currency: Any, day: str, fx_cfg: FXConfig, cache: dict, table_cache: dict) -> Optional[float]:
    """The factor converting an amount in ``currency`` into EUR at the ECB rate of ``day`` (1.0 for EUR; ``None`` without a usable rate)."""
    code = str(currency or BASE).strip()
    if code.upper() == BASE:
        return 1.0
    key = (code, day)
    if key not in cache:
        cache[key] = fx_resolver.resolve_fx_rate(conn, code, BASE, day, fx_cfg, table_exists_cache=table_cache).conversion_factor
    return cache[key]


def _dividends_eur(conn: sqlite3.Connection) -> tuple[Optional[float], int]:
    """The net dividends (amount - taxes - fees) in EUR, each at the ECB rate of its payment day, and the number of payments without a rate."""
    fx_cfg, cache, table_cache = FXConfig(), {}, {}
    total, unconverted, seen = 0.0, 0, False
    for row in conn.execute("SELECT transaction_date, amount, fees, taxes, currency FROM transactions WHERE transaction_type = 'DIVIDEND'"):
        seen = True
        factor = _eur_factor(conn, row["currency"], str(row["transaction_date"])[:10], fx_cfg, cache, table_cache)
        if factor is None:
            unconverted += 1
            continue
        total += (float(row["amount"] or 0.0) - float(row["taxes"] or 0.0) - float(row["fees"] or 0.0)) * factor
    return (round(total, 2) if seen else None), unconverted


def _strategy_context(conn: sqlite3.Connection, day: str, security_ids: list[int]) -> dict[str, Any]:
    """The strategy facts of the holdings beyond the engine's one strategy per row: the parts of the total of several portfolios
    (``portfolio_scope.total_strategy_breakdown``: one strategy when all deciding portfolios share it, else ``mixed``), the open Swing campaign of each
    holding in the connection's context, and whether the strategy can be changed here: only in ONE portfolio, never in the total, where one security
    may have different strategies in different portfolios (without per-portfolio strategies there is one strategy per security)."""
    current = portfolio_scope.current(conn)
    per_portfolio = portfolio_scope.strategies_available(conn)
    campaigns: dict[int, int] = {}
    if security_ids and conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'swing_campaign'").fetchone() is not None:
        marks = ",".join("?" * len(security_ids))
        campaigns = {int(r[0]): int(r[1]) for r in conn.execute(
            f"SELECT security_id, MIN(id) FROM swing_campaign WHERE status = 'open' AND security_id IN ({marks}) GROUP BY security_id", security_ids)}
    return {"portfolio_id": current, "editable": current is not None or not per_portfolio,
            "parts": portfolio_scope.total_strategy_breakdown(conn, day), "campaigns": campaigns if current is not None or not per_portfolio else {}}


def transactions(conn: sqlite3.Connection, security_id: Optional[int] = None, limit: Optional[int] = TRANSACTION_LIMIT) -> list[dict[str, Any]]:
    """The stored transactions of the connection's portfolio context, newest first (optionally of one security), with the portfolio of each.

    ``limit=None`` reads all of them (a position is always rebuilt from its complete history, never from the newest rows only)."""
    portfolio = (", t.portfolio_id, pf.name AS portfolio_name FROM transactions t LEFT JOIN main.portfolio pf ON pf.id = t.portfolio_id"
                 if portfolio_scope.available(conn) else " FROM transactions t")
    sql = ("SELECT t.id, t.security_id, s.symbol, s.name, t.transaction_type, t.transaction_date, t.shares, t.price, t.amount, t.fees, t.taxes, t.currency, t.broker, " + _notes_column(conn, "t.")
           + (", t.external_id" if "external_id" in {r[1] for r in conn.execute("PRAGMA table_info(transactions)")} else "")  # origin: manual:, parqet, canonical:
           + portfolio + " LEFT JOIN security s ON s.id = t.security_id")
    params: list[Any] = []
    if security_id is not None:
        sql += " WHERE t.security_id = ?"
        params.append(int(security_id))
    sql += " ORDER BY t.transaction_date DESC, t.id DESC"
    if limit is not None:
        sql += " LIMIT ?"
        params.append(max(1, int(limit)))
    out = []
    for r in conn.execute(sql, params):
        row = dict(r)
        opening = _opening(row.pop("notes"))
        if opening:  # an opening holding is told apart from a transfer between depots (limited history before it)
            row["opening_takeover"] = True
            row["original_purchase_date"] = opening["original_purchase_date"]
        out.append(row)
    return out


def price_history(conn: sqlite3.Connection, security_id: int, start: Optional[str] = None) -> dict[str, Any]:
    """The stored daily bars of one security (trading currency, as stored)."""
    sec = conn.execute("SELECT id, symbol, name, isin, currency, asset_type FROM security WHERE id = ?", (int(security_id),)).fetchone()
    if sec is None:
        raise ValueError(f"security_id {security_id} not found")
    sql = "SELECT trade_date, open, high, low, close, volume, currency FROM market_data WHERE security_id = ? AND close IS NOT NULL"
    params: list[Any] = [int(security_id)]
    if start:
        sql += " AND trade_date >= ?"
        params.append(str(start)[:10])
    bars = [dict(r) for r in conn.execute(sql + " ORDER BY trade_date", params)]
    currencies = sorted({b["currency"] for b in bars if b["currency"]})
    return {"security": dict(sec), "currency": currencies[-1] if len(currencies) == 1 else (currencies or [None])[-1],
            "currencies": currencies, "bars": [{k: b[k] for k in ("trade_date", "open", "high", "low", "close", "volume")} for b in bars]}


class _Prices:
    """The daily closes of one security for lookups "latest close on or before a day"."""

    def __init__(self, rows: list[sqlite3.Row]):
        self.dates = [str(r["trade_date"])[:10] for r in rows]
        self.rows = rows

    def at(self, day: str, max_age: int) -> Optional[tuple[float, str, str]]:
        i = bisect.bisect_right(self.dates, day) - 1
        if i < 0 or (date.fromisoformat(day) - date.fromisoformat(self.dates[i])).days > max_age:
            return None
        return float(self.rows[i]["close"]), self.rows[i]["currency"], self.dates[i]


def portfolio_history(conn: sqlite3.Connection, end: Optional[str] = None, *, data_quality: Optional[DataQualityConfig] = None,
                      fx_config: Optional[FXConfig] = None, security_id: Optional[int] = None,
                      portfolio_id: Optional[int] = None) -> dict[str, Any]:
    """Daily invested capital (cost basis of the holdings) and EUR market value since the first transaction.

    ``security_id`` / ``portfolio_id`` restrict the replay to one position (one security, optionally in one portfolio) -- the same
    computation, so the investment review reads exactly the figures of the depot history."""
    dq, fx_cfg = data_quality or DataQualityConfig(), fx_config or FXConfig()
    # a position is one (portfolio, security): the total of several portfolios replays each portfolio's transactions on its own (the average cost of
    # one portfolio never mixes with another's), exactly like the stored positions
    has_portfolio = portfolio_scope.available(conn)
    portfolio = "portfolio_id" if has_portfolio else "0"
    where, params = [], []
    if security_id is not None:
        where.append("security_id = ?")
        params.append(int(security_id))
    if portfolio_id is not None and has_portfolio:
        where.append("portfolio_id = ?")
        params.append(int(portfolio_id))
    rows = conn.execute(f"SELECT security_id, {portfolio} AS portfolio_id, transaction_type, transaction_date, shares, amount, fees, taxes, currency, {_notes_column(conn)} FROM transactions "
                        + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY transaction_date, id", params).fetchall()
    last_day = date.fromisoformat(str(end)[:10]) if end else date.today()
    if not rows:
        return {"base_currency": BASE, "points": [], "first_valued_date": None, "end": last_day.isoformat()}
    securities = _security_rows(conn)
    actions = {sid: corporate_actions.load_corporate_actions(conn, sid) for sid in {int(r["security_id"]) for r in rows}}
    prices: dict[int, _Prices] = {}
    fx_cache: dict[tuple[str, str], Optional[float]] = {}
    table_cache: dict[str, bool] = {}
    state: dict[tuple[int, int], list[float]] = {}  # (portfolio_id, security_id) -> [shares, remaining cost basis, invested]
    basis_unknown: set[tuple[int, int]] = set()  # positions whose EUR cost basis contains an amount without an FX rate
    non_eur_cash = False
    unconverted = 0

    def price_eur(sid: int, day: str) -> Optional[float]:
        if sid not in prices:
            prices[sid] = _Prices(conn.execute("SELECT trade_date, close, currency FROM market_data WHERE security_id = ? AND close IS NOT NULL AND close > 0 "
                                               "ORDER BY trade_date", (sid,)).fetchall())
        hit = prices[sid].at(day, dq.market_data_max_age_days)
        if hit is None:
            return None
        close, currency, _ = hit
        factor = _eur_factor(conn, currency, day, fx_cfg, fx_cache, table_cache)
        return None if factor is None else close * factor

    points: list[dict[str, Any]] = []
    index, day = 0, date.fromisoformat(str(rows[0]["transaction_date"])[:10])
    while day <= last_day:
        text = day.isoformat()
        flow: Optional[float] = 0.0
        dividends: Optional[float] = 0.0
        fx_missing: list[str] = []
        opening_unvalued: list[str] = []  # transferred holdings (openings included) without a price on their day: the flow of the day is unknown
        while index < len(rows) and str(rows[index]["transaction_date"])[:10] <= text:
            r = rows[index]
            index += 1
            sid = int(r["security_id"])
            key = (int(r["portfolio_id"]), sid)
            kind = r["transaction_type"]
            if (r["currency"] or BASE) != BASE:
                non_eur_cash = True
            # the amounts in EUR at the ECB rate of the transaction day (historical rate); without one the day's flow is unknown, not unconverted
            factor = _eur_factor(conn, r["currency"], str(r["transaction_date"])[:10], fx_cfg, fx_cache, table_cache)
            if factor is None:
                unconverted += 1
                symbol = str(securities[sid]["symbol"] if sid in securities and securities[sid]["symbol"] else sid)
                if symbol not in fx_missing:
                    fx_missing.append(symbol)
                if kind == "DIVIDEND":
                    dividends = None
                elif kind in ("BUY", "SELL"):  # a transfer's flow is its market value (below), not its booked amount
                    flow = None
                if kind in ("BUY", "TRANSFERIN"):
                    basis_unknown.add(key)
                factor = 0.0  # the share quantity still moves; the unknown amount is carried by the flags above
            eur = {"transaction_type": kind, "amount": float(r["amount"] or 0.0) * factor, "fees": float(r["fees"] or 0.0) * factor,
                   "taxes": float(r["taxes"] or 0.0) * factor}
            quantity = float(r["shares"] or 0.0) * corporate_actions.cumulative_split_factor(actions[sid], str(r["transaction_date"]), None)
            cash_flow, cash_dividends = _cash(eur, 0.0, 0.0)
            if kind in ("TRANSFERIN", "TRANSFEROUT"):
                # a security transfer (opening holding, depot transfer, broker delivery) moves its market value of the day, not its booked cost basis:
                # no return out of the gain made before, in neither depot
                transfer_price = price_eur(sid, text)
                cash_flow = None if transfer_price is None else (quantity if kind == "TRANSFERIN" else -quantity) * transfer_price
                if transfer_price is None:
                    opening_unvalued.append(str(securities[sid]["symbol"] if sid in securities and securities[sid]["symbol"] else sid))
            flow = None if flow is None or cash_flow is None else flow + cash_flow
            dividends = None if dividends is None else dividends + cash_dividends
            s = state.setdefault(key, [0.0, 0.0, 0.0])
            s[0], s[1], s[2] = apply_cost_basis(s[0], s[1], s[2], kind, quantity, eur["amount"], eur["fees"], eur["taxes"])
            if abs(s[0]) < 1e-9:
                s[0] = s[1] = 0.0
                basis_unknown.discard(key)  # a closed position starts a new cost basis
        held = {key: s for key, s in state.items() if s[0] > 0}
        value: Optional[float] = 0.0
        missing: list[str] = []
        for (_, sid), s in held.items():
            p = price_eur(sid, text)
            if p is None:
                symbol = str(securities[sid]["symbol"] if sid in securities and securities[sid]["symbol"] else sid)
                if symbol not in missing:
                    missing.append(symbol)
            elif value is not None:
                value += s[0] * p
        if missing:
            value = None
        invested = None if any(key in basis_unknown for key in held) else sum(s[1] for s in held.values())
        point = {"date": text, "invested_eur": None if invested is None else round(invested, 2),
                 "market_value_eur": None if value is None else round(value, 2),
                 "unrealized_eur": None if value is None or invested is None else round(value - invested, 2), "positions": len({sid for _, sid in held}),
                 "flow_eur": None if flow is None else round(flow, 2), "dividends_eur": None if dividends is None else round(dividends, 2)}
        if missing:
            point["missing"] = missing
        if fx_missing:
            point["fx_missing"] = fx_missing
        if opening_unvalued:
            point["opening_unvalued"] = opening_unvalued
        points.append(point)
        day += timedelta(days=1)
    first_valued = next((p["date"] for p in points if p["market_value_eur"] is not None and p["positions"]), None)
    unvalued: dict[str, int] = {}
    for p in points:
        for symbol in p.get("missing", ()):
            unvalued[symbol] = unvalued.get(symbol, 0) + 1
    return {"base_currency": BASE, "points": points, "first_valued_date": first_valued, "end": last_day.isoformat(),
            "non_eur_transactions": non_eur_cash, "unconverted_transactions": unconverted, "periods": periods(points, last_day),
            "unvalued_days": dict(sorted(unvalued.items(), key=lambda kv: -kv[1])),
            "fx_from": {r[0]: r[1] for r in conn.execute("SELECT quote_currency, MIN(rate_date) FROM fx_rates WHERE base_currency = ? GROUP BY quote_currency", (BASE,))},
            "basis": "invested = cost basis of the holdings (average cost); market value = daily close x ECB rate of that day; "
                     "a day with one unvalued holding has no market value; flow = buys (amount + fees + taxes) minus sells (amount - fees - taxes), "
                     "a security transfer (opening holding, depot transfer, delivery) at its market value of the day, "
                     "amounts in another currency at the ECB rate of the transaction day (without one the flow is unknown); "
                     "performance = time-weighted return of the valued days, chained only over days without a gap"}


def _cash(row: Any, flow: float, dividends: float) -> tuple[float, float]:
    """The external cash flow of one buy (+) or sell (-), and the dividends paid out (income); a transfer's flow is its market value (``portfolio_history``)."""
    amount, fees, taxes = float(row["amount"] or 0.0), float(row["fees"] or 0.0), float(row["taxes"] or 0.0)
    kind = row["transaction_type"]
    if kind == "BUY":
        flow += amount + fees + taxes
    elif kind == "SELL":
        flow -= amount - fees - taxes
    elif kind == "DIVIDEND":
        dividends += amount - fees - taxes
    return flow, dividends


PERIODS: tuple[tuple[str, Optional[int]], ...] = (("1M", 1), ("3M", 3), ("6M", 6), ("1J", 12), ("3J", 36), ("5J", 60), ("MAX", None))


def _months_back(day: date, months: int) -> date:
    month = day.month - months
    year = day.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    for d in (day.day, 30, 29, 28):
        try:
            return date(year, month, d)
        except ValueError:
            continue
    return date(year, month, 28)


def performance(points: list[dict[str, Any]], start: str, end: str) -> dict[str, Any]:
    """Value change and time-weighted return between two days.

    Daily return ``(V_t - flow_t + dividends_t) / V_t-1 - 1``: buys and sells are external flows, not performance; dividends are income.  The
    chain needs a market value on every day of the span (a gap makes the return unknown, never estimated)."""
    span = [p for p in points if start <= p["date"] <= end]
    if not span:
        return {"start": start, "end": end, "available": False, "reason": T("keine Tage im Zeitraum")}
    first, last = span[0], span[-1]
    out: dict[str, Any] = {"start": first["date"], "end": last["date"], "value_start_eur": first["market_value_eur"], "value_end_eur": last["market_value_eur"]}
    unknown_cash = [p["date"] for p in span[1:] if p.get("flow_eur") is None or p.get("dividends_eur") is None]
    if unknown_cash:
        return {**out, "available": False, "reason": T("{0} Tage mit Zahlungen ohne EUR-Kurs oder Übertrag ohne Kurs am Tag (erster {1})", len(unknown_cash), unknown_cash[0])}
    flows = sum(p["flow_eur"] for p in span[1:])
    dividends = sum(p["dividends_eur"] for p in span[1:])
    out.update({"net_flows_eur": round(flows, 2), "dividends_eur": round(dividends, 2)})
    gaps = [p["date"] for p in span if p["market_value_eur"] is None]
    if gaps:
        return {**out, "available": False, "reason": T("{0} Tage ohne Depotwert (erster {1})", len(gaps), gaps[0])}
    index = 1.0
    for previous, current in zip(span, span[1:]):
        if previous["market_value_eur"] and previous["market_value_eur"] > 0:
            index *= (current["market_value_eur"] - current["flow_eur"] + current["dividends_eur"]) / previous["market_value_eur"]
    gain = last["market_value_eur"] - first["market_value_eur"] - flows + dividends
    return {**out, "available": True, "value_change_eur": round(last["market_value_eur"] - first["market_value_eur"], 2), "result_eur": round(gain, 2),
            "twr_pct": round((index - 1.0) * 100.0, 4)}


def periods(points: list[dict[str, Any]], end: date) -> list[dict[str, Any]]:
    """The fixed periods of the chart; MAX starts with the first fully valued day (the history before has no market value)."""
    first_valued = next((p["date"] for p in points if p["market_value_eur"] is not None and p["positions"]), None)
    out = []
    for label, months in PERIODS:
        if months is None:
            start = first_valued
        else:
            start = _months_back(end, months).isoformat()
            if first_valued and start < first_valued:
                out.append({"period": label, "start": start, "end": end.isoformat(), "available": False,
                            "reason": T("Depotwert erst ab {0} rekonstruierbar", first_valued)})
                continue
        out.append({"period": label, **(performance(points, start, end.isoformat()) if start else {"available": False, "reason": T("kein bewertbarer Tag")})})
    return out
