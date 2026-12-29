"""Risk profile of one depot or of the total portfolio (v1.9.0, package RS01).

Read-only: nothing here changes holdings, transactions or cash values.  Every figure is
calculated by the module that already owns it --

* the daily EUR value series of the depot: :mod:`portfolio_history`
* annualized volatility and the drawdown helpers: :mod:`trading_analytics`
* sector concentration and its guard: :mod:`sector_overview`
* company / ETF look-through concentration: :mod:`effective_exposure`
* conversion of the position currencies: :mod:`fx_resolver`
* the depot's own strategy: :mod:`depot_strategy`
* one depot versus the total: :mod:`portfolio_scope`

No second engine, no new dependency, no new table.  A figure that cannot be calculated from
the data that is actually stored stays ``None`` and says why; it is never estimated.
"""
from __future__ import annotations

import math
import sqlite3
from datetime import date
from typing import Any, Optional

# The trading modules import each other by plain module name (see portfolio_construction.py).
import analysis_engine  # noqa: F401  (imported lazily below, kept for the tool inventory)
import depot_strategy
import effective_exposure
import fx_resolver
import portfolio_construction
import portfolio_history
import portfolio_risk
import portfolio_scope
import sector_overview
import trading_analytics
from engine_i18n import T

__all__ = [
    "build_risk_profile",
    "daily_return_series",
    "portfolio_volatility_pct",
    "max_drawdown",
    "concentration",
    "currency_exposure",
    "risk_contributions",
    "position_volatility_pct",
    "strategy_conformity",
    "VOLATILITY_WINDOW_DAYS",
    "DRAWDOWN_WINDOW_DAYS",
]

#: Trading days of the volatility window (the same default as :mod:`trading_analytics`).
VOLATILITY_WINDOW_DAYS = trading_analytics.VOLATILITY_DAYS
#: Trading days of the drawdown window (the same default as :mod:`trading_analytics`).
DRAWDOWN_WINDOW_DAYS = trading_analytics.DRAWDOWN_WINDOW_DAYS


def _num(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if number != number else number


def daily_returns(points: list[dict[str, Any]], trading_days: Optional[set[str]] = None) -> list[tuple[str, float]]:
    """``(date, return)`` of the depot's EUR market value, in the definition of
    :func:`portfolio_history.performance`: ``(V_t - flow_t + dividends_t) / V_t-1 - 1``.

    ``trading_days`` (the dates with a stored close of a held security) restricts the returns to trading
    days: the calendar days in between (weekends, holidays) carry the last close forward and would add
    zero returns.  Their flows and dividends are added to the next trading day's interval.

    Buys and sells are external flows and therefore no return.  An interval without a market value at
    either end, or with a flow or dividend that could not be converted to EUR (``None``), has an unknown
    return: it is skipped and the chain restarts -- never estimated.
    """
    out: list[tuple[str, float]] = []
    previous: Optional[float] = None
    flow: Optional[float] = 0.0
    dividends: Optional[float] = 0.0
    for point in points:
        day = str(point.get("date"))
        point_flow, point_dividends = point.get("flow_eur", 0.0), point.get("dividends_eur", 0.0)
        flow = None if flow is None or point_flow is None else flow + (_num(point_flow) or 0.0)
        dividends = None if dividends is None or point_dividends is None else dividends + (_num(point_dividends) or 0.0)
        if trading_days is not None and day not in trading_days:
            continue
        value = _num(point.get("market_value_eur"))
        if value is None or value <= 0:
            previous, flow, dividends = None, 0.0, 0.0
            continue
        if previous is not None and flow is not None and dividends is not None:
            out.append((day, (value - flow + dividends) / previous - 1.0))
        previous, flow, dividends = value, 0.0, 0.0
    return out


def daily_return_series(points: list[dict[str, Any]], trading_days: Optional[set[str]] = None) -> list[float]:
    """The returns of :func:`daily_returns` without their dates."""
    return [value for _, value in daily_returns(points, trading_days)]


def trading_days(conn: sqlite3.Connection) -> set[str]:
    """The dates with a stored close of a security the (scoped) transactions ever held."""
    return {str(r[0])[:10] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM market_data WHERE close IS NOT NULL AND close > 0 "
        "AND security_id IN (SELECT DISTINCT security_id FROM transactions)")}


