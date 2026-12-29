# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Historical stress phases of one depot or of the total portfolio (v1.9.0, package RS04).

The question this module answers is *how far a past stress phase can be reconstructed from the price and FX data that is actually
stored* -- and it answers it twice, with two views that are deliberately kept apart:

``actual_development``            (a) the depot as it really was: the daily EUR value of the holdings replayed from the stored
                                   transactions (:func:`portfolio_history.portfolio_history`) and the time-weighted return of the window
                                   (:func:`portfolio_history.performance`).  It is only available for the days on which a price and an FX
                                   rate exist; a day without one has no value and is named, never bridged.
``hypothetical_on_current_holdings`` (b) what the stored returns of the window would have done to *today's* holdings: the price return of
                                   each open position over the window, in its trading currency and in EUR, applied to the quantity held
                                   today.  This is a counterfactual, not a history: today's positions did not exist back then.

Nothing is invented here: no substitute prices, no reconstruction of a missing series, no new data source.  A window that the stored data
cannot cover says so per security (:func:`trading_analytics.quality_status` for the bar count, ``fx_coverage`` for the rate coverage) and
the phase is labelled ``reconstructable: partial|not_reconstructable`` with the reason.

Read-only: only SELECTs, no write, no network, no new table.
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from typing import Any, Optional, Sequence

import fx_resolver
import portfolio_history
import portfolio_risk_profile
import portfolio_scope
import trading_analytics
from strategy_config import DataQualityConfig, FXConfig
from engine_i18n import T

__all__ = [
    "PHASE_PRESETS",
    "phase_window",
    "data_coverage",
    "actual_development",
    "hypothetical_on_current_holdings",
    "stress_phases",
]

#: The named stress phases of the task; the windows are calendar windows, the data decides what can be shown.
PHASE_PRESETS: tuple[dict[str, str], ...] = (
    {"key": "finanzkrise-2008", "label": "Finanzkrise 2008", "start": "2008-01-01", "end": "2009-03-31"},
    {"key": "covid-2020", "label": "COVID-19-Markteinbruch 2020", "start": "2020-01-01", "end": "2020-06-30"},
    {"key": "zins-tech-2022", "label": "Zins- und Technologiekorrektur 2022", "start": "2022-01-01", "end": "2022-12-31"},
)


def _num(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number


def phase_window(start: str, end: str) -> dict[str, str]:
    """A freely chosen historical window, normalised to ``YYYY-MM-DD`` and checked."""
    first, last = str(start)[:10], str(end)[:10]
    date.fromisoformat(first)
    date.fromisoformat(last)
    if last < first:
        raise ValueError(T("Zeitraum endet vor seinem Anfang: {0} .. {1}", first, last))
    return {"start": first, "end": last}


def _bars(conn: sqlite3.Connection, security_id: int, start: str, end: str) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute(
        "SELECT trade_date, close, currency FROM market_data WHERE security_id = ? AND close IS NOT NULL AND close > 0 "
        "AND trade_date >= ? AND trade_date <= ? ORDER BY trade_date", (int(security_id), start, end))]


def _open_positions(conn: sqlite3.Connection, portfolio_id: Optional[int]) -> list[dict[str, Any]]:
    """The positions held today in the requested scope, with today's quantity and EUR value (``portfolio_history.holdings``)."""
    previous = portfolio_scope.current(conn)
    try:
        portfolio_scope.scope(conn, portfolio_id)
        holdings = portfolio_history.holdings(conn)
    finally:
        if previous is None:
            portfolio_scope.unscope(conn)
        else:
            portfolio_scope.scope(conn, previous)
    return holdings.get("positions") or []


def _covers_window(bars: Sequence[dict[str, Any]], start: str, max_age_days: int) -> bool:
    """The stored series reaches the start of the window: at least two closes, the first one within the market-data age rule."""
    if len(bars) < 2:
        return False
    first = date.fromisoformat(str(bars[0]["trade_date"])[:10])
    return first <= date.fromisoformat(start) + timedelta(days=max_age_days)


