# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM03: what changed in the portfolio since the last reference stand.

Deterministic and read-only.  Every number shown here comes from the modules that already
produce the Dashboard, the sector page and the effective-exposure view:

* ``portfolio_construction.build_composition`` supplies weights, sector shares, concentration,
  correlation clusters, the strategy allocation and the cash/reserve totals - one call per scope;
* ``portfolio_scope`` supplies the scoping (one portfolio or the whole book);
* ``effective_exposure.build_effective_exposure`` supplies the largest *effective* company
  (direct holding plus the look-through share of the ETFs);
* ``strategy_config`` supplies the configured limits, which are reported as a finding, never
  enforced as a block.

The **reference stand** is the composition of the reference date (prices as of that date) plus the
quantity stand that the stored transactions produced up to that date.  Quantities are replayed
from the ``transactions`` table with the same sign convention the canonical rebuild uses
(``transaction_import.SUPPORTED_TYPES``: BUY/TRANSFERIN add, SELL/TRANSFEROUT reduce); no second
valuation, risk or scoring engine is introduced and no new table is written.
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import date
from typing import Any, Iterable, Optional

import effective_exposure
import fx_resolver
import portfolio_construction
import portfolio_history
import portfolio_scope
import runtime_paths
import strategy_config
import depot_strategy
import viper_reasoning

#: transaction types that increase / reduce the quantity of a security (transaction_import.SUPPORTED_TYPES)
QUANTITY_SIGN = {"BUY": 1.0, "TRANSFERIN": 1.0, "SELL": -1.0, "TRANSFEROUT": -1.0}


def _num(value: Any) -> Optional[float]:
    return None if value is None else float(value)


def _pct(part: Optional[float], total: Optional[float]) -> Optional[float]:
    if part is None or total in (None, 0):
        return None
    return float(part) / float(total) * 100.0


def _delta(before: Optional[float], after: Optional[float]) -> Optional[float]:
    if before is None or after is None:
        return None
    return float(after) - float(before)


def holdings_at(conn: sqlite3.Connection, as_of: Optional[str] = None, portfolio_id: Optional[int] = None) -> dict[int, float]:
    """Quantity per security that the stored transactions produced up to ``as_of`` (inclusive)."""
    sql = "SELECT security_id, transaction_type, shares FROM transactions WHERE 1=1"
    params: list[Any] = []
    if portfolio_id is not None and portfolio_scope.available(conn):
        sql += " AND portfolio_id = ?"
        params.append(int(portfolio_id))
    if as_of:
        sql += " AND substr(transaction_date, 1, 10) <= ?"
        params.append(str(as_of)[:10])
    out: dict[int, float] = {}
    for row in conn.execute(sql + " ORDER BY transaction_date, id", params):
        sign = QUANTITY_SIGN.get(str(row[1] or "").upper())
        if sign is None:
            continue  # DIVIDEND / COST carry no quantity
        shares = _num(row[2]) or 0.0
        out[int(row[0])] = out.get(int(row[0]), 0.0) + sign * shares
    return out


def _close_at(conn: sqlite3.Connection, security_id: int, as_of: str) -> tuple[Optional[float], Optional[str]]:
    """The stored close of one security on or before ``as_of`` (no look-ahead) and its trading currency."""
    import bisect

    history = portfolio_history.price_history(conn, security_id, None)
    bars = history.get("bars") or ()
    dates = [str(b["trade_date"])[:10] for b in bars]
    index = bisect.bisect_right(dates, str(as_of)[:10]) - 1
    if index < 0:
        return None, history.get("currency")
    return float(bars[index]["close"]), history.get("currency")