def return_index(points: list[dict[str, Any]], trading_days: Optional[set[str]] = None) -> list[dict[str, Any]]:
    """The flow-adjusted value index (start 100) of the depot: :func:`daily_returns` chained.

    Buys and sells move the market value but not the index, so a drawdown on the index is a loss of
    value, not a withdrawal.  An unknown interval (see :func:`daily_returns`) adds no return: the index
    stays on its last level, nothing is estimated for the gap.
    """
    returns = daily_returns(points, trading_days)
    if not returns:
        return []
    known = dict(returns)
    first = next(str(p["date"]) for p in points if (trading_days is None or str(p["date"]) in trading_days)
                 and _num(p.get("market_value_eur")))
    out = [{"date": first, "market_value_eur": 100.0}]
    level = 100.0
    for point in points:
        day = str(point["date"])
        if day <= first or day not in known:
            continue
        level *= 1.0 + known[day]
        out.append({"date": day, "market_value_eur": level})
    return out


def portfolio_volatility_pct(points: list[dict[str, Any]], window: int = VOLATILITY_WINDOW_DAYS,
                             trading_days: Optional[set[str]] = None) -> Optional[float]:
    """Annualized volatility (percent) of the depot's daily returns on trading days; ``None`` without enough days.

    The standard deviation is :func:`trading_analytics.annualized_volatility_pct`, the same
    figure (window in trading days, annualized with sqrt(252)) the single security uses.
    """
    returns = daily_return_series(points, trading_days)
    if len(returns) < 2:
        return None
    # trading_analytics.annualized_volatility_pct expects a close series and derives the returns
    # itself, so the flow-adjusted returns are compounded back into an index of the same shape.
    index = [1.0]
    for value in returns[-(window + 1):]:
        index.append(index[-1] * (1.0 + value))
    return trading_analytics.annualized_volatility_pct(index, window)


def max_drawdown(points: list[dict[str, Any]], window: Optional[int] = DRAWDOWN_WINDOW_DAYS) -> dict[str, Any]:
    """The deepest peak-to-trough decline of a value series, with its recovery.

    The risk profile passes the flow-adjusted :func:`return_index`, so buys and sells are no drawdown.
    ``available`` is ``False`` when the series has no two valued days.  ``recovery_date``
    stays ``None`` while the value has not reached the old peak again -- an open drawdown, not a
    missing figure.
    """
    series = [(p["date"], _num(p.get("market_value_eur"))) for p in points]
    series = [(day, value) for day, value in series if value is not None and value > 0]
    if window:
        series = series[-int(window):]
    if len(series) < 2:
        return {"available": False, "reason": T("keine bewerteten Tage in der Historie"), "days": len(series)}

    peak_value = peak_date = None
    worst = {"depth_pct": 0.0, "peak_date": None, "trough_date": None, "trough_value": None}
    for day, value in series:
        if peak_value is None or value > peak_value:
            peak_value, peak_date = value, day
        depth = (value / peak_value - 1.0) * 100.0 if peak_value else 0.0
        if depth < worst["depth_pct"]:
            worst = {"depth_pct": depth, "peak_date": peak_date, "trough_date": day, "trough_value": value}

    out: dict[str, Any] = {
        "available": worst["depth_pct"] < 0.0,
        "depth_pct": worst["depth_pct"] if worst["depth_pct"] < 0.0 else 0.0,
        "peak_date": worst["peak_date"], "trough_date": worst["trough_date"],
        "peak_value": None, "trough_value": None,
        "days_peak_to_trough": None, "days_trough_to_recovery": None, "recovery_date": None,
        "open": True, "days": len(series), "window_days": window,
    }
    if not out["available"]:
        out["reason"] = T("der Verlauf ist nie unter sein Hoch gefallen")
        return out

    peak_value = _num(dict((d, v) for d, v in series).get(worst["peak_date"]))
    out["peak_value"] = peak_value
    out["trough_value"] = worst["trough_value"]
    out["days_peak_to_trough"] = _days_between(worst["peak_date"], worst["trough_date"])
    recovery = next((day for day, value in series
                     if worst["trough_date"] < day and peak_value is not None and value >= peak_value), None)
    out["recovery_date"] = recovery
    out["open"] = recovery is None
    out["days_trough_to_recovery"] = _days_between(worst["trough_date"], recovery) if recovery else None
    return out


