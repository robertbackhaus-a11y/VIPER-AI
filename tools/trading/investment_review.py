# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IR02: the historical investment decisions per security and depot, reconstructed from what is already stored (read-only).

The module answers one question with existing data only: **what was decided, and was it preceded by an analysis?**  It reads the stored
transactions (``portfolio_history.transactions``), the stored intelligence cases (``analysis_store.list_cases``), the strategy assignments and
swing campaigns, and puts them side by side in time.  It writes nothing and calls no language model.

The position is rebuilt with the existing core logic only:

* each (depot, security) is replayed over its **complete** transaction history in ascending order; ``since`` / ``until`` / ``limit`` only
  select what is reported, never what is replayed (``until`` also cuts the replay: nothing after it is read, no look-ahead);
* shares and cost basis follow ``transaction_import.apply_cost_basis`` (average cost; BUY/TRANSFERIN add, SELL/TRANSFEROUT reduce) on the
  split-adjusted quantity of ``corporate_actions.cumulative_split_factor`` -- exactly the replay of ``portfolio_history``;
* the decision kind follows from the position before and after each transaction (first purchase, increase, re-entry, partial or full sale).

Two things are kept apart in every row:

* ``recommendation`` - what the engine recommended in the last **finished** analysis case (``thesis_monitor.FINISHED``) that was available on
  the transaction day, for the **same security** and the **same depot** (or depot-neutral, reported as such);
* ``decision`` - what was actually done (the transaction itself).

Everything that cannot be linked defensibly is reported as ``nicht zuordenbar`` with the reason instead of being guessed; running and failed
cases are never a decision basis.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Any, Iterator, Optional

import analysis_store
import corporate_actions
import fx_resolver
import portfolio_history
import portfolio_scope
import security_aliases
import thesis_monitor
import trading_analytics
import viper_reasoning
from transaction_import import apply_cost_basis
from engine_i18n import T

# the evidence keys an assumption refers to, as they appear in its text ("fundamental:period_end")
EVIDENCE_KEY = re.compile(r"\b[a-z][a-z0-9_]*:[a-z0-9_]+")

# the transaction types that change a position; the rest is context (income, cost basis, custody transfer)
POSITION_TYPES = {"BUY", "SELL"}
INCOME_TYPES = {"DIVIDEND"}
TRANSFER_TYPES = {"TRANSFERIN", "TRANSFEROUT"}
OPENING_TYPES = {"BUY", "TRANSFERIN"}

# what the engine recommended, mapped onto what a decision can be
RECOMMENDATION_BUY = {"BUY", "ADD", "ACCUMULATE", "INITIATE"}
RECOMMENDATION_SELL = {"SELL", "TRIM", "REDUCE", "EXIT"}
RECOMMENDATION_HOLD = {"HOLD", "WATCH", "MONITOR", "NONE"}

UNASSIGNABLE = "nicht zuordenbar"
AGAINST = "gegenrichtung"

# the decision kinds that are a position decision (and therefore comparable with the recommendation)
POSITION_KINDS = {"erstkauf", "aufstockung", "wiedereinstieg", "teilverkauf", "vollstaendiger_verkauf"}

# an assumption of a thesis is never confirmed or refuted here: there is no evidence history with a rule that could decide it
ASSUMPTION_STATUS = "nicht ueberpruefbar"

EPSILON = 1e-9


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


def _analysis_day(case: dict[str, Any]) -> Optional[str]:
    """The day the analysis refers to (``as_of``)."""
    return _day(case.get("as_of")) or _day(case.get("created_at"))


def _available_day(case: dict[str, Any]) -> Optional[str]:
    """The day the result of a case was available as a decision basis: when it finished (else its analysis day)."""
    return _day(case.get("finished_at")) or _analysis_day(case)


def _fits_depot(case: dict[str, Any], portfolio_id: Optional[int]) -> bool:
    """A case fits a depot when it was made for that depot or depot-neutral (``portfolio_id`` NULL)."""
    return portfolio_id is None or case.get("portfolio_id") is None or int(case["portfolio_id"]) == int(portfolio_id)


def _strategy_events(conn: sqlite3.Connection, security_id: int, portfolio_id: Optional[int]) -> dict[str, list[dict[str, Any]]]:
    """The stored strategy assignments and swing campaigns of one security in one depot (empty when the tables do not exist)."""
    out: dict[str, list[dict[str, Any]]] = {"assignments": [], "campaigns": [], "campaign_events": []}
    if not portfolio_scope.strategies_available(conn):
        return out
    depot, params = ("", (security_id,)) if portfolio_id is None else (" AND (portfolio_id = ? OR portfolio_id IS NULL)", (security_id, int(portfolio_id)))
    for row in conn.execute("SELECT id, strategy_type, effective_from, effective_to, source, portfolio_id FROM main.strategy_assignment "
                            f"WHERE security_id = ?{depot} ORDER BY effective_from, id", params):
        out["assignments"].append(dict(row))
    campaigns = {int(r["id"]): dict(r) for r in conn.execute(
        "SELECT id, strategy_assignment_id, opened_at, closed_at, status, portfolio_id "
        f"FROM main.swing_campaign WHERE security_id = ?{depot} ORDER BY id", params)}
    out["campaigns"] = list(campaigns.values())
    for campaign_id in campaigns:
        for row in conn.execute("SELECT id, campaign_id, event_type, event_at FROM main.swing_campaign_event WHERE campaign_id = ? ORDER BY event_at, id",
                                (campaign_id,)):
            out["campaign_events"].append(dict(row))
    return out


def _strategy_at(events: dict[str, list[dict[str, Any]]], day: Optional[str]) -> dict[str, Any]:
    """The strategy facts that were in force on ``day`` (no look-ahead), as references: the assignment and campaign by id and type, the
    campaign's events counted -- not copied, so the size of a sequence grows linearly with its events."""
    if day is None:
        return {"assignment": None, "campaign": None, "campaign_events": 0}
    assignment = None
    for row in events["assignments"]:
        start = _day(row.get("effective_from"))
        end = _day(row.get("effective_to"))
        if start is not None and start <= day and (end is None or end >= day):
            assignment = row  # the last one in force
    campaign = None
    for row in events["campaigns"]:
        opened, closed = _day(row.get("opened_at")), _day(row.get("closed_at"))
        if opened is not None and opened <= day and (closed is None or closed >= day):
            campaign = row  # the last campaign open on that day
    count = 0
    if campaign is not None:
        count = sum(1 for r in events["campaign_events"]
                    if r.get("campaign_id") == campaign["id"] and _day(r.get("event_at")) is not None and _day(r["event_at"]) <= day)
    return {
        "assignment": None if assignment is None else {"id": assignment.get("id"), "strategy_type": assignment.get("strategy_type"),
                                                       "effective_from": assignment.get("effective_from"), "source": assignment.get("source")},
        "campaign": None if campaign is None else {"id": campaign.get("id"), "status": campaign.get("status"), "opened_at": campaign.get("opened_at")},
        "campaign_events": count,
    }


