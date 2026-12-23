# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IR02: the historical investment decisions per security and depot, reconstructed from what is already stored (read-only).

The module answers one question with existing data only: **what was decided, and was it preceded by an analysis?**  It reads the stored
transactions (``portfolio_history.transactions``), the stored intelligence cases (``analysis_store.list_cases``), the strategy assignments and
swing campaigns, and puts them side by side in time.  It computes no valuation, no performance and no reasoning of its own, writes nothing and
calls no language model.

Two things are kept apart in every row:

* ``recommendation`` - what the engine recommended in the analysis case that precedes the transaction (``engine_action``/``action``);
* ``decision`` - what was actually done (the transaction itself).

A thesis is attached to a decision only when a defensible time link exists: the case was finished **before** the transaction, for the **same
security** and for the **same depot** (or the case is depot-neutral, which is reported as such).  Everything else is reported as
``nicht zuordenbar`` with the reason instead of being guessed.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any, Iterator, Optional

import analysis_store
import fx_resolver
import portfolio_history
import portfolio_scope
import security_aliases
import thesis_monitor
import trading_analytics
import viper_reasoning

# the evidence keys an assumption refers to, as they appear in its text ("fundamental:period_end")
EVIDENCE_KEY = re.compile(r"\b[a-z][a-z0-9_]*:[a-z0-9_]+")

# the transaction types that change a position; the rest is context (income, cost basis, custody transfer)
POSITION_TYPES = {"BUY", "SELL"}
INCOME_TYPES = {"DIVIDEND"}
TRANSFER_TYPES = {"TRANSFERIN", "TRANSFEROUT"}

# what the engine recommended, mapped onto what a decision can be
RECOMMENDATION_BUY = {"BUY", "ADD", "ACCUMULATE", "INITIATE"}
RECOMMENDATION_SELL = {"SELL", "TRIM", "REDUCE", "EXIT"}
RECOMMENDATION_HOLD = {"HOLD", "WATCH", "MONITOR", "NONE"}

UNASSIGNABLE = "nicht zuordenbar"

# the decision kinds that are a position decision (and therefore comparable with the recommendation)
POSITION_KINDS = {"erstkauf", "aufstockung", "wiedereinstieg", "teilverkauf", "vollstaendiger_verkauf"}


def _day(value: Any) -> Optional[str]:
    """The date part of a stored timestamp (``YYYY-MM-DD``); ``None`` when there is none."""
    text = str(value or "").strip()
    return text[:10] if len(text) >= 10 else None


def _num(value: Any) -> Optional[float]:
    try:
        return float(value) if value is not None and value != "" else None
    except (TypeError, ValueError):
        return None


@contextmanager
def _scoped(conn: sqlite3.Connection, portfolio_id: Optional[int]) -> Iterator[None]:
    """Read through the portfolio context ``portfolio_id`` and restore the former context afterwards (the TEMP views of :func:`portfolio_scope.scope`)."""
    previous = portfolio_scope.current(conn) if portfolio_scope.available(conn) else None
    portfolio_scope.scope(conn, portfolio_id)
    try:
        yield
    finally:
        portfolio_scope.scope(conn, previous)


def _cases_by_security(conn: sqlite3.Connection, security_ids: list[int], limit: int = 200) -> dict[int, list[dict[str, Any]]]:
    """The stored analysis cases per security, oldest first (``analysis_store.list_cases`` returns the newest first)."""
    out: dict[int, list[dict[str, Any]]] = {}
    for sid in security_ids:
        out[sid] = list(reversed(analysis_store.list_cases(conn, sid, limit=limit)))
    return out


def _strategy_events(conn: sqlite3.Connection, security_id: int) -> dict[str, list[dict[str, Any]]]:
    """The stored strategy assignments and swing campaigns of one security (empty when the tables do not exist)."""
    out: dict[str, list[dict[str, Any]]] = {"assignments": [], "campaigns": [], "campaign_events": []}
    if not portfolio_scope.strategies_available(conn):
        return out
    for row in conn.execute("SELECT id, strategy_type, effective_from, effective_to, source, rationale, portfolio_id FROM main.strategy_assignment "
                            "WHERE security_id = ? ORDER BY effective_from, id", (security_id,)):
        out["assignments"].append(dict(row))
    campaigns = {int(r["id"]): dict(r) for r in conn.execute(
        "SELECT id, strategy_assignment_id, opened_at, closed_at, status, original_quantity, reference_avg_cost, reference_currency, source, rationale, portfolio_id "
        "FROM main.swing_campaign WHERE security_id = ? ORDER BY id", (security_id,))}
    out["campaigns"] = list(campaigns.values())
    for campaign_id in campaigns:
        for row in conn.execute("SELECT id, campaign_id, event_type, event_at, quantity, price, currency, transaction_id, source, notes "
                                "FROM main.swing_campaign_event WHERE campaign_id = ? ORDER BY event_at, id", (campaign_id,)):
            out["campaign_events"].append(dict(row))
    return out


def _strategy_at(events: dict[str, list[dict[str, Any]]], day: Optional[str]) -> dict[str, Any]:
    """The strategy facts that were already in force on ``day`` (no look-ahead: only assignments/campaigns opened on or before it)."""
    if day is None:
        return {"assignment": None, "campaign": None, "campaign_events": []}
    assignment = None
    for row in events["assignments"]:
        start = _day(row.get("effective_from"))
        end = _day(row.get("effective_to"))
        if start is not None and start <= day and (end is None or end >= day):
            assignment = row  # the last one in force
    campaign = None
    for row in events["campaigns"]:
        if _day(row.get("opened_at")) is not None and _day(row["opened_at"]) <= day:
            campaign = row  # the last opened one
    campaign_events = [r for r in events["campaign_events"] if _day(r.get("event_at")) is not None and _day(r["event_at"]) <= day]
    return {"assignment": assignment, "campaign": campaign, "campaign_events": campaign_events}