def _days_between(start: Optional[str], end: Optional[str]) -> Optional[int]:
    from datetime import date as _date

    def parse(text: Optional[str]) -> Optional[_date]:
        if not text:
            return None
        try:
            return _date.fromisoformat(str(text)[:10])
        except ValueError:
            return None

    first, last = parse(start), parse(end)
    return (last - first).days if first and last else None


def concentration(conn: sqlite3.Connection, *, as_of: Optional[str] = None,
                  context: Optional[Any] = None, max_sector_weight: Optional[float] = None,
                  lookthrough: bool = True, top: int = 10) -> dict[str, Any]:
    """Where the invested value sits: per position, per company (ETF look-through) and per sector.

    The sector figures and their guard come from :func:`sector_overview.build_sector_overview`, the
    company figures from :func:`effective_exposure.build_effective_exposure` -- the same numbers the
    portfolio construction shows.  ``top_positions`` lists the capital weights, not risk contributions.
    """
    holdings = portfolio_history.holdings(conn, as_of)
    positions = holdings.get("positions") or []
    total = _num((holdings.get("totals") or {}).get("market_value_eur")) or 0.0

    sectors = sector_overview.build_sector_overview(
        conn, as_of=as_of, max_sector_weight=max_sector_weight, lookthrough=lookthrough, context=context)
    companies = effective_exposure.build_effective_exposure(
        conn, as_of=as_of, top=top, context=context, with_companies=True)

    top_positions = [{"security_id": p.get("security_id"), "symbol": p.get("symbol"), "name": p.get("name"),
                      "market_value_eur": p.get("market_value_eur"), "weight_pct": p.get("weight_pct"),
                      "strategy": p.get("strategy")} for p in positions[:top]]
    weights = [w for w in (_num(p.get("weight_pct")) for p in positions) if w is not None]
    groups = sectors.get("sectors") or []
    sector_rows = [{"label": g.get("label"), "kind": g.get("kind"), "market_value_eur": g.get("market_value_eur"),
                    "weight_pct": g.get("weight_pct"), "guard_status": g.get("guard_status"),
                    "limit_pct": g.get("limit_pct"), "headroom_pct": g.get("headroom_pct"),
                    "position_count": g.get("position_count")} for g in groups]
    company_rows = [{k: c.get(k) for k in ("isin", "name", "effective_value_eur", "effective_weight_pct",
                                            "direct_value_eur", "etf_value_eur", "position_count")}
                    for c in (companies.get("top") or [])[:top]]
    return {
        "as_of": holdings.get("as_of"), "base_currency": holdings.get("base_currency"),
        "total_market_value_eur": total, "position_count": len(positions),
        "top_positions": top_positions,
        "largest_position_weight_pct": max(weights) if weights else None,
        "top_n_weight_pct": sum(weights[:top]) if weights else None,
        "herfindahl_index": sum((w / 100.0) ** 2 for w in weights) if weights else None,
        "sectors": sector_rows, "companies": company_rows,
        "sector_limit_pct": sectors.get("limit_pct"), "lookthrough_enabled": bool(sectors.get("lookthrough_enabled")),
        "effective_top_share_pct": companies.get("top_share_pct"),
        "effective_company_count": companies.get("company_count"),
    }