def _fingerprint_state(case: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Which information stands the analysis case rested on, as stored in its fingerprint (no valuation is recomputed here)."""
    fp = (case or {}).get("fingerprint") or {}
    keys = ("market_data", "fundamentals", "valuation")
    present = [k for k in keys if fp.get(k) is not None]
    return {"present_keys": present, "missing_keys": [k for k in keys if fp.get(k) is None],
            "engine_action": fp.get("engine_action")}


def _recommendation(cases: list[dict[str, Any]], day: Optional[str], portfolio_id: Optional[int]) -> dict[str, Any]:
    """The last finished analysis case that was available on the transaction day for this depot, or the reason why there is none."""
    if day is None:
        return {"assignable": False, "reason": T("Transaktion ohne Datum"), "case": None}
    before = [c for c in cases if (_available_day(c) or "9999-12-31") <= day]
    finished = [c for c in before if c.get("status") in thesis_monitor.FINISHED]
    if not finished:
        if before:
            states = ", ".join(sorted({str(c.get("status")) for c in before}))
            return {"assignable": False, "case": None,
                    "reason": T("vor der Transaktion nur nicht abgeschlossene Analysefälle ({0}): keine Entscheidungsgrundlage", states)}
        return {"assignable": False, "reason": T("keine Analyse vor der Transaktion (Datenlücke)"), "case": None}
    fitting = [c for c in finished if _fits_depot(c, portfolio_id)]
    if not fitting:
        depots = ", ".join(sorted({str(c.get("portfolio_id")) for c in finished}))
        return {"assignable": False, "case": None,
                "reason": T("Analysen vor der Transaktion gehören nur zu Depot {0}, Transaktion zu Depot {1}", depots, portfolio_id)}
    best = max(fitting, key=lambda c: (_analysis_day(c) or "", int(c.get("id") or 0)))
    neutral = best.get("portfolio_id") is None
    return {
        "assignable": True,
        "reason": (T("Analyse ist depotneutral (portfolio_id NULL): fachlicher, aber kein depotbezogener Zusammenhang") if neutral
                   else T("abgeschlossene Analyse vor der Transaktion, gleiches Wertpapier und Depot")),
        "case": {
            "id": best.get("id"), "status": best.get("status"), "as_of": best.get("as_of"), "finished_at": best.get("finished_at"),
            "engine_action": best.get("engine_action"), "action": best.get("action"), "confidence": best.get("confidence"),
            "portfolio_id": best.get("portfolio_id"),
            "days_before": (date.fromisoformat(day) - date.fromisoformat(_analysis_day(best) or day)).days,
            "basis": _fingerprint_state(best),
        },
    }


def _deviation(recommendation: dict[str, Any], kind: str) -> str:
    """Recommendation against the decision that was actually taken - a separate field, never merged into one score."""
    if not recommendation.get("assignable"):
        return UNASSIGNABLE
    action = str((recommendation.get("case") or {}).get("engine_action") or (recommendation.get("case") or {}).get("action") or "").upper()
    if action in RECOMMENDATION_BUY and kind in ("erstkauf", "aufstockung", "wiedereinstieg"):
        return "empfehlung_umgesetzt"
    if action in RECOMMENDATION_SELL and kind in ("teilverkauf", "vollstaendiger_verkauf"):
        return "empfehlung_umgesetzt"
    if action in RECOMMENDATION_HOLD and kind in POSITION_KINDS:
        return "abweichung_zu_empfehlung"
    if action in RECOMMENDATION_BUY and kind in ("teilverkauf", "vollstaendiger_verkauf"):
        return AGAINST
    if action in RECOMMENDATION_SELL and kind in ("erstkauf", "aufstockung", "wiedereinstieg"):
        return AGAINST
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
    converted = resolution.convert(float(amount))
    return {"amount_eur": None if converted is None else round(converted, 2),
            "fx": {"from": code, "to": "EUR", "rate": resolution.rate, "as_of": resolution.rate_date,
                   "quality": getattr(getattr(resolution.quality, "status", None), "name", None) if resolution.quality else None}}


def _kind(ttype: str, before: float, after: float, ever_held: bool) -> str:
    """The decision kind from the position before and after the transaction (split-adjusted shares)."""
    if ttype == "BUY":
        if before > EPSILON:
            return "aufstockung"
        return "wiedereinstieg" if ever_held else "erstkauf"
    if ttype == "SELL":
        if before <= EPSILON:
            return "verkauf_ohne_bestand"
        return "vollstaendiger_verkauf" if after <= EPSILON else "teilverkauf"
    if ttype in TRANSFER_TYPES:
        return "transfer"
    if ttype in INCOME_TYPES:
        return "dividende"
    return "kontext"


def _state(shares: float, closed_by: Optional[str]) -> str:
    """``offen`` while shares are held; afterwards how the last holding ended (sale or transfer out of the depot)."""
    if shares > EPSILON:
        return "offen"
    if closed_by == "SELL":
        return "abgeschlossen"
    if closed_by == "TRANSFEROUT":
        return "uebertragen"
    return "ohne_position"


def _sequence(conn: sqlite3.Connection, depot: Optional[int], sid: int, txns: list[dict[str, Any]], since_day: Optional[str],
              undated: int) -> Optional[dict[str, Any]]:
    """The replay of one (depot, security) over its complete history up to ``until``; only the events from ``since_day`` on are reported."""
    with _scoped(conn, depot):
        cases = _cases_by_security(conn, [sid]).get(sid, [])
        strategies = _strategy_events(conn, sid, depot)
    actions = corporate_actions.load_corporate_actions(conn, sid)
    cache: dict[str, Any] = {}
    shares = remaining = invested = 0.0
    ever_held, closed_by = False, None
    shares_at_start: Optional[float] = None
    first_decision: Optional[dict[str, Any]] = None
    first_opening: Optional[str] = None
    opening: Optional[dict[str, Any]] = None  # the takeover of an opening holding (limited history)
    currencies: set[str] = set()
    counts: dict[str, int] = {}
    events: list[dict[str, Any]] = []
    gaps: list[str] = []
    for row in txns:
        ttype = str(row.get("transaction_type") or "").upper()
        day = _day(row.get("transaction_date"))
        if since_day and shares_at_start is None and day >= since_day:
            shares_at_start = shares
        raw = _num(row.get("shares")) or 0.0
        factor = corporate_actions.cumulative_split_factor(actions, str(row.get("transaction_date")), None)
        quantity = raw * factor
        before = shares
        shares, remaining, invested = apply_cost_basis(shares, remaining, invested, ttype, quantity, _num(row.get("amount")) or 0.0,
                                                       _num(row.get("fees")) or 0.0, _num(row.get("taxes")) or 0.0)
        if abs(shares) < EPSILON:
            shares = remaining = 0.0
        if ttype in OPENING_TYPES | {"SELL", "TRANSFEROUT"} and row.get("currency"):
            currencies.add(str(row["currency"]).strip())
        kind = _kind(ttype, before, shares, ever_held)
        if ttype == "TRANSFERIN" and row.get("opening_takeover"):
            # an opening holding taken over without its earlier history: neither a purchase nor a transfer between depots
            kind = "anfangsbestand"
            if opening is None:
                opening = {"takeover_date": day, "original_purchase_date": row.get("original_purchase_date")}
                bought = T("ursprünglich gekauft am {0}", opening['original_purchase_date']) if opening["original_purchase_date"] else T("ursprüngliches Kaufdatum unbekannt")
                gaps.append(T("Anfangsbestand zum {0} übernommen ({1}): Historie davor nicht erfasst, Ergebnis ab dem Übernahmestichtag", day, bought))
        if kind == "verkauf_ohne_bestand":
            gaps.append(T("Verkauf ohne rekonstruierbaren Bestand (Historie unvollständig)"))
        elif ttype in ("SELL", "TRANSFEROUT") and quantity > before + EPSILON:
            gaps.append(T("Abgangsmenge übersteigt den rekonstruierten Bestand (Historie unvollständig)"))
        if ttype in OPENING_TYPES and first_opening is None:
            first_opening = day
        if before > EPSILON and shares <= EPSILON:
            closed_by = ttype
        if shares > EPSILON:
            ever_held = True
        if first_decision is None and kind in POSITION_KINDS:
            first_decision = {"date": day, "kind": kind}
        if since_day and day < since_day:
            continue
        counts[kind] = counts.get(kind, 0) + 1
        recommendation = _recommendation(cases, day, depot)
        event = {
            "transaction_id": row.get("id"), "date": day, "transaction_type": ttype, "kind": kind,
            "shares": raw, "price": _num(row.get("price")), "amount": _num(row.get("amount")),
            "fees": _num(row.get("fees")), "taxes": _num(row.get("taxes")), "currency": row.get("currency"),
            "amount_eur": _fx_amount(conn, _num(row.get("amount")), row.get("currency"), day, cache),
            "shares_after": round(shares, 6),
            "recommendation": recommendation,
            "deviation": _deviation(recommendation, kind) if kind in POSITION_KINDS else None,
            "strategy": _strategy_at(strategies, day),
        }
        if factor != 1.0:
            event["split_factor"] = factor
        events.append(event)
    if since_day and shares_at_start is None:
        shares_at_start = shares  # every transaction lies before the window
    if not events and not (shares_at_start or 0.0) > EPSILON:
        return None
    if undated:
        gaps.append(T("{0} Transaktion(en) ohne Datum nicht berücksichtigt", undated))
    first = txns[0] if txns else {}
    out = {
        "security_id": sid,
        "symbol": first.get("symbol"),
        "name": first.get("name"),
        "portfolio_id": depot,
        "portfolio": portfolio_scope.label(conn, depot) if portfolio_scope.available(conn) else None,
        "portfolio_name": first.get("portfolio_name"),
        "state": _state(shares, closed_by),
        "shares": round(shares, 6),
        "cost_basis_local": round(remaining, 2),
        "cost_basis_currency": next(iter(currencies)) if len(currencies) == 1 else None,
        "events": events,
        "counts": counts,
        "first_decision": first_decision or {"date": None, "kind": None},
        "first_position_date": first_opening,
        "opening_takeover": opening,
        "strategy_at_first_position": _strategy_at(strategies, first_opening),
        "thesis": _thesis_of(events),
        "data_gaps": sorted(set(_gaps(events) + gaps)),
    }
    if since_day:
        out["shares_at_window_start"] = round(shares_at_start or 0.0, 6)
    return out


def decision_sequences(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                       until: Optional[str] = None, limit: Optional[int] = 500, security_id: Optional[int] = None) -> list[dict[str, Any]]:
    """One reconstructable decision sequence per security and depot, ordered by symbol.

    Read-only: every (depot, security) is replayed over its complete stored history up to ``until`` and each reported step is put next
    to the analysis case and the strategy facts that were available on that day.  ``since`` selects the reported events (a position
    held at the start of the window is reported even without an event in it); ``limit`` is the maximum number of securities (sequences)
    reported, never a cut of the history.
    """
    with _scoped(conn, portfolio_id):
        rows = portfolio_history.transactions(conn, security_id, limit=None)
    since_day, until_day = _day(since), _day(until)
    grouped: dict[tuple[Optional[int], int], list[dict[str, Any]]] = {}
    undated: dict[tuple[Optional[int], int], int] = {}
    for row in rows:
        sid = row.get("security_id")
        if sid is None:
            continue
        key = (row.get("portfolio_id"), int(sid))
        day = _day(row.get("transaction_date"))
        if day is None:
            undated[key] = undated.get(key, 0) + 1
            continue
        if until_day and day > until_day:
            continue  # no look-ahead: the replay stops at the end of the window
        grouped.setdefault(key, []).append(row)
    out: list[dict[str, Any]] = []
    for (depot, sid), txns in grouped.items():
        txns.sort(key=lambda r: (str(r.get("transaction_date") or ""), int(r.get("id") or 0)))
        sequence = _sequence(conn, depot, sid, txns, since_day, undated.get((depot, sid), 0))
        if sequence is not None:
            out.append(sequence)
    out.sort(key=lambda r: (str(r.get("symbol") or ""), str(r.get("portfolio") or "")))
    return out if limit is None else out[: max(0, int(limit))]


def _thesis_of(events: list[dict[str, Any]]) -> dict[str, Any]:
    """The investment thesis behind the sequence, or the transparent reason why there is none."""
    assignable = [e for e in events if e["recommendation"].get("assignable")]
    if not assignable:
        return {"status": UNASSIGNABLE, "reason": (events[0]["recommendation"].get("reason") if events else T("keine Transaktion im Zeitraum")),
                "case_id": None}
    first = assignable[0]
    case = first["recommendation"]["case"]
    later = [e["recommendation"]["case"]["id"] for e in assignable[1:] if e["recommendation"].get("case")]
    return {"status": "zugeordnet", "reason": first["recommendation"].get("reason"), "case_id": case.get("id"),
            "as_of": case.get("as_of"), "engine_action": case.get("engine_action"), "action": case.get("action"),
            "later_case_ids": sorted({c for c in later if c != case.get("id")}),
            "unassignable_events": sum(1 for e in events if not e["recommendation"].get("assignable"))}


def _gaps(events: list[dict[str, Any]]) -> list[str]:
    """The historical data gaps of the sequence, stated instead of being filled."""
    gaps: list[str] = []
    unassignable = sum(1 for e in events if not e["recommendation"].get("assignable"))
    if unassignable:
        gaps.append(T("{0} von {1} Entscheidungen ohne vorhergehende Analyse", unassignable, len(events)))
    if any(e["amount_eur"].get("amount_eur") is None for e in events if e.get("amount") is not None):
        gaps.append(T("mindestens eine Transaktion ohne belastbaren EUR-Kurs (fx_rates-Lücke)"))
    if events and not any(e["strategy"].get("assignment") for e in events):
        gaps.append(T("keine Strategiezuordnung zum Entscheidungszeitpunkt"))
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


def _evidence(case: Optional[dict[str, Any]]) -> dict[str, Any]:
    """The evidence catalogue a case stored with its result (``{"fundamental:roe_pct": "roe_pct = 12.3", ...}``); empty without one."""
    result = (case or {}).get("result")
    catalogue = result.get("evidence") if isinstance(result, dict) else None
    return catalogue if isinstance(catalogue, dict) else {}


def _evidence_keys(text: Any) -> list[str]:
    """The evidence keys an assumption rests on, in the order they appear in its text."""
    keys: list[str] = []
    for key in EVIDENCE_KEY.findall(str(text or "")):
        if key not in keys:
            keys.append(key)
    return keys


def _finished_cases(conn: sqlite3.Connection, security_id: int, portfolio_id: Optional[int] = None) -> list[dict[str, Any]]:
    """The finished analysis cases of one security that fit the depot, oldest first: the original thesis first, the revaluations after it."""
    cases = [c for c in analysis_store.list_cases(conn, security_id, limit=200)
             if c.get("status") in thesis_monitor.FINISHED and _fits_depot(c, portfolio_id)]
    cases.sort(key=lambda c: (str(c.get("as_of") or ""), int(c.get("id") or 0)))
    return [analysis_store.get_case(conn, int(case["id"]), steps=False) or case for case in cases]


def _assumption_status(assumption: Any, original: dict[str, Any], latest: Optional[dict[str, Any]]) -> dict[str, Any]:
    """An assumption of the original thesis, with the evidence it names in the original and the newest stand side by side.

    An assumption is never reported as confirmed or refuted: an unbacked assumption (no evidence key) has nothing to check, and for a
    backed one there is no evidence history with a rule that decides it (a changed value is not a refutation).  ``status`` therefore is
    always ``nicht ueberpruefbar``; ``reason`` says why, ``evidence`` shows the stored values so a reader can judge them.
    """
    keys = _evidence_keys(assumption)
    values: list[dict[str, Any]] = []
    missing: list[str] = []
    if not keys:
        reason = T("unbelegte Annahme: kein Belegschlüssel genannt")
    elif latest is None:
        reason = T("kein späterer Analysestand")
    else:
        values = [{"key": key, "original": original.get(key), "latest": latest.get(key)} for key in keys]
        missing = [key for key in keys if key not in original or key not in latest]
        reason = (T("Belegschlüssel ohne gespeicherten Wert in einem der Stände") if missing
                  else T("Belegwerte beider Stände gegenübergestellt; eine Prüfregel für Bestätigung oder Widerlegung existiert nicht"))
    return {"assumption": assumption, "evidence_keys": keys, "status": ASSUMPTION_STATUS, "reason": reason,
            "evidence": values, "missing_keys": missing}


def _traded_security_ids(conn: sqlite3.Connection) -> set[int]:
    """The securities the transactions of the current portfolio context refer to (the securities a review is about)."""
    return {int(row["security_id"]) for row in conn.execute("SELECT DISTINCT security_id FROM transactions WHERE security_id IS NOT NULL")}


def _securities(conn: sqlite3.Connection, scope: set[int]) -> list[tuple[int, Optional[str], Optional[str]]]:
    """The securities to look at (id, symbol, name), ordered by symbol."""
    return [(int(row["id"]), row["symbol"], row["name"]) for row in conn.execute("SELECT id, symbol, name FROM security ORDER BY symbol, id")
            if int(row["id"]) in scope]


def thesis_development(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                       until: Optional[str] = None, limit: Optional[int] = 500, security_id: Optional[int] = None) -> list[dict[str, Any]]:
    """IR03: how the thesis of each traded security developed from its original analysis stand (read-only).

    Per security with transactions in the depot (or the whole book): the original thesis (oldest finished case of that depot or
    depot-neutral), the revaluations after it, the changes in the stored fingerprint against that original stand and its assumptions
    with the stored evidence side by side.  The reference is the newest revaluation; without one, today's fingerprint -- unless
    ``until`` lies in the past (that would be a look-ahead).  Missing historical stands are reported as data gaps, never filled.
    ``limit`` is the maximum number of securities.
    """
    today = date.today().isoformat()
    out: list[dict[str, Any]] = []
    with _scoped(conn, portfolio_id):
        securities = _securities(conn, _traded_security_ids(conn))
        if security_id is not None:
            securities = [s for s in securities if s[0] == int(security_id)]
        for sid, symbol, name in (securities if limit is None else securities[: max(0, int(limit))]):
            cases = _finished_cases(conn, sid, portfolio_id)
            if since:
                cases = [c for c in cases if str(c.get("as_of") or "") >= since]
            if until:
                cases = [c for c in cases if str(c.get("as_of") or "") <= until]
            gaps: list[str] = []
            if not cases:
                gaps.append(T("kein abgeschlossener Analysefall: keine urspruengliche These vorhanden"))
                out.append({"security_id": sid, "symbol": symbol, "name": name, "status": "keine_these",
                            "original": None, "revaluations": [], "assumptions": [], "changes": [], "data_gaps": gaps})
                continue
            original = cases[0]
            original_fp = original.get("fingerprint") or {}
            if not original_fp:
                gaps.append(T("der urspruengliche Fall hat keinen Fingerprint: Aenderungen nicht vergleichbar"))
            if not original.get("result"):
                gaps.append(T("der urspruengliche Fall hat kein Ergebnis (result_json): These nicht lesbar"))
            later = cases[1:]
            if not later:
                gaps.append(T("kein Zwischenstand: nur der urspruengliche Stand ist vorhanden"))
            stands = [s for s in ((c.get("fingerprint") or {}) for c in later) if s]
            assumptions = [_assumption_status(a, _evidence(original), _evidence(later[-1]) if later else None)
                           for a in (_hypothesis(original).get("assumptions") or [])]
            if stands:
                reference: Optional[dict[str, Any]] = stands[-1]
            elif until is None or until >= today:
                try:
                    reference = viper_reasoning.current_fingerprint(conn, sid)
                except sqlite3.Error as exc:  # an incomplete database: the comparison is not possible, and that is said
                    reference = None
                    gaps.append(T("heutiger Stand nicht lesbar ({0}): kein Vergleich mit dem urspruenglichen Stand", exc))
            else:
                reference = None
                gaps.append(T("kein Stand bis {0}: ein Vergleich mit dem heutigen Stand wäre ein Vorgriff", until))
            out.append({
                "security_id": sid, "symbol": symbol, "name": name,
                "status": thesis_monitor.classify(original_fp, reference) if reference is not None else "kein_vergleichsstand",
                "original": _stand(original, "urspruengliche These"),
                "revaluations": [_stand(c, T("Neubewertung")) for c in later],
                "assumptions": assumptions,
                "changes": thesis_monitor.changes(original_fp, reference) if reference is not None else [],
                "portfolio_suitability": _suitability(original, later),
                "data_gaps": gaps,
            })
    return out


def _stand(case: dict[str, Any], role: str) -> dict[str, Any]:
    """One analysis stand as it is stored: when it was made, what it concluded and what it assumed."""
    hypothesis = _hypothesis(case)
    review_block = (case.get("result") or {}).get("review") if isinstance(case.get("result"), dict) else None
    return {
        "role": role, "case_id": case.get("id"), "as_of": case.get("as_of"), "data_as_of": case.get("data_as_of"),
        "status": case.get("status"), "question": case.get("question"), "supersedes_id": case.get("supersedes_id"),
        "portfolio_id": case.get("portfolio_id"),
        "engine_action": case.get("engine_action"), "proposed_action": (review_block or {}).get("action") or case.get("action"),
        "thesis": hypothesis.get("thesis"), "counter_thesis": hypothesis.get("counter_thesis"),
        "assumptions": list(hypothesis.get("assumptions") or []),
        "data_gaps": list(hypothesis.get("data_gaps") or []),
        "has_fingerprint": bool(case.get("fingerprint")),
    }


def _suitability(original: dict[str, Any], later: list[dict[str, Any]]) -> dict[str, Any]:
    """Whether the portfolio suitability of the security changed against the original stand (the stored proposal ``action`` of the
    cases, else the engine action)."""
    original_action = original.get("action") or original.get("engine_action")
    actions = [(c.get("id"), c.get("action") or c.get("engine_action")) for c in later]
    changed = [(case_id, action) for case_id, action in actions if action and action != original_action]
    return {"original_action": original_action, "changed": bool(changed), "changes": changed,
            "note": (T("Portfolio-Eignung hat sich gegenueber dem urspruenglichen Stand geaendert") if changed
                     else T("keine andere Handlungsempfehlung als im urspruenglichen Stand") if actions
                     else T("kein spaeterer Stand: nicht ueberpruefbar"))}


def _analysis_link(case_id: Any) -> str:
    """The route of one intelligence case (``#/analysis/<case id>``), or the intelligence overview without a case."""
    return f"#/analysis/{case_id}" if case_id is not None else "#/intelligence"


def review(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
           until: Optional[str] = None, limit: Optional[int] = 500, security_id: Optional[int] = None) -> dict[str, Any]:
    """The IR02 view: the reconstructed decision sequences of one depot, the whole book or one security, with the recommendation/decision
    split.  The thesis development, performance and decision quality are blocks of the cockpit (``review_cockpit``), not repeated here."""
    sequences = decision_sequences(conn, portfolio_id, since=since, until=until, limit=limit, security_id=security_id)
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
        "security_id": security_id,
        "securities": len(sequences),
        "sequences": sequences,
        "deviations": deviations,
        "unassignable": unassignable,
        "data_gaps": sorted({g for s in sequences for g in s["data_gaps"]}),
        "links": [{"security_id": s["security_id"], "symbol": s["symbol"], "case_id": s["thesis"].get("case_id"),
                   "analysis": _analysis_link(s["thesis"].get("case_id"))} for s in sequences if s["thesis"].get("case_id")],
    }


# --- IR04: Performance- und Beitragsanalyse -------------------------------------------------

# the strategy buckets the contribution analysis is split by; everything else stays "nicht_zugeordnet"
STRATEGY_BUCKETS = ("long_term", "swing")
NO_SECTOR = "nicht zugeordnet"


def _strategy_bucket(strategy: dict[str, Any]) -> str:
    """The long-term/swing bucket of a position, taken from the strategy assignment in force when it was opened."""
    assignment = strategy.get("assignment") or {}
    value = str(assignment.get("strategy_type") or "").strip().lower()
    return value if value in STRATEGY_BUCKETS else "nicht_zugeordnet"


def _stored_position(conn: sqlite3.Connection, portfolio_id: Optional[int], security_id: int) -> Optional[dict[str, Any]]:
    """The stored position accounting of exactly one (depot, security) -- never the sum over depots."""
    if portfolio_scope.available(conn) and portfolio_id is not None:
        row = conn.execute("SELECT realized_gain, currency, remaining_cost_basis, last_transaction_at FROM main.portfolio_position "
                           "WHERE portfolio_id = ? AND security_id = ?", (int(portfolio_id), int(security_id))).fetchone()
    else:
        row = conn.execute("SELECT realized_gain, currency, remaining_cost_basis, last_transaction_at FROM positions WHERE security_id = ?",
                           (int(security_id),)).fetchone()
    return dict(row) if row is not None else None


def _realized(position: Optional[dict[str, Any]], until: Optional[str]) -> tuple[Optional[float], Optional[float], Optional[str], Optional[str]]:
    """``(realized EUR, realized local, currency, data gap)`` from the stored position.

    The stored realized gain is the broker's value in the position currency.  It is used in EUR only when it is stored in EUR and does not
    contain transactions after ``until``; a value in another currency is not converted, because that needs the historical rate of every sale."""
    if position is None:
        return None, None, None, T("keine gespeicherte Position: realisierter Gewinn nicht belegbar")
    value, currency = _num(position.get("realized_gain")), (position.get("currency") or "EUR")
    if until and (_day(position.get("last_transaction_at")) or "") > until:
        return None, value, currency, T("gespeicherter realisierter Gewinn enthält Transaktionen nach {0}: für den Zeitraum nicht belegbar", until)
    if str(currency).strip().upper() != "EUR":
        return None, value, currency, (T("realisierter Gewinn nur in {0} gespeichert: ohne historischen Kurs je Verkauf keine belastbare EUR-Umrechnung", currency))
    return value, value, currency, None


def _sector_layers() -> tuple[Any, Optional[str]]:
    """The sector map of ``sector_assignment`` (the source of the sector overview and the sector guard), or the reason it is unavailable."""
    import sector_assignment

    try:
        return sector_assignment.read_layers(), None
    except (OSError, ValueError, sector_assignment.SectorMapError) as exc:
        return None, f"Sektorzuordnung nicht lesbar: {exc}"[:200]


def _sector_of(conn: sqlite3.Connection, security_id: int, layers: Any, index: Any) -> Optional[str]:
    import sector_assignment

    if layers is None:
        return None
    try:
        key = sector_assignment.listing_key(conn, security_id, index)
    except sqlite3.Error:
        return None
    return sector_assignment.resolve(layers, key)["sector"]


def _previous_day(day: str) -> str:
    return (date.fromisoformat(day) - timedelta(days=1)).isoformat()


def _fx_effect(shares: float, cost_local: Optional[float], cost_currency: Optional[str], cost_eur: Optional[float], value_eur: Optional[float],
               close: Optional[float], price_currency: Optional[str]) -> tuple[Optional[float], str]:
    """The currency effect of the open remainder of a position, or why it cannot be determined.

    Average-cost model: the cost basis in EUR (each purchase at its historical ECB rate) divided by the cost basis in the trading currency
    is the average entry rate.  The currency effect is the EUR market value less the market value in trading currency at that entry rate;
    it is zero when the rate did not move.  Realized parts have no lot history, so they are not decomposed."""
    if shares <= EPSILON:
        return None, T("keine offene Restposition: realisierte Währungseffekte ohne Lot-Historie nicht zerlegbar")
    if not cost_currency or not price_currency:
        return None, T("Handels- oder Transaktionswährung unbekannt (oder gemischt): Währungseffekt nicht bestimmbar")
    if cost_currency.upper() == "EUR" and price_currency.upper() == "EUR":
        return 0.0, T("Position in EUR gekauft und bewertet: kein Währungseffekt")
    if cost_currency != price_currency:
        return None, T("Kauf in {0}, Kurs in {1}: Währungseffekt nicht belastbar bestimmbar", cost_currency, price_currency)
    if not cost_local or cost_eur is None or value_eur is None or close is None:
        return None, T("Kostenbasis oder Marktwert in EUR fehlt (Kurs- oder FX-Lücke): Währungseffekt nicht bestimmbar")
    return (round(value_eur - shares * close * cost_eur / cost_local, 2),
            T("offene Restposition: EUR-Marktwert abzüglich Marktwert in Handelswährung zum durchschnittlichen Einstiegskurs (Kostenbasis EUR / Kostenbasis Handelswährung)"))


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


def _position_performance(conn: sqlite3.Connection, seq: dict[str, Any], since: Optional[str], end: str, layers: Any, index: Any,
                          start_at_close: bool = False) -> dict[str, Any]:
    """IR04 for one (depot, security): the depot history of exactly this position (``portfolio_history.portfolio_history``) and its
    :func:`portfolio_history.performance` -- the figures of the depot performance, not a second calculation."""
    sid, depot = int(seq["security_id"]), seq.get("portfolio_id")
    gaps = list(seq.get("data_gaps") or [])
    history = portfolio_history.portfolio_history(conn, end, security_id=sid, portfolio_id=depot)
    points = [p for p in history["points"] if p["date"] <= end]
    decision_day = seq.get("first_position_date")
    perf = None
    if points and decision_day:
        if since and (since > decision_day or (start_at_close and since == decision_day)):
            start, series = since, points
        else:  # from before the first purchase: the purchase itself (with fees and taxes) is the first flow of the result
            start = _previous_day(decision_day)
            series = [{"date": start, "market_value_eur": 0.0, "invested_eur": 0.0, "flow_eur": 0.0, "dividends_eur": 0.0, "positions": 0}] + points
        perf = portfolio_history.performance(series, start, end)
        if not perf.get("available"):
            gaps.append(T("Ergebnis nicht berechenbar: {0}", perf.get('reason')))
    last = points[-1] if points else {}
    shares = float(seq.get("shares") or 0.0)
    value_eur = last.get("market_value_eur") if shares > EPSILON else 0.0
    cost_eur = last.get("invested_eur") if shares > EPSILON else 0.0
    if shares > EPSILON and cost_eur is None:
        gaps.append(T("Kostenbasis in EUR unbekannt: mindestens ein Kauf ohne EUR-Kurs am Transaktionstag"))
    unrealized = round(value_eur - cost_eur, 2) if value_eur is not None and cost_eur is not None else None
    position = _stored_position(conn, depot, sid)
    realized, realized_local, realized_currency, realized_gap = _realized(position, None if end >= date.today().isoformat() else end)
    if realized_gap:
        gaps.append(realized_gap)

    prices = portfolio_history.price_history(conn, sid)
    bars = [b for b in prices["bars"] if str(b.get("trade_date") or "")[:10] <= end and _num(b.get("close")) is not None]
    closes = [float(b["close"]) for b in bars]
    if not bars:
        gaps.append(T("keine Kursreihe für das Wertpapier (Entwicklung nicht berechenbar)"))
    window_start = max(filter(None, (decision_day, since)), default=None)
    window = [float(b["close"]) for b in bars if window_start is None or str(b["trade_date"])[:10] >= window_start]
    local_return = trading_analytics.performance_pct(window, len(window) - 1) if len(window) > 1 else None
    fx_effect, fx_basis = _fx_effect(shares, _num(seq.get("cost_basis_local")), seq.get("cost_basis_currency"), cost_eur, value_eur,
                                     closes[-1] if closes else None, prices.get("currency"))
    strategy = seq.get("strategy_at_first_position") or {}
    return {
        "security_id": sid, "symbol": seq.get("symbol"), "portfolio": seq.get("portfolio"), "portfolio_id": depot,
        "quote_currency": prices["currencies"][0] if len(prices["currencies"]) == 1 else None,
        "sector": _sector_of(conn, sid, layers, index) or NO_SECTOR, "strategy_bucket": _strategy_bucket(strategy),
        "strategy_type": (strategy.get("assignment") or {}).get("strategy_type"),
        "decision_date": decision_day, "state": seq.get("state"), "shares": seq.get("shares"),
        "price_return_pct_local": None if local_return is None else round(local_return, 4),
        "drawdown_52w_pct": trading_analytics.drawdown_52w_pct(closes) if closes else None,
        "annualized_volatility_pct": trading_analytics.annualized_volatility_pct(closes) if closes else None,
        "twr_pct": perf.get("twr_pct") if perf and perf.get("available") else None,
        "result_eur": perf.get("result_eur") if perf and perf.get("available") else None,
        "result_period": {"start": perf.get("start"), "end": perf.get("end")} if perf else None,
        "market_value_eur": value_eur, "cost_basis_eur": cost_eur, "unrealized_eur": unrealized,
        "realized_eur": realized, "realized_local": realized_local, "realized_currency": realized_currency,
        "dividends_eur": perf.get("dividends_eur") if perf and perf.get("available") else None,
        "fx_effect_eur": fx_effect, "fx_effect_basis": fx_basis,
        "data_gaps": sorted(set(gaps)),
    }


def performance_attribution(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                            until: Optional[str] = None, limit: Optional[int] = 500,
                            sequences: Optional[list[dict[str, Any]]] = None, security_id: Optional[int] = None,
                            start_at_close: bool = False) -> dict[str, Any]:
    """IR04: the development of each investment since its first purchase (or since ``since``), the realized/unrealized result, the net
    dividends and the currency effect of the open remainder, and the contribution per position, sector and strategy - long-term and swing
    separately.

    Every figure comes from the existing calculations: the depot history of the position (``portfolio_history.portfolio_history`` with its
    cash-flow definition including fees and taxes, the split-adjusted average-cost replay, daily valuation with the ECB rate of the day and
    transactions on days without a price bar), :func:`portfolio_history.performance`, the stored realized gain of the (depot, security),
    ``trading_analytics`` and the sector map of ``sector_assignment``.  Nothing is valued with information from after ``until``; what cannot
    be determined is ``None`` with the reason in ``data_gaps``.
    """
    if sequences is None:
        sequences = decision_sequences(conn, portfolio_id, since=since, until=until, limit=limit, security_id=security_id)
    end = until or date.today().isoformat()
    layers, sector_gap = _sector_layers()
    try:
        index = security_aliases.load_alias_index(conn)
    except sqlite3.Error:
        index = None
    with _scoped(conn, portfolio_id):
        rows = [_position_performance(conn, seq, since, end, layers, index, start_at_close) for seq in sequences]
    by_strategy: dict[str, list[dict[str, Any]]] = {bucket: [] for bucket in STRATEGY_BUCKETS}
    by_strategy["nicht_zugeordnet"] = []
    for row in rows:
        by_strategy[row["strategy_bucket"]].append(row)

    def total(items: list[dict[str, Any]], field: str) -> Optional[float]:
        values = [r[field] for r in items if r[field] is not None]
        return round(sum(values), 2) if values else None

    gaps = sorted({g for row in rows for g in row["data_gaps"]} | ({sector_gap} if sector_gap else set()))
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "portfolio_id": portfolio_id,
        "portfolio": portfolio_scope.label(conn, portfolio_id) if portfolio_scope.available(conn) else None,
        "until": until, "securities": len(rows),
        "positions": rows,
        "by_sector": _contribution(rows, "sector"),
        "by_strategy": {bucket: _contribution(items, "strategy_bucket") for bucket, items in by_strategy.items()},
        "by_strategy_summary": {bucket: {"positions": len(items), "result_eur": total(items, "result_eur"),
                                         "realized_eur": total(items, "realized_eur"), "dividends_eur": total(items, "dividends_eur"),
                                         "unknown": sum(1 for r in items if r["result_eur"] is None)}
                                for bucket, items in by_strategy.items()},
        "basis": T("Ergebnis und TWR je Position aus der Depot-Historie dieser Position (Zahlungsströme inkl. Gebühren und Steuern, Fremdwährung zum EZB-Kurs des Transaktionstags, Bewertung mit dem EZB-Kurs des Tages); realisiert = gespeicherter Wert der Position, nur in EUR; unrealisiert = Marktwert minus Kostenbasis in EUR"),
        "data_gaps": gaps,
    }