def reference_weights(conn: sqlite3.Connection, as_of: Optional[str], portfolio_id: Optional[int] = None) -> dict[str, float]:
    """``{symbol: weight_pct}`` of the reference stand: the stored transactions up to ``as_of`` valued at the
    stored close of that day, converted to EUR.  No new table and no second valuation engine - only the stored
    market data and the stored FX rates are read."""
    if not as_of:
        return {}
    with portfolio_scope.scoped(conn, portfolio_id):
        quantities = holdings_at(conn, as_of, portfolio_id)
        symbols = {int(r[0]): str(r[1]) for r in conn.execute("SELECT id, symbol FROM security")}
        cache: dict[str, Optional[float]] = {}
        values: dict[str, float] = {}
        for security_id, quantity in quantities.items():
            if quantity <= 0:
                continue
            close, currency = _close_at(conn, security_id, as_of)
            if close is None:
                continue
            factor = cache.get(str(currency))
            if factor is None:
                resolution = fx_resolver.resolve_fx_rate(conn, currency, "EUR", as_of)
                factor = resolution.conversion_factor
                cache[str(currency)] = factor
            value = quantity * close * (factor if factor is not None else 1.0)
            symbol = symbols.get(security_id) or str(security_id)
            values[symbol] = values.get(symbol, 0.0) + value
        total = sum(values.values())
        return {symbol: value / total * 100.0 for symbol, value in values.items()} if total else {}


def composition(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, as_of: Optional[str] = None,
                config: Optional[strategy_config.StrategyConfig] = None) -> dict[str, Any]:
    """The composition of one scope (``portfolio_id=None`` means the whole book)."""
    with portfolio_scope.scoped(conn, portfolio_id):
        return portfolio_construction.build_composition(conn, as_of=as_of, config=config)


def weights(comp: dict[str, Any]) -> dict[str, float]:
    """``{symbol: weight_pct}`` - the Dashboard's own weights."""
    return {str(h["symbol"]): float(h["weight_pct"]) for h in comp.get("holdings") or () if _num(h.get("weight_pct")) is not None}


def sector_weights(comp: dict[str, Any]) -> dict[str, float]:
    """``{sector: weight_pct}`` - the sector page's own shares (direct plus ETF look-through)."""
    groups = (comp.get("sectors") or {}).get("groups") or ()
    return {str(g["label"]): float(g["weight_pct"]) for g in groups if _num(g.get("weight_pct")) is not None}


def largest_effective_company(conn: sqlite3.Connection, portfolio_id: Optional[int] = None) -> dict[str, Any]:
    """The largest effective company of the scope (direct holding plus ETF look-through)."""
    with portfolio_scope.scoped(conn, portfolio_id):
        exposure = effective_exposure.build_effective_exposure(conn)
    companies = exposure.get("companies") or ()
    best = max(companies, key=lambda c: _num(c.get("effective_weight_pct")) or 0.0) if companies else {}
    return best


def clusters(comp: dict[str, Any]) -> list[dict[str, Any]]:
    """Correlation clusters of the composition (members, weight, market value)."""
    return list((comp.get("correlation") or {}).get("clusters") or ())


def capital(comp: dict[str, Any]) -> dict[str, Any]:
    """Cash / reserve / strategy allocation of the composition."""
    totals = comp.get("totals") or {}
    allocation = comp.get("allocation") or {}
    return {
        "cash_available_eur": _num(totals.get("cash_available_eur")),
        "minimum_cash_reserve_eur": _num(totals.get("minimum_cash_reserve_eur")),
        "invested_value_eur": _num(totals.get("invested_value_eur")),
        "total_with_cash_eur": _num(totals.get("total_with_cash_eur")),
        "cash_share_pct": _num(totals.get("cash_share_pct")),
        "long_term_weight_pct": _num(allocation.get("long_term_weight_pct")),
        "swing_weight_pct": _num(allocation.get("swing_weight_pct")),
        "allocation_guardrails": list(allocation.get("guardrails") or ()),
    }


