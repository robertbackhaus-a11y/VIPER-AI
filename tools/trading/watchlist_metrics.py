# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Read-only key figures of the Watchlist table: price, distance to the 52-week high, risk, P/E, FCF yield and debt in years.

Every figure comes from an existing function on rows already in the database; nothing is estimated and nothing is written:

* price: the latest unadjusted ``market_data.close`` with its date and trading currency, as ``valuation_metrics._latest_price`` reads it (the adjusted
  ``current_price`` of ``trading_analytics`` would not match a target entry price, which is given in the trading currency);
* to the high: ``trading_analytics.drawdown_52w_pct`` on the adjusted series (0 = at the high, negative = below it);
* risk: ``trading_analytics.annualized_volatility_pct`` over ``RISK_WINDOW`` days (needs ``RISK_WINDOW + 1`` prices).  The stocks of the whole watchlist
  are ordered by it, ascending; risk = max(1, round(100 x place / count)).  ETFs and funds do not count and get none.  With fewer than ``RISK_MIN_STOCKS``
  rated stocks there is no risk, only the volatility;
* P/E and FCF yield: ``pe_ttm`` / ``fcf_yield_pct`` of ``valuation_metrics.latest``, with its date;
* debt in years: (total_debt - cash) / free_cash_flow_ttm of the same valuation row.  Banks and insurers get none (their balance sheet makes the figure
  meaningless), when the industry of the Security Master names them.