def _recommendation(cases: list[dict[str, Any]], day: Optional[str], portfolio_id: Optional[int]) -> dict[str, Any]:
    """The analysis case that precedes the decision, or the reason why there is none (no case is invented here)."""
    if day is None:
        return {"assignable": False, "reason": "Transaktion ohne Datum", "case": None}
    best = None
    for case in cases:  # oldest first
        as_of = _day(case.get("as_of")) or _day(case.get("created_at"))
        if as_of is None or as_of > day:
            continue
        best = case  # the last case finished on or before the transaction
    if best is None:
        return {"assignable": False, "reason": "keine Analyse vor der Transaktion (Datenlücke)", "case": None}
    case_portfolio = best.get("portfolio_id")
    depot_note = None
    if case_portfolio is None:
        depot_note = "Analyse ist depotscharf (portfolio_id NULL): fachlicher, aber kein depotscharfer Zusammenhang"
    elif portfolio_id is not None and int(case_portfolio) != int(portfolio_id):
        return {"assignable": False, "reason": f"Analyse gehört zu Depot {case_portfolio}, Transaktion zu Depot {portfolio_id}", "case": None}
    return {
        "assignable": True,
        "reason": depot_note or "Analyse vor der Transaktion, gleiches Wertpapier und Depot",
        "case": {
            "id": best.get("id"), "status": best.get("status"), "as_of": best.get("as_of"), "data_as_of": best.get("data_as_of"),
            "engine_action": best.get("engine_action"), "action": best.get("action"), "confidence": best.get("confidence"),
            "question": best.get("question"), "portfolio_id": case_portfolio, "supersedes_id": best.get("supersedes_id"),
            "days_before": (_day_to_date(day) - _day_to_date(_day(best.get("as_of")) or _day(best.get("created_at")))).days,
        },
    }


def _day_to_date(day: Optional[str]) -> date:
    return date.min if not day else date.fromisoformat(day)


def _deviation(recommendation: dict[str, Any], kind: str) -> str:
    """Recommendation against the decision that was actually taken - a separate field, never merged into one score."""
    if not recommendation.get("assignable"):
        return UNASSIGNABLE
    action = str((recommendation.get("case") or {}).get("engine_action") or (recommendation.get("case") or {}).get("action") or "").upper()
    if action in RECOMMENDATION_BUY and kind in ("erstkauf", "aufstockung", "wiedereinstieg"):
        return "empfehlung_umgesetzt"
    if action in RECOMMENDATION_SELL and kind in ("teilverkauf", "vollstaendiger_verkauf"):
        return "empfehlung_umgesetzt"
    if action in RECOMMENDATION_HOLD and kind in ("erstkauf", "aufstockung", "wiedereinstieg", "teilverkauf", "vollstaendiger_verkauf"):
        return "abweichung_zu_empfehlung"
    if action in RECOMMENDATION_BUY and kind in ("teilverkauf", "vollstaendiger_verkauf"):
        return "gegenreichtung"
    if action in RECOMMENDATION_SELL and kind in ("erstkauf", "aufstockung", "wiedereinstieg"):
        return "gegenreichtung"
    return "nicht_eingeordnet"


def _fx_amount(conn: sqlite3.Connection, amount: Optional[float], currency: Optional[str], day: Optional[str], cache: dict[str, Any]) -> dict[str, Any]:
    """The amount in EUR through the existing resolver (no look-ahead: the rate at or before the transaction date)."""
    if amount is None:
        return {"amount_eur": None, "fx": None}
    code = (currency or "").strip().upper()
    if not code:
        return {"amount_eur": None, "fx": None}
    if code == "EUR":
        return {"amount_eur": round(float(amount), 2), "fx": {"from": code, "to": "EUR", "rate": 1.0, "quality": "same currency"}}
    key = f"{code}|{day or ''}"
    if key not in cache:
        cache[key] = fx_resolver.resolve_fx_rate(conn, code, "EUR", day or date.today().isoformat(), table_exists_cache=cache.setdefault("_schema", {}))
    resolution = cache[key]
    factor = resolution.conversion_factor
    quality = resolution.quality
    out = {"amount_eur": resolution.convert(float(amount)),
           "fx": {"from": code, "to": "EUR", "rate": resolution.rate, "as_of": resolution.rate_date,
                  "quality": getattr(getattr(quality, "status", None), "name", None) if quality else None}}
    return out


def _classify(kind_counts: dict[str, int], shares: float) -> str:
    if shares > 0:
        return "offen"
    return "abgeschlossen" if kind_counts.get("vollstaendiger_verkauf") else "ohne_position"


