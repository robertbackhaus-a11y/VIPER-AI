# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Separate fundamental score (0-100) next to the unchanged momentum score; read-only and deterministic.

``valuation_metrics`` row + fundamentals TTM (current and prior year) -> components, coverage, notes -> score or ``DATA_INSUFFICIENT``.

The score is a deliberate, documented exception to the roadmap rule "no new scores" (ROADMAP, Fundamental-Score).  It stays a separate
perspective: it changes no ``momentum_score``, no ``BUY_SCORE_THRESHOLD``, no entry logic, no rank and no planner action, and it is never
combined with the momentum score into an overall score.  ``fundamental_quality`` of the promotion / opportunity view is a data-quality status
and has nothing to do with this score.

Rules (weights, bands and thresholds in ``strategy_config.FundamentalScoreConfig``; all of them are UNTESTED STARTING ASSUMPTIONS):

* components: valuation (P/E, EV/EBITDA, relative to the sector median when enough peers have a value, else absolute bands), cash flow
  (FCF yield, FCF / net income), growth (revenue and net income, TTM against the TTM one year earlier) and balance sheet (net debt / EBITDA);
* banks and insurers (``universe/financial_models_v1.json`` or an industry naming a bank / insurer) use P/E, P/B, return on equity and growth;
  free cash flow, EV/EBITDA and net debt are not applicable to them;
* growth rates are capped at +-30 % for the score, the raw rate is kept; above +100 % or on a prior-year base near zero the note
  ``BASE_EFFECT`` is set; with a prior-year net income of zero or below no rate is calculated;
* a loss (negative P/E) or a negative EBITDA is never cheap: such a metric scores 0;
* a missing value never counts as 0: the weights of the available metrics are normalised and the coverage is reported; below
  ``min_coverage_pct`` there is no score, only ``DATA_INSUFFICIENT``;
* known special effects (``universe/fundamental_special_items_v1.json``) are flagged, never estimated or adjusted.