def _rows(before: dict[str, float], after: dict[str, float]) -> list[dict[str, Any]]:
    """One row per key of both stands; ``changed`` marks a difference above rounding."""
    rows: list[dict[str, Any]] = []
    for key in sorted(set(before) | set(after)):
        b, a = before.get(key), after.get(key)
        d = _delta(b, a)
        rows.append({
            "key": key,
            "before": b,
            "after": a,
            "delta": d,
            "delta_pct": (d / b * 100.0) if (b not in (None, 0) and d is not None) else None,
            "changed": bool(d is not None and abs(d) > 1e-9),
            "added": b is None,
            "removed": a is None,
        })
    rows.sort(key=lambda r: (-(abs(r["delta"]) if r["delta"] is not None else 0.0), r["key"]))
    return rows


def _cluster_key(cluster: dict[str, Any]) -> str:
    members = cluster.get("members")
    if isinstance(members, dict):
        names = sorted(str(m) for m in members)
    elif isinstance(members, (list, tuple)):
        names = sorted(str(m[0] if isinstance(m, (list, tuple)) else m) for m in members)
    else:
        names = sorted(str(s) for s in (cluster.get("security_ids") or ()))
    return "+".join(names)


def compare_scopes(conn: sqlite3.Connection, reference_as_of: Optional[str], portfolio_id: Optional[int] = None,
                   config: Optional[strategy_config.StrategyConfig] = None) -> dict[str, Any]:
    """Compare every scope (single portfolio and the whole book) against the reference stand."""
    scopes: list[Optional[int]] = [portfolio_id] if portfolio_id is not None else [None] + [int(p["id"]) for p in portfolio_scope.list_portfolios(conn)]
    per_scope: list[dict[str, Any]] = []
    for scope in scopes:
        current = composition(conn, scope)
        reference = composition(conn, scope, reference_as_of) if reference_as_of else None
        ref_w = reference_weights(conn, reference_as_of, scope) if reference_as_of else {}
        cfg = config or depot_strategy.config_for(conn, scope)  # each scope against its own depot strategy (the total: the consolidated one)
        per_scope.append(_compare_one(conn, scope, reference, current, cfg, ref_w))
    return {
        "reference_as_of": reference_as_of,
        "as_of": (per_scope[0]["current"] or {}).get("as_of") if per_scope else None,
        "scope": portfolio_id,
        "scope_label": portfolio_scope.label(conn, portfolio_id),
        "scopes": per_scope,
        "total": _compare_one(conn, None, None, composition(conn, None), config or depot_strategy.config_for(conn, None)) if portfolio_id is not None else per_scope[0] if per_scope else None,
    }


def _compare_one(conn: sqlite3.Connection, scope: Optional[int], reference: Optional[dict[str, Any]],
                  current: dict[str, Any], cfg: strategy_config.StrategyConfig,
                  ref_w: Optional[dict[str, float]] = None) -> dict[str, Any]:
    cur_w, ref_w = weights(current), ref_w if ref_w is not None else weights(reference or {})
    cur_s, ref_s = sector_weights(current), sector_weights(reference or {})
    cur_c = current.get("concentration") or {}
    ref_c = (reference or {}).get("concentration") or {}
    findings = _findings(current, cfg)
    return {
        "scope": scope,
        "scope_label": portfolio_scope.label(conn, scope),
        "has_reference": reference is not None,
        "weights": _rows(ref_w, cur_w),
        "sectors": _rows(ref_s, cur_s) if ref_s else [],
        "concentration": {
            "positions": _rows({k: _num((ref_c.get("positions") or {}).get(k)) for k in ("top1_pct", "top5_pct", "top10_pct")},
                               {k: _num((cur_c.get("positions") or {}).get(k)) for k in ("top1_pct", "top5_pct", "top10_pct")}),
            "companies": _rows({k: _num((ref_c.get("companies") or {}).get(k)) for k in ("top1_pct", "top5_pct", "top10_pct")},
                               {k: _num((cur_c.get("companies") or {}).get(k)) for k in ("top1_pct", "top5_pct", "top10_pct")}),
            "single_name_limit_pct": _num(cur_c.get("single_name_limit_pct")),
            "largest_effective_company": largest_effective_company(conn, scope),
        },
        "correlation": {
            "threshold": _num((current.get("correlation") or {}).get("threshold")),
            "clusters": [_cluster_row(c) for c in clusters(current)],
            "reference_clusters": [_cluster_row(c) for c in clusters(reference or {})],
        },
        "capital": {"before": capital(reference) if reference else None, "after": capital(current)},
        "findings": findings,
        "current": {"as_of": current.get("as_of"), "totals": current.get("totals")},
    }