def decision_sequences(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                       until: Optional[str] = None, limit: int = 500) -> list[dict[str, Any]]:
    """One reconstructable decision sequence per security and depot, ordered by symbol.

    Read-only: the stored transactions are walked in time, the position is followed, and each step is put next to the analysis case and the
    strategy facts that were already available on that day.
    """
    with _scoped(conn, portfolio_id):
        rows = portfolio_history.transactions(conn, None, limit=max(1, int(limit)))
    since_day, until_day = _day(since), _day(until)
    grouped: dict[tuple[Optional[int], int], list[dict[str, Any]]] = {}
    for row in rows:
        day = _day(row.get("transaction_date"))
        if day is None or (since_day and day < since_day) or (until_day and day > until_day):
            continue
        sid = row.get("security_id")
        if sid is None:
            continue
        grouped.setdefault((row.get("portfolio_id"), int(sid)), []).append(row)

    out: list[dict[str, Any]] = []
    for (depot, sid), txns in grouped.items():
        txns.sort(key=lambda r: (str(r.get("transaction_date") or ""), int(r.get("id") or 0)))
        with _scoped(conn, depot):
            cases = _cases_by_security(conn, [sid])
            strategies = _strategy_events(conn, sid)
        cache: dict[str, Any] = {}
        shares = 0.0
        counts: dict[str, int] = {}
        events: list[dict[str, Any]] = []
        for row in txns:
            ttype = str(row.get("transaction_type") or "").upper()
            day = _day(row.get("transaction_date"))
            qty = _num(row.get("shares")) or 0.0
            kind = "kontext"
            if ttype in POSITION_TYPES:
                before = shares
                shares = shares + qty if ttype == "BUY" else shares - qty
                if ttype == "BUY":
                    kind = "erstkauf" if before <= 0 else "aufstockung"
                    if before <= 0 and counts.get("vollstaendiger_verkauf"):
                        kind = "wiedereinstieg"
                else:
                    kind = "vollstaendiger_verkauf" if shares <= 0 else "teilverkauf"
            elif ttype in INCOME_TYPES:
                kind = "dividende"
            elif ttype in TRANSFER_TYPES:
                kind = "transfer"
            counts[kind] = counts.get(kind, 0) + 1
            recommendation = _recommendation(cases.get(sid, []), day, depot)
            events.append({
                "transaction_id": row.get("id"), "date": day, "transaction_type": ttype, "kind": kind,
                "shares": qty, "price": _num(row.get("price")), "amount": _num(row.get("amount")),
                "fees": _num(row.get("fees")), "taxes": _num(row.get("taxes")), "currency": row.get("currency"),
                "amount_eur": _fx_amount(conn, _num(row.get("amount")), row.get("currency"), day, cache),
                "shares_after": round(shares, 6),
                "recommendation": recommendation,
                "deviation": _deviation(recommendation, kind) if kind in POSITION_KINDS else None,
                "strategy": _strategy_at(strategies, day),
            })
        first = events[0] if events else {}
        out.append({
            "security_id": sid,
            "symbol": (txns[0].get("symbol") if txns else None),
            "name": (txns[0].get("name") if txns else None),
            "portfolio_id": depot,
            "portfolio": portfolio_scope.label(conn, depot) if portfolio_scope.available(conn) else None,
            "portfolio_name": (txns[0].get("portfolio_name") if txns else None),
            "state": _classify(counts, shares),
            "shares": round(shares, 6),
            "events": events,
            "counts": counts,
            "first_decision": {"date": first.get("date"), "kind": first.get("kind")},
            "thesis": _thesis_of(events),
            "data_gaps": _gaps(events),
        })
    return sorted(out, key=lambda r: (str(r.get("symbol") or ""), str(r.get("portfolio") or "")))


def _thesis_of(events: list[dict[str, Any]]) -> dict[str, Any]:
    """The investment thesis behind the sequence, or the transparent reason why there is none."""
    assignable = [e for e in events if e["recommendation"].get("assignable")]
    if not assignable:
        return {"status": UNASSIGNABLE, "reason": (events[0]["recommendation"].get("reason") if events else "keine Transaktionen"), "case_id": None}
    first = assignable[0]
    case = first["recommendation"]["case"]
    later = [e["recommendation"]["case"]["id"] for e in assignable[1:] if e["recommendation"].get("case")]
    return {"status": "zugeordnet", "reason": first["recommendation"].get("reason"), "case_id": case.get("id"),
            "as_of": case.get("as_of"), "engine_action": case.get("engine_action"), "action": case.get("action"),
            "question": case.get("question"), "later_case_ids": sorted({c for c in later if c != case.get("id")}),
            "unassignable_events": sum(1 for e in events if not e["recommendation"].get("assignable"))}


def _gaps(events: list[dict[str, Any]]) -> list[str]:
    """The historical data gaps of the sequence, stated instead of being filled."""
    gaps: list[str] = []
    unassignable = sum(1 for e in events if not e["recommendation"].get("assignable"))
    if unassignable:
        gaps.append(f"{unassignable} von {len(events)} Entscheidungen ohne vorhergehende Analyse")
    if any(e["amount_eur"].get("amount_eur") is None for e in events if e.get("amount") is not None):
        gaps.append("mindestens eine Transaktion ohne belastbaren EUR-Kurs (fx_rates-Lücke)")
    if not any(e["strategy"].get("assignment") for e in events):
        gaps.append("keine Strategiezuordnung zum Entscheidungszeitpunkt")
    return gaps


def find_security(conn: sqlite3.Connection, text: Any) -> list[dict[str, Any]]:
    """The securities a query refers to, through the existing alias index (canonical symbol, alias, ISIN, WKN)."""
    index = security_aliases.load_alias_index(conn)
    return [{"security_id": sid, "key": index.key_for(sid), "aliases": index.aliases_of(sid)}
            for sid in sorted(index.security_ids_for_query(text))]


def _hypothesis(case: dict[str, Any]) -> dict[str, Any]:
    """The hypothesis block of a stored case (thesis, counter_thesis, assumptions, ...); empty when the case has no result."""
    result = case.get("result")
    block = result.get("hypothesis") if isinstance(result, dict) else None
    return block if isinstance(block, dict) else {}


def _evidence_keys(text: Any) -> list[str]:
    """The evidence keys an assumption rests on, in the order they appear in its text."""
    keys: list[str] = []
    for key in EVIDENCE_KEY.findall(str(text or "")):
        if key not in keys:
            keys.append(key)
    return keys


def _finished_cases(conn: sqlite3.Connection, security_id: int) -> list[dict[str, Any]]:
    """The finished analysis cases of one security, oldest first: the original thesis first, the later revaluations after it."""
    cases = [c for c in analysis_store.list_cases(conn, security_id, limit=200)
             if c.get("status") in thesis_monitor.FINISHED]
    cases.sort(key=lambda c: (str(c.get("as_of") or ""), int(c.get("id") or 0)))
    out: list[dict[str, Any]] = []
    for case in cases:
        out.append(analysis_store.get_case(conn, int(case["id"])) or case)
    return out


def _assumption_status(assumption: Any, original: dict[str, Any], stands: list[dict[str, Any]]) -> dict[str, Any]:
    """Whether an assumption of the original thesis is confirmed, refuted or still unverifiable.

    The status follows only from the stored fingerprints: ``bestaetigt`` when every evidence key the assumption names is present in
    the original stand and unchanged in the newest one, ``widerlegt`` when at least one of them changed value, ``nicht ueberpruefbar``
    when a key is missing in either stand or when there is no later stand at all. Nothing is inferred from outside the history.
    """
    keys = _evidence_keys(assumption)
    missing: list[str] = []
    changed: list[str] = []
    for key in keys:
        if key not in original:
            missing.append(key)
            continue
        values = [stand.get(key) for stand in stands if key in stand]
        if not values:
            missing.append(key)
        elif any(value != original[key] for value in values):
            changed.append(key)
    if not stands:
        status = "nicht ueberpruefbar"
    elif changed:
        status = "widerlegt"
    elif missing:
        status = "nicht ueberpruefbar"
    else:
        status = "bestaetigt"
    return {"assumption": assumption, "evidence_keys": keys, "status": status,
            "changed_keys": changed, "missing_keys": sorted(set(missing))}