Nothing is written, fetched or estimated; no order, no recommendation.
"""

from __future__ import annotations

import json
import sqlite3
import statistics
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

import valuation_metrics
from strategy_config import FundamentalScoreConfig

UNIVERSE = Path(__file__).resolve().parent / "universe"
FINANCIAL_MODELS_FILE = UNIVERSE / "financial_models_v1.json"
SPECIAL_ITEMS_FILE = UNIVERSE / "fundamental_special_items_v1.json"

SCORED, DATA_INSUFFICIENT, NOT_APPLICABLE = "SCORED", "DATA_INSUFFICIENT", "NOT_APPLICABLE"
STANDARD, FINANCIAL = "standard", "financial"
MOMENTUM_WITHOUT_FUNDAMENTALS = "MOMENTUM_WITHOUT_FUNDAMENTALS"
FUNDAMENTALS_WITHOUT_MOMENTUM = "FUNDAMENTALS_WITHOUT_MOMENTUM"
ASSUMPTION_NOTE = "weights, bands and thresholds are untested starting assumptions (no backtest)"

# The metrics of each component (the component weight is split equally over them).
METRICS = {
    STANDARD: {"valuation": ("pe", "ev_ebitda"), "cashflow": ("fcf_yield", "fcf_conversion"), "growth": ("revenue_growth", "earnings_growth"),
               "balance": ("net_debt_ebitda",)},
    FINANCIAL: {"valuation": ("pe", "pb"), "profitability": ("roe",), "growth": ("revenue_growth", "earnings_growth")},
}


@dataclass
class FundamentalInputs:
    """Everything the pure score needs; every value may be missing (None)."""

    model: str = STANDARD
    pe_ttm: Optional[float] = None
    ev_ebitda: Optional[float] = None
    enterprise_value: Optional[float] = None
    pb: Optional[float] = None
    fcf_yield_pct: Optional[float] = None
    free_cash_flow_ttm: Optional[float] = None
    net_income_ttm: Optional[float] = None
    ebitda_ttm: Optional[float] = None
    total_debt: Optional[float] = None
    cash: Optional[float] = None
    total_equity: Optional[float] = None
    # growth: both TTMs from the same rows and currency (the reporting currency; the valuation row may be in the price currency)
    growth_revenue: Optional[float] = None
    growth_revenue_prior: Optional[float] = None
    growth_net_income: Optional[float] = None
    growth_net_income_prior: Optional[float] = None
    sector: Optional[str] = None
    sector_median_pe: Optional[float] = None
    sector_median_ev_ebitda: Optional[float] = None
    special_items: Sequence[Mapping[str, Any]] = ()
    as_of_date: Optional[str] = None
    ttm_period_end: Optional[str] = None
    prior_ttm_period_end: Optional[str] = None
    balance_sheet_period_end: Optional[str] = None
    notes: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- pure helpers
def _num(value: Any) -> Optional[float]:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def band(value: Optional[float], good: float, bad: float) -> Optional[float]:
    """100 at ``good``, 0 at ``bad``, linear in between and capped outside; None without a value."""
    if value is None or good == bad:
        return None
    share = (value - bad) / (good - bad)
    return round(max(0.0, min(1.0, share)) * 100.0, 1)


def growth_rate(current: Optional[float], prior: Optional[float], *, earnings: bool, prior_revenue: Optional[float] = None,
                config: FundamentalScoreConfig = FundamentalScoreConfig()) -> dict[str, Any]:
    """``{raw_pct, capped_pct, notes}`` of one TTM growth rate.  No rate from a prior-year net income of zero or below (or a revenue base that
    is not positive); ``BASE_EFFECT`` above ``base_effect_pct`` or, for net income, on a prior-year margin below ``base_near_zero_margin_pct``."""
    out: dict[str, Any] = {"raw_pct": None, "capped_pct": None, "notes": []}
    if current is None or prior is None:
        return out
    if prior <= 0.0:
        out["notes"].append("PRIOR_LOSS_NO_RATE" if earnings else "PRIOR_BASE_NOT_POSITIVE")
        return out
    raw = (current / prior - 1.0) * 100.0
    out["raw_pct"] = round(raw, 1)
    near_zero = earnings and prior_revenue is not None and prior_revenue > 0.0 and prior / prior_revenue * 100.0 < config.base_near_zero_margin_pct
    if raw > config.base_effect_pct or near_zero:
        out["notes"].append("BASE_EFFECT")
    out["capped_pct"] = round(max(-config.growth_cap_pct, min(config.growth_cap_pct, raw)), 1)
    return out


def _valuation_metric(name: str, value: Optional[float], loss: bool, median: Optional[float], absolute: tuple[float, float],
                      config: FundamentalScoreConfig) -> dict[str, Any]:
    """P/E or EV/EBITDA: 0 on a loss / negative EBITDA (never cheap), relative to a positive sector median, else the absolute band."""
    if loss:
        return {"value": value, "score": 0.0, "basis": "loss", "note": "NEGATIVE_EARNINGS" if name == "pe" else "NEGATIVE_EBITDA"}
    if value is None:
        return {"value": None, "score": None, "basis": None}
    if value <= 0.0:
        return {"value": value, "score": 0.0, "basis": "loss", "note": "NEGATIVE_EARNINGS" if name == "pe" else "NEGATIVE_EBITDA"}
    if median is not None and median > 0.0:
        ratio = value / median
        return {"value": round(value, 2), "score": band(ratio, *config.sector_relative_band), "basis": "sector", "sector_median": round(median, 2),
                "ratio_to_sector": round(ratio, 2)}
    return {"value": round(value, 2), "score": band(value, *absolute), "basis": "absolute"}


def _metrics(inputs: FundamentalInputs, config: FundamentalScoreConfig) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Each metric as ``{value, score, basis, ...}`` (score None = missing) plus the notes."""
    notes: list[str] = []
    ni, ebitda = _num(inputs.net_income_ttm), _num(inputs.ebitda_ttm)
    m: dict[str, dict[str, Any]] = {}
    financial = inputs.model == FINANCIAL
    m["pe"] = _valuation_metric("pe", _num(inputs.pe_ttm), ni is not None and ni <= 0.0, None if financial else _num(inputs.sector_median_pe),
                                config.pe_band, config)
    if financial:
        pb, equity = _num(inputs.pb), _num(inputs.total_equity)
        if equity is not None and equity <= 0.0:
            m["pb"] = {"value": None, "score": 0.0, "basis": "negative_equity", "note": "NEGATIVE_EQUITY"}
        else:
            m["pb"] = {"value": None if pb is None else round(pb, 2), "score": band(pb, *config.pb_financial_band), "basis": "absolute"}
        roe = ni / equity * 100.0 if ni is not None and equity is not None and equity > 0.0 else None
        m["roe"] = {"value": None if roe is None else round(roe, 1), "score": band(roe, *config.roe_financial_band), "basis": "absolute"}
    else:
        ev = _num(inputs.enterprise_value)
        if ev is not None and ev <= 0.0:
            m["ev_ebitda"] = {"value": None, "score": None, "basis": None, "note": "EV_NOT_POSITIVE"}
        else:
            m["ev_ebitda"] = _valuation_metric("ev_ebitda", _num(inputs.ev_ebitda), ebitda is not None and ebitda <= 0.0,
                                               _num(inputs.sector_median_ev_ebitda), config.ev_ebitda_band, config)
        fy = _num(inputs.fcf_yield_pct)
        m["fcf_yield"] = {"value": None if fy is None else round(fy, 2), "score": band(fy, *config.fcf_yield_band), "basis": "absolute"}
        fcf = _num(inputs.free_cash_flow_ttm)
        if fcf is not None and ni is not None and ni > 0.0:
            conversion = fcf / ni
            m["fcf_conversion"] = {"value": round(conversion, 2), "score": band(conversion, *config.fcf_conversion_band), "basis": "absolute"}
        else:
            m["fcf_conversion"] = {"value": None, "score": None, "basis": None}
            if fcf is not None and ni is not None:
                notes.append("FCF_CONVERSION_NOT_MEANINGFUL: net income TTM not positive")
        debt, cash = _num(inputs.total_debt), _num(inputs.cash)
        if debt is None or cash is None:
            m["net_debt_ebitda"] = {"value": None, "score": None, "basis": None}
        elif debt - cash <= 0.0:
            m["net_debt_ebitda"] = {"value": round((debt - cash) / ebitda, 2) if ebitda else None, "score": 100.0, "basis": "net_cash", "note": "NET_CASH"}
        elif ebitda is None:
            m["net_debt_ebitda"] = {"value": None, "score": None, "basis": None}
        elif ebitda <= 0.0:
            m["net_debt_ebitda"] = {"value": None, "score": 0.0, "basis": "loss", "note": "NEGATIVE_EBITDA"}
        else:
            ratio = (debt - cash) / ebitda
            m["net_debt_ebitda"] = {"value": round(ratio, 2), "score": band(ratio, *config.net_debt_ebitda_band), "basis": "absolute"}
    for name, current, prior, earnings in (("revenue_growth", inputs.growth_revenue, inputs.growth_revenue_prior, False),
                                           ("earnings_growth", inputs.growth_net_income, inputs.growth_net_income_prior, True)):
        rate = growth_rate(_num(current), _num(prior), earnings=earnings, prior_revenue=_num(inputs.growth_revenue_prior), config=config)
        cap = config.growth_cap_pct
        m[name] = {"value": rate["capped_pct"], "raw_pct": rate["raw_pct"], "score": band(rate["capped_pct"], cap, -cap), "basis": "ttm_vs_prior_ttm"}
        for code in rate["notes"]:
            m[name]["note"] = code
            notes.append(f"{code}: {name}" + (f" {rate['raw_pct']:+.1f} %" if rate["raw_pct"] is not None else ""))
    for name, metric in m.items():
        if metric.get("note") in ("NEGATIVE_EARNINGS", "NEGATIVE_EBITDA", "NET_CASH", "EV_NOT_POSITIVE", "NEGATIVE_EQUITY"):
            notes.append(f"{metric['note']}: {name}")
    return m, notes


