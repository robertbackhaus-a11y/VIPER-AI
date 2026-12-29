# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""VIPER's own reasoning workflow for one security, built as a LangGraph ``StateGraph``:

    observe -> assess_data --(insufficient)--> finalize
                          `--> quantitative  (deterministic) --.
                          `--> qualitative   (LLM + evidence) --+-> hypothesis (LLM) -> evidence_check --(gaps, once)--> hypothesis
                                                                                                    `--> risk_context -> decide (LLM) -> review -> finalize

* Deterministic: every figure (prices, technical and fundamental metrics, the engine decision, portfolio weight, sector guard) comes from the
  existing engine (``analysis_engine``, ``trading_orchestrator``, ``portfolio_history``, ``sector_overview``) on a read-only connection.
* LLM: only interpretation - the news/event reading, thesis and counter-thesis with assumptions and uncertainty, and a reasoned proposal.  Every
  claim must cite evidence ids of the catalogue built in ``observe`` (``metric:*``, ``engine:*``, ``news:<id>``, ``event:<id>``); the evidence
  check refuses unknown ids and sends the hypothesis back once.
* The proposal is never an order: ``review`` checks it against the holding (no SELL of a security that is not held), marks where it differs from
  the engine and gives it a validity date.  Nothing here writes outside the two analysis tables.
* LangGraph does the orchestration: parallel branches, conditional edges, and checkpointing with ``SqliteSaver`` in the trading database
  (one thread per case; no database of its own), so a
  case interrupted by a crash or a failed LLM call continues with :func:`resume` from its last finished step.  The step protocol is written to
  ``analysis_step`` as each node starts and finishes; the result to ``analysis_case``.
* Portfolio context: a case is analysed in one context (``analysis_case.portfolio_id``: one depot, or NULL = the total of all active depots).
  Every deterministic input is read through ``portfolio_scope.scope`` in that context, so position, weight and risk are those of the depot (or
  of the whole holding); prices, news and fundamentals are global.
* Re-evaluation: the case stores a fingerprint of its inputs; :func:`staleness` says what changed since (new prices, news, events, position,
  engine action, expired validity), and :func:`run_analysis` with ``supersedes_id`` starts the follow-up case.  There is no permanent loop.
"""

from __future__ import annotations

import contextvars
import json
import operator
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Any, Callable, Iterator, Optional, TypedDict

import analysis_store
import portfolio_scope

LLM = Callable[[str, str], str]  # (system prompt, user prompt) -> JSON text

NEWS_DAYS, NEWS_LIMIT = 45, 15
EVENT_DAYS, EVENT_LIMIT = 180, 10
MAX_HYPOTHESIS_ATTEMPTS = 2
MAX_VALIDITY_DAYS = 90
HELD_ACTIONS = ("HOLD", "ADD", "TRIM", "SELL")
NOT_HELD_ACTIONS = ("WATCH", "BUY", "NO_ACTION")
CONFIDENCE = ("low", "medium", "high")

SYSTEM = (
    "Du bist der Analyse-Baustein von VIPER-AI, einer lokalen Portfolio-Analyse. Du interpretierst nur: alle Zahlen kommen aus der Engine und "
    "werden nicht neu berechnet. Belege nennst du mit ihren IDs (z. B. metric:rsi14, engine:action, news:123) in den evidence-Feldern; das System "
    "prüft sie, im Text werden sie nicht wiederholt. Erfinde keine Daten und keine Belege. Ein Handlungsvorschlag ist keine Order. "
    "Antworte knapp und ausschließlich mit einem JSON-Objekt."  # the language of the answer is added by the caller (the web: viper_ai.shared.i18n.answer_language)
)


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _distinct_news(evidence: dict) -> dict:
    """The news and event entries of the catalogue for the model, a repeated headline only once (the catalogue itself keeps every entry)."""
    seen, out = set(), {}
    for key, text in evidence.items():
        if not key.startswith(("news:", "event:")):
            continue
        title = re.sub(r"\W+", " ", text.split(": ", 1)[-1].lower()).strip()
        if key.startswith("news:") and title in seen:
            continue
        seen.add(title)
        out[key] = text
    return out


class State(TypedDict, total=False):
    case_id: int
    security_id: int
    portfolio_id: Optional[int]
    question: str
    as_of: Optional[str]
    db_path: str
    observation: dict
    evidence: dict
    data_quality: dict
    quantitative: dict
    qualitative: dict
    hypothesis: dict
    evidence_check: dict
    attempts: int
    risk: dict
    proposal: dict
    review: dict
    log: Annotated[list, operator.add]


# -- helpers ----------------------------------------------------------------------------------------------------------------------
def _num(value: Any) -> Optional[float]:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _round(value: Any, digits: int = 2) -> Any:
    n = _num(value)
    return round(n, digits) if n is not None else value


def readonly(db_path: str, portfolio_id: Optional[int] = None) -> sqlite3.Connection:
    """A read-only connection in the portfolio context ``portfolio_id`` (``None`` = the total)."""
    conn = sqlite3.connect(f"file:///{Path(db_path).resolve().as_posix()}?mode=ro", uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    try:
        portfolio_scope.scope(conn, portfolio_id)
    except BaseException:
        conn.close()
        raise
    return conn


@contextmanager
def writable(db_path: str) -> Iterator[sqlite3.Connection]:
    """A short write connection for the analysis tables (closed at the end; ``analysis_store`` commits each write)."""
    conn = sqlite3.connect(str(db_path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
    finally:
        conn.close()


def parse_json(text: str) -> dict:
    """The JSON object of an LLM answer (also inside a code fence or surrounded by text)."""
    text = (text or "").strip()
    try:
        value = json.loads(text)
    except ValueError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise ValueError("Die Modellantwort enthält kein JSON-Objekt") from None
        value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("Die Modellantwort ist kein JSON-Objekt")
    return value


def _cited(items: Any) -> list[dict]:
    out = []
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict):
            out.append({"evidence": [str(e) for e in (item.get("evidence") if isinstance(item.get("evidence"), list) else [item.get("evidence")]) if e],
                        "note": str(item.get("note") or item.get("text") or "")})
    return out


# -- deterministic inputs -------------------------------------------------------------------------------------------------------------
def _composition(conn: sqlite3.Connection, as_of: Optional[str]) -> dict:
    """The depot composition of ``portfolio_construction`` (portfolio-wide, the same for every security), or the reason it is unavailable."""
    import portfolio_construction

    try:
        return {"composition": portfolio_construction.build_composition(conn, as_of=as_of)}
    except Exception as exc:  # noqa: BLE001 - context, not required
        return {"unavailable": f"{type(exc).__name__}: {exc}"[:200]}


def _depot_strategy(conn: sqlite3.Connection) -> dict:
    """The strategy of the depot of the connection's portfolio context (``depot_strategy.brief``), or the reason it is unavailable."""
    import depot_strategy

    try:
        return depot_strategy.brief(conn)
    except Exception as exc:  # noqa: BLE001 - context, not required
        return {"unavailable": f"{type(exc).__name__}: {exc}"[:200]}


def _benchmark(conn, as_of):
    import benchmarking

    try:
        return benchmarking.compare(conn, "MAX", as_of=as_of)
    except (ValueError, sqlite3.Error):
        return {"available": False}


def _risk_profile(conn: sqlite3.Connection, as_of: Optional[str]) -> dict:
    """The risk profile of the depot of the connection's portfolio context (``portfolio_risk_profile``), or the reason it is unavailable."""
    import portfolio_risk_profile

    try:
        return portfolio_risk_profile.build_risk_profile(conn, portfolio_scope.current(conn), as_of=as_of)
    except Exception as exc:  # noqa: BLE001 - context, not required
        return {"unavailable": f"{type(exc).__name__}: {exc}"[:200]}


def _portfolio_risk(profile: dict, security_id: int) -> dict:
    """The compact risk context of one analysis: the depot's volatility and drawdown, the security's weight against its risk contribution,
    the largest risk contributors and the non-EUR share -- figures of the risk profile, nothing recomputed."""
    if profile.get("unavailable"):
        return profile
    contributions = profile.get("risk_contributions") or {}
    rows = contributions.get("positions") or []
    pick = ("symbol", "weight_pct", "volatility_pct", "risk_contribution_pct", "weight_vs_risk")
    own = next((r for r in rows if r.get("security_id") == int(security_id)), None)
    return {"depot_volatility_pct": _round((profile.get("volatility") or {}).get("annualized_pct")),
            "depot_max_drawdown_pct": _round((profile.get("drawdown") or {}).get("depth_pct")),
            "position": None if own is None else {k: _round(own.get(k)) for k in pick},
            "largest_risk_contributors": [{k: _round(r.get(k)) for k in pick} for r in rows[:3] if r.get("risk_contribution_pct") is not None],
            "non_eur_weight_pct": _round((profile.get("currency") or {}).get("non_eur_weight_pct")),
            "basis": "Risikoprofil (Tagesrenditen an Handelstagen, flussbereinigter Drawdown, Risikobeitrag = Anteil an der Portfoliovarianz)"}


def _construction_context(conn: sqlite3.Connection, security_id: int, as_of: Optional[str], composition: Optional[dict] = None) -> dict:
    """The composition of the depot as far as it concerns ``security_id`` (``portfolio_construction``): company share including ETFs, correlation cluster,
    ETF overlaps and the findings that name it.  Context, not required: a failure is reported, never raised.  ``composition`` is the already
    built result of :func:`_composition` (portfolio-wide); only the part that concerns ``security_id`` is derived here."""
    built = composition if composition is not None else _composition(conn, as_of)
    if "composition" not in built:
        return {"unavailable": built.get("unavailable")}
    comp = built["composition"]
    symbol = (conn.execute("SELECT symbol FROM security WHERE id = ?", (security_id,)).fetchone() or [None])[0]
    holding = next((h for h in comp["holdings"] if h["security_id"] == security_id), None)
    company = next((c for c in comp["concentration"]["largest_companies"] if c["ticker"] == symbol), None)
    cluster = next((c for c in comp["correlation"]["clusters"] if security_id in c["security_ids"]), None)
    names = {symbol, (holding or {}).get("name")} - {None}
    return {
        "weight_pct": _round((holding or {}).get("weight_pct")),
        "company_effective_weight_pct": _round((company or {}).get("effective_weight_pct")),
        "single_name_limit_pct": comp["concentration"]["single_name_limit_pct"],
        "cluster": None if cluster is None else {"members": cluster["members"], "weight_pct": _round(cluster["weight_pct"])},
        "cluster_limit_pct": comp["correlation"]["limit_pct"],
        "etf_overlap": [p for p in comp["etf_overlap"]["pairs"] if symbol in (p["a"], p["b"])],
        "findings": [f for f in comp["findings"] if any(n and n in str(f.get("subject")) for n in names)],
        "portfolio_findings": [f["code"] for f in comp["findings"]],
        "cash_share_pct": _round(comp["totals"]["cash_share_pct"]),
    }


RUN_MEMO: contextvars.ContextVar[Optional[dict]] = contextvars.ContextVar("viper_run_memo", default=None)


@contextmanager
def run_memo() -> Iterator[dict]:
    """One run-scoped memo of the portfolio-wide engine results (orchestrator run, holdings, sector view, composition,
    snapshots).  A caller that evaluates many securities in one process (the monitoring and review cockpits) reuses them
    instead of recomputing the same portfolio context per security; without the context manager every call behaves as before.

    Keys: a portfolio-wide result is keyed by ``as_of`` and the portfolio context of the connection, a security-specific one
    additionally by the security id -- a result of one security is never handed to another."""
    memo: dict = {}
    token = RUN_MEMO.set(memo)
    try:
        yield memo
    finally:
        RUN_MEMO.reset(token)


def _context(conn: sqlite3.Connection) -> Optional[int]:
    """The portfolio context of the connection, part of every portfolio-wide memo key (one run may read several depots)."""
    try:
        return portfolio_scope.current(conn)
    except sqlite3.Error:
        return None


def _orchestrator(conn: sqlite3.Connection, as_of: Optional[str], memo: Optional[dict]) -> dict:
    import trading_orchestrator

    return _memo(memo, ("orchestrator", as_of, _context(conn)),
                 lambda: trading_orchestrator.run_trading_orchestrator(conn, as_of=as_of).primitive())


def _engine_record(orchestrator: dict, security_id: int) -> Optional[dict]:
    """The orchestrator's result row of one security (held position or entry candidate), or ``None``."""
    return next((r for r in (orchestrator.get("existing_position_results") or []) + (orchestrator.get("entry_candidate_results") or [])
                 if r.get("security_id") == int(security_id)), None)


def engine_action(conn: sqlite3.Connection, security_id: int, as_of: Optional[str] = None) -> Optional[str]:
    """Today's engine action of one security -- the value :func:`gather` reports as ``engine.action`` -- without the rest of the observation.

    Uses the same (run-memoised) orchestrator run as :func:`gather`; ``None`` when the engine cannot assess the security."""
    try:
        record = _engine_record(_orchestrator(conn, as_of, RUN_MEMO.get()), int(security_id))
    except Exception:  # noqa: BLE001 - a security the engine cannot assess has no engine action
        return None
    return ((record or {}).get("decision") or {}).get("action")


def current_fingerprint(conn: sqlite3.Connection, security_id: int) -> dict:
    """Today's :func:`fingerprint` of one security.  Only ``engine_action`` comes from the engine, so the full observation is not gathered."""
    return fingerprint(conn, security_id, {"engine": {"action": engine_action(conn, security_id)}})


def _memo(memo: Optional[dict], key: tuple, factory: Callable[[], Any]) -> Any:
    """``factory()`` once per run for ``key`` (``None`` memo = always compute, i.e. the previous behaviour)."""
    if memo is None:
        return factory()
    if key not in memo:
        memo[key] = factory()
    return memo[key]


def gather(conn: sqlite3.Connection, security_id: int, as_of: Optional[str] = None) -> tuple[dict, dict]:
    """``(observation, evidence catalogue)`` of one security from the existing engine; read-only."""
    import analysis_engine
    import portfolio_history
    import sector_overview
    import investment_decision_support
    from analysis_contracts import to_primitive

    memo = RUN_MEMO.get()
    sec = conn.execute("SELECT id, symbol, name, isin, asset_type, currency FROM security WHERE id = ?", (int(security_id),)).fetchone()
    if sec is None:
        raise ValueError(f"security_id {security_id} not found")
    snapshot = to_primitive(_memo(memo, ("snapshot", int(security_id), as_of),
                                 lambda: analysis_engine.build_analysis_snapshot(int(security_id), as_of, connection=conn)))
    context = _context(conn)
    orchestrator = _orchestrator(conn, as_of, memo)
    record = _engine_record(orchestrator, int(security_id))
    plan = orchestrator.get("portfolio_action_plan") or {}
    plan_action = next((a for a in plan.get("existing_position_actions") or [] if a.get("security_id") == int(security_id)), None)
    holdings = _memo(memo, ("holdings", as_of, context), lambda: portfolio_history.holdings(conn, as_of))
    position = next((p for p in holdings["positions"] if p["security_id"] == int(security_id)), None)
    sector = None
    try:
        overview = _memo(memo, ("sectors", as_of, context), lambda: sector_overview.build_sector_overview(conn, as_of=as_of))
        for group in overview.get("sectors", []):
            for p in group.get("positions", []):
                if p.get("security_id") == int(security_id) and p.get("origin", "direct") == "direct":
                    sector = {"sector": group.get("label"), "assigned": group.get("assigned"), "weight_pct": group.get("weight_pct"),
                              "guard_status": group.get("guard_status"), "limit_pct": group.get("limit_pct")}
    except Exception as exc:  # noqa: BLE001 - the sector view is context, not required
        sector = {"unavailable": f"{type(exc).__name__}: {exc}"[:200]}
    composition = _memo(memo, ("composition", as_of, context), lambda: _composition(conn, as_of))
    construction = _construction_context(conn, int(security_id), as_of, composition)
    evaluation = str(snapshot.get("as_of") or as_of or date.today().isoformat())[:10]
    # a range on the column itself (ISO dates/timestamps compare as text), so the (security_id, date) index is used for the date too
    day_after = (date.fromisoformat(evaluation) + timedelta(days=1)).isoformat()
    news = [dict(r) for r in conn.execute(
        "SELECT id, published_at, title, summary, publisher, is_material, sentiment FROM news WHERE security_id = ? AND published_at >= ? AND published_at < ? "
        "ORDER BY is_material DESC, published_at DESC LIMIT ?", (int(security_id), (date.fromisoformat(evaluation) - timedelta(days=NEWS_DAYS)).isoformat(), day_after, NEWS_LIMIT))]
    events = [dict(r) for r in conn.execute(
        "SELECT id, event_date, event_type, title FROM events WHERE security_id = ? AND event_date >= ? AND event_date < ? ORDER BY event_date DESC LIMIT ?",
        (int(security_id), (date.fromisoformat(evaluation) - timedelta(days=EVENT_DAYS)).isoformat(), day_after, EVENT_LIMIT))]
    tech, fund, pos = snapshot.get("technical") or {}, snapshot.get("fundamental") or {}, snapshot.get("position") or {}
    val = snapshot.get("valuation") or {}
    decision = (record or {}).get("decision") or {}
    decision_support = _memo(memo, ("decision_support", int(security_id), as_of),
                             lambda: investment_decision_support.build_investment_decision_support(
                                 conn, [int(security_id)], as_of=as_of)["items"][0])
    observation = {
        "security": dict(sec), "as_of": evaluation, "market_data_as_of": (tech.get("quality") or {}).get("as_of"),
        "quality": {k: (snapshot.get(k) or {}).get("quality") for k in ("technical", "fundamental", "valuation", "event_risk", "risk", "position")},
        "technical": {k: _round(tech.get(k)) for k in ("current_price", "perf_1m_pct", "perf_3m_pct", "perf_6m_pct", "dist_sma50_pct", "dist_sma200_pct", "rsi14",
                                                        "drawdown_52w_pct", "volatility_60d_annualized_pct", "momentum_score", "data_points")},
        "fundamental": {k: _round(fund.get(k)) for k in ("period_end", "period_type", "currency", "source", "source_reference", "publication_date",
                                                          "revenue_yoy_growth_pct", "net_income_yoy_growth_pct", "operating_margin_pct", "fcf_margin_pct",
                                                          "gross_margin_pct", "net_margin_pct", "net_debt", "cash_conversion_pct", "roe_pct",
                                                          "shares_outstanding", "shares_change_pct", "trend_findings")},
        # Multiples calculated from VIPER's own prices and fundamentals (source VIPER_CALCULATED), not analyst estimates; empty when an input is missing.
        "valuation": {k: _round(val.get(k)) for k in ("source", "metrics_as_of", "currency", "ttm_period_end", "market_cap", "enterprise_value", "pe_ttm", "ps_ttm",
                                                       "pb", "ev_revenue", "ev_ebitda", "p_fcf", "fcf_yield_pct", "historical_multiples")},
        "engine": {"action": decision.get("action"), "confidence": decision.get("confidence"), "action_quantity": decision.get("action_quantity"),
                   "reasons": decision.get("reasons") or [], "risks": decision.get("risks") or [], "blocking_data_gaps": decision.get("blocking_data_gaps") or [],
                   "stop": _round(decision.get("stop")), "tp1": _round(decision.get("tp1")), "tp2": _round(decision.get("tp2")),
                   "strategy": (record or {}).get("strategy") or pos.get("strategy"), "priority": (record or {}).get("priority"),
                   "plan_block_reason": (plan_action or {}).get("plan_block_reason"), "simulation_only": plan.get("simulation_only")},
        "decision_support": decision_support,
        "position": None if position is None else {k: _round(position.get(k)) for k in ("quantity", "market_value_eur", "cost_basis_eur", "unrealized_pct", "weight_pct",
                                                                                         "day_change_pct", "strategy")},
        "held": position is not None,
        "portfolio_context": portfolio_scope.label(conn, portfolio_scope.current(conn)),
        "portfolio": {k: _round(holdings["totals"].get(k)) for k in ("market_value_eur", "cash_eur", "swing_weight_pct", "long_term_weight_pct")},
        "sector": sector,
        "construction": construction,
        # the investment strategy of the depot (goal, horizon, principles, bands and limits; the total: the depots with their goals)
        "benchmark": _memo(memo, ("benchmark", as_of, context), lambda: _benchmark(conn, as_of)),
        "depot_strategy": _memo(memo, ("depot_strategy", context), lambda: _depot_strategy(conn)),
        # the risk profile of the depot (v1.9.0): volatility, drawdown, this security's weight against its risk contribution
        "portfolio_risk": _portfolio_risk(_memo(memo, ("risk_profile", as_of, context), lambda: _risk_profile(conn, as_of)), int(security_id)),
        "news": [{"id": n["id"], "date": str(n["published_at"])[:10], "title": n["title"], "publisher": n["publisher"], "material": bool(n["is_material"])} for n in news],
        "events": [{"id": e["id"], "date": str(e["event_date"])[:10], "type": e["event_type"], "title": e["title"]} for e in events],
    }
    evidence: dict[str, str] = {}
    for key, value in observation["technical"].items():
        if value is not None:
            evidence[f"metric:{key}"] = f"{key} = {value}"
    for key, value in observation["fundamental"].items():
        if value is not None:
            evidence[f"fundamental:{key}"] = f"{key} = {value}"
    for key, value in observation["valuation"].items():
        if value is not None and key not in ("source", "metrics_as_of", "currency", "ttm_period_end"):
            evidence[f"valuation:{key}"] = f"{key} = {value} ({observation['valuation']['source']}, Kurs {observation['valuation']['metrics_as_of']}, TTM bis {observation['valuation']['ttm_period_end']})"
    engine = observation["engine"]
    if engine["action"]:
        evidence["engine:action"] = f"Engine-Aktion {engine['action']} (Gründe: {', '.join(engine['reasons']) or '—'})"
    for lens in ("company_quality", "valuation", "portfolio_fit"):
        value = decision_support.get(lens) or {}
        quality = value.get("quality") or value.get("allocation_quality") or value.get("position_quality") or {}
        evidence[f"{lens}:status"] = f"{lens} Datenstatus: {quality.get('status') or 'not_assessed'}"
    if observation["position"]:
        evidence["portfolio:position"] = f"Position: {observation['position']}"
    if sector and sector.get("sector"):
        evidence["portfolio:sector"] = f"Sektor {sector['sector']}: {sector.get('weight_pct')} % (Guard {sector.get('guard_status')})"
    if construction.get("cluster"):
        evidence["portfolio:cluster"] = (f"Korrelationscluster {', '.join(construction['cluster']['members'])}: {construction['cluster']['weight_pct']} % "
                                         f"(Grenze {construction.get('cluster_limit_pct')} %)")
    if construction.get("company_effective_weight_pct") is not None:
        evidence["portfolio:company"] = f"Effektiver Firmenanteil inkl. ETFs: {construction['company_effective_weight_pct']} % (Grenze {construction.get('single_name_limit_pct')} %)"
    comparison = observation.get("benchmark") or {}
    if comparison.get("available"):
        evidence["portfolio:benchmark"] = (
            f"EUR {comparison['start']} – {comparison['end']}: {comparison['portfolio_pct']} % / "
            f"Benchmark {comparison['benchmark_pct']} %, Δ {comparison['spread_pp']} pp")
    strategy = observation.get("depot_strategy") or {}
    if strategy.get("configured"):
        goal = "; ".join(str(strategy[k]) for k in ("investment_goal", "orientation") if strategy.get(k))
        evidence["portfolio:strategy"] = (f"Depotstrategie {strategy.get('portfolio')}: {goal or 'ohne Text'}"
                                          + (f", Horizont {strategy['horizon_years']} Jahre" if strategy.get("horizon_years") else ""))[:400]
    for n in observation["news"]:
        evidence[f"news:{n['id']}"] = f"{n['date']} {n['publisher'] or ''}: {n['title']}"
    for e in observation["events"]:
        evidence[f"event:{e['id']}"] = f"{e['date']} {e['type']}: {e['title'] or ''}"
    return observation, evidence


def fingerprint(conn: sqlite3.Connection, security_id: int, observation: dict) -> dict:
    """What the case was based on, to tell later whether new data call for a re-evaluation."""
    sid = int(security_id)
    return {
        "market_data": conn.execute("SELECT MAX(trade_date) FROM market_data WHERE security_id = ?", (sid,)).fetchone()[0],
        "news": conn.execute("SELECT MAX(id) FROM news WHERE security_id = ?", (sid,)).fetchone()[0],
        "events": conn.execute("SELECT MAX(id) FROM events WHERE security_id = ?", (sid,)).fetchone()[0],
        "shares": (conn.execute("SELECT shares FROM positions WHERE security_id = ?", (sid,)).fetchone() or [0.0])[0],
        "engine_action": (observation.get("engine") or {}).get("action"),
        "fundamentals": conn.execute("SELECT MAX(id) FROM fundamentals WHERE security_id = ?", (sid,)).fetchone()[0],
        "valuation": conn.execute("SELECT MAX(id) FROM valuation_metrics WHERE security_id = ?", (sid,)).fetchone()[0],
    }


def staleness(conn: sqlite3.Connection, case: dict, today: Optional[date] = None) -> list[str]:
    """Why a finished case should be evaluated again (empty: still current)."""
    reasons: list[str] = []
    old = case.get("fingerprint") or {}
    if case.get("valid_until") and (today or date.today()).isoformat() > str(case["valid_until"]):
        reasons.append(f"Gültigkeit abgelaufen ({case['valid_until']})")
    current = fingerprint(conn, int(case["security_id"]), {})  # the same stored values; the engine action is not part of the staleness
    if old:
        if current["market_data"] != old.get("market_data"):
            reasons.append(f"neue Kurse (bis {current['market_data']})")
        if (current["news"] or 0) > (old.get("news") or 0):
            reasons.append("neue Meldungen")
        if (current["events"] or 0) > (old.get("events") or 0):
            reasons.append("neue Unternehmensereignisse")
        if abs(float(current["shares"] or 0) - float(old.get("shares") or 0)) > 1e-9:
            reasons.append("Position geändert")
        if current["fundamentals"] != old.get("fundamentals"):
            reasons.append("neue Fundamentaldaten")
        if current["valuation"] != old.get("valuation"):
            reasons.append("aktualisierte Bewertung")
    return reasons


# -- the graph --------------------------------------------------------------------------------------------------------------------------
def build_graph(llm: LLM, checkpointer=None):
    from langgraph.graph import END, START, StateGraph

    def step(node: str, kind: str, fn: Callable[[State], dict]) -> Callable[[State], dict]:
        """Run one node and write its protocol row for the Intelligence page: at the start (running), then with its output or error."""
        def run(state: State) -> dict:
            started = analysis_store.now()
            with writable(state["db_path"]) as conn:
                step_id = analysis_store.start_step(conn, state["case_id"], node, kind, started)
            try:
                update = fn(state)
            except Exception as exc:
                with writable(state["db_path"]) as conn:
                    analysis_store.finish_step(conn, step_id, state["case_id"], node, kind, started, None, f"{type(exc).__name__}: {exc}"[:1000])
                raise
            shown = {k: v for k, v in update.items() if k not in ("log", "observation", "evidence")}
            if node == "observe":
                shown = {"evidence": len(update.get("evidence") or {}), "news": len(update["observation"]["news"]), "events": len(update["observation"]["events"]),
                         "held": update["observation"]["held"], "engine_action": update["observation"]["engine"]["action"]}
            with writable(state["db_path"]) as conn:
                analysis_store.finish_step(conn, step_id, state["case_id"], node, kind, started, shown)
            return {**update, "log": [node]}
        return run

    def observe(state: State) -> dict:
        conn = readonly(state["db_path"], state.get("portfolio_id"))
        try:
            observation, evidence = gather(conn, state["security_id"], state.get("as_of"))
        finally:
            conn.close()
        return {"observation": observation, "evidence": evidence}

    def assess_data(state: State) -> dict:
        o = state["observation"]
        gaps = [f"{k}: {', '.join((q or {}).get('details') or []) or (q or {}).get('status')}" for k, q in o["quality"].items()
                if q and q.get("status") not in ("available", "not_applicable")]
        price = o["technical"].get("current_price") is not None
        status = "INSUFFICIENT" if not price else ("LIMITED" if gaps or not o["news"] else "SUFFICIENT")
        return {"data_quality": {"status": status, "gaps": gaps, "market_data_as_of": o["market_data_as_of"], "news": len(o["news"]), "events": len(o["events"])}}

    def quantitative(state: State) -> dict:
        o = state["observation"]
        return {"quantitative": {"technical": o["technical"], "fundamental": o["fundamental"], "valuation": o.get("valuation") or {}, "engine": o["engine"],
                                 "position": o["position"], "decision_support": o.get("decision_support")}}

    def qualitative(state: State) -> dict:
        o = state["observation"]
        if not o["news"] and not o["events"]:
            return {"qualitative": {"summary": "Keine Meldungen oder Ereignisse im Betrachtungszeitraum.", "signals": [], "llm": False}}
        items = _distinct_news(state["evidence"])
        answer = parse_json(llm(SYSTEM, "Lies die Meldungen und Ereignisse zu " + f"{o['security']['symbol']} ({o['security']['name']}). Belege:\n"
                                + _dumps(items) + "\nFasse gleiche Themen zu einem Signal zusammen (höchstens 6); Meldungen ohne Bezug zur These weglassen.\n"
                                'Antwort: {"summary": "2-3 Sätze", "signals": [{"evidence": ["news:ID"], "direction": "positiv|negativ|neutral", '
                                '"note": "1 Satz"}]}'))
        return {"qualitative": {"summary": str(answer.get("summary") or ""), "signals": _cited(answer.get("signals")), "llm": True}}

    def hypothesis(state: State) -> dict:
        o = state["observation"]
        feedback = (state.get("evidence_check") or {}).get("problems") or []
        # The values of metric:*, fundamental:*, valuation:*, engine:* and portfolio:position are in the figures, the news content in the qualitative result:
        # the model gets their ids, not the same data a second time.  The evidence check still uses the whole catalogue.
        qual = {"summary": state["qualitative"].get("summary"), "signals": state["qualitative"].get("signals")}
        signalled = {e for item in qual["signals"] or [] for e in item["evidence"]}
        ids = [k for k in state["evidence"] if k != "portfolio:sector" and (not k.startswith(("news:", "event:")) or k in signalled)]
        sector = {k: v for k, v in state["evidence"].items() if k == "portfolio:sector"}
        prompt = (f"Frage: {state['question']}\nWertpapier: {o['security']['symbol']} ({o['security']['name']}), gehalten: {'ja' if o['held'] else 'nein'}"
                  f" (Depot-Kontext: {o.get('portfolio_context') or 'Gesamt'})\n"
                  "Aufgabe: These und Gegenthese mit Belegen; Unternehmensqualität, Bewertung und Portfolio-Eignung bleiben getrennt. Die Aktion wählt der nächste Schritt.\n"
                  f"Datenlage: {_dumps(state['data_quality'])}\nKennzahlen (deterministisch): {_dumps(state['quantitative'])}\n"
                  f"Meldungslage: {_dumps(qual)}\n" + (f"Sektor: {_dumps(sector)}\n" if sector else "")
                  + f"Beleg-IDs: {', '.join(ids)}\n"
                  + (f"Korrigiere diese Probleme der letzten Antwort: {feedback}\n" if feedback else "")
                  + 'Antwort: {"thesis": "2-3 Sätze", "counter_thesis": "2-3 Sätze", "assumptions": ["höchstens 4"], '
                  '"evidence_for": [{"evidence": ["ID"], "note": "1 Satz"}], "evidence_against": [{"evidence": ["ID"], "note": "1 Satz"}], '
                  '"uncertainty": "niedrig|mittel|hoch", "data_gaps": ["..."]}')
        a = parse_json(llm(SYSTEM, prompt))
        return {"hypothesis": {"thesis": str(a.get("thesis") or ""), "counter_thesis": str(a.get("counter_thesis") or ""),
                               "assumptions": [str(x) for x in a.get("assumptions") or []], "evidence_for": _cited(a.get("evidence_for")),
                               "evidence_against": _cited(a.get("evidence_against")), "uncertainty": str(a.get("uncertainty") or ""),
                               "data_gaps": [str(x) for x in a.get("data_gaps") or []]},
                "attempts": int(state.get("attempts") or 0) + 1}

    def evidence_check(state: State) -> dict:
        h, known = state["hypothesis"], set(state["evidence"])
        cited = [e for part in ("evidence_for", "evidence_against") for item in h[part] for e in item["evidence"]]
        cited += [e for item in state["qualitative"].get("signals", []) for e in item["evidence"]]
        unknown = sorted({e for e in cited if e not in known})
        problems = [f"unbekannte Belege: {', '.join(unknown)}"] if unknown else []
        if not h["thesis"] or not h["counter_thesis"]:
            problems.append("These und Gegenthese müssen beide vorhanden sein")
        if not h["evidence_for"] and not h["evidence_against"]:
            problems.append("keine Belege zitiert")
        return {"evidence_check": {"ok": not problems, "problems": problems, "cited": sorted(set(cited) & known), "attempt": state.get("attempts")}}

    def after_check(state: State) -> str:
        return "hypothesis" if not state["evidence_check"]["ok"] and int(state.get("attempts") or 0) < MAX_HYPOTHESIS_ATTEMPTS else "risk_context"

    def risk_context(state: State) -> dict:
        o = state["observation"]
        return {"risk": {"portfolio_context": o.get("portfolio_context"), "held": o["held"], "position": o["position"], "sector": o["sector"], "portfolio": o["portfolio"],
                         "portfolio_fit": (o.get("decision_support") or {}).get("portfolio_fit"), "construction": o.get("construction"),
                         "depot_strategy": o.get("depot_strategy"), "portfolio_risk": o.get("portfolio_risk"),
                         "engine_action": o["engine"]["action"], "engine_reasons": o["engine"]["reasons"], "plan_block_reason": o["engine"]["plan_block_reason"],
                         "volatility_60d_pct": o["technical"].get("volatility_60d_annualized_pct"), "drawdown_52w_pct": o["technical"].get("drawdown_52w_pct")}}

    def decide(state: State) -> dict:
        allowed = HELD_ACTIONS if state["observation"]["held"] else NOT_HELD_ACTIONS
        check = {k: state["evidence_check"].get(k) for k in ("ok", "problems")}  # the cited ids are in the thesis already
        prompt = (f"These: {_dumps(state['hypothesis'])}\nPrüfung der Belege: {_dumps(check)}\n"
                  f"Risiko und Portfoliokontext (deterministisch): {_dumps(state['risk'])}\nErlaubte Aktionen: {', '.join(allowed)}.\n"
                  "Wäge These und Gegenthese ab und schlage eine Aktion vor. Weiche von der Engine-Aktion nur mit Begründung ab.\n"
                  "Die Depotzusammensetzung (construction: Firmenanteil inkl. ETFs, Korrelationscluster, Befunde mit Grenze) ist eine eigene Perspektive; nenne sie getrennt.\n"
                  "Die Depotstrategie (depot_strategy: Anlageziel, Horizont, Ausrichtung, Grundsätze, Korridore und Grenzen) ist der Maßstab des Depots; "
                  "prüfe den Vorschlag dagegen und nenne einen Widerspruch ausdrücklich.\n"
                  'Antwort: {"action": "...", "rationale": "2-4 Sätze: warum diese Aktion, die entscheidenden Faktoren und warum die Gegenargumente '
                  'zu keiner anderen Aktion führen", "confidence": "low|medium|high", "horizon_days": 30, "review_triggers": ["höchstens 4"], '
                  '"evidence": ["die entscheidenden IDs"]}')
        a = parse_json(llm(SYSTEM, prompt))
        return {"proposal": {"action": str(a.get("action") or "").upper(), "rationale": str(a.get("rationale") or ""), "confidence": str(a.get("confidence") or "").lower(),
                             "horizon_days": a.get("horizon_days"), "review_triggers": [str(x) for x in a.get("review_triggers") or []],
                             "evidence": [str(x) for x in a.get("evidence") or []]}}

    def review(state: State) -> dict:
        p, o = state["proposal"], state["observation"]
        allowed = HELD_ACTIONS if o["held"] else NOT_HELD_ACTIONS
        problems = []
        if p["action"] not in allowed:
            problems.append(f"Aktion {p['action'] or '—'} ist für {'eine gehaltene' if o['held'] else 'eine nicht gehaltene'} Position nicht zulässig; ersetzt durch "
                            f"{'HOLD' if o['held'] else 'WATCH'}")
        action = p["action"] if p["action"] in allowed else ("HOLD" if o["held"] else "WATCH")
        unknown = [e for e in p["evidence"] if e not in state["evidence"]]
        if unknown:
            problems.append(f"unbekannte Belege im Vorschlag: {', '.join(unknown)}")
        confidence = p["confidence"] if p["confidence"] in CONFIDENCE else "low"
        if state["data_quality"]["status"] != "SUFFICIENT" and confidence == "high":
            confidence = "medium"
            problems.append("Konfidenz wegen eingeschränkter Datenlage auf mittel begrenzt")
        if not state["evidence_check"]["ok"]:
            confidence = "low"
            problems.append("Belegprüfung nach zwei Versuchen nicht bestanden: " + "; ".join(state["evidence_check"]["problems"]))
        horizon = p["horizon_days"] if isinstance(p["horizon_days"], int) and 1 <= p["horizon_days"] <= MAX_VALIDITY_DAYS else MAX_VALIDITY_DAYS // 3
        engine = o["engine"]["action"]
        return {"review": {"action": action, "confidence": confidence, "engine_action": engine, "agrees_with_engine": engine is None or action == engine,
                           "valid_until": (date.fromisoformat(o["as_of"]) + timedelta(days=horizon)).isoformat(), "problems": problems,
                           "is_order": False, "note": "Vorschlag der Analyse – keine Order, keine Buchung."}}

    def finalize(state: State) -> dict:
        return {}

    graph = StateGraph(State)
    for name, kind, fn in (("observe", "deterministic", observe), ("assess_data", "deterministic", assess_data), ("quantitative", "deterministic", quantitative),
                           ("qualitative", "llm", qualitative), ("hypothesis", "llm", hypothesis), ("evidence_check", "deterministic", evidence_check),
                           ("risk_context", "deterministic", risk_context), ("decide", "llm", decide), ("review", "deterministic", review)):
        graph.add_node(name, step(name, kind, fn))
    graph.add_node("finalize", finalize)
    graph.add_edge(START, "observe")
    graph.add_edge("observe", "assess_data")
    graph.add_conditional_edges("assess_data", lambda s: "finalize" if s["data_quality"]["status"] == "INSUFFICIENT" else ["quantitative", "qualitative"],
                                ["finalize", "quantitative", "qualitative"])
    graph.add_edge(["quantitative", "qualitative"], "hypothesis")
    graph.add_edge("hypothesis", "evidence_check")
    graph.add_conditional_edges("evidence_check", after_check, ["hypothesis", "risk_context"])
    graph.add_edge("risk_context", "decide")
    graph.add_edge("decide", "review")
    graph.add_edge("review", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile(checkpointer=checkpointer)


def _compiled(db_path: str, llm: LLM):
    """The graph with LangGraph's ``SqliteSaver`` on the trading database (its tables ``checkpoints`` / ``writes`` are created by the migration)."""
    from langgraph.checkpoint.sqlite import SqliteSaver

    conn = sqlite3.connect(str(db_path), check_same_thread=False, timeout=10.0)
    conn.execute("PRAGMA busy_timeout=10000")
    return build_graph(llm, SqliteSaver(conn)), conn


def _finish(db_path: str, case_id: int, state: dict) -> dict:
    dq, review = state.get("data_quality") or {}, state.get("review")
    result = {k: state.get(k) for k in ("data_quality", "quantitative", "qualitative", "hypothesis", "evidence_check", "risk", "proposal", "review", "evidence", "log")}
    result["observation"] = {k: (state.get("observation") or {}).get(k) for k in ("security", "as_of", "market_data_as_of", "held", "portfolio_context", "engine", "position",
                                                                                    "sector", "construction", "depot_strategy", "news", "events", "decision_support")}
    ro = readonly(db_path, state.get("portfolio_id"))
    try:
        fp = fingerprint(ro, state["security_id"], state.get("observation") or {})
    finally:
        ro.close()
    with writable(db_path) as conn:
        if dq.get("status") == "INSUFFICIENT":
            analysis_store.finish_case(conn, case_id, status="INSUFFICIENT_DATA", result=result, data_as_of=dq.get("market_data_as_of"), fingerprint=fp,
                                       engine_action=((state.get("observation") or {}).get("engine") or {}).get("action"))
        else:
            analysis_store.finish_case(conn, case_id, status="DONE", result=result, data_as_of=dq.get("market_data_as_of"), action=review["action"],
                                       engine_action=review["engine_action"], confidence=review["confidence"], valid_until=review["valid_until"], fingerprint=fp)
        return analysis_store.get_case(conn, case_id)


def _execute(db_path: str, case_id: int, thread_id: str, llm: LLM, initial: Optional[dict]) -> dict:
    app, conn = _compiled(db_path, llm)
    try:
        state = app.invoke(initial, {"configurable": {"thread_id": thread_id}})
    except Exception as exc:
        with writable(db_path) as w:
            analysis_store.fail_case(w, case_id, f"{type(exc).__name__}: {exc}")
            return analysis_store.get_case(w, case_id)
    finally:
        conn.close()
    return _finish(db_path, case_id, state)


def start_case(db_path: str, security_id: int, *, question: str = "", model: str = "", as_of: Optional[str] = None, trigger: str = "manual",
               supersedes_id: Optional[int] = None, portfolio_id: Optional[int] = None) -> int:
    """Create the case row (status RUNNING) and answer its id; :func:`run_case` executes it.  ``portfolio_id``: the portfolio context (``None`` =
    the total of all active depots)."""
    with writable(db_path) as conn:
        if not analysis_store.available(conn):
            raise RuntimeError("Die Analyse-Tabellen fehlen: Migrate-TradingAnalysisCases.py --write ausführen")
        if conn.execute("SELECT 1 FROM security WHERE id = ?", (int(security_id),)).fetchone() is None:
            raise ValueError(f"security_id {security_id} not found")
        portfolio_id = portfolio_scope.require_portfolio(conn, portfolio_id)
        return analysis_store.create_case(conn, security_id=int(security_id), question=question or "Wie ist die Investmentthese zu bewerten und was ist zu tun?",
                                          thread_id=f"viper-case-{uuid.uuid4().hex}", as_of=as_of or date.today().isoformat(), model=model, trigger=trigger,
                                          supersedes_id=supersedes_id, portfolio_id=portfolio_id)


def run_case(db_path: str, case_id: int, llm: LLM) -> dict:
    with writable(db_path) as conn:
        case = analysis_store.get_case(conn, case_id)
    return _execute(db_path, case_id, case["thread_id"], llm, {"case_id": case_id, "security_id": case["security_id"], "portfolio_id": case.get("portfolio_id"),
                                                                "question": case["question"],
                                                                "as_of": None if case["as_of"] == date.today().isoformat() else case["as_of"], "db_path": str(db_path),
                                                                "attempts": 0, "log": []})


def run_analysis(db_path: str, security_id: int, llm: LLM, **kwargs: Any) -> dict:
    return run_case(db_path, start_case(db_path, security_id, **kwargs), llm)


def resume(db_path: str, case_id: int, llm: LLM) -> dict:
    """Continue an interrupted or failed case from its last LangGraph checkpoint (finished steps are not repeated)."""
    with writable(db_path) as conn:
        case = analysis_store.get_case(conn, case_id)
        if case is None:
            raise ValueError(f"analysis case {case_id} not found")
        if case["status"] in ("DONE", "INSUFFICIENT_DATA"):
            return case
        analysis_store.reopen_case(conn, case_id)
    app, cp = _compiled(db_path, llm)
    try:
        has_checkpoint = app.get_state({"configurable": {"thread_id": case["thread_id"]}}).next
    finally:
        cp.close()
    if not has_checkpoint:
        return run_case(db_path, case_id, llm)
    return _execute(db_path, case_id, case["thread_id"], llm, None)