def thesis_development(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                       until: Optional[str] = None, limit: int = 500) -> list[dict[str, Any]]:
    """IR03: how the thesis of each security developed from its original analysis stand to today (read-only).

    Per security: the original thesis (oldest finished case), the revaluations that supersede it (``supersedes_id`` chain), the
    changes in company quality, valuation and portfolio suitability against that original stand, and the status of each of its
    assumptions. Missing historical stands are reported as data gaps, never filled.
    """
    with _scoped(conn, portfolio_id):
        securities = _securities(conn, _depot_security_ids(conn))
    out: list[dict[str, Any]] = []
    for security_id, symbol, name in securities[: int(limit)]:
        cases = _finished_cases(conn, security_id)
        if since:
            cases = [c for c in cases if str(c.get("as_of") or "") >= since]
        if until:
            cases = [c for c in cases if str(c.get("as_of") or "") <= until]
        gaps: list[str] = []
        if not cases:
            gaps.append("kein abgeschlossener Analysefall: keine urspruengliche These vorhanden")
            out.append({"security_id": security_id, "symbol": symbol, "name": name, "status": "keine_these",
                        "original": None, "revaluations": [], "assumptions": [], "changes": [],
                        "data_gaps": gaps})
            continue
        original = cases[0]
        original_fp = original.get("fingerprint") or {}
        if not original_fp:
            gaps.append("der urspruengliche Fall hat keinen Fingerprint: Aenderungen nicht vergleichbar")
        if not original.get("result"):
            gaps.append("der urspruengliche Fall hat kein Ergebnis (result_json): These nicht lesbar")
        later = cases[1:]
        if not later:
            gaps.append("kein Zwischenstand: nur der urspruengliche Stand ist vorhanden")
        stands = [(c.get("fingerprint") or {}) for c in cases[1:]]
        stands = [s for s in stands if s]
        assumptions = [_assumption_status(a, original_fp, stands)
                       for a in (_hypothesis(original).get("assumptions") or [])]
        # Compare the original stand against the latest stored revaluation; with no revaluation, against today's state.
        reference_fp = stands[-1] if stands else _current_fingerprint(conn, security_id)
        changes = thesis_monitor.changes(original_fp, reference_fp)
        out.append({
            "security_id": security_id, "symbol": symbol, "name": name,
            "status": thesis_monitor.classify(original_fp, reference_fp),
            "original": _stand(original, "urspruengliche These"),
            "revaluations": [_stand(c, "Neubewertung") for c in later],
            "assumptions": assumptions,
            "changes": changes,
            "portfolio_suitability": _suitability(original, later),
            "data_gaps": gaps,
        })
    return out


def _current_fingerprint(conn: sqlite3.Connection, security_id: int) -> dict[str, Any]:
    """Today's fingerprint of one security, through the existing reasoning module (empty when the engine cannot assess it)."""
    try:
        observation = viper_reasoning.gather(conn, security_id)[0]
    except Exception:
        observation = {}
    try:
        return viper_reasoning.fingerprint(conn, security_id, observation or {}) or {}
    except Exception:
        return {}


def _stand(case: dict[str, Any], role: str) -> dict[str, Any]:
    """One analysis stand as it is stored: when it was made, what it concluded and what it assumed."""
    hypothesis = _hypothesis(case)
    review_block = (case.get("result") or {}).get("review") if isinstance(case.get("result"), dict) else None
    return {
        "role": role, "case_id": case.get("id"), "as_of": case.get("as_of"), "data_as_of": case.get("data_as_of"),
        "status": case.get("status"), "question": case.get("question"), "supersedes_id": case.get("supersedes_id"),
        "engine_action": case.get("engine_action"), "proposed_action": (review_block or {}).get("action"),
        "thesis": hypothesis.get("thesis"), "counter_thesis": hypothesis.get("counter_thesis"),
        "assumptions": list(hypothesis.get("assumptions") or []),
        "data_gaps": list(hypothesis.get("data_gaps") or []),
        "has_fingerprint": bool(case.get("fingerprint")),
    }


def _suitability(original: dict[str, Any], later: list[dict[str, Any]]) -> dict[str, Any]:
    """Whether the portfolio suitability of the security changed against the original stand (proposal action of the cases)."""
    original_action = original.get("proposed_action") or original.get("engine_action")
    actions = [(c.get("id"), c.get("proposed_action") or c.get("engine_action")) for c in later]
    changed = [(case_id, action) for case_id, action in actions if action and action != original_action]
    return {"original_action": original_action, "changed": bool(changed), "changes": changed,
            "note": ("Portfolio-Eignung hat sich gegenueber dem urspruenglichen Stand geaendert" if changed
                     else "keine andere Handlungsempfehlung als im urspruenglichen Stand" if actions
                     else "kein spaeterer Stand: nicht ueberpruefbar")}


def _depot_security_ids(conn: sqlite3.Connection) -> Optional[set[int]]:
    """The securities the transactions of the current portfolio context refer to (``None`` when the context has no portfolio at all)."""
    if not portfolio_scope.available(conn) or portfolio_scope.current(conn) is None:
        return None
    return {int(row["security_id"]) for row in conn.execute(
        "SELECT DISTINCT security_id FROM transactions WHERE security_id IS NOT NULL")}


def _securities(conn: sqlite3.Connection, scope: Optional[set[int]]) -> list[tuple[int, Optional[str], Optional[str]]]:
    """The securities to look at: the ones of the depot (``None`` = the whole book) that have any finished case."""
    out: list[tuple[int, Optional[str], Optional[str]]] = []
    for row in conn.execute("SELECT id, symbol, name FROM security ORDER BY symbol, id"):
        if scope is not None and int(row["id"]) not in scope:
            continue
        out.append((int(row["id"]), row["symbol"], row["name"]))
    return out