def _cluster_row(cluster: dict[str, Any]) -> dict[str, Any]:
    members = cluster.get("members")
    names = sorted(str(m) for m in (members.values() if isinstance(members, dict) else members)) if members else []
    return {"members": names, "weight_pct": _num(cluster.get("weight_pct")), "market_value_eur": _num(cluster.get("market_value_eur"))}


def _findings(comp: dict[str, Any], cfg: strategy_config.StrategyConfig) -> list[dict[str, Any]]:
    """Configured limits as a finding (never as a block): sector weight, single name, correlation cluster."""
    out: list[dict[str, Any]] = []
    limit_sector = float(cfg.risk.max_sector_weight) * 100.0
    for group in (comp.get("sectors") or {}).get("groups") or ():
        weight = _num(group.get("weight_pct"))
        if weight is not None and weight > limit_sector + 1e-9:
            out.append({"code": "SECTOR_WEIGHT_ABOVE_LIMIT", "subject": str(group.get("label")), "value_pct": weight, "limit_pct": limit_sector})
    limit_name = _num((comp.get("concentration") or {}).get("single_name_limit_pct"))
    for company in (comp.get("concentration") or {}).get("largest_companies") or ():
        weight = _num(company.get("effective_weight_pct"))
        if limit_name is not None and weight is not None and weight > limit_name + 1e-9:
            out.append({"code": "EFFECTIVE_COMPANY_ABOVE_LIMIT", "subject": str(company.get("name") or company.get("ticker")), "value_pct": weight, "limit_pct": limit_name})
    limit_cluster = _num((comp.get("correlation") or {}).get("limit_pct"))
    for cluster in clusters(comp):
        weight = _num(cluster.get("weight_pct"))
        if limit_cluster is not None and weight is not None and weight > limit_cluster + 1e-9:
            out.append({"code": "CORRELATION_CLUSTER_ABOVE_LIMIT", "subject": _cluster_key(cluster), "value_pct": weight, "limit_pct": limit_cluster})
    for code in ((comp.get("allocation") or {}).get("guardrails") or ()):
        out.append({"code": str(code), "subject": "allocation", "value_pct": None, "limit_pct": None})
    return out


def compare_all(conn: sqlite3.Connection, reference_as_of: Optional[str] = None, portfolio_id: Optional[int] = None) -> dict[str, Any]:
    """Entry point used by the views: one scope or the whole book, against the reference stand."""
    return compare_scopes(conn, reference_as_of, portfolio_id)


def _default_db() -> str:
    return str(runtime_paths.default_db_path())


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="IM03 portfolio monitoring: current stand against a reference stand")
    parser.add_argument("--db-path", default=_default_db())
    parser.add_argument("--portfolio-id", type=int, default=None)
    parser.add_argument("--reference", default=None, help="reference stand date (YYYY-MM-DD); default: none")
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args(list(argv) if argv is not None else None)
    conn = viper_reasoning.readonly(args.db_path, args.portfolio_id)
    try:
        result = compare_all(conn, args.reference, args.portfolio_id)
    finally:
        conn.close()
    for scope in result["scopes"]:
        print(f"scope {scope['scope_label']} (id={scope['scope']}) reference={result['reference_as_of']}")
        for row in scope["weights"][: args.limit]:
            print(f"  weight {row['key']}: {row['before']} -> {row['after']} (delta {row['delta']})")
        for row in scope["sectors"][: args.limit]:
            print(f"  sector {row['key']}: {row['before']} -> {row['after']} (delta {row['delta']})")
        for finding in scope["findings"]:
            print(f"  finding {finding['code']} {finding['subject']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
