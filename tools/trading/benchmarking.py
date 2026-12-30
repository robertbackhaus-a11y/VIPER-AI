# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0
"""Dated targets per portfolio. Scope 0 is an independent consolidated mandate."""

import json
import math
import sqlite3
from datetime import date
from statistics import fmean, pstdev

import investment_review
import portfolio_history
import portfolio_risk_profile as risk
import portfolio_scope
from engine_i18n import T
from strategy_config import FXConfig


def _has(conn, table):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


def _scope(conn, portfolio_id=None):
    """The stored scope: the given depot, else the depot of this connection; 0 is the total."""
    return (portfolio_scope.current(conn) if portfolio_id is None else portfolio_id) or 0


def history(conn):
    if not _has(conn, "benchmark_assignment"):
        return []
    return [{"since": day, "components": json.loads(data)} for day, data in conn.execute(
        "SELECT since, components FROM benchmark_assignment WHERE scope=? ORDER BY since",
        (_scope(conn),))]


def configuration(conn):
    return {"history": history(conn), "definitions": definitions(conn), "default": default(conn),
            "securities": [dict(row) for row in conn.execute(
                "SELECT id, symbol, name FROM security ORDER BY symbol, name")]}


def _components(conn, components):
    """The validated basket: known securities, one kind per component, weights adding up to 100 %."""
    if not isinstance(components, list) or not components:
        raise ValueError(T("Referenz fehlt"))
    selected = {}
    for item in components:
        if not isinstance(item, dict):
            raise ValueError(T("Ungültige Referenz"))
        sid, weight, kind = item.get("id"), item.get("weight"), item.get("kind")
        if type(sid) is not int or not 0 < sid < 2**63:
            raise ValueError(T("Bitte für jede Zeile ein Wertpapier wählen"))
        if sid in selected:
            raise ValueError(T("Ein Wertpapier ist mehrfach gewählt"))
        if kind not in ("price", "total", "adjusted"):
            raise ValueError(T("Ungültige Kursart"))
        if type(weight) not in (int, float) or not 0 < weight <= 100:
            raise ValueError(T("Jedes Gewicht muss größer als 0 und höchstens 100 % sein"))
        row = conn.execute("SELECT symbol, name FROM security WHERE id=?", (sid,)).fetchone()
        if not row:
            raise ValueError(T("Wertpapier unbekannt"))
        selected[sid] = {"id": sid, "symbol": row[0] or row[1], "weight": weight, "kind": kind}
    if not math.isclose(sum(c["weight"] for c in selected.values()), 100, rel_tol=0, abs_tol=1e-8):
        raise ValueError(T("Gewichte müssen zusammen 100 % ergeben"))
    return list(selected.values())