def review(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
           until: Optional[str] = None, limit: int = 500) -> dict[str, Any]:
    """The IR02 view: the reconstructed decision sequences of one depot or of the whole book, with the recommendation/decision split."""
    sequences = decision_sequences(conn, portfolio_id, since=since, until=until, limit=limit)
    unassignable = [{"security_id": s["security_id"], "symbol": s["symbol"], "portfolio": s["portfolio"], "reason": s["thesis"].get("reason")}
                    for s in sequences if s["thesis"].get("status") == UNASSIGNABLE]
    deviations: dict[str, int] = {}
    for s in sequences:
        for e in s["events"]:
            if e.get("deviation"):
                deviations[e["deviation"]] = deviations.get(e["deviation"], 0) + 1
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "portfolio_id": portfolio_id,
        "portfolio": portfolio_scope.label(conn, portfolio_id) if portfolio_scope.available(conn) else None,
        "securities": len(sequences),
        "sequences": sequences,
        "deviations": deviations,
        "unassignable": unassignable,
        "thesis_development": thesis_development(conn, portfolio_id, since=since, until=until, limit=limit),
        "data_gaps": sorted({g for s in sequences for g in s["data_gaps"]}),
        "links": [{"security_id": s["security_id"], "symbol": s["symbol"], "case_id": s["thesis"].get("case_id"),
                   "analysis": f"#/analysis/{s['security_id']}"} for s in sequences if s["thesis"].get("case_id")],
    }


# --- IR04: Performance- und Beitragsanalyse -------------------------------------------------

# the strategy buckets the contribution analysis is split by; everything else stays "nicht_zugeordnet"
STRATEGY_BUCKETS = ("long_term", "swing")


def _strategy_bucket(strategy: dict[str, Any]) -> str:
    """The long-term/swing bucket of a decision, taken from the strategy assignment that was in force at the decision."""
    assignment = strategy.get("assignment") or {}
    value = str(assignment.get("strategy_type") or "").strip().lower()
    return value if value in STRATEGY_BUCKETS else "nicht_zugeordnet"


def _stored_positions(conn: sqlite3.Connection, portfolio_id: Optional[int]) -> dict[int, dict[str, Any]]:
    """The stored position accounting (shares, cost basis, realized gain) of the current portfolio context, per security."""
    where = "portfolio_id = ?" if portfolio_id is not None else ""
    params: tuple[Any, ...] = (int(portfolio_id),) if portfolio_id is not None else ()
    out: dict[int, dict[str, Any]] = {}
    for row in conn.execute(portfolio_scope.aggregate_positions_sql(where), params):
        out[int(row["security_id"])] = dict(row)
    return out


def _eur(event: dict[str, Any]) -> float:
    """The EUR amount of a decision event (the resolver already resolved it; 0.0 when it could not be resolved)."""
    resolved = event.get("amount_eur")
    if isinstance(resolved, dict):
        return _num(resolved.get("amount_eur")) or 0.0
    return _num(resolved) or 0.0


def _closes(bars: list[dict[str, Any]], until: Optional[str]) -> list[float]:
    """The stored closes up to ``until`` (no look-ahead: later bars are not read)."""
    out: list[float] = []
    for bar in bars:
        day = str(bar.get("trade_date") or "")[:10]
        if until is not None and day and day > until:
            continue
        value = _num(bar.get("close"))
        if value is not None:
            out.append(value)
    return out


def _valuation_points(conn: sqlite3.Connection, events: list[dict[str, Any]], bars: list[dict[str, Any]],
                      until: Optional[str], cache: dict[str, Any], currency: Optional[str] = None) -> list[dict[str, Any]]:
    """One point per stored trading day, in the shape :func:`portfolio_history.performance` consumes.

    The held share count is carried forward across days without a transaction, so every trading day of the span has a
    market value (a single unvalued day makes :func:`portfolio_history.performance` report the result as unknown).
    ``flow_eur`` follows the external-cash convention of :func:`portfolio_history._cash`: a buy adds cash (+), a sale
    removes it (-); dividends are income, never a flow.
    """
    by_day: dict[str, list[dict[str, Any]]] = {}
    for event in events:
        if event.get("date"):
            by_day.setdefault(str(event["date"])[:10], []).append(event)
    points: list[dict[str, Any]] = []
    shares: Optional[float] = None
    for bar in bars:
        day = str(bar.get("trade_date") or "")[:10]
        if until is not None and day and day > until:
            continue
        close = _num(bar.get("close"))
        if close is None:
            continue
        day_events = by_day.get(day, [])
        if day_events:
            held = _num(day_events[-1].get("shares_after"))
            if held is not None:
                shares = held
        flow = 0.0
        income = 0.0
        for event in day_events:
            kind = str(event.get("transaction_type")).upper()
            if kind in POSITION_TYPES:
                amount = _eur(event)
                flow += amount if kind == "BUY" else -amount
            elif kind in INCOME_TYPES:
                income += _eur(event)
        value = None
        if shares is not None:
            value = _fx_amount(conn, close * float(shares), currency or bar.get("currency"), day, cache).get("amount_eur")
        points.append({"date": day, "market_value_eur": value, "flow_eur": flow, "dividends_eur": income, "close": close})
    return points


