# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Read-only decision-support view for long-term investment research.

The view deliberately keeps company quality, valuation, portfolio fit, and
the existing trading-engine action apart.  It does not score, rank, size, or
recommend investments; it only composes established engine contracts.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date
import sqlite3
from typing import Any, Iterable, Optional

from analysis_contracts import to_primitive
from analysis_engine import build_analysis_snapshot, build_portfolio_context
from decision_engine import decide
from strategy_config import StrategyConfig
import depot_strategy
import trading_orchestrator


def _quality(value: Any) -> dict[str, Any]:
    primitive = to_primitive(value)
    return primitive if isinstance(primitive, dict) else {"status": "UNAVAILABLE", "details": []}


def _portfolio_for_security(portfolio: Any, security_id: int) -> Any:
    """Reuse a portfolio context and only select its existing security exposure."""
    exposure = next((item for item in portfolio.exposures if item.security_id == security_id), None)
    value = None if exposure is None else exposure.market_value_eur
    weight = None
    if value is not None and portfolio.total_market_value not in (None, 0):
        weight = float(value) / float(portfolio.total_market_value) * 100.0
    return replace(
        portfolio,
        current_security_id=security_id,
        current_security_market_value=value,
        current_security_market_value_eur=value,
        current_security_weight_pct=weight,
    )


def _planner_actions(report: dict[str, Any]) -> dict[int, dict[str, Any]]:
    plan = report.get("portfolio_action_plan") or {}
    result: dict[int, dict[str, Any]] = {}
    for key in ("existing_position_actions", "planned_entries", "deferred_entries"):
        for item in plan.get(key) or []:
            if item.get("security_id") is not None:
                result[int(item["security_id"])] = {"source": key, **item}
    return result


def _engine_records(report: dict[str, Any]) -> dict[int, dict[str, Any]]:
    records = [*(report.get("existing_position_results") or []), *(report.get("entry_candidate_results") or [])]
    return {int(item["security_id"]): item for item in records if item.get("security_id") is not None}


def _item(snapshot: Any, portfolio: Any, engine: dict[str, Any], planner: Optional[dict[str, Any]]) -> dict[str, Any]:
    fundamental = to_primitive(snapshot.fundamental)
    valuation = to_primitive(snapshot.valuation)
    position = to_primitive(snapshot.position)
    context = _portfolio_for_security(portfolio, snapshot.security_id)
    exposure = next((item for item in context.exposures if item.security_id == snapshot.security_id), None)
    held = bool(position.get("has_position"))
    return {
        "security_id": snapshot.security_id,
        "symbol": snapshot.symbol,
        "name": snapshot.name,
        "asset_type": snapshot.asset_type,
        "company_quality": {
            "quality": _quality(snapshot.fundamental.quality),
            "period_end": fundamental.get("period_end"),
            "period_type": fundamental.get("period_type"),
            "currency": fundamental.get("currency"),
            "source": fundamental.get("source"),
            "source_reference": fundamental.get("source_reference"),
            "publication_date": fundamental.get("publication_date"),
            "metrics": {key: fundamental.get(key) for key in (
                "revenue_yoy_growth_pct", "net_income_yoy_growth_pct", "gross_margin_pct", "operating_margin_pct",
                "net_margin_pct", "fcf_margin_pct", "net_debt", "cash_conversion_pct", "roe_pct",
                "shares_outstanding", "shares_change_pct",
            )},
            "historical_periods": fundamental.get("historical_periods") or [],
            "trend_findings": fundamental.get("trend_findings") or [],
        },
        "valuation": {
            "quality": _quality(snapshot.valuation.quality),
            "source": valuation.get("source"),
            "metrics_as_of": valuation.get("metrics_as_of"),
            "ttm_period_end": valuation.get("ttm_period_end"),
            "currency": valuation.get("currency"),
            "metrics": {key: valuation.get(key) for key in (
                "market_cap", "enterprise_value", "pe_ttm", "ps_ttm", "pb", "ev_revenue", "ev_ebitda", "p_fcf", "fcf_yield_pct",
            )},
            "historical_multiples": valuation.get("historical_multiples") or [],
        },
        "portfolio_fit": {
            "held": held,
            "position_quality": _quality(snapshot.position.quality),
            "strategy": position.get("strategy"),
            "position_quantity": position.get("shares"),
            "market_value_eur": None if exposure is None else exposure.market_value_eur,
            "weight_pct": context.current_security_weight_pct,
            "portfolio_total_market_value_eur": context.total_market_value,
            "long_term_weight_pct": context.long_term_weight_pct,
            "swing_weight_pct": context.swing_weight_pct,
            "allocation_quality": _quality(context.allocation_quality),
            "allocation_guardrails": list(context.allocation_guardrails or ()),
            "planner": planner or {"status": "NOT_ASSESSED", "reason": "No existing planner action for this security."},
            "sector_correlation_projection": {
                "status": "NOT_ASSESSED",
                "reason": "No additional investment amount is inferred for this comparison.",
            },
        },
        "engine_action": engine,
        "data_quality": to_primitive(snapshot.data_quality),
    }


def build_investment_decision_support(
    connection: sqlite3.Connection,
    security_ids: Iterable[int],
    *,
    as_of: Optional[str] = None,
) -> dict[str, Any]:
    """Compose one to five existing securities for side-by-side reading.

    The caller-defined order is preserved.  The function is read-only and
    rejects duplicates so it cannot imply a ranking.
    """
    ids = [int(value) for value in security_ids]
    if not 1 <= len(ids) <= 5:
        raise ValueError("security_ids must contain between one and five existing securities")
    if len(set(ids)) != len(ids):
        raise ValueError("security_ids must not contain duplicates")
    connection.row_factory = sqlite3.Row
    existing = {int(row[0]) for row in connection.execute(
        f"SELECT id FROM security WHERE id IN ({','.join('?' for _ in ids)})", ids
    )}
    missing = [security_id for security_id in ids if security_id not in existing]
    if missing:
        raise ValueError(f"security_ids not found: {', '.join(map(str, missing))}")

    snapshots = {security_id: build_analysis_snapshot(security_id, as_of=as_of, connection=connection) for security_id in ids}
    portfolio = build_portfolio_context(as_of=as_of, connection=connection)
    report = trading_orchestrator.run_trading_orchestrator(connection, as_of=as_of).primitive()
    engine_records = _engine_records(report)
    planner_actions = _planner_actions(report)
    items = []
    for security_id in ids:
        record = engine_records.get(security_id) or {}
        decision = record.get("decision")
        if not decision:
            decision = to_primitive(decide(snapshots[security_id], depot_strategy.config_for(connection), _portfolio_for_security(portfolio, security_id)))
        engine = {
            "action": decision.get("action"), "confidence": decision.get("confidence"),
            "reasons": decision.get("reasons") or [], "risks": decision.get("risks") or [],
            "blocking_data_gaps": decision.get("blocking_data_gaps") or [],
            "strategy": record.get("strategy") or to_primitive(snapshots[security_id].position).get("strategy"),
            "source": "existing_decision_engine",
        }
        items.append(_item(snapshots[security_id], portfolio, engine, planner_actions.get(security_id)))
    return {
        "status": "AVAILABLE",
        "as_of": as_of or date.today().isoformat(),
        "portfolio": {
            "total_market_value_eur": portfolio.total_market_value,
            "allocation_quality": _quality(portfolio.allocation_quality),
            "allocation_guardrails": list(portfolio.allocation_guardrails or ()),
        },
        "items": items,
        "notice": "Separate facts for company quality, valuation, portfolio fit, and the existing engine action. No score, ranking, or investment recommendation is calculated.",
    }