def currency_exposure(conn: sqlite3.Connection, positions: list[dict[str, Any]],
                      as_of: Optional[str] = None, config: Optional[Any] = None) -> dict[str, Any]:
    """The invested EUR value per quote currency of the positions, with the ECB rate that is actually stored.

    ``market_value_eur`` is already the EUR value of the position (:func:`portfolio_history.holdings`);
    the rate is shown for information only.  The currency is the position's *quote* currency: a US share
    or an ETF with US holdings that is quoted in EUR counts as EUR.  A currency without a usable ECB rate
    is named in ``unresolved`` -- no fallback rate, no estimate.
    """
    base = "EUR"
    if not as_of:
        as_of = date.today().isoformat()
    by_currency: dict[str, dict[str, Any]] = {}
    for position in positions:
        value = _num(position.get("market_value_eur"))
        if value is None:
            continue
        currency = (position.get("price_currency") or base).upper()
        row = by_currency.setdefault(currency, {"currency": currency, "positions": 0, "market_value_eur": 0.0,
                                                "rate": None, "rate_date": None, "source": None, "quality": None})
        row["positions"] += 1
        row["market_value_eur"] += value

    total = sum(row["market_value_eur"] for row in by_currency.values())
    rows = []
    for currency in sorted(by_currency):
        row = by_currency[currency]
        if currency == base:
            row.update({"rate": 1.0, "rate_date": None, "source": "base currency", "quality": "base"})
        else:
            resolution = fx_resolver.resolve_fx_rate(conn, currency, base, as_of, config)
            quality = getattr(getattr(resolution, "quality", None), "status", None)
            row.update({"rate": _num(getattr(resolution, "rate", None)),
                        "rate_date": getattr(resolution, "rate_date", None),
                        "source": getattr(resolution, "source", None),
                        "quality": getattr(quality, "value", quality)})
        row["weight_pct"] = row["market_value_eur"] / total * 100.0 if total else 0.0
        rows.append(row)

    unresolved = [row["currency"] for row in rows if row["currency"] != base and row.get("rate") is None]
    return {
        "base_currency": base, "as_of": as_of, "currencies": rows,
        "basis": T("Notierungswährung der Position; Marktwerte in EUR, der Kurs ist nur Information"),
        "non_eur_weight_pct": sum(row["weight_pct"] for row in rows if row["currency"] != base),
        "unresolved": unresolved,
        "complete": not unresolved,
    }


def position_volatility_pct(closes: Any, window: int = VOLATILITY_WINDOW_DAYS) -> Optional[float]:
    """Annualized volatility (percent) of one position from its own stored closes; ``None`` without enough days.

    The figure is :func:`trading_analytics.annualized_volatility_pct` -- the function the single security
    analysis uses -- so a position's volatility and the depot's volatility are measured the same way.
    """
    series = [float(closes[key]) for key in sorted(closes)]
    if len(series) < 2:
        return None
    return trading_analytics.annualized_volatility_pct(series, window)