def data_coverage(conn: sqlite3.Connection, start: str, end: str, *, portfolio_id: Optional[int] = None,
                  positions: Optional[Sequence[dict[str, Any]]] = None,
                  data_quality: Optional[DataQualityConfig] = None) -> dict[str, Any]:
    """Which of the requested positions actually have stored bars -- and FX rates -- over the whole window.

    ``bars_in_window`` is the number of stored daily closes in the window, ``quality`` the usual :func:`trading_analytics.quality_status`
    of that count.  A position is ``covered`` only when its series reaches the start of the window (``partial_window`` otherwise: it
    starts inside the window and would only show part of the phase) and, for another currency, an FX rate exists."""
    window = phase_window(start, end)
    max_age = (data_quality or DataQualityConfig()).market_data_max_age_days
    if positions is None:
        positions = _open_positions(conn, portfolio_id)
    fx_cfg, table_cache = FXConfig(), {}
    rows: list[dict[str, Any]] = []
    for position in positions:
        sid = int(position["security_id"])
        bars = _bars(conn, sid, window["start"], window["end"])
        currency = position.get("price_currency") or position.get("currency")
        rate = None if str(currency or "EUR").upper() == "EUR" else fx_resolver.resolve_fx_rate(
            conn, currency, "EUR", window["end"], fx_cfg, table_exists_cache=table_cache)
        fx_ok = str(currency or "EUR").upper() == "EUR" or (rate is not None and rate.conversion_factor is not None)
        reaches_start = _covers_window(bars, window["start"], max_age)
        rows.append({
            "security_id": sid, "symbol": position.get("symbol"), "name": position.get("name"),
            "currency": currency, "asset_type": position.get("asset_type"),
            "quantity_today": position.get("quantity"), "market_value_today_eur": position.get("market_value_eur"),
            "bars_in_window": len(bars), "quality": trading_analytics.quality_status(len(bars)),
            "first_bar": str(bars[0]["trade_date"])[:10] if bars else None,
            "partial_window": bool(bars) and not reaches_start,
            "fx_rate_available": None if rate is None else rate.conversion_factor is not None,
            "fx_rate_date": None if rate is None else rate.rate_date,
            "covered": reaches_start and fx_ok,
        })
    covered = sum(1 for r in rows if r["covered"])
    today_total = sum(_num(r["market_value_today_eur"]) or 0.0 for r in rows)
    covered_value = sum(_num(r["market_value_today_eur"]) or 0.0 for r in rows if r["covered"])
    return {"start": window["start"], "end": window["end"], "positions": rows,
            "covered_positions": covered, "uncovered_positions": len(rows) - covered,
            "partial_window_positions": sum(1 for r in rows if r["partial_window"]),
            "coverage_pct": round(covered / len(rows) * 100.0, 1) if rows else None,
            "covered_value_pct": round(covered_value / today_total * 100.0, 1) if today_total else None}