def fundamental_score(inputs: FundamentalInputs, config: FundamentalScoreConfig = FundamentalScoreConfig()) -> dict[str, Any]:
    """The separate fundamental score of one security (pure).  Returns status, score (None unless SCORED), model, coverage, components with
    their metrics, notes and the data dates."""
    weights = dict(config.financial_weights if inputs.model == FINANCIAL else config.weights)
    metrics, notes = _metrics(inputs, config)
    notes = list(dict.fromkeys([*inputs.notes, *notes]))
    components: dict[str, Any] = {}
    applicable = available = weighted = 0.0
    for component, names in METRICS[inputs.model].items():
        weight = float(weights.get(component, 0.0))
        per_metric = weight / len(names)
        present = [metrics[n]["score"] for n in names if metrics[n]["score"] is not None]
        applicable += weight
        available += per_metric * len(present)
        weighted += per_metric * sum(present)
        components[component] = {
            "weight": weight, "score": round(sum(present) / len(present), 1) if present else None,
            "coverage_pct": round(len(present) / len(names) * 100.0, 1), "metrics": {n: metrics[n] for n in names},
        }
    coverage = round(available / applicable * 100.0, 1) if applicable else 0.0
    status = SCORED if coverage >= config.min_coverage_pct and available > 0 else DATA_INSUFFICIENT
    if status == DATA_INSUFFICIENT:
        notes.insert(0, f"DATA_INSUFFICIENT: coverage {coverage:.0f} % below {config.min_coverage_pct:.0f} %")
    if inputs.model == FINANCIAL:
        notes.append("FINANCIAL_MODEL: free cash flow, EV/EBITDA and net debt not applicable")
    for item in inputs.special_items:
        notes.append(f"SPECIAL_ITEM: {item.get('kind')} {item.get('period_end')} ({item.get('note') or 'no detail'})")
    return {
        "status": status, "score": round(weighted / available, 1) if status == SCORED else None, "model": inputs.model, "coverage_pct": coverage,
        "components": components, "notes": notes, "sector": inputs.sector,
        "as_of": {"price_date": inputs.as_of_date, "ttm_period_end": inputs.ttm_period_end, "prior_ttm_period_end": inputs.prior_ttm_period_end,
                  "balance_sheet_period_end": inputs.balance_sheet_period_end},
        "assumptions": ASSUMPTION_NOTE,
    }