def risk_contributions(conn: sqlite3.Connection, *, as_of: Optional[str] = None,
                       volatility_window: int = VOLATILITY_WINDOW_DAYS, config: Optional[Any] = None,
                       stale_max_age_days: Optional[int] = None) -> dict[str, Any]:
    """Which positions add to the portfolio's volatility: capital weight next to risk contribution.

    Nothing is invented here.  The correlations are :func:`portfolio_risk.return_correlation` with the depot's
    own ``RiskGuardConfig`` (same window, minimum common days and staleness rule as the planner's guard), the
    per-position volatility is :func:`trading_analytics.annualized_volatility_pct`, the capital weight is the
    weight :func:`portfolio_history.holdings` already reports.  From those only the standard decomposition is
    derived: ``cov(i, j) = rho_ij * sigma_i * sigma_j``, portfolio variance ``w' * cov * w``, component
    contribution ``w_i * (cov * w)_i`` and marginal contribution ``(cov * w)_i``.

    A position gets a risk contribution only when its own volatility and *every* correlation pair to the other
    positions that carry a volatility are actually computable; otherwise it is listed with
    ``risk_contribution_pct = None`` and the reason.  The contributions therefore refer to the basis named in
    ``basis`` -- never to a silently reduced portfolio.  There is no total risk score and no ranking: weight and
    risk contribution stay separate fields.
    """
    holdings = portfolio_history.holdings(conn, as_of)
    positions = holdings.get("positions") or []
    cfg = config if config is not None else depot_strategy.config_for(conn)
    max_age = cfg.data_quality.market_data_max_age_days if stale_max_age_days is None else stale_max_age_days
    ids = [int(p["security_id"]) for p in positions if p.get("security_id") is not None]
    inputs = (portfolio_risk.load_risk_inputs(conn, ids, as_of=as_of) if ids
              else portfolio_risk.RiskInputs({}, {}, {}, None, False))
    total = sum(_num(p.get("market_value_eur")) or 0.0 for p in positions)

    sigma: dict[int, Optional[float]] = {}
    rows: dict[int, dict[str, Any]] = {}
    for position in positions:
        sid = int(position["security_id"])
        closes = inputs.closes.get(sid) or {}
        value = _num(position.get("market_value_eur")) or 0.0
        vol = position_volatility_pct(closes, volatility_window)
        sigma[sid] = vol
        rows[sid] = {
            "security_id": sid, "symbol": position.get("symbol"), "name": position.get("name"),
            "strategy": position.get("strategy"), "sector": inputs.sector_of.get(sid),
            "market_value_eur": value,
            "weight_pct": (value / total * 100.0) if total else None,
            "volatility_pct": vol,
            "volatility_status": "AVAILABLE" if vol is not None else "NO_PRICE_HISTORY",
            "price_days": len(closes),
            "risk_contribution_pct": None, "risk_contribution_vol_pct": None,
            "marginal_contribution_pct_per_pp": None,
            "correlation_pairs_missing": 0, "reason": None,
        }

    # -- correlations between the held positions (the planner's own function and limits)
    pair_rows: list[dict[str, Any]] = []
    rho_by_id: dict[tuple[int, int], float] = {}
    unavailable: dict[str, int] = {}
    missing: dict[int, int] = {sid: 0 for sid in ids}
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            rho, days, why = portfolio_risk.return_correlation(
                inputs.closes.get(a) or {}, inputs.closes.get(b) or {},
                window=int(cfg.risk.correlation_window_days), minimum=int(cfg.risk.correlation_min_common_days),
                as_of=inputs.as_of, max_age_days=max_age)
            if rho is None:
                missing[a] += 1
                missing[b] += 1
                unavailable[why or "UNAVAILABLE"] = unavailable.get(why or "UNAVAILABLE", 0) + 1
                pair_rows.append({"a": rows[a]["symbol"], "b": rows[b]["symbol"], "correlation": None,
                                  "common_days": days, "reason": why})
                continue
            rho_by_id[(a, b)] = rho
            pair_rows.append({"a": rows[a]["symbol"], "b": rows[b]["symbol"], "correlation": round(rho, 4),
                              "common_days": days, "reason": None})

    # -- component contributions, only over the positions whose covariance is complete.  A position without a
    # volatility is outside the basis and costs the others nothing; among the rest, the position with the most
    # missing pairs leaves the basis until every remaining pair is known (no correlation is assumed).
    basis = [sid for sid in ids if sigma.get(sid) is not None]

    def pair_known(a: int, b: int) -> bool:
        return (a, b) in rho_by_id or (b, a) in rho_by_id

    while basis:
        gaps = {sid: sum(1 for other in basis if other != sid and not pair_known(sid, other)) for sid in basis}
        worst = max(basis, key=lambda sid: (gaps[sid], -(rows[sid]["market_value_eur"] or 0.0)))
        if gaps[worst] == 0:
            break
        basis.remove(worst)
    for sid in ids:
        missing[sid] = sum(1 for other in ids if other != sid and sigma.get(other) is not None
                           and sigma.get(sid) is not None and not pair_known(sid, other))
    basis_value = sum(rows[sid]["market_value_eur"] or 0.0 for sid in basis)
    portfolio_vol_pct: Optional[float] = None
    if basis and basis_value > 0:
        weight = {sid: (rows[sid]["market_value_eur"] or 0.0) / basis_value for sid in basis}
        covariance: dict[tuple[int, int], float] = {}
        for i, a in enumerate(basis):
            for b in basis[i + 1:]:
                rho = rho_by_id.get((a, b))
                if rho is None:
                    continue
                covariance[(a, b)] = covariance[(b, a)] = rho * (sigma[a] / 100.0) * (sigma[b] / 100.0)
        for sid in basis:
            covariance.setdefault((sid, sid), (sigma[sid] / 100.0) ** 2)
        weighted = {a: sum(covariance[(a, b)] * weight[b] for b in basis) for a in basis}
        variance = sum(weight[a] * weighted[a] for a in basis)
        portfolio_vol_pct = math.sqrt(variance) * 100.0 if variance > 0 else 0.0
        for sid in basis:
            contribution = weight[sid] * weighted[sid]
            # risk_contribution_pct is the share of the portfolio variance (sums to 100 %),
            # risk_contribution_vol_pct the same contribution in volatility units (sums to sigma_p).
            rows[sid]["risk_contribution_vol_pct"] = (contribution / math.sqrt(variance) * 100.0) if variance > 0 else None
            rows[sid]["risk_contribution_pct"] = (contribution / variance * 100.0) if variance > 0 else None
            rows[sid]["marginal_contribution_pct_per_pp"] = (weighted[sid] / math.sqrt(variance)) if variance > 0 else None

    for sid in ids:
        row = rows[sid]
        row["correlation_pairs_missing"] = missing.get(sid, 0)
        if row["risk_contribution_pct"] is None:
            row["reason"] = (T("keine Kurshistorie") if row["volatility_pct"] is None
                             else T("{0} Korrelationspaare nicht berechenbar", missing.get(sid, 0)))

    ordered = sorted((rows[sid] for sid in ids), key=lambda r: -(r["risk_contribution_pct"] or -1.0))
    for row in ordered:
        row["weight_vs_risk"] = _weight_vs_risk(row)
    return {
        "as_of": holdings.get("as_of"), "base_currency": holdings.get("base_currency"),
        "total_market_value_eur": total, "position_count": len(ids),
        "method": {
            "weight": T("Anteil der marktwertgewichteten Position am investierten Marktwert (portfolio_history.holdings)"),
            "volatility": T("annualisierte Volatilitaet der Tagesrenditen der Position in ihrer Handelswaehrung, ohne Wechselkurseffekt (trading_analytics.annualized_volatility_pct, Fenster ") + str(volatility_window) + " Handelstage)",
            "volatility_currency": "Handelswaehrung",
            "correlation": T("portfolio_risk.return_correlation, Fenster ") + str(cfg.risk.correlation_window_days) + T(", mindestens ") + str(cfg.risk.correlation_min_common_days) + T(" gemeinsame Handelstage"),
            "risk_contribution": T("Anteil der Portfoliovarianz: w_i * (cov * w)_i / (w' cov w); cov(i,j) = rho_ij * sigma_i * sigma_j"),
            "marginal_contribution": T("(cov * w)_i / sigma_p -- Aenderung der Portfoliovolatilitaet in Prozentpunkten je 1 Prozentpunkt Kapitalgewicht"),
        },
        "portfolio_volatility_pct": portfolio_vol_pct,
        "basis": {"positions": len(basis), "market_value_eur": basis_value,
                  "weight_of_total_pct": (basis_value / total * 100.0) if total else None,
                  "security_ids": sorted(basis)},
        "positions": ordered,
        "by_sector": _aggregate(ordered, "sector"),
        "by_strategy": _aggregate(ordered, "strategy"),
        "correlations": {"pairs_assessed": sum(1 for p in pair_rows if p["correlation"] is not None),
                         "pairs_unavailable": sum(unavailable.values()),
                         "unavailable_reasons": dict(sorted(unavailable.items())),
                         "threshold": cfg.risk.correlation_threshold,
                         "window_days": int(cfg.risk.correlation_window_days),
                         "min_common_days": int(cfg.risk.correlation_min_common_days),
                         "pairs": pair_rows},
        "data_gaps": {"positions_without_volatility": sorted(str(rows[sid]["symbol"]) for sid in ids if rows[sid]["volatility_pct"] is None),
                      "positions_without_complete_covariance": sorted(str(rows[sid]["symbol"]) for sid in ids if rows[sid]["risk_contribution_pct"] is None),
                      "sectors_unknown": sorted(str(rows[sid]["symbol"]) for sid in ids if rows[sid]["sector"] is None)},
        "complete": bool(ids) and len(basis) == len(ids),
    }