# --- IR05: Entscheidungsqualität -------------------------------------------------

# the criteria a decision is looked at; each one is answered from stored data only, never summed into a score
QUALITY_CRITERIA = ("vorhandene_analyse", "bewertungslage", "strategiezuordnung", "kampagnenstatus",
                    "abweichung_zu_empfehlung", "thesenbelege")

# a pattern is reported as recurring from this many decisions on
MIN_PATTERN_DECISIONS = 3

# the deviation values that mean the decision went against the stored recommendation
AGAINST_RECOMMENDATION = ("abweichung_zu_empfehlung", AGAINST)


def _criterion(name: str, status: str, beleg: dict[str, Any]) -> dict[str, Any]:
    """One answerable criterion of a decision with the stored evidence behind it (``erfuellt`` / ``nicht_erfuellt`` / ``nicht_pruefbar``)."""
    return {"criterion": name, "status": status, "beleg": beleg}


def _criteria_of(event: dict[str, Any], thesis: dict[str, Any]) -> list[dict[str, Any]]:
    """The criteria of one decision, answered against the information that was available on the decision day."""
    rec = event.get("recommendation") or {}
    rec_case = rec.get("case") or {}
    strategy = event.get("strategy") or {}
    deviation = event.get("deviation")
    fp = rec_case.get("basis") or _fingerprint_state(None)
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
                   {"case_id": rec_case.get("id"), "status": rec_case.get("status"), "as_of": rec_case.get("as_of"),
                    "days_before": rec_case.get("days_before"), "reason": rec.get("reason")}),
        _criterion("bewertungslage", bewertung, fp),
        _criterion("strategiezuordnung", "erfuellt" if assignment else "nicht_erfuellt",
                   {"assignment_id": (assignment or {}).get("id"), "strategy_type": (assignment or {}).get("strategy_type"),
                    "effective_from": (assignment or {}).get("effective_from")}),
        _criterion("kampagnenstatus", "nicht_zutreffbar" if campaign is None else "erfuellt",
                   {"campaign_id": (campaign or {}).get("id"), "status": (campaign or {}).get("status"),
                    "opened_at": (campaign or {}).get("opened_at"), "events": strategy.get("campaign_events") or 0}),
        _criterion("abweichung_zu_empfehlung", abweichung,
                   {"deviation": deviation, "engine_action": rec_case.get("engine_action"),
                    "decision_kind": event.get("kind"), "transaction_id": event.get("transaction_id")}),
        _criterion("thesenbelege", "erfuellt" if thesis.get("status") == "zugeordnet" else "nicht_erfuellt",
                   {"thesis_status": thesis.get("status"), "case_id": thesis.get("case_id"),
                    "reason": thesis.get("reason")}),
    ]


