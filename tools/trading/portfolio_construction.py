# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Portfolio construction (read-only): the composition of a portfolio, what-if scenarios and the comparison of variants.

``portfolio context -> composition``; ``portfolio context + changes -> scenario context -> composition + rule checks``; ``2-3 scenarios -> comparison``.

This module only composes existing building blocks; it recomputes none of them:

* values, weights, cash and strategy allocation: ``analysis_engine.build_portfolio_context`` and ``portfolio_context.derive_allocation_guardrails``;
* sectors with ETF look-through: ``sector_overview.build_sector_overview``; companies (direct + ETF share): ``effective_exposure.build_effective_exposure``;
* correlation: ``portfolio_risk.load_risk_inputs`` / ``return_correlation`` (same window, minimum and threshold as the planner's guard); the guards of a purchase:
  ``portfolio_risk.RiskBook.assess``, exactly as the Portfolio Action Planner applies them;
* company quality and valuation: ``analysis_engine.build_analysis_snapshot``; sale taxes: the planner's estimate (``portfolio_action_planner._estimate_taxes``).

New are only figures that exist nowhere else: the share of the largest 1/5/10 positions and companies, the correlation clusters of the holdings (connected
pairs at or above the threshold) and the pairwise overlap of two held ETFs (sum of the smaller weight of every common company, the company matching of
``effective_exposure``).

A scenario is a calculation in memory: nothing is written, no order, no booking, no strategy assignment.  A rule that a scenario breaks is a finding with the
limit and the value, never a block.  There is no score, no ranking and no "better" variant.  The portfolio context of the connection
(``portfolio_scope.scope``) is the scope: one depot or the total.
"""

from __future__ import annotations

import math
import sqlite3
from dataclasses import replace
from typing import Any, Mapping, Optional, Sequence

import portfolio_scope
from analysis_contracts import AvailabilityStatus, DataQuality, PortfolioSecurityExposure, StrategyType, to_primitive
from portfolio_context import derive_allocation_guardrails
from portfolio_risk import RiskBook, load_risk_inputs, return_correlation
from strategy_config import StrategyConfig
import depot_strategy

OPERATION = "get_portfolio_construction"
MAX_CHANGES = 10
MAX_VARIANTS = 3
LARGEST = 10
_EPS = 1e-9

BUY, SELL, CASH = "buy", "sell", "cash"
FUNDAMENTAL_METRICS = ("revenue_yoy_growth_pct", "operating_margin_pct", "net_margin_pct", "fcf_margin_pct", "roe_pct")
VALUATION_METRICS = ("pe_ttm", "ev_ebitda", "p_fcf", "fcf_yield_pct")


def _num(value: Any) -> Optional[float]:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value)) else None


def _pct(part: float, total: float) -> Optional[float]:
    return part / total * 100.0 if total > _EPS else None


def _top_share(values: Sequence[float], n: int, total: float) -> Optional[float]:
    return _pct(sum(sorted(values, reverse=True)[:n]), total)


# --------------------------------------------------------------------------- composition
def _correlation(conn: sqlite3.Connection, held: Mapping[int, float], symbols: Mapping[int, str], total: float, as_of: str, config: StrategyConfig) -> dict[str, Any]:
    cfg = config.risk
    inputs = load_risk_inputs(conn, held, as_of=as_of)
    ids = sorted(held)
    pairs: list[dict[str, Any]] = []
    unavailable: dict[str, int] = {}
    links: dict[int, set[int]] = {sid: set() for sid in ids}
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            rho, days, why = return_correlation(inputs.closes.get(a) or {}, inputs.closes.get(b) or {}, window=int(cfg.correlation_window_days),
                                                minimum=int(cfg.correlation_min_common_days), as_of=as_of, max_age_days=config.data_quality.market_data_max_age_days)
            if rho is None:
                unavailable[why or "UNAVAILABLE"] = unavailable.get(why or "UNAVAILABLE", 0) + 1
                continue
            pairs.append({"a": symbols.get(a, str(a)), "b": symbols.get(b, str(b)), "correlation": round(rho, 3), "common_days": days})
            if rho >= cfg.correlation_threshold - _EPS:
                links[a].add(b)
                links[b].add(a)
    clusters, seen = [], set()
    for sid in ids:
        if sid in seen or not links[sid]:
            continue
        stack, members = [sid], set()
        while stack:
            node = stack.pop()
            if node not in members:
                members.add(node)
                stack.extend(links[node] - members)
        seen |= members
        value = sum(held[m] for m in members)
        clusters.append({"members": sorted(symbols.get(m, str(m)) for m in members), "security_ids": sorted(members), "market_value_eur": value,
                         "weight_pct": _pct(value, total)})
    clusters.sort(key=lambda c: -c["market_value_eur"])
    pairs.sort(key=lambda p: -p["correlation"])
    return {"threshold": cfg.correlation_threshold, "window_days": int(cfg.correlation_window_days), "min_common_days": int(cfg.correlation_min_common_days),
            "limit_pct": cfg.max_sector_weight * 100.0, "pairs_assessed": len(pairs), "pairs_unavailable": sum(unavailable.values()),
            "unavailable_reasons": dict(sorted(unavailable.items())), "clusters": clusters, "strongest_pairs": pairs[:LARGEST]}


def _etf_overlap(exposure: Mapping[str, Any]) -> dict[str, Any]:
    weights: dict[str, dict[str, float]] = {}
    for company in exposure.get("companies") or []:
        for item in company["contributors"]:
            etf = weights.setdefault(item["etf"], {})
            etf[company["key"]] = etf.get(company["key"], 0.0) + float(item["weight_in_etf_pct"] or 0.0)
    etfs = [e for e in exposure.get("etfs") or [] if e["symbol"] in weights]
    pairs = []
    for i, a in enumerate(etfs):
        for b in etfs[i + 1:]:
            wa, wb = weights[a["symbol"]], weights[b["symbol"]]
            common = set(wa) & set(wb)
            pairs.append({"a": a["symbol"], "b": b["symbol"], "overlap_pct": sum(min(wa[k], wb[k]) for k in common), "common_companies": len(common),
                          "a_as_of": a["as_of"], "b_as_of": b["as_of"]})
    pairs.sort(key=lambda p: -p["overlap_pct"])
    return {"method": "sum of the smaller weight of every common company (share of each ETF's holdings)", "pairs": pairs,
            "etfs": [{"symbol": e["symbol"], "status": e["status"], "as_of": e["as_of"]} for e in exposure.get("etfs") or []]}


def _holding(snapshot: Any, exposure: PortfolioSecurityExposure, total: float, sector: Optional[str]) -> dict[str, Any]:
    fundamental, valuation = to_primitive(snapshot.fundamental), to_primitive(snapshot.valuation)
    return {"security_id": exposure.security_id, "symbol": exposure.symbol, "name": snapshot.name, "asset_type": snapshot.asset_type,
            "strategy": exposure.strategy.value, "quantity": _num(exposure.quantity), "market_value_eur": _num(exposure.market_value_eur),
            "weight_pct": _pct(float(exposure.market_value_eur or 0.0), total), "sector": sector,
            "company_quality": {"status": snapshot.fundamental.quality.status.value, "period_end": fundamental.get("period_end"),
                                "metrics": {k: fundamental.get(k) for k in FUNDAMENTAL_METRICS}},
            "valuation": {"status": snapshot.valuation.quality.status.value, "metrics_as_of": valuation.get("metrics_as_of"),
                          "metrics": {k: valuation.get(k) for k in VALUATION_METRICS}}}


def build_composition(conn: sqlite3.Connection, *, as_of: Optional[str] = None, context: Optional[Any] = None, config: Optional[StrategyConfig] = None,
                      snapshots: Optional[dict[int, Any]] = None, universe_dir: Optional[Any] = None) -> dict[str, Any]:
    """The composition of the portfolio of ``conn`` (or of the scenario ``context``).  Read-only.  ``snapshots`` is a cache of analysis snapshots by security id;
    ``universe_dir`` is the folder of the ETF and sector files (default: that of the installation)."""
    import analysis_engine
    import effective_exposure
    import sector_overview

    cfg = config or depot_strategy.config_for(conn)
    if context is None:
        context = analysis_engine.build_portfolio_context(as_of=as_of, connection=conn)
    evaluation = str(context.evaluation_as_of)[:10]
    snapshots = {} if snapshots is None else snapshots
    warnings: list[str] = []
    held = [e for e in context.exposures if e.quantity is not None and float(e.quantity) > 0]
    valued = {int(e.security_id): float(e.market_value_eur) for e in held if _num(e.market_value_eur) and float(e.market_value_eur) > 0}
    symbols = {int(e.security_id): e.symbol or str(e.security_id) for e in held}
    total = sum(valued.values())
    if len(valued) < len(held):
        warnings.append(f"UNVALUED_POSITIONS: {len(held) - len(valued)} open position(s) without a EUR valuation are not part of the values")
    cash = _num(context.cash_available)

    exposure = effective_exposure.build_effective_exposure(conn, as_of=as_of, universe_dir=universe_dir, context=context, top=LARGEST, with_companies=True)
    sectors = sector_overview.build_sector_overview(conn, as_of=as_of, universe_dir=universe_dir, context=context, max_sector_weight=cfg.risk.max_sector_weight)
    warnings += [w for w in exposure.get("warnings", []) + sectors.get("warnings", []) if w not in warnings]
    sector_of = {}
    for group in sectors["sectors"]:
        for entry in group["positions"]:
            if entry.get("origin") == sector_overview.ORIGIN_DIRECT and not entry.get("is_etf"):
                sector_of[int(entry["security_id"])] = group["label"] or None
    correlation = _correlation(conn, valued, symbols, total, evaluation, cfg)

    holdings = []
    for e in sorted(held, key=lambda x: -(float(x.market_value_eur or 0.0))):
        sid = int(e.security_id)
        if sid not in snapshots:
            try:
                snapshots[sid] = analysis_engine.build_analysis_snapshot(sid, as_of=as_of, connection=conn)
            except Exception as exc:  # noqa: BLE001 - the holding stays, its quality is unknown
                snapshots[sid] = None
                warnings.append(f"SNAPSHOT_UNAVAILABLE: {e.symbol}: {type(exc).__name__}")
        snap = snapshots[sid]
        holdings.append(_holding(snap, e, total, sector_of.get(sid)) if snap is not None else
                        {"security_id": sid, "symbol": e.symbol, "strategy": e.strategy.value, "market_value_eur": _num(e.market_value_eur),
                         "weight_pct": _pct(float(e.market_value_eur or 0.0), total), "sector": sector_of.get(sid), "company_quality": None, "valuation": None})

    companies = exposure.get("companies") or []
    single_limit = None if cfg.sizing.max_security_weight is None else cfg.sizing.max_security_weight * 100.0
    findings: list[dict[str, Any]] = []
    for group in sectors["sectors"]:
        if group["guard_status"] == sector_overview.GUARD_OVER:
            findings.append({"code": "SECTOR_ABOVE_LIMIT", "subject": group["label"], "value_pct": group["weight_pct"], "limit_pct": group["limit_pct"]})
    if single_limit is not None:
        for company in companies:
            if company["effective_weight_pct"] > single_limit + _EPS:
                findings.append({"code": "COMPANY_ABOVE_SINGLE_NAME_LIMIT", "subject": company["name"], "value_pct": company["effective_weight_pct"], "limit_pct": single_limit})
    for cluster in correlation["clusters"]:
        if (cluster["weight_pct"] or 0.0) > correlation["limit_pct"] + _EPS:
            findings.append({"code": "CORRELATION_CLUSTER_ABOVE_LIMIT", "subject": ", ".join(cluster["members"]), "value_pct": cluster["weight_pct"],
                             "limit_pct": correlation["limit_pct"]})
    reserve = cfg.sizing.minimum_cash_reserve
    if cash is not None and cash < 0:
        findings.append({"code": "CASH_NEGATIVE", "subject": "cash", "value_eur": cash, "limit_eur": 0.0})
    elif cash is not None and reserve is not None and cash < reserve - _EPS:
        findings.append({"code": "CASH_BELOW_RESERVE", "subject": "cash", "value_eur": cash, "limit_eur": reserve})
    for code in context.allocation_guardrails or ():
        if code == "WITHIN_TARGET_RANGE":  # the state "inside both bands" (portfolio_context) is not a finding
            continue
        findings.append({"code": code, "subject": "allocation", "value_pct": context.swing_weight_pct if "SWING" in code else context.long_term_weight_pct})

    targets = cfg.portfolio
    scope_id = portfolio_scope.current(conn)
    return {
        "ok": True, "operation": OPERATION, "as_of": evaluation, "base_currency": "EUR",
        "portfolio": {"id": scope_id, "name": portfolio_scope.label(conn, scope_id)},
        "totals": {"invested_value_eur": total, "cash_available_eur": cash, "cash_quality": context.cash_quality.status.value,
                   "total_with_cash_eur": total + cash if cash is not None else None,
                   "cash_share_pct": _pct(cash, total + cash) if cash is not None and cash >= 0 else None, "position_count": len(held),
                   "minimum_cash_reserve_eur": reserve},
        "allocation": {"long_term_weight_pct": context.long_term_weight_pct, "swing_weight_pct": context.swing_weight_pct,
                       "quality": context.allocation_quality.status.value, "details": list(context.allocation_quality.details),
                       "targets_pct": {"long_term": [targets.long_term_min_pct * 100.0, targets.long_term_max_pct * 100.0],
                                       "swing": [targets.swing_min_pct * 100.0, targets.swing_max_pct * 100.0]},
                       "guardrails": list(context.allocation_guardrails or ())},
        "concentration": {
            "positions": {f"top{n}_pct": _top_share(list(valued.values()), n, total) for n in (1, 5, 10)},
            "companies": {f"top{n}_pct": _top_share([c["effective_value_eur"] for c in companies], n, total) for n in (1, 5, 10)},
            "single_name_limit_pct": single_limit, "company_basis": exposure["guard"]["status"],
            "largest_companies": [{"name": c["name"], "ticker": c["ticker"], "direct_weight_pct": c["direct_weight_pct"], "etf_weight_pct": c["etf_weight_pct"],
                                   "effective_weight_pct": c["effective_weight_pct"], "etfs": sorted({x["etf"] for x in c["contributors"]})} for c in companies[:LARGEST]],
        },
        "sectors": {"limit_pct": sectors["limit_pct"], "lookthrough": sectors["lookthrough"],
                    "groups": [{"label": g["label"], "kind": g["kind"], "market_value_eur": g["market_value_eur"], "weight_pct": g["weight_pct"],
                                "direct_weight_pct": g["direct_weight_pct"], "etf_weight_pct": g["etf_weight_pct"], "guard_status": g["guard_status"],
                                "headroom_pct": g["headroom_pct"]} for g in sectors["sectors"]]},
        "correlation": correlation,
        "etf_overlap": _etf_overlap(exposure),
        "holdings": holdings,
        "findings": findings,
        "checks": {"effective_exposure_reconciles": exposure["checks"]["reconciles"], "sector_overview_reconciles": sectors["checks"]["reconciles"]},
        "warnings": warnings,
    }


# --------------------------------------------------------------------------- scenario
def _quality(details: Sequence[str] = (), as_of: Optional[str] = None) -> DataQuality:
    return DataQuality(AvailabilityStatus.UNAVAILABLE if details else AvailabilityStatus.AVAILABLE, tuple(details), as_of)


def apply_changes(conn: sqlite3.Connection, context: Any, changes: Sequence[Mapping[str, Any]], *, as_of: Optional[str] = None,
                  config: Optional[StrategyConfig] = None, snapshots: Optional[dict[int, Any]] = None) -> tuple[Any, list[dict[str, Any]]]:
    """The portfolio context after ``changes`` (in memory) and one result per change.

    A change is ``{"action": "buy", "security_id", "amount_eur" | "quantity", "strategy"?}``, ``{"action": "sell", "security_id", "quantity" | "amount_eur" | "all": true}``
    or ``{"action": "cash", "amount_eur"}`` (positive = deposit).  A purchase is a whole number of shares (rounded down, as the planner sizes) at the EUR price of the
    current valuation; a sale adds its proceeds net of the planner's conservative tax estimate.  The purchase guards are ``RiskBook.assess`` in the order of the
    changes, as in the planner.  A change that cannot be valued is reported and left out; it never invents a price."""
    import analysis_engine
    from portfolio_action_planner import _estimate_taxes

    cfg = config or depot_strategy.config_for(conn)
    if len(changes) > MAX_CHANGES:
        raise ValueError(f"at most {MAX_CHANGES} changes per scenario")
    snapshots = {} if snapshots is None else snapshots
    evaluation = str(context.evaluation_as_of)[:10]
    exposures = {int(e.security_id): e for e in context.exposures}
    cash = _num(context.cash_available)
    swing, long_term = _num(context.swing_market_value), _num(context.long_term_market_value)
    allocation_issue: Optional[str] = None
    ids = set(exposures) | {int(c["security_id"]) for c in changes if c.get("security_id") is not None}
    book = RiskBook(load_risk_inputs(conn, ids, as_of=evaluation), cfg.risk,
                    exposures={sid: float(e.market_value_eur or 0.0) for sid, e in exposures.items()}, max_age_days=cfg.data_quality.market_data_max_age_days)
    total = sum(float(e.market_value_eur or 0.0) for e in exposures.values() if e.quantity and float(e.quantity) > 0)
    results: list[dict[str, Any]] = []

    def snapshot(sid: int) -> Any:
        if sid not in snapshots:
            snapshots[sid] = analysis_engine.build_analysis_snapshot(sid, as_of=as_of, connection=conn)
        return snapshots[sid]

    for index, change in enumerate(changes, start=1):
        action = str(change.get("action") or "").lower()
        result: dict[str, Any] = {"index": index, "action": action, "applied": False}
        results.append(result)
        if action == CASH:
            amount = _num(change.get("amount_eur"))
            if amount is None:
                result["reason"] = "AMOUNT_REQUIRED"
                continue
            if cash is None:
                result["reason"] = "CASH_STATE_UNAVAILABLE"
                continue
            cash += amount
            result.update(applied=True, amount_eur=amount)
            continue
        if action not in (BUY, SELL) or change.get("security_id") is None:
            result["reason"] = "INVALID_CHANGE"
            continue
        sid = int(change["security_id"])
        current = exposures.get(sid)
        snap = snapshot(sid)
        result.update(security_id=sid, symbol=snap.symbol, name=snap.name)
        price = _num(current.market_price_eur) if current is not None else None
        if price is None and str(snap.position.valuation_currency or "").upper() == "EUR":
            price = _num(snap.position.current_price_cost_currency)
        if price is None or price <= 0:
            result["reason"] = "EUR_PRICE_UNAVAILABLE"
            continue
        held_qty = float(current.quantity or 0.0) if current is not None else 0.0
        if action == BUY:
            quantity = _num(change.get("quantity"))
            amount = _num(change.get("amount_eur"))
            quantity = math.floor(quantity) if quantity is not None else (math.floor(amount / price) if amount is not None else None)
            if quantity is None or quantity <= 0:
                result["reason"] = "QUANTITY_ZERO" if quantity == 0 else "AMOUNT_OR_QUANTITY_REQUIRED"
                continue
            value = quantity * price
            strategy_text = str(change.get("strategy") or (current.strategy.value if current is not None else snap.position.strategy.value) or "unknown")
            strategy = StrategyType(strategy_text) if strategy_text in {s.value for s in StrategyType} else StrategyType.UNKNOWN
            new_qty = held_qty + quantity
            guards = book.assess(sid, value, total)
            book.buy(sid, value)
            total += value
            if cash is not None:
                cash -= value
            if current is not None and current.strategy is not strategy:
                allocation_issue = allocation_issue or "a purchase changes the strategy of a held position"
            if strategy is StrategyType.SWING and swing is not None:
                swing += value
            elif strategy is StrategyType.LONG_TERM and long_term is not None:
                long_term += value
            else:
                allocation_issue = allocation_issue or f"no swing/long_term strategy for {snap.symbol}"
            exposures[sid] = replace(current, quantity=new_qty, market_value_eur=new_qty * price) if current is not None else PortfolioSecurityExposure(
                security_id=sid, symbol=snap.symbol, strategy=strategy, quantity=float(quantity), market_value_eur=value, market_price_native=snap.position.current_price_native,
                market_price_currency=snap.position.current_price_currency, market_price_eur=price, valuation_quality=_quality(as_of=evaluation),
                strategy_quality=_quality(() if strategy is not StrategyType.UNKNOWN else ("strategy unknown",), evaluation))
            # the capital rules of the planner's sizing (entry_sizing / add_sizing), with the planner's reason codes; a finding here, never a block
            policy = cfg.sizing
            initial = policy.max_initial_swing_weight
            if current is None and strategy is StrategyType.SWING and initial is not None and value / total > initial + _EPS:
                guards["initial_swing_weight"] = {"status": "ABOVE_LIMIT", "reason": "ENTRY_INITIAL_WEIGHT_LIMIT", "weight_pct": value / total * 100.0, "limit_pct": initial * 100.0}
            if policy.max_security_weight is not None and new_qty * price / total > policy.max_security_weight + _EPS:
                guards["security_weight"] = {"status": "ABOVE_LIMIT", "reason": "ENTRY_SECURITY_WEIGHT_LIMIT", "weight_pct": new_qty * price / total * 100.0,
                                             "limit_pct": policy.max_security_weight * 100.0, "basis": "direct position"}
            if cash is not None and policy.minimum_cash_reserve is not None and cash < policy.minimum_cash_reserve - _EPS:
                guards["cash_reserve"] = {"status": "BELOW_RESERVE", "reason": "ENTRY_CASH_RESERVE_LIMIT", "cash_after_eur": cash, "reserve_eur": policy.minimum_cash_reserve,
                                          "external_funding_available": bool(context.external_funding_available)}
            if strategy is StrategyType.SWING and swing is not None and swing / total > cfg.portfolio.swing_max_pct + _EPS:
                guards["swing_allocation"] = {"status": "ABOVE_LIMIT", "reason": "ENTRY_SWING_ALLOCATION_LIMIT", "weight_pct": swing / total * 100.0,
                                              "limit_pct": cfg.portfolio.swing_max_pct * 100.0}
            result.update(applied=True, quantity=quantity, price_eur=price, value_eur=value, strategy=strategy.value, guards=guards)
            continue
        if current is None or held_qty <= 0:
            result["reason"] = "NO_POSITION"
            continue
        if change.get("all"):
            quantity = held_qty
        else:
            quantity = _num(change.get("quantity"))
            amount = _num(change.get("amount_eur"))
            quantity = quantity if quantity is not None else (math.ceil(amount / price) if amount is not None else None)
        if quantity is None or quantity <= 0:
            result["reason"] = "AMOUNT_OR_QUANTITY_REQUIRED"
            continue
        quantity = min(float(quantity), held_qty)
        gross = quantity * price
        basis = {sid: {"avg_cost": snap.position.avg_cost, "currency": snap.position.cost_basis_currency}}
        sale = {"security_id": sid, "quantity": quantity, "gross": gross}
        tax = _estimate_taxes([sale], basis, cfg.tax)
        book.sell(sid, gross)
        total -= gross
        if cash is not None:
            cash += sale["net"]
        part = {current.strategy.value: 1.0} if current.strategy in (StrategyType.SWING, StrategyType.LONG_TERM) else None
        if part is None:
            allocation_issue = allocation_issue or f"strategy of {snap.symbol} is {current.strategy.value} in this scope"
        elif current.strategy is StrategyType.SWING and swing is not None:
            swing -= gross
        elif long_term is not None:
            long_term -= gross
        new_qty = held_qty - quantity
        exposures[sid] = replace(current, quantity=new_qty, market_value_eur=new_qty * price)
        result.update(applied=True, quantity=quantity, price_eur=price, gross_proceeds_eur=gross, estimated_tax_eur=sale.get("tax_conservative"),
                      net_proceeds_eur=sale["net"], tax_estimate_quality=tax["tax_estimate_quality"])

    remaining = tuple(e for e in exposures.values() if e.quantity is not None and float(e.quantity) > _EPS)
    new_total = sum(float(e.market_value_eur or 0.0) for e in remaining)
    allocation_quality = context.allocation_quality
    swing_pct = long_term_pct = None
    if allocation_issue is None and allocation_quality.status is AvailabilityStatus.AVAILABLE and swing is not None and long_term is not None and new_total > _EPS:
        swing_pct, long_term_pct = swing / new_total * 100.0, long_term / new_total * 100.0
    else:
        details = tuple(allocation_quality.details) + ((allocation_issue,) if allocation_issue else ())
        allocation_quality = DataQuality(AvailabilityStatus.UNAVAILABLE, details or ("allocation unavailable",), evaluation)
        swing = long_term = None
    guardrails = derive_allocation_guardrails(swing_weight_pct=swing_pct, long_term_weight_pct=long_term_pct, allocation_quality=allocation_quality,
                                              config=cfg.portfolio)
    scenario = replace(context, exposures=remaining, total_market_value=new_total, swing_market_value=swing, swing_weight_pct=swing_pct,
                       long_term_market_value=long_term, long_term_weight_pct=long_term_pct, allocation_quality=allocation_quality,
                       allocation_guardrails=guardrails, cash_available=cash, etf_exposure_by_security=(), etf_exposure_quality=None,
                       other_class_direct_by_security=())
    return scenario, results


_METRICS = (
    ("invested_value_eur", lambda c: c["totals"]["invested_value_eur"]),
    ("cash_available_eur", lambda c: c["totals"]["cash_available_eur"]),
    ("cash_share_pct", lambda c: c["totals"]["cash_share_pct"]),
    ("position_count", lambda c: c["totals"]["position_count"]),
    ("long_term_weight_pct", lambda c: c["allocation"]["long_term_weight_pct"]),
    ("swing_weight_pct", lambda c: c["allocation"]["swing_weight_pct"]),
    ("top1_position_pct", lambda c: c["concentration"]["positions"]["top1_pct"]),
    ("top5_position_pct", lambda c: c["concentration"]["positions"]["top5_pct"]),
    ("top1_company_pct", lambda c: c["concentration"]["companies"]["top1_pct"]),
    ("top10_company_pct", lambda c: c["concentration"]["companies"]["top10_pct"]),
    ("largest_sector_pct", lambda c: max((g["weight_pct"] for g in c["sectors"]["groups"] if g["kind"] == "sector"), default=None)),
    ("largest_cluster_pct", lambda c: max((x["weight_pct"] or 0.0 for x in c["correlation"]["clusters"]), default=0.0)),
    ("finding_count", lambda c: len(c["findings"])),
)


def metrics(composition: Mapping[str, Any]) -> dict[str, Any]:
    """The headline figures of a composition, the rows of a comparison."""
    return {name: read(composition) for name, read in _METRICS}


def _sector_weights(composition: Mapping[str, Any]) -> dict[str, float]:
    return {g["label"]: g["weight_pct"] for g in composition["sectors"]["groups"] if g["kind"] == "sector"}


def _diff(base: Mapping[str, Any], other: Mapping[str, Any]) -> dict[str, Optional[float]]:
    return {k: (other[k] - base[k]) if isinstance(other.get(k), (int, float)) and isinstance(base.get(k), (int, float)) else None for k in base}


def build_scenario(conn: sqlite3.Connection, changes: Sequence[Mapping[str, Any]], *, as_of: Optional[str] = None, config: Optional[StrategyConfig] = None,
                   base: Optional[Mapping[str, Any]] = None, context: Optional[Any] = None, snapshots: Optional[dict[int, Any]] = None,
                   name: Optional[str] = None, universe_dir: Optional[Any] = None) -> dict[str, Any]:
    """The composition after ``changes`` with the result of every change and the difference to the current composition ``base``."""
    import analysis_engine

    cfg = config or depot_strategy.config_for(conn)
    snapshots = {} if snapshots is None else snapshots
    if context is None:
        context = analysis_engine.build_portfolio_context(as_of=as_of, connection=conn)
    if base is None:
        base = build_composition(conn, as_of=as_of, context=context, config=cfg, snapshots=snapshots, universe_dir=universe_dir)
    scenario_context, results = apply_changes(conn, context, changes, as_of=as_of, config=cfg, snapshots=snapshots)
    composition = build_composition(conn, as_of=as_of, context=scenario_context, config=cfg, snapshots=snapshots, universe_dir=universe_dir)
    def key(finding: Mapping[str, Any]) -> tuple[str, str]:  # a cluster is the same finding when its members change
        return finding["code"], "" if finding["code"] == "CORRELATION_CLUSTER_ABOVE_LIMIT" else str(finding["subject"])

    base_keys, scenario_keys = {key(f) for f in base["findings"]}, {key(f) for f in composition["findings"]}
    new_findings = [f for f in composition["findings"] if key(f) not in base_keys]
    resolved = [f for f in base["findings"] if key(f) not in scenario_keys]
    base_metrics, scenario_metrics = metrics(base), metrics(composition)
    base_sectors, scenario_sectors = _sector_weights(base), _sector_weights(composition)
    return {"name": name, "changes": results, "applied_count": sum(1 for r in results if r["applied"]), "composition": composition,
            "metrics": scenario_metrics, "difference": _diff(base_metrics, scenario_metrics),
            "sector_difference_pct": {k: scenario_sectors.get(k, 0.0) - base_sectors.get(k, 0.0) for k in sorted(set(base_sectors) | set(scenario_sectors))},
            "new_findings": new_findings, "resolved_findings": resolved}


def build_portfolio_construction(conn: sqlite3.Connection, *, as_of: Optional[str] = None, variants: Sequence[Mapping[str, Any]] = (),
                                 config: Optional[StrategyConfig] = None, detail: bool = True, universe_dir: Optional[Any] = None) -> dict[str, Any]:
    """The current composition and up to ``MAX_VARIANTS`` scenarios (``{"name", "changes"}``) side by side.  No ranking: the variants keep the given order."""
    import analysis_engine

    if len(variants) > MAX_VARIANTS:
        raise ValueError(f"at most {MAX_VARIANTS} variants")
    cfg = config or depot_strategy.config_for(conn)
    snapshots: dict[int, Any] = {}
    context = analysis_engine.build_portfolio_context(as_of=as_of, connection=conn)
    base = build_composition(conn, as_of=as_of, context=context, config=cfg, snapshots=snapshots, universe_dir=universe_dir)
    scenarios = [build_scenario(conn, list(v.get("changes") or []), as_of=as_of, config=cfg, base=base, context=context, snapshots=snapshots,
                                name=str(v.get("name") or f"Variante {i}"), universe_dir=universe_dir) for i, v in enumerate(variants, start=1)]
    if not detail:  # the chat: headline figures, changes and findings only
        for s in scenarios:
            s.pop("composition")
    result = {**base, "metrics": metrics(base), "scenarios": scenarios,
              "note": "Simulation only: no order, no booking, no ranking. Findings show a limit and a value; they are not blocked."}
    if not detail:  # holdings and single pairs are long; clusters, overlaps and findings stay
        result.pop("holdings")
        result["correlation"] = {k: v for k, v in result["correlation"].items() if k != "strongest_pairs"}
    return result