def not_applicable(reason: str) -> dict[str, Any]:
    return {"status": NOT_APPLICABLE, "score": None, "model": None, "coverage_pct": None, "components": {}, "notes": [reason], "sector": None,
            "as_of": {}, "assumptions": ASSUMPTION_NOTE}


def score_conflict(momentum: Any, fundamental: Optional[Mapping[str, Any]], config: FundamentalScoreConfig = FundamentalScoreConfig()) -> Optional[str]:
    """``MOMENTUM_WITHOUT_FUNDAMENTALS`` / ``FUNDAMENTALS_WITHOUT_MOMENTUM`` or None.  Only a SCORED fundamental score and a known momentum
    score are compared; the momentum score keeps its own scale (about -90 to +70)."""
    m = _num(momentum)
    f = _num((fundamental or {}).get("score")) if (fundamental or {}).get("status") == SCORED else None
    if m is None or f is None:
        return None
    if m >= config.conflict_momentum_high and f < config.conflict_fundamental_low:
        return MOMENTUM_WITHOUT_FUNDAMENTALS
    if f >= config.conflict_fundamental_high and m < config.conflict_momentum_low:
        return FUNDAMENTALS_WITHOUT_MOMENTUM
    return None


def compact(result: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    """The few fields a table row carries: score, status, component scores, coverage, data date, notes."""
    if not result:
        return {"fundamental_score": None, "fundamental_status": None}
    return {
        "fundamental_score": result.get("score"), "fundamental_status": result.get("status"), "fundamental_model": result.get("model"),
        "fundamental_coverage_pct": result.get("coverage_pct"),
        "fundamental_components": {name: c.get("score") for name, c in (result.get("components") or {}).items()},
        "fundamental_as_of": (result.get("as_of") or {}).get("ttm_period_end"),
        "fundamental_notes": short_notes(result.get("notes") or []),
    }


_METRIC_NAMES = {name for model in METRICS.values() for names in model.values() for name in names}


def short_notes(notes: Iterable[str]) -> list[str]:
    """The notes as codes (``BASE_EFFECT:revenue_growth``, ``DATA_INSUFFICIENT``) for table rows; the full text stays in the result."""
    out = []
    for note in notes:
        code, _, detail = str(note).partition(":")
        metric = detail.strip().split(" ")[0] if detail.strip() else ""
        out.append(f"{code}:{metric}" if metric in _METRIC_NAMES else code)
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------- reading (read-only SELECTs)
@lru_cache(maxsize=4)
def _json(path: str) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def financial_keys(path: Path = FINANCIAL_MODELS_FILE) -> frozenset[str]:
    return frozenset(str(s).upper() for s in _json(str(path)).get("bank_insurance") or [])


def special_items(path: Path = SPECIAL_ITEMS_FILE) -> list[dict[str, Any]]:
    return [i for i in _json(str(path)).get("items") or [] if isinstance(i, dict)]


def is_financial(key: Optional[str], industry: Optional[str], keys: Iterable[str]) -> bool:
    text = str(industry or "").lower()
    return (key is not None and key.upper() in set(keys)) or "bank" in text or "insurance" in text


def _days_between(later: Optional[str], earlier: Optional[str]) -> Optional[int]:
    try:
        return (date.fromisoformat(str(later)[:10]) - date.fromisoformat(str(earlier)[:10])).days
    except (TypeError, ValueError):
        return None


def prior_ttm(rows: Sequence[sqlite3.Row], current: valuation_metrics.Ttm, config: FundamentalScoreConfig = FundamentalScoreConfig()
              ) -> tuple[Optional[valuation_metrics.Ttm], Optional[str]]:
    """(TTM about one year before ``current``, None) or (None, reason): the rows ending at least ``prior_ttm_min_days`` before the current
    TTM, in the same currency as its anchor; the chosen TTM must end ``prior_ttm_min_days`` to ``prior_ttm_max_days`` earlier."""
    if current.period_end is None or current.anchor is None:
        return None, "GROWTH_UNAVAILABLE: no current TTM"
    cutoff = (date.fromisoformat(current.period_end[:10]) - timedelta(days=config.prior_ttm_min_days)).isoformat()
    earlier = [r for r in rows if r["period_end"] <= cutoff and r["currency"] == current.anchor["currency"]]
    prior = valuation_metrics.trailing(earlier) if earlier else None
    if prior is None or prior.period_end is None:
        return None, "GROWTH_UNAVAILABLE: no prior-year TTM"
    gap = _days_between(current.period_end, prior.period_end)
    if gap is None or not config.prior_ttm_min_days <= gap <= config.prior_ttm_max_days:
        return None, f"GROWTH_UNAVAILABLE: prior TTM ends {prior.period_end}, not one year before {current.period_end}"
    return prior, None


def sector_medians(conn: sqlite3.Connection, as_of: str, sector_of: Mapping[int, Optional[str]]) -> dict[str, dict[str, Any]]:
    """Per sector the median of the positive P/E and EV/EBITDA of the latest valuation row (on or before ``as_of``) of every stock with a
    sector, with the number of values."""
    if not valuation_metrics.table_exists(conn):
        return {}
    rows = conn.execute(
        f"SELECT v.security_id, v.pe_ttm, v.ev_ebitda FROM {valuation_metrics.TABLE} v JOIN data_sources d ON d.id = v.source_id "
        f"WHERE d.name = ? AND v.as_of_date <= ? AND v.id = (SELECT v2.id FROM {valuation_metrics.TABLE} v2 WHERE v2.security_id = v.security_id "
        "AND v2.source_id = v.source_id AND v2.as_of_date <= ? ORDER BY v2.as_of_date DESC, v2.id DESC LIMIT 1)",
        (valuation_metrics.SOURCE_NAME, as_of, as_of),
    ).fetchall()
    values: dict[str, dict[str, list[float]]] = {}
    for sid, pe, ev_ebitda in rows:
        sector = sector_of.get(int(sid))
        if not sector:
            continue
        bucket = values.setdefault(sector, {"pe": [], "ev_ebitda": []})
        for name, value in (("pe", pe), ("ev_ebitda", ev_ebitda)):
            if value is not None and float(value) > 0.0:
                bucket[name].append(float(value))
    return {sector: {f"median_{n}": (statistics.median(v) if v else None) for n, v in b.items()} | {f"count_{n}": len(v) for n, v in b.items()}
            for sector, b in values.items()}


def load_inputs(conn: sqlite3.Connection, security_id: int, as_of: str, *, model: str = STANDARD, sector: Optional[str] = None,
                medians: Optional[Mapping[str, Any]] = None, key: Optional[str] = None, items: Sequence[Mapping[str, Any]] = (),
                config: FundamentalScoreConfig = FundamentalScoreConfig()) -> FundamentalInputs:
    """The inputs of one security from its latest valuation row and its visible fundamentals (point-in-time for the row's price date)."""
    inputs = FundamentalInputs(model=model, sector=sector)
    row = valuation_metrics.latest(conn, security_id, as_of)
    if row is None:
        inputs.notes.append("NO_VALUATION_ROW: no calculated valuation multiples")
        return inputs
    for name in ("pe_ttm", "ev_ebitda", "enterprise_value", "pb", "fcf_yield_pct", "free_cash_flow_ttm", "net_income_ttm", "ebitda_ttm",
                 "total_debt", "cash", "total_equity", "ttm_period_end", "balance_sheet_period_end"):
        setattr(inputs, name, row[name])
    inputs.as_of_date = row["as_of_date"]
    medians = medians or {}
    if model == STANDARD:
        for name in ("pe", "ev_ebitda"):
            if (medians.get(f"count_{name}") or 0) >= config.sector_min_peers:
                setattr(inputs, f"sector_median_{name}", medians.get(f"median_{name}"))
        if inputs.sector_median_pe is None or inputs.sector_median_ev_ebitda is None:
            inputs.notes.append(f"VALUATION_ABSOLUTE: fewer than {config.sector_min_peers} sector peers with a value" if sector else
                                "VALUATION_ABSOLUTE: no sector assigned")
    previous = conn.row_factory
    conn.row_factory = sqlite3.Row
    try:
        rows = valuation_metrics._visible_rows(conn, int(security_id), str(inputs.as_of_date)[:10])
        newest = conn.execute("SELECT MAX(period_end) FROM fundamentals WHERE security_id = ?" + valuation_metrics._VISIBLE_SQL, (int(security_id), as_of, as_of, as_of)).fetchone()[0]
        if newest and inputs.ttm_period_end and str(newest) > str(inputs.ttm_period_end) and (not rows or str(newest) > str(rows[0]["period_end"])):
            inputs.notes.append(f"VALUATION_ROW_OUTDATED: fundamentals up to {newest} are stored, the valuation row of {inputs.as_of_date} predates them "
                                "(Refresh-TradingValuationMetrics)")
    finally:
        conn.row_factory = previous
    current = valuation_metrics.trailing(list(rows))
    age = _days_between(inputs.as_of_date, current.period_end)
    if age is not None and age > valuation_metrics.TTM_MAX_AGE_DAYS:  # the same limit as the multiples: an old TTM is no trailing figure
        prior, reason = None, f"GROWTH_UNAVAILABLE: TTM {current.period_end} older than {valuation_metrics.TTM_MAX_AGE_DAYS} days"
    else:
        prior, reason = prior_ttm(rows, current, config)
    if prior is None:
        inputs.notes.append(reason)
    else:
        inputs.growth_revenue, inputs.growth_revenue_prior = current.flows.get("revenue"), prior.flows.get("revenue")
        inputs.growth_net_income, inputs.growth_net_income_prior = current.flows.get("net_income"), prior.flows.get("net_income")
        inputs.prior_ttm_period_end = prior.period_end
    # a special item matters when it lies in the current or the prior-year TTM (about two years up to the current TTM end)
    end = str(inputs.ttm_period_end or "")[:10]
    start = (date.fromisoformat(end) - timedelta(days=730)).isoformat() if end else None
    for item in items:
        if key and start and str(item.get("symbol") or "").upper() == key.upper() and start < str(item.get("period_end") or "") <= end:
            inputs.special_items = [*inputs.special_items, item]
    return inputs


def score_securities(conn: sqlite3.Connection, security_ids: Iterable[int], as_of: Optional[str] = None, *, layers: Any = None,
                     config: FundamentalScoreConfig = FundamentalScoreConfig()) -> dict[int, dict[str, Any]]:
    """``security_id -> fundamental_score result`` for the given securities (read-only).  ``layers`` are the two sector-map layers
    (``sector_assignment.read_layers``); without them the valuation is rated on absolute bands only.  ETFs and other non-stocks are
    ``NOT_APPLICABLE``; a security that fails to load is ``DATA_INSUFFICIENT`` with the reason, never an exception."""
    import sector_assignment
    import security_aliases

    as_of = as_of or date.today().isoformat()
    index = security_aliases.AliasIndex.from_connection(conn)
    keys_financial, items = financial_keys(), special_items()
    effective = sector_assignment.effective(layers) if layers is not None else {}
    meta = {int(r[0]): (r[1], r[2]) for r in conn.execute("SELECT id, asset_type, industry FROM security").fetchall()}
    key_of = {sid: sector_assignment.listing_key(conn, sid, index) for sid in meta}
    sector_of = {sid: effective.get(str(key).upper()) or effective.get(str(key)) for sid, key in key_of.items() if key and str(meta[sid][0] or "").lower() == "stock"}
    medians = sector_medians(conn, as_of, sector_of)
    out: dict[int, dict[str, Any]] = {}
    for sid in dict.fromkeys(int(i) for i in security_ids):
        asset_type, industry = meta.get(sid, (None, None))
        if str(asset_type or "").lower() != "stock":
            out[sid] = not_applicable(f"NOT_APPLICABLE: asset_type={asset_type}")
            continue
        key, sector = key_of.get(sid), sector_of.get(sid)
        model = FINANCIAL if is_financial(key, industry, keys_financial) else STANDARD
        try:
            inputs = load_inputs(conn, sid, as_of, model=model, sector=sector, medians=medians.get(sector or ""), key=key, items=items, config=config)
            out[sid] = fundamental_score(inputs, config)
        except Exception as exc:  # one broken security must not break a table
            out[sid] = {**not_applicable(f"DATA_INSUFFICIENT: {type(exc).__name__}: {exc}"), "status": DATA_INSUFFICIENT}
    return out