def _ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS benchmark_definition (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        components TEXT NOT NULL, substitute INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS benchmark_default (
        scope INTEGER PRIMARY KEY, benchmark_id INTEGER NOT NULL,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")


def definitions(conn):
    """The named benchmarks available for a comparison, independent of any depot assignment."""
    if not _has(conn, "benchmark_definition"):
        return []
    return [{"id": row[0], "name": row[1], "components": json.loads(row[2]), "substitute": bool(row[3]),
             "updated_at": row[4]} for row in conn.execute(
        "SELECT id, name, components, substitute, updated_at FROM benchmark_definition ORDER BY name")]


def _definition(conn, definition_id):
    row = _has(conn, "benchmark_definition") and conn.execute("SELECT id, name, components, substitute FROM benchmark_definition WHERE id=?",
                       (definition_id,)).fetchone()
    if not row:
        raise ValueError(T("Benchmark unbekannt"))
    return {"id": row[0], "name": row[1], "components": json.loads(row[2]), "substitute": bool(row[3])}


def default(conn, portfolio_id=None):
    """The standard benchmark of one depot (``None`` = the depot of this connection, 0 the total); never an assignment."""
    if not _has(conn, "benchmark_default"):
        return None
    row = conn.execute("SELECT benchmark_id FROM benchmark_default WHERE scope=?", (_scope(conn, portfolio_id),)).fetchone()
    return _definition(conn, row[0]) if row else None


def set_default(conn, portfolio_id, definition_id):
    """Name the standard benchmark of a depot. Existing assignments stay untouched."""
    portfolio_scope.require_portfolio(conn, portfolio_id, active=True)
    _definition(conn, definition_id)
    with conn:
        _ensure(conn)
        conn.execute("INSERT OR REPLACE INTO benchmark_default (scope, benchmark_id, updated_at) "
                     "VALUES (?,?,CURRENT_TIMESTAMP)", (portfolio_id or 0, int(definition_id)))
    return default(conn, portfolio_id or 0)


def clear_default(conn, portfolio_id):
    """The depot has no standard benchmark any more; works on a database that never had one."""
    portfolio_scope.require_portfolio(conn, portfolio_id, active=True)
    with conn:
        _ensure(conn)
        conn.execute("DELETE FROM benchmark_default WHERE scope=?", (portfolio_id or 0,))


def create_definition(conn, name, components, substitute=False):
    if not isinstance(name, str) or not name.strip():
        raise ValueError(T("Name fehlt"))
    basket = _components(conn, components)
    with conn:
        _ensure(conn)
        try:
            row = conn.execute("INSERT INTO benchmark_definition (name, components, substitute) VALUES (?,?,?)",
                               (name.strip(), json.dumps(basket), int(bool(substitute))))
        except sqlite3.IntegrityError:
            raise ValueError(T("Benchmark-Name bereits vergeben")) from None
        return _definition(conn, row.lastrowid)


def update_definition(conn, definition_id, name=None, components=None, substitute=None):
    current = _definition(conn, definition_id)
    basket = _components(conn, components) if components is not None else current["components"]
    if name is not None and not isinstance(name, str):
        raise ValueError(T("Name fehlt"))
    name = current["name"] if name is None else name.strip()
    if not name:
        raise ValueError(T("Name fehlt"))
    substitute = current["substitute"] if substitute is None else bool(substitute)
    with conn:
        try:
            conn.execute("UPDATE benchmark_definition SET name=?, components=?, substitute=?, updated_at=CURRENT_TIMESTAMP "
                         "WHERE id=?", (name, json.dumps(basket), int(substitute), int(definition_id)))
        except sqlite3.IntegrityError:
            raise ValueError(T("Benchmark-Name bereits vergeben")) from None
    return _definition(conn, definition_id)


def delete_definition(conn, definition_id):
    """Removes the named benchmark and its standard pointer; stored depot assignments and their history stay."""
    _definition(conn, definition_id)
    with conn:
        conn.execute("DELETE FROM benchmark_default WHERE benchmark_id=?", (int(definition_id),))
        conn.execute("DELETE FROM benchmark_definition WHERE id=?", (int(definition_id),))


def delete_assignment(conn, portfolio_id, since):
    """Deletes one dated assignment of a depot; the remaining ones keep their dates and components."""
    portfolio_scope.require_portfolio(conn, portfolio_id, active=True)
    if not _has(conn, "benchmark_assignment"):
        raise ValueError(T("Zuordnung fehlt"))
    with conn:
        deleted = conn.execute("DELETE FROM benchmark_assignment WHERE scope=? AND since=?",
                               (portfolio_id or 0, since)).rowcount
    if not deleted:
        raise ValueError(T("Zuordnung fehlt"))


def save(conn, portfolio_id, since, components):
    portfolio_scope.require_portfolio(conn, portfolio_id, active=True)
    if not isinstance(since, str) or len(since) != 10 or since > date.today().isoformat():
        raise ValueError(T("Ungültiger Benchmark-Stichtag"))
    try:
        if date.fromisoformat(since).isoformat() != since:
            raise ValueError
    except ValueError:
        raise ValueError(T("Ungültiger Benchmark-Stichtag")) from None
    selected = _components(conn, components)
    with conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS benchmark_assignment (
            scope INTEGER NOT NULL, since TEXT NOT NULL, components TEXT NOT NULL,
            PRIMARY KEY(scope, since))""")
        saved = conn.execute("INSERT OR IGNORE INTO benchmark_assignment VALUES (?,?,?)",
                             (portfolio_id or 0, since, json.dumps(selected)))
        if not saved.rowcount:
            raise ValueError(T("Für diesen Stichtag besteht bereits eine Zuordnung"))


# No verified MSCI World index series is identified in the data (IE00B4L5Y983 is the iShares Core MSCI World
# ETF IWDA, not the index), so the SPDR MSCI World UCITS ETF (SPPW) stays the marked substitute reference.
MSCI_WORLD_ETF_ISIN = "IE00BFY0GT14"


def _covered(conn, security_id, field):
    """True when the security really carries a stored series in ``field`` (BM-FIX03: no reference without data)."""
    return conn.execute(f"SELECT COUNT(*) FROM market_data WHERE security_id=? AND {field} > 0",
                        (security_id,)).fetchone()[0] > 0


STANDARD_NAME = "MSCI World (ETF, bereinigt)"  # stored once, the same in every language; the interface marks it "Ersatzreferenz"


def seed_standard(conn):
    """MSCI World as the shipped standard benchmark. Without a verified index series the marked substitute
    (an MSCI World ETF with adjusted history) is offered. Never touches an existing assignment or default.

    Repeatable: the standard is recognised by its content (the substitute ETF alone, adjusted), not by its name,
    so a renamed standard is found again and never seeded twice."""
    with conn:
        _ensure(conn)
    etf = conn.execute("SELECT id FROM security WHERE isin=?", (MSCI_WORLD_ETF_ISIN,)).fetchone()
    if not etf or not _covered(conn, etf[0], "adjusted_close"):
        return None
    for definition in definitions(conn):
        if definition["substitute"] and [(c["id"], c["kind"]) for c in definition["components"]] == [(etf[0], "adjusted")]:
            return definition
    return create_definition(conn, STANDARD_NAME, [{"id": etf[0], "weight": 100, "kind": "adjusted"}], substitute=True)


MAX_GAP_DAYS = 7  # longest stretch bridged between two real closes (holidays), never filled with prices


def _gap(early, late):
    return (date.fromisoformat(late) - date.fromisoformat(early)).days


def _quoted(conn, entry, sessions):
    """Depot trading days on which every component of this basket has a stored close."""
    days = set(sessions)
    for component in entry["components"]:
        field = "adjusted_close" if component["kind"] == "adjusted" else "close"
        days &= {str(r[0]) for r in conn.execute(
            f"SELECT trade_date FROM market_data WHERE security_id=? AND {field} > 0", (component["id"],))}
    return days


def _effective(assignments, quoted):
    """The close each assignment takes effect at: the first one from its date, a switch at the last common
    close of both baskets up to its date. Without such a close nearby the declared date stays (and fails)."""
    since = assignments[0]["since"]
    day = min((d for d in quoted[0] if d >= since), default=since)
    out = [{**assignments[0], "effective": day if _gap(since, day) <= MAX_GAP_DAYS else since}]
    for i, entry in enumerate(assignments[1:], 1):
        since = entry["since"]
        day = max((d for d in quoted[i - 1] & quoted[i] if d <= since), default=since)
        out.append({**entry, "effective": max(out[-1]["effective"], day if _gap(day, since) <= MAX_GAP_DAYS else since)})
    return out


def _reference(conn, assignments, days):
    # A change at close affects the next interval. Both baskets need that close.
    rates, tables, cfg = {}, {}, FXConfig()
    level = 100.0
    series = [{"date": days[0], "market_value_eur": level}]
    for i, entry in enumerate(assignments):
        start = max(days[0], entry["effective"])
        end = assignments[i + 1]["effective"] if i + 1 < len(assignments) else days[-1]
        if start >= end:
            continue
        required = {d for d in days if start <= d <= end} | {start, end}
        basket = []
        for component in entry["components"]:
            field = "adjusted_close" if component["kind"] == "adjusted" else "close"
            quotes = {}
            rows = conn.execute(f"SELECT trade_date, {field}, currency, source_id FROM market_data "
                                "WHERE security_id=? AND trade_date BETWEEN ? AND ? ORDER BY trade_date",
                                (component["id"], start, end))
            sources = set()
            for day, close, currency, source in rows:
                if day not in required:
                    continue
                sources.add((source, currency))
                if (day in quotes or len(sources) > 1 or not currency or not isinstance(close, (float, int))
                        or not math.isfinite(close) or close <= 0):
                    raise ValueError(T("Uneindeutige oder ungültige Kursreihe für {0} ({1})", component["symbol"], day))
                factor = portfolio_history._eur_factor(conn, currency, day, cfg, rates, tables)
                if not factor or not math.isfinite(factor) or factor <= 0:
                    raise ValueError(T("EUR-Umrechnung fehlt für {0} ({1})", component["symbol"], day))
                quotes[day] = close * factor
            missing = {start, end}.difference(quotes)
            if missing:
                raise ValueError(T("Kurs fehlt für {0} ({1})", component["symbol"], min(missing)))
            basket.append((component["weight"] / 100, quotes, component["symbol"]))
        common = sorted(d for d in required if all(d in quotes for _, quotes, _ in basket))
        for early, late in zip(common, common[1:]):
            skipped = sorted(d for d in required if early < d < late)
            if skipped and _gap(early, late) > MAX_GAP_DAYS:
                symbol = next(s for _, quotes, s in basket if skipped[0] not in quotes)
                raise ValueError(T("Kurs fehlt für {0} ({1})", symbol, skipped[0]))
        previous = start
        for day in common[1:]:
            level *= sum(w * prices[day] / prices[previous] for w, prices, _ in basket)
            series.append({"date": day, "market_value_eur": level})
            previous = day
    return series


def compare(conn, period="1J", start=None, end=None, *, detail=False, as_of=None, definition_id=None):
    """``definition_id`` compares against a named benchmark for this one request only: nothing is written and
    the stored benchmark history stays as it is."""
    cutoff = min(str(as_of)[:10], date.today().isoformat()) if as_of else date.today().isoformat()
    assignments = [a for a in history(conn) if a["since"] <= cutoff]
    out = {"available": False, "active": assignments[-1] if assignments else None, "period": period,
           "temporary": None, "default": default(conn)}
    if definition_id is not None:
        chosen = _definition(conn, definition_id)
        assignments = [{"since": "1900-01-01", "components": chosen["components"], "definition": chosen}]
        out["temporary"] = chosen
        out["active"] = None
    if not assignments:
        return {**out, "reason": T("Keine Benchmark zugeordnet") if definition_id is None
                 else T("Benchmark nicht verfügbar")}
    months = dict(portfolio_history.PERIODS)
    if not isinstance(period, str) or (period not in months and period != "custom"):
        raise ValueError(T("Ungültiger Zeitraum"))
    sessions = risk.trading_days(conn)
    quoted = [_quoted(conn, a, sessions) for a in assignments]
    assignments = _effective(assignments, quoted)

    def close_until(day):
        """The last common close up to ``day`` of the basket in force then, or None when none is near."""
        i = max((n for n, a in enumerate(assignments) if a["effective"] <= day), default=0)
        found = max((d for d in quoted[i] if d <= day), default=None)
        return found if found and _gap(found, day) <= MAX_GAP_DAYS else None

    if period == "custom":
        if not isinstance(start, str) or not isinstance(end, str) or start >= end or end > cutoff:
            raise ValueError(T("Ungültiger Zeitraum"))
        try:
            if date.fromisoformat(start).isoformat() != start or date.fromisoformat(end).isoformat() != end:
                raise ValueError
        except ValueError:
            raise ValueError(T("Ungültiger Zeitraum")) from None
    else:
        end = max((d for d in sessions if d <= cutoff), default=None)
        if not end:
            return {**out, "reason": T("Keine Handelstage")}
        # An index not yet quoted on the newest depot day: both sides end at the last common close.
        end = close_until(end) or end
        start = portfolio_history._months_back(date.fromisoformat(end), months[period]).isoformat() if months[period] else None
        if start:
            # Weekend/holiday anniversary: use the preceding actual close for both.
            start = close_until(start) or start
    data = portfolio_history.portfolio_history(conn, end)
    first = data["first_valued_date"]
    start = start or max(first or end, assignments[0]["effective"])
    if period == "MAX":  # a booking on a weekend: the comparison begins with the next depot trading day
        start = min((d for d in sessions if d >= start), default=start)
    out.update(start=start, end=end, base_currency="EUR", rebalance="each_interval", return_basis="time_weighted")
    if definition_id is not None:  # a temporary comparison starts with the first close the reference has
        start = max(start, assignments[0]["effective"])
    if not first or start < first or start >= end or start < assignments[0]["effective"]:
        return {**out, "reason": T("Depot oder Zuordnung deckt den Zeitraum nicht ab")}
    if start not in sessions or end not in sessions:
        return {**out, "reason": T("Start und Ende müssen Handelstage sein")}
    used = [a for a in assignments if a["effective"] <= end]
    used = [a for a in used if a["effective"] <= start][-1:] + [a for a in used if a["effective"] > start]
    out["history"] = used
    points = [p for p in data["points"] if start <= p["date"] <= end]
    perf = portfolio_history.performance(points, start, end)
    if not perf["available"]:
        return {**out, "reason": perf["reason"]}
    if any(p["market_value_eur"] <= 0 for p in points):
        return {**out, "reason": T("Kein durchgehend positives Depotvermögen")}
    days = sorted((sessions & {p["date"] for p in points}) | {start, end})
    try:
        benchmark = _reference(conn, used, days)
    except ValueError as exc:
        return {**out, "reason": str(exc)}
    portfolio = risk.return_index(points)
    levels = {p["date"]: p["market_value_eur"] for p in portfolio}
    if len(portfolio) != len(points) or min(levels.values()) <= 0:
        return {**out, "reason": T("Renditekette unvollständig")}
    series = [{"date": p["date"], "portfolio": levels[p["date"]], "benchmark": p["market_value_eur"]} for p in benchmark]
    last = series[-1]
    out.update(available=True, portfolio_pct=perf["twr_pct"], benchmark_pct=round(last["benchmark"] - 100, 4),
               spread_pp=round(last["portfolio"] - last["benchmark"], 4),
               relative_pct=round((last["portfolio"] / last["benchmark"] - 1) * 100, 4),
               dividends_eur=perf["dividends_eur"], net_flows_eur=perf["net_flows_eur"])
    if detail:
        out["series"] = series
        out["contributions"] = contributions(conn, start, end)
        out["observed_sessions"] = len(series)
        out["skipped_sessions"] = len(days) - len(series)
        out["result_eur"] = perf["result_eur"]
    out["risk"] = metrics(series)
    return out


def contributions(conn, start, end):
    review = investment_review.performance_attribution(conn, portfolio_scope.current(conn), since=start, until=end,
                                                      limit=None, start_at_close=True)
    rows = review["positions"]
    return {key: investment_review._contribution(rows, key)
            for key in ("symbol", "sector", "strategy_bucket", "quote_currency")}


def metrics(series):
    result = {"observations": len(series) - 1, "beta": None, "tracking_pct": None, "information": None,
              "sharpe": None, "relative_attribution": None}
    days = (date.fromisoformat(series[-1]["date"]) - date.fromisoformat(series[0]["date"])).days
    returns = {}
    for key in ("portfolio", "benchmark"):
        points = [{"date": row["date"], "market_value_eur": row[key]} for row in series]
        drawdown = risk.max_drawdown(points, window=None)
        daily = risk.daily_return_series(points)
        returns[key] = daily
        downside = math.sqrt(fmean(min(r, 0) ** 2 for r in daily))
        result[key] = {
            "annual_pct": ((series[-1][key] / 100) ** (365 / days) - 1) * 100 if days >= 365 else None,
            "volatility_pct": risk.portfolio_volatility_pct(points, window=len(daily)),
            "drawdown_pct": drawdown["depth_pct"],
            "recovery_days": drawdown["days_trough_to_recovery"],
            "sortino": fmean(daily) * math.sqrt(252) / downside if len(daily) >= 20 and downside else None,
        }
    if result["observations"] >= 20:
        x, y = returns["portfolio"], returns["benchmark"]
        active = [a - b for a, b in zip(x, y)]
        sigma = pstdev(y)
        if sigma > 1e-12:
            mx, my = fmean(x), fmean(y)
            result["beta"] = fmean((a - mx) * (b - my) for a, b in zip(x, y)) / sigma ** 2
        tracking = pstdev(active)
        result["tracking_pct"] = tracking * math.sqrt(252) * 100 if tracking > 1e-12 else 0.0
        if tracking > 1e-12:
            result["information"] = fmean(active) * math.sqrt(252) / tracking
    return result