def _contribution(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    """The results added up per group (position, sector or strategy) - a sum, never a score."""
    groups: dict[str, dict[str, Any]] = {}
    for row in rows:
        name = str(row.get(key) or "ohne_angabe")
        group = groups.setdefault(name, {"group": name, "positions": 0, "result_eur": 0.0, "realized_eur": 0.0,
                                         "unrealized_eur": 0.0, "dividends_eur": 0.0, "fx_effect_eur": 0.0,
                                         "unknown": 0})
        group["positions"] += 1
        for field in ("result_eur", "realized_eur", "unrealized_eur", "dividends_eur", "fx_effect_eur"):
            value = row.get(field)
            if value is not None:
                group[field] = round(group[field] + float(value), 2)
        group["unknown"] += 1 if row.get("result_eur") is None else 0
    out = sorted(groups.values(), key=lambda g: (-abs(g["result_eur"]), g["group"]))
    total = sum(abs(g["result_eur"]) for g in out)
    for group in out:
        group["share_of_absolute_result_pct"] = round(group["result_eur"] / total * 100.0, 1) if total else None
    return out


def performance_attribution(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                            until: Optional[str] = None, limit: int = 500,
                            sequences: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """IR04: the development of each investment since its first decision, the realized/unrealized result, the dividends and the
    currency effect, and the contribution per position, sector and strategy - long-term and swing separately.

    Only the stored calculations are used (:func:`portfolio_history.performance`, :func:`trading_analytics.performance_pct`,
    ``drawdown_52w_pct``/``annualized_volatility_pct``, :mod:`fx_resolver`, :func:`portfolio_scope.aggregate_positions_sql`).
    Nothing is valued with information from after ``until``; later facts are reported as such.
    """
    cache: dict[str, Any] = {}
    sequences = decision_sequences(conn, portfolio_id, since=since, until=until, limit=limit) if sequences is None else list(sequences)
    with _scoped(conn, portfolio_id):
        stored = _stored_positions(conn, portfolio_id)
    industries = {int(r["id"]): r["industry"] for r in conn.execute("SELECT id, industry FROM security")}
    rows: list[dict[str, Any]] = []
    for seq in sequences:
        sid = int(seq["security_id"])
        events = seq["events"]
        position_events = [e for e in events if str(e.get("transaction_type")).upper() in POSITION_TYPES]
        decision_day = position_events[0]["date"] if position_events else (events[0]["date"] if events else None)
        first = position_events[0] if position_events else (events[0] if events else {})
        strategy = first.get("strategy") or {}
        bucket = _strategy_bucket(strategy)
        history = portfolio_history.price_history(conn, sid, start=since) if sid else {"bars": [], "currency": None}
        bars = history["bars"]
        closes = _closes(bars, until)
        points = _valuation_points(conn, events, bars, until, cache, history.get("currency"))
        perf = portfolio_history.performance(points, decision_day, until or "9999-12-31") if points and decision_day else None
        local_return = trading_analytics.performance_pct(closes, len(closes) - 1) if len(closes) > 1 else None
        result_eur = perf.get("result_eur") if perf else None
        twr_pct = perf.get("twr_pct") if perf else None
        position = stored.get(sid) or {}
        realized = _num(position.get("realized_gain"))
        cost_basis = _num(position.get("remaining_cost_basis"))
        income = sum(_eur(e) for e in events if str(e.get("transaction_type")).upper() in INCOME_TYPES)
        # the currency effect: the EUR result against the result the local-currency price return implies on the stored cost basis
        fx_effect = None
        if result_eur is not None and local_return is not None and cost_basis:
            fx_effect = round(result_eur - local_return / 100.0 * cost_basis, 2)
        # the unrealized remainder of the stored position: the stored value when it exists, otherwise the result less the realized gain
        unrealized = _num(position.get("unrealized_eur"))
        if unrealized is None and result_eur is not None and realized is not None:
            unrealized = round(result_eur - realized, 2)
        gaps = list(seq.get("data_gaps") or [])
        if not bars:
            gaps.append("keine Kursreihe für das Wertpapier (Entwicklung nicht berechenbar)")
        if realized is None:
            gaps.append("keine gespeicherte Position (realisierter Teilverkauf nicht belegbar)")
        rows.append({
            "security_id": sid, "symbol": seq.get("symbol"), "portfolio": seq.get("portfolio"),
            "sector": industries.get(sid), "strategy_bucket": bucket,
            "strategy_type": (strategy.get("assignment") or {}).get("strategy_type"),
            "decision_date": decision_day, "state": seq.get("state"), "shares": seq.get("shares"),
            "shares_at_decision": first.get("shares_after"),
            "price_return_pct_local": local_return,
            "drawdown_52w_pct": trading_analytics.drawdown_52w_pct(closes) if closes else None,
            "annualized_volatility_pct": trading_analytics.annualized_volatility_pct(closes) if closes else None,
            "twr_pct": twr_pct, "result_eur": result_eur,
            "realized_eur": realized, "unrealized_eur": unrealized,
            "cost_basis_eur": cost_basis, "dividends_eur": round(income, 2) if income else 0.0,
            "fx_effect_eur": fx_effect,
            "fx_effect_basis": "EUR-Ergebnis abzüglich dem lokalen Kursrendite-Ergebnis auf der gespeicherten Kostenbasis" if fx_effect is not None else None,
            "data_gaps": sorted(set(gaps)),
        })
    by_strategy: dict[str, list[dict[str, Any]]] = {bucket: [] for bucket in STRATEGY_BUCKETS}
    by_strategy["nicht_zugeordnet"] = []
    for row in rows:
        by_strategy[row["strategy_bucket"]].append(row)
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "portfolio_id": portfolio_id,
        "portfolio": portfolio_scope.label(conn, portfolio_id) if portfolio_scope.available(conn) else None,
        "until": until, "securities": len(rows),
        "positions": rows,
        "by_sector": _contribution(rows, "sector"),
        "by_strategy": {bucket: _contribution(items, "strategy_bucket") for bucket, items in by_strategy.items()},
        "by_strategy_summary": {bucket: {"positions": len(items),
                                          "result_eur": round(sum(r["result_eur"] for r in items if r["result_eur"] is not None), 2)
                                          if any(r["result_eur"] is not None for r in items) else None,
                                          "realized_eur": round(sum(r["realized_eur"] for r in items if r["realized_eur"] is not None), 2)
                                          if any(r["realized_eur"] is not None for r in items) else None,
                                          "dividends_eur": round(sum(r["dividends_eur"] for r in items), 2)}
                                 for bucket, items in by_strategy.items()},
        "data_gaps": sorted({g for row in rows for g in row["data_gaps"]}),
    }


# --- IR05: Entscheidungsqualität -------------------------------------------------

# the criteria a decision is looked at; each one is answered from stored data only, never summed into a score
QUALITY_CRITERIA = ("vorhandene_analyse", "bewertungslage", "strategiezuordnung", "kampagnenstatus",
                    "abweichung_zu_empfehlung", "thesenbelege")

# a pattern is reported as recurring from this many decisions on
MIN_PATTERN_DECISIONS = 3

# the deviation values that mean the decision went against the stored recommendation
AGAINST_RECOMMENDATION = ("abweichung_zu_empfehlung", "gegenreichtung")


def _criterion(name: str, status: str, beleg: dict[str, Any]) -> dict[str, Any]:
    """One answerable criterion of a decision with the stored evidence behind it (``erfuellt`` / ``nicht_erfuellt`` / ``nicht_pruefbar``)."""
    return {"criterion": name, "status": status, "beleg": beleg}


def _fingerprint_state(case: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Which information stands the analysis case rested on, as stored in its fingerprint (no valuation is recomputed here)."""
    fp = (case or {}).get("fingerprint") or {}
    keys = ("market_data", "fundamentals", "valuation")
    present = [k for k in keys if fp.get(k) is not None]
    return {"present_keys": present, "missing_keys": [k for k in keys if fp.get(k) is None],
            "engine_action": fp.get("engine_action")}


def _criteria_of(event: dict[str, Any], case: Optional[dict[str, Any]], thesis: dict[str, Any]) -> list[dict[str, Any]]:
    """The criteria of one decision, answered against the information that was available on the decision day."""
    rec = event.get("recommendation") or {}
    rec_case = rec.get("case") or {}
    strategy = event.get("strategy") or {}
    deviation = event.get("deviation")
    fp = _fingerprint_state(case)
    campaign = strategy.get("campaign")
    assignment = strategy.get("assignment")
    if not rec.get("assignable"):
        bewertung = "nicht_pruefbar"
    elif fp["missing_keys"]:
        bewertung = "nicht_erfuellt"
    else:
        bewertung = "erfuellt"
    if deviation in AGAINST_RECOMMENDATION:
        abweichung = "nicht_erfuellt"
    elif deviation == "empfehlung_umgesetzt":
        abweichung = "erfuellt"
    else:
        abweichung = "nicht_pruefbar"
    return [
        _criterion("vorhandene_analyse", "erfuellt" if rec.get("assignable") else "nicht_erfuellt",
                   {"case_id": rec_case.get("id"), "as_of": rec_case.get("as_of"),
                    "days_before": rec_case.get("days_before"), "reason": rec.get("reason")}),
        _criterion("bewertungslage", bewertung, fp),
        _criterion("strategiezuordnung", "erfuellt" if assignment else "nicht_erfuellt",
                   {"strategy_type": (assignment or {}).get("strategy_type"),
                    "effective_from": (assignment or {}).get("effective_from"),
                    "rationale": (assignment or {}).get("rationale")}),
        _criterion("kampagnenstatus", "nicht_zutreffbar" if campaign is None else "erfuellt",
                   {"campaign_id": (campaign or {}).get("id"), "status": (campaign or {}).get("status"),
                    "opened_at": (campaign or {}).get("opened_at"),
                    "events": len(strategy.get("campaign_events") or [])}),
        _criterion("abweichung_zu_empfehlung", abweichung,
                   {"deviation": deviation, "engine_action": rec_case.get("engine_action"),
                    "decision_kind": event.get("kind"), "transaction_id": event.get("transaction_id")}),
        _criterion("thesenbelege", "erfuellt" if thesis.get("status") == "zugeordnet" else "nicht_erfuellt",
                   {"thesis_status": thesis.get("status"), "case_id": thesis.get("case_id"),
                    "reason": thesis.get("reason")}),
    ]


def decision_quality(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                     until: Optional[str] = None, limit: int = 500,
                     sequences: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """IR05: the decision quality of each reconstructable decision, kept strictly separate from the later financial result.

    Per decision: whether it was traceable against the information available at the time (analysis, valuation stand, strategy
    assignment, campaign status), how the analysis, the engine recommendation and the actual transaction relate to each other, and
    the data gaps that make a criterion unanswerable. No quality score, no overall rating, no strategy change.
    """
    sequences = decision_sequences(conn, portfolio_id, since=since, until=until, limit=limit) if sequences is None else list(sequences)
    out: list[dict[str, Any]] = []
    for sequence in sequences:
        sid = int(sequence["security_id"])
        with _scoped(conn, sequence.get("portfolio_id")):
            cases = {int(c["id"]): c for c in _cases_by_security(conn, [sid]).get(sid, []) if c.get("id") is not None}
        thesis = sequence.get("thesis") or {}
        for event in sequence["events"]:
            if event.get("kind") not in POSITION_KINDS:
                continue
            case = cases.get((event.get("recommendation") or {}).get("case", {}).get("id")) if (event.get("recommendation") or {}).get("assignable") else None
            out.append({
                "security_id": sid, "symbol": sequence.get("symbol"), "portfolio": sequence.get("portfolio"),
                "portfolio_id": sequence.get("portfolio_id"), "state": sequence.get("state"),
                "date": event.get("date"), "kind": event.get("kind"), "transaction_id": event.get("transaction_id"),
                "shares": event.get("shares"), "deviation": event.get("deviation"),
                "engine_action": ((event.get("recommendation") or {}).get("case") or {}).get("engine_action"),
                "criteria": _criteria_of(event, case, thesis),
                "data_gaps": sequence.get("data_gaps") or [],
            })
    return sorted(out, key=lambda r: (str(r.get("date") or ""), str(r.get("symbol") or "")))


def _pattern(pattern: str, beschreibung: str, matches: list[dict[str, Any]]) -> dict[str, Any]:
    """One recurring observation with its evidence timestamps - an observation, not a judgement."""
    dates = sorted(str(m.get("date")) for m in matches if m.get("date"))
    return {"pattern": pattern, "beschreibung": beschreibung, "anzahl": len(matches),
            "wiederkehrend": len(matches) >= MIN_PATTERN_DECISIONS,
            "von_bis": [dates[0], dates[-1]] if dates else None, "belege": matches}


def recurring_patterns(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                       until: Optional[str] = None, limit: int = 500,
                       sequences: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """Observations that occur in several decisions, each with the decisions it was observed in (no score, no strategy change)."""
    decisions = decision_quality(conn, portfolio_id, since=since, until=until, limit=limit, sequences=sequences)
    theses = thesis_development(conn, portfolio_id, since=since, until=until, limit=limit)

    def evidence(decision: dict[str, Any]) -> dict[str, Any]:
        return {"date": decision.get("date"), "symbol": decision.get("symbol"), "portfolio": decision.get("portfolio"),
                "kind": decision.get("kind"), "transaction_id": decision.get("transaction_id"),
                "deviation": decision.get("deviation")}

    def criterion(decision: dict[str, Any], name: str) -> dict[str, Any]:
        return next((c for c in decision["criteria"] if c["criterion"] == name), {})

    def collect(name: str, beschreibung: str, predicate) -> Optional[dict[str, Any]]:
        matches = [evidence(d) for d in decisions if predicate(d)]
        return _pattern(name, beschreibung, matches) if matches else None

    def buys(d: dict[str, Any]) -> bool:
        return d.get("kind") in ("erstkauf", "aufstockung", "wiedereinstieg")

    def sells(d: dict[str, Any]) -> bool:
        return d.get("kind") in ("teilverkauf", "vollstaendiger_verkauf")

    patterns = [
        collect("kauf_gegen_empfehlung", "Kaeufe, die gegen die gespeicherte Handlungsempfehlung liefen",
                lambda d: buys(d) and d.get("deviation") in AGAINST_RECOMMENDATION),
        collect("verkauf_gegen_empfehlung", "Verkaeufe, die gegen die gespeicherte Handlungsempfehlung liefen",
                lambda d: sells(d) and d.get("deviation") in AGAINST_RECOMMENDATION),
        collect("entscheidung_ohne_vorhergehende_analyse", "Entscheidungen ohne zuordenbare Analyse vor dem Entscheidungstag",
                lambda d: criterion(d, "vorhandene_analyse").get("status") == "nicht_erfuellt"),
        collect("kauf_ohne_strategiezuordnung", "Kaeufe ohne Strategiezuordnung zum Entscheidungszeitpunkt",
                lambda d: buys(d) and criterion(d, "strategiezuordnung").get("status") == "nicht_erfuellt"),
        collect("empfehlung_umgesetzt", "Entscheidungen, die der Handlungsempfehlung entsprachen",
                lambda d: d.get("deviation") == "empfehlung_umgesetzt"),
    ]
    ohne_beleg = [{"symbol": row.get("symbol"), "case_id": (row.get("original") or {}).get("case_id"),
                   "assumption": a.get("assumption"), "status": a.get("status")}
                  for row in theses for a in (row.get("assumptions") or []) if not a.get("evidence_keys")]
    if ohne_beleg:
        patterns.append(_pattern("annahme_ohne_evidenzschluessel", "Annahmen der These ohne benannten Belegschluessel", ohne_beleg))
    return [p for p in patterns if p is not None]


def decision_quality_review(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                            until: Optional[str] = None, limit: int = 500,
                            sequences: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """The IR05 view: decision quality per decision and the recurring observations across decisions (read-only)."""
    decisions = decision_quality(conn, portfolio_id, since=since, until=until, limit=limit, sequences=sequences)
    deviations: dict[str, int] = {}
    criteria: dict[str, dict[str, int]] = {name: {} for name in QUALITY_CRITERIA}
    for decision in decisions:
        deviations[decision["deviation"]] = deviations.get(decision["deviation"], 0) + 1
        for item in decision["criteria"]:
            counts = criteria.setdefault(item["criterion"], {})
            counts[item["status"]] = counts.get(item["status"], 0) + 1
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "portfolio_id": portfolio_id,
        "portfolio": portfolio_scope.label(conn, portfolio_id) if portfolio_scope.available(conn) else None,
        "decisions": decisions,
        "criteria_counts": criteria,
        "deviations": deviations,
        "patterns": recurring_patterns(conn, portfolio_id, since=since, until=until, limit=limit, sequences=sequences),
        "data_gaps": sorted({g for d in decisions for g in (d.get("data_gaps") or [])}),
        "note": "Entscheidungsqualität ist strikt getrennt vom spaeteren finanziellen Ergebnis; es wird kein Qualitaetsscore und keine Gesamtbewertung gebildet.",
    }


def _default_db() -> str:
    import runtime_paths

    return str(runtime_paths.default_db_path())


def main() -> int:
    parser = argparse.ArgumentParser(description="IR02: historische Investmententscheidungen je Wertpapier und Depot (read-only)")
    parser.add_argument("--db-path", "--db", dest="db_path", type=str, default=None)
    parser.add_argument("--portfolio-id", type=int, default=None)
    parser.add_argument("--since", type=str, default=None)
    parser.add_argument("--until", type=str, default=None)
    parser.add_argument("--limit", type=int, default=500)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    conn = viper_reasoning.readonly(args.db_path or _default_db(), args.portfolio_id)
    try:
        result = review(conn, args.portfolio_id, since=args.since, until=args.until, limit=args.limit)
    finally:
        conn.close()
    import json

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        return 0
    print(f"Investmententscheidungen ({result['securities']} Wertpapiere, Depot: {result['portfolio']})")
    for row in result["sequences"]:
        print(f"  {row['symbol'] or row['security_id']} [{row['portfolio']}] {row['state']} {row['shares']} Stück - These: {row['thesis']['status']}")
        for event in row["events"]:
            rec = event["recommendation"]
            case = rec.get("case") or {}
            print(f"    {event['date']} {event['kind']:<20} {event['shares']:>12} @ {event['price']}  Empfehlung: {case.get('engine_action') or rec.get('reason')} ({event['deviation']})")
    print(f"Thesenentwicklung: {len(result['thesis_development'])} Wertpapiere")
    for row in result["thesis_development"]:
        original = row["original"] or {}
        print(f"  {row['symbol'] or row['security_id']}: {row['status']} - {len(row['revaluations'])} Neubewertung(en), "
              f"{sum(1 for a in row['assumptions'] if a['status'] == 'bestaetigt')} bestaetigte Annahme(n)"
              f"{'' if original else ' (keine These)'}")
        for gap in row["data_gaps"]:
            print(f"    Datenluecke: {gap}")
    print(f"Abweichungen: {result['deviations']}")
    for gap in result["data_gaps"]:
        print(f"  Datenlücke: {gap}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