A figure that cannot be given is ``None`` with a short reason code in ``na`` (``REASONS`` says what each means).
"""

from __future__ import annotations

import bisect
import re
import sqlite3
from typing import Any, Iterable, Optional

import trading_analytics as ta
import valuation_metrics as vm

RISK_WINDOW = 252  # trading days of the volatility behind the risk (one year)
RISK_MIN_STOCKS = 20  # fewer rated stocks on the watchlist: no risk, only the volatility
NOT_RATED_TYPES = {"etf", "fund"}  # asset types outside the risk comparison
FINANCIAL_INDUSTRY = re.compile(r"bank|insur|assur|versicher|reinsur|rückversicher", re.IGNORECASE)

# the reason codes of ``na`` (field -> code); the web table shows them in German (viper_ai/shared/viewmodels/watchlist.py)
REASONS = {
    "NO_PRICE": "no close price",
    "SHORT_HISTORY": f"fewer than {ta.QUALITY_LIMITED_MIN_ROWS} prices",
    "VOL_HISTORY": f"fewer than {RISK_WINDOW + 1} prices for the one-year volatility",
    "ETF": "ETF or fund: not part of the risk comparison of the stocks",
    "FEW_STOCKS": f"fewer than {RISK_MIN_STOCKS} stocks of the watchlist with a volatility: no comparison",
    "NO_VALUATION": "no calculated valuation row",
    "LOSS": "loss: net income (TTM) not positive",
    "NO_PE": "P/E not calculable (price, shares or net income missing)",
    "NO_FCF_YIELD": "FCF yield not calculable (free cash flow or market cap missing)",
    "NO_DEBT_DATA": "debt, cash or free cash flow missing in the valuation row",
    "NET_CASH": "no net debt: cash at least as high as the financial debt",
    "NO_FCF": "no surplus: free cash flow (TTM) not positive",
    "FINANCIAL": "bank or insurer: debt in years is not meaningful",
}


def _round(value: Optional[float], digits: int) -> Optional[float]:
    return None if value is None else round(float(value), digits) + 0.0  # + 0.0: no "-0.0"


def target_gap_pct(price: Optional[float], target: Any) -> Optional[float]:
    """(price / target - 1) x 100; None without a price or a positive target.  <= 0 means the target is reached."""
    if price is None or isinstance(target, bool) or not isinstance(target, (int, float)) or target <= 0:
        return None
    return round((float(price) / float(target) - 1.0) * 100.0, 1)


def _security(conn: sqlite3.Connection, security_id: int) -> tuple[str, str]:
    row = conn.execute("SELECT asset_type, industry FROM security WHERE id = ?", (security_id,)).fetchone()
    return (str(row[0] or "").lower(), str(row[1] or "")) if row else ("", "")


def _price(conn: sqlite3.Connection, security_id: int, as_of: str) -> Optional[sqlite3.Row]:
    previous = conn.row_factory
    conn.row_factory = sqlite3.Row
    try:
        return vm._latest_price(conn, security_id, as_of)
    finally:
        conn.row_factory = previous


def _valuation(row: Optional[sqlite3.Row], financial: bool) -> dict[str, Any]:
    out: dict[str, Any] = {"pe": None, "fcf_yield_pct": None, "debt_years": None, "valuation_date": None}
    na: dict[str, str] = {}
    if row is None:
        na.update(pe="NO_VALUATION", fcf_yield_pct="NO_VALUATION", debt_years="FINANCIAL" if financial else "NO_VALUATION")
        return {**out, "na": na}
    out["valuation_date"] = row["as_of_date"]
    out["pe"] = _round(row["pe_ttm"], 1)
    if out["pe"] is None:
        income = row["net_income_ttm"]
        na["pe"] = "LOSS" if income is not None and float(income) <= 0 else "NO_PE"
    out["fcf_yield_pct"] = _round(row["fcf_yield_pct"], 1)
    if out["fcf_yield_pct"] is None:
        na["fcf_yield_pct"] = "NO_FCF_YIELD"
    debt, cash, fcf = row["total_debt"], row["cash"], row["free_cash_flow_ttm"]
    if financial:
        na["debt_years"] = "FINANCIAL"
    elif debt is None or cash is None:
        na["debt_years"] = "NO_DEBT_DATA"
    elif float(debt) - float(cash) <= 0:
        na["debt_years"] = "NET_CASH"
    elif fcf is None:
        na["debt_years"] = "NO_DEBT_DATA"
    elif float(fcf) <= 0:
        na["debt_years"] = "NO_FCF"
    else:
        out["debt_years"] = round((float(debt) - float(cash)) / float(fcf), 1)
    return {**out, "na": na}


def compute(conn: sqlite3.Connection, security_ids: Iterable[int], as_of: str) -> dict[int, dict[str, Any]]:
    """The key figures of every given security (the whole watchlist: the risk compares exactly these), keyed by security_id.  Read-only SELECTs."""
    source = ta._get_yahoo_source_id(conn)
    out: dict[int, dict[str, Any]] = {}
    for sid in security_ids:
        sid = int(sid)
        asset_type, industry = _security(conn, sid)
        na: dict[str, str] = {}
        price = _price(conn, sid, as_of)
        closes = ta._load_price_series(conn, sid, as_of, source_id=source)
        high = ta.drawdown_52w_pct(closes)
        volatility = ta.annualized_volatility_pct(closes, window=RISK_WINDOW)
        if price is None:
            na["price"] = "NO_PRICE"
        if high is None:
            na["to_high_pct"] = "NO_PRICE" if not closes else "SHORT_HISTORY"
        if volatility is None:
            na["volatility_pct"] = "NO_PRICE" if not closes else "VOL_HISTORY"
        etf = asset_type in NOT_RATED_TYPES
        if etf:
            na["risk"] = "ETF"
        elif volatility is None:
            na["risk"] = na["volatility_pct"]
        valuation = _valuation(vm.latest(conn, sid, as_of), bool(FINANCIAL_INDUSTRY.search(industry)))
        na.update(valuation.pop("na"))
        out[sid] = {
            "price": None if price is None else round(float(price["close"]), 4), "price_currency": None if price is None else (price["currency"] or None),
            "price_date": None if price is None else str(price["trade_date"])[:10],
            "to_high_pct": _round(high, 1), "volatility_pct": _round(volatility, 1), "risk": None, "rated": None if etf else volatility,
            **valuation, "na": na,
        }
    _rank_risk(out)
    for item in out.values():
        del item["rated"]
    return out


def _rank_risk(items: dict[int, dict[str, Any]]) -> None:
    """Risk 1..100 by the volatility place among the rated stocks (ties share the higher place); nothing with fewer than ``RISK_MIN_STOCKS``."""
    rated = [i for i in items.values() if i["rated"] is not None]
    if len(rated) < RISK_MIN_STOCKS:
        for item in rated:
            item["na"]["risk"] = "FEW_STOCKS"
        return
    values = sorted(i["rated"] for i in rated)  # the unrounded volatility
    count = len(values)
    for item in rated:
        place = bisect.bisect_right(values, item["rated"])
        item["risk"] = max(1, round(100 * place / count))