def actual_development(conn: sqlite3.Connection, start: str, end: str, *, portfolio_id: Optional[int] = None,
                       data_quality: Optional[DataQualityConfig] = None,
                       fx_config: Optional[FXConfig] = None) -> dict[str, Any]:
    """View (a): the depot's real value in the window, replayed from the stored transactions and stored closes.

    The value of a day is ``None`` when one held position has no price or no FX rate that day (``portfolio_history`` rule); the window is
    reported as not calculable when the replay cannot cover it, with the reason and the named gaps."""
    window = phase_window(start, end)
    previous = portfolio_scope.current(conn)
    try:
        portfolio_scope.scope(conn, portfolio_id)
        history = portfolio_history.portfolio_history(conn, window["end"], data_quality=data_quality, fx_config=fx_config,
                                                     portfolio_id=portfolio_id)
        days = portfolio_risk_profile.trading_days(conn)
    finally:
        if previous is None:
            portfolio_scope.unscope(conn)
        else:
            portfolio_scope.scope(conn, previous)
    points = [p for p in (history.get("points") or []) if window["start"] <= p["date"] <= window["end"]]
    valued = [p for p in points if p["market_value_eur"] is not None]
    result = portfolio_history.performance(points, window["start"], window["end"]) if points else {
        "available": False, "reason": T("keine Transaktionen im Zeitraum")}
    gaps = sorted({symbol for p in points for symbol in p.get("missing", ())})
    fx_gaps = sorted({symbol for p in points for symbol in p.get("fx_missing", ())})
    first_valued = history.get("first_valued_date")
    drawdown = portfolio_risk_profile.max_drawdown(portfolio_risk_profile.return_index(points, days), None) if points else {
        "available": False, "reason": T("keine Tage im Zeitraum")}
    return {
        "view": "actual_development",
        "view_label": T("Tatsächliche historische Depotentwicklung"),
        "start": window["start"], "end": window["end"],
        "portfolio": portfolio_scope.label(conn, portfolio_id),
        "days": len(points), "valued_days": len(valued),
        "first_valued_date": first_valued,
        "value_start_eur": valued[0]["market_value_eur"] if valued else None,
        "value_end_eur": valued[-1]["market_value_eur"] if valued else None,
        "performance": result,
        "twr_pct": result.get("twr_pct"),
        "max_drawdown_pct": drawdown.get("depth_pct") if drawdown.get("available") else (0.0 if "depth_pct" in drawdown else None),
        "drawdown": drawdown,
        "missing_prices": gaps, "missing_fx": fx_gaps,
        "unvalued_days": history.get("unvalued_days") or {},
        "reconstructable": "yes" if result.get("available") else "no",
        "reason": result.get("reason") or (T("Depotwert erst ab {0} rekonstruierbar", first_valued) if first_valued and first_valued > window["start"] else None),
    }


def _window_return(bars: Sequence[dict[str, Any]]) -> Optional[float]:
    """The price return of one stored series over the window, in its trading currency: last close / first close - 1."""
    if len(bars) < 2:
        return None
    first, last = _num(bars[0]["close"]), _num(bars[-1]["close"])
    if not first:
        return None
    return (last / first - 1.0) * 100.0