def decision_quality(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                     until: Optional[str] = None, limit: Optional[int] = 500,
                     sequences: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """IR05: the decision quality of each reconstructable decision, kept strictly separate from the later financial result.

    Per decision: whether it was traceable against the information available at the time (finished analysis, valuation stand, strategy
    assignment, campaign status), how the analysis, the engine recommendation and the actual transaction relate to each other, and
    the data gaps that make a criterion unanswerable. No quality score, no overall rating, no strategy change.  The case facts come
    from the sequence (``recommendation.case.basis``); no case is read a second time.
    """
    sequences = decision_sequences(conn, portfolio_id, since=since, until=until, limit=limit) if sequences is None else list(sequences)
    out: list[dict[str, Any]] = []
    for sequence in sequences:
        thesis = sequence.get("thesis") or {}
        for event in sequence["events"]:
            if event.get("kind") not in POSITION_KINDS:
                continue
            out.append({
                "security_id": sequence.get("security_id"), "symbol": sequence.get("symbol"), "portfolio": sequence.get("portfolio"),
                "portfolio_id": sequence.get("portfolio_id"), "state": sequence.get("state"),
                "date": event.get("date"), "kind": event.get("kind"), "transaction_id": event.get("transaction_id"),
                "shares": event.get("shares"), "deviation": event.get("deviation"),
                "engine_action": ((event.get("recommendation") or {}).get("case") or {}).get("engine_action"),
                "criteria": _criteria_of(event, thesis),
            })
    return sorted(out, key=lambda r: (str(r.get("date") or ""), str(r.get("symbol") or "")))


def _pattern(pattern: str, beschreibung: str, matches: list[dict[str, Any]]) -> dict[str, Any]:
    """One recurring observation with its evidence timestamps - an observation, not a judgement."""
    dates = sorted(str(m.get("date")) for m in matches if m.get("date"))
    return {"pattern": pattern, "beschreibung": beschreibung, "anzahl": len(matches),
            "wiederkehrend": len(matches) >= MIN_PATTERN_DECISIONS,
            "von_bis": [dates[0], dates[-1]] if dates else None, "belege": matches}


def recurring_patterns(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                       until: Optional[str] = None, limit: Optional[int] = 500,
                       sequences: Optional[list[dict[str, Any]]] = None, decisions: Optional[list[dict[str, Any]]] = None,
                       theses: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """Observations that occur in several decisions, each with the decisions it was observed in (no score, no strategy change).

    ``decisions`` / ``theses`` are already computed IR05/IR03 results of the same call; they are computed only when not passed."""
    if decisions is None:
        decisions = decision_quality(conn, portfolio_id, since=since, until=until, limit=limit, sequences=sequences)
    if theses is None:
        theses = thesis_development(conn, portfolio_id, since=since, until=until, limit=limit)

    def evidence(decision: dict[str, Any]) -> dict[str, Any]:
        # a reference to the decision (its full facts are in the decision sequence), not a copy
        return {"date": decision.get("date"), "symbol": decision.get("symbol"), "transaction_id": decision.get("transaction_id")}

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
        collect("kauf_gegen_empfehlung", T("Kaeufe, die gegen die gespeicherte Handlungsempfehlung liefen"),
                lambda d: buys(d) and d.get("deviation") in AGAINST_RECOMMENDATION),
        collect("verkauf_gegen_empfehlung", T("Verkaeufe, die gegen die gespeicherte Handlungsempfehlung liefen"),
                lambda d: sells(d) and d.get("deviation") in AGAINST_RECOMMENDATION),
        collect("entscheidung_ohne_vorhergehende_analyse", T("Entscheidungen ohne zuordenbare abgeschlossene Analyse vor dem Entscheidungstag"),
                lambda d: criterion(d, "vorhandene_analyse").get("status") == "nicht_erfuellt"),
        collect("kauf_ohne_strategiezuordnung", T("Kaeufe ohne Strategiezuordnung zum Entscheidungszeitpunkt"),
                lambda d: buys(d) and criterion(d, "strategiezuordnung").get("status") == "nicht_erfuellt"),
        collect("empfehlung_umgesetzt", T("Entscheidungen, die der Handlungsempfehlung entsprachen"),
                lambda d: d.get("deviation") == "empfehlung_umgesetzt"),
    ]
    ohne_beleg = [{"symbol": row.get("symbol"), "case_id": (row.get("original") or {}).get("case_id"),
                   "assumption": a.get("assumption"), "status": a.get("status")}
                  for row in theses for a in (row.get("assumptions") or []) if not a.get("evidence_keys")]
    if ohne_beleg:
        patterns.append(_pattern("annahme_ohne_evidenzschluessel", T("Annahmen der These ohne benannten Belegschluessel (unbelegt)"), ohne_beleg))
    return [p for p in patterns if p is not None]


def decision_quality_review(conn: sqlite3.Connection, portfolio_id: Optional[int] = None, *, since: Optional[str] = None,
                            until: Optional[str] = None, limit: Optional[int] = 500,
                            sequences: Optional[list[dict[str, Any]]] = None,
                            theses: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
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
        "patterns": recurring_patterns(conn, portfolio_id, since=since, until=until, limit=limit, sequences=sequences,
                                       decisions=decisions, theses=theses),
        "data_gaps": sorted({g for d in decisions for g in (d.get("data_gaps") or [])}),
        "note": T("Entscheidungsqualität ist strikt getrennt vom spaeteren finanziellen Ergebnis; es wird kein Qualitaetsscore und keine Gesamtbewertung gebildet."),
    }


def _default_db() -> str:
    import runtime_paths

    return str(runtime_paths.default_db_path())


def main() -> int:
    parser = argparse.ArgumentParser(description="IR02/IR03: historische Investmententscheidungen und Thesenentwicklung je Wertpapier und Depot (read-only)")
    parser.add_argument("--db-path", "--db", dest="db_path", type=str, default=None)
    parser.add_argument("--portfolio-id", type=int, default=None)
    parser.add_argument("--security-id", type=int, default=None)
    parser.add_argument("--since", type=str, default=None)
    parser.add_argument("--until", type=str, default=None)
    parser.add_argument("--limit", type=int, default=500, help="maximale Anzahl Wertpapiere")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    conn = viper_reasoning.readonly(args.db_path or _default_db(), args.portfolio_id)
    try:
        with viper_reasoning.run_memo():
            result = review(conn, args.portfolio_id, since=args.since, until=args.until, limit=args.limit, security_id=args.security_id)
            result["thesis_development"] = thesis_development(conn, args.portfolio_id, since=args.since, until=args.until, limit=args.limit,
                                                              security_id=args.security_id)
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
            print(f"    {event['date']} {event['kind']:<22} {event['shares']:>12} @ {event['price']}  Empfehlung: {case.get('engine_action') or rec.get('reason')} ({event['deviation']})")
    print(f"Thesenentwicklung: {len(result['thesis_development'])} Wertpapiere")
    for row in result["thesis_development"]:
        original = row["original"] or {}
        print(f"  {row['symbol'] or row['security_id']}: {row['status']} - {len(row['revaluations'])} Neubewertung(en), "
              f"{len(row['assumptions'])} Annahme(n), keine davon automatisch bestaetigt oder widerlegt"
              f"{'' if original else T(" (keine These)")}")
        for gap in row["data_gaps"]:
            print(f"    Datenluecke: {gap}")
    print(f"Abweichungen: {result['deviations']}")
    for gap in result["data_gaps"]:
        print(f"  Datenlücke: {gap}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