def _aggregate(rows: list[dict[str, Any]], field: str) -> list[dict[str, Any]]:
    """Capital weight and risk contribution of the positions of one sector or one strategy."""
    groups: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = row.get(field)
        group = groups.setdefault(str(key) if key is not None else "UNBEKANNT", {
            field: key, "positions": 0, "market_value_eur": 0.0, "weight_pct": 0.0,
            "risk_contribution_pct": 0.0, "risk_contribution_vol_pct": 0.0, "attributable_positions": 0})
        group["positions"] += 1
        group["market_value_eur"] += row["market_value_eur"] or 0.0
        group["weight_pct"] += row["weight_pct"] or 0.0
        if row["risk_contribution_pct"] is not None:
            group["risk_contribution_pct"] += row["risk_contribution_pct"]
            group["risk_contribution_vol_pct"] += row["risk_contribution_vol_pct"] or 0.0
            group["attributable_positions"] += 1
    out = sorted(groups.values(), key=lambda g: -g["weight_pct"])
    for group in out:
        group["risk_contribution_pct"] = round(group["risk_contribution_pct"], 4)
        group["risk_contribution_vol_pct"] = round(group["risk_contribution_vol_pct"], 6)
        group["weight_pct"] = round(group["weight_pct"], 4)
        group["risk_contribution_minus_weight_pct"] = round(group["risk_contribution_pct"] - group["weight_pct"], 4)
    return out