def hypothetical_on_current_holdings(conn: sqlite3.Connection, start: str, end: str, *, portfolio_id: Optional[int] = None,
                                     fx_config: Optional[FXConfig] = None) -> dict[str, Any]:
    """View (b): the stored returns of the window applied to *today's* holdings -- a counterfactual, not a history.

    Each open position contributes its own stored price return over the window (trading currency) and, where an FX rate exists at both
    ends, its EUR return; the hypothetical value is today's market value grown by that return.  A position without a stored series in the
    window contributes nothing and is listed as a gap -- it is never given a substitute price."""
    window = phase_window(start, end)
    positions = _open_positions(conn, portfolio_id)
    fx_cfg = fx_config or FXConfig()
    max_age = DataQualityConfig().market_data_max_age_days
    table_cache: dict[str, bool] = {}
    rows: list[dict[str, Any]] = []
    for position in positions:
        sid = int(position["security_id"])
        bars = _bars(conn, sid, window["start"], window["end"])
        partial = bool(bars) and not _covers_window(bars, window["start"], max_age)
        local = None if partial else _window_return(bars)
        currency = position.get("price_currency") or position.get("currency") or "EUR"
        today = _num(position.get("market_value_eur"))
        first_date = str(bars[0]["trade_date"])[:10] if bars else None
        last_date = str(bars[-1]["trade_date"])[:10] if bars else None
        eur = None
        if local is not None and str(currency).upper() != "EUR":
            start_rate = fx_resolver.resolve_fx_rate(conn, currency, "EUR", first_date, fx_cfg, table_exists_cache=table_cache)
            end_rate = fx_resolver.resolve_fx_rate(conn, currency, "EUR", last_date, fx_cfg, table_exists_cache=table_cache)
            if start_rate.conversion_factor and end_rate.conversion_factor:
                # EUR return = (1 + local return) * (end factor / start factor) - 1
                eur = ((1.0 + local / 100.0) * (end_rate.conversion_factor / start_rate.conversion_factor) - 1.0) * 100.0
        elif local is not None:
            eur = local
        rows.append({
            "security_id": sid, "symbol": position.get("symbol"), "name": position.get("name"), "currency": currency,
            "bars_in_window": len(bars), "quality": trading_analytics.quality_status(len(bars)),
            "first_bar": first_date, "last_bar": last_date,
            "return_local_pct": None if local is None else round(local, 4),
            "return_eur_pct": None if eur is None else round(eur, 4),
            "market_value_today_eur": today,
            "hypothetical_value_today_eur": None if today is None or eur is None else round(today * (1.0 + eur / 100.0), 2),
            "hypothetical_change_eur": None if today is None or eur is None else round(today * (eur / 100.0), 2),
            "gap": (None if bars and not partial else
                    T("Kurse erst ab {0}: nur Teilfenster, nicht verwendet", first_date) if partial else T("keine gespeicherten Kurse im Zeitraum")),
        })
    usable = [r for r in rows if r["return_eur_pct"] is not None]
    today_total = sum(r["market_value_today_eur"] or 0.0 for r in usable)
    all_today = sum(_num(r["market_value_today_eur"]) or 0.0 for r in rows)
    hypothetical_total = sum(r["hypothetical_value_today_eur"] or 0.0 for r in usable)
    return {
        "view": "hypothetical_on_current_holdings",
        "view_label": T("Hypothetische Anwendung historischer Renditen auf heutige Bestände"),
        "start": window["start"], "end": window["end"],
        "portfolio": portfolio_scope.label(conn, portfolio_id),
        "positions": rows,
        "usable_positions": len(usable), "gap_positions": len(rows) - len(usable),
        "covered_value_pct": round(today_total / all_today * 100.0, 1) if all_today else None,
        "market_value_today_eur": round(today_total, 2) if usable else None,
        "hypothetical_value_today_eur": round(hypothetical_total, 2) if usable else None,
        "hypothetical_change_eur": round(hypothetical_total - today_total, 2) if usable else None,
        "hypothetical_change_pct": round((hypothetical_total / today_total - 1.0) * 100.0, 4) if today_total else None,
        "note": T("Gegenfaktisch: die Renditen des Zeitraums werden auf die heutigen Stückzahlen angewendet; die heutigen Bestände existierten damals nicht."),
    }


def stress_phases(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *,
                  phases: Optional[Sequence[dict[str, str]]] = None,
                  data_quality: Optional[DataQualityConfig] = None,
                  fx_config: Optional[FXConfig] = None) -> dict[str, Any]:
    """Both views of every named phase (plus any freely chosen window), with the data coverage that decides what is reconstructable."""
    chosen = list(phases) if phases else [dict(p) for p in PHASE_PRESETS]
    out: list[dict[str, Any]] = []
    for phase in chosen:
        window = phase_window(str(phase["start"]), str(phase["end"]))
        positions = _open_positions(conn, portfolio_id)
        coverage = data_coverage(conn, window["start"], window["end"], portfolio_id=portfolio_id, positions=positions,
                                 data_quality=data_quality)
        actual = actual_development(conn, window["start"], window["end"], portfolio_id=portfolio_id,
                                    data_quality=data_quality, fx_config=fx_config)
        hypothetical = hypothetical_on_current_holdings(conn, window["start"], window["end"], portfolio_id=portfolio_id,
                                                        fx_config=fx_config)
        covered = coverage["covered_positions"]
        total = len(coverage["positions"])
        out.append({
            "key": phase.get("key"), "label": T(phase.get("label")) if phase.get("label") else f"{window['start']} – {window['end']}",
            "start": window["start"], "end": window["end"],
            "reconstructable": "yes" if covered and covered == total else ("partial" if covered else "no"),
            "coverage": coverage,
            "actual_development": actual,
            "hypothetical_on_current_holdings": hypothetical,
        })
    return {"base_currency": portfolio_history.BASE, "phases": out,
            "views": {"actual_development": T("(a) tatsächliche historische Depotentwicklung aus Transaktionen und gespeicherten Kursen"),
                      "hypothetical_on_current_holdings": T("(b) hypothetische Anwendung der historischen Renditen auf die heutigen Bestände")}}