def _weight_vs_risk(row: dict[str, Any]) -> Optional[str]:
    """The plain statement of the difference between capital weight and risk contribution."""
    contribution = row.get("risk_contribution_pct")
    weight = row.get("weight_pct")
    if contribution is None or weight is None:
        return None
    difference = contribution - weight
    if abs(difference) < 0.5:
        return "RISIKOBEITRAG_ENTSPRICHT_GEWICHT"
    return "UEBERGEWICHTET_IM_RISIKO" if difference > 0 else "UNTERGEWICHTET_IM_RISIKO"


def strategy_conformity(conn: sqlite3.Connection, portfolio_id: Optional[int] = None) -> dict[str, Any]:
    """The depot against its own strategy: :func:`depot_strategy.conformity`, unchanged.

    The total lists every active depot against its own strategy, so a depot outside its frame is
    visible in the consolidated view.
    """
    return depot_strategy.conformity(conn, portfolio_id)


def build_risk_profile(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *,
                       as_of: Optional[str] = None, volatility_window: int = VOLATILITY_WINDOW_DAYS,
                       drawdown_window: Optional[int] = DRAWDOWN_WINDOW_DAYS,
                       max_sector_weight: Optional[float] = None) -> dict[str, Any]:
    """The risk profile of one depot (``portfolio_id``) or of the total (``None``).

    Read-only: the portfolio context is set for the reading and restored afterwards, so the caller's
    context is unchanged.  ``None`` figures mean "not calculable from the stored data".
    """
    if conn is None:
        conn = analysis_engine._open_read_only_connection(analysis_engine.DB_PATH)
    previous = portfolio_scope.current(conn)
    try:
        portfolio_scope.scope(conn, portfolio_id)
        holdings = portfolio_history.holdings(conn, as_of)
        history = portfolio_history.portfolio_history(conn, as_of, portfolio_id=portfolio_id)
        points = history.get("points") or []
        positions = holdings.get("positions") or []
        totals = holdings.get("totals") or {}

        days = trading_days(conn)
        returns = daily_return_series(points, days)
        volatility = portfolio_volatility_pct(points, volatility_window, days)
        drawdown = max_drawdown(return_index(points, days), drawdown_window)
        drawdown["basis"] = T("flussbereinigter Wertindex (Käufe und Verkäufe zählen nicht als Verlust), Fenster in Handelstagen")
        return {
            "as_of": holdings.get("as_of"), "base_currency": holdings.get("base_currency"),
            "portfolio_id": portfolio_scope.current(conn), "portfolio": portfolio_scope.label(conn, portfolio_id),
            "total_market_value_eur": totals.get("market_value_eur"),
            "cash_eur": totals.get("cash_eur"), "position_count": len(positions),
            "volatility": {
                "annualized_pct": volatility,
                "window_days": volatility_window, "return_days": len(returns),
                "basis": T("Tagesrenditen des Depotwerts an Handelstagen, flussbereinigt, annualisiert mit Wurzel 252"),
                "available": volatility is not None,
                "reason": None if volatility is not None else T("zu wenige bewertete Handelstage in der Historie"),
            },
            "drawdown": drawdown,
            "concentration": concentration(conn, as_of=as_of, max_sector_weight=max_sector_weight),
            "risk_contributions": risk_contributions(conn, as_of=as_of, volatility_window=volatility_window),
            "currency": currency_exposure(conn, positions, as_of),
            "strategy": strategy_conformity(conn, portfolio_id),
            "history_days": len(points), "first_valued_date": history.get("first_valued_date"),
        }
    finally:
        if previous is None:
            portfolio_scope.unscope(conn)
        else:
            portfolio_scope.scope(conn, previous)
