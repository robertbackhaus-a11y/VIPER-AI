# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Narrow strategy administration: set or remove the strategy of ONE security in ONE portfolio (the ``set_security_strategy`` MCP action).

The strategy of a security is its active row in ``strategy_assignment`` (dated intervals per security, never overlapping).  This module writes the
assignment and -- only when the caller asks for it explicitly -- the one Swing campaign the change needs (see below).  No watchlist row, position,
promotion record, order or transaction is written.  Every statement is parameterized and the change runs in one atomic transaction
(``BEGIN IMMEDIATE`` .. ``COMMIT``; any error or block rolls everything back, nothing is half done).

Allowed values are ``swing``, ``long_term`` and ``None`` (= remove the active assignment).  ``tactical`` and ``unknown`` exist in the schema but
are not used and are not offered.  The checks run in this order and a block writes nothing::

    1. the security exists   2. the strategy is valid   3. the active strategy already equals the wanted one -> UNCHANGED
    4. an open Swing campaign: leaving Swing needs ``close_campaign`` (else BLOCKED_ACTIVE_CAMPAIGN)
    5. a held security (shares > 0) keeps a strategy: ``None`` is refused (BLOCKED_HELD_REQUIRES_STRATEGY)
    6. a held security that becomes ``swing`` needs an open campaign: ``start_campaign`` (else SWING_CAMPAIGN_REQUIRED)   7. write

Held positions (the former BLOCKED_HELD_POSITION): a held ``swing`` position without an open campaign is a blocking orchestrator issue
(``SWING_CAMPAIGN_UNAVAILABLE``), and an open campaign references the Swing assignment.  The strategy of a held position may change, but only
together with its campaign, using the existing campaign rules -- never a strategy without the campaign it needs, never a campaign left behind:

* ``long_term`` -> ``swing`` (held): the campaign is started on the day of the change with the rule of an explicit campaign start of the import
  (``--campaign-opened-at``, ``transaction_import._plan_campaign``): baseline = the quantity held before that day at its average cost, trades of that
  day are reconciled as events; it must reconcile exactly (delta 0), else nothing is written (CAMPAIGN_INITIALIZATION_REQUIRED).
* ``swing`` -> ``long_term`` with an open campaign: the campaign is closed with the rules of ``Manage-TradingSwingCampaigns.py close`` on the last
  day of the Swing assignment (the day before the change; no close event, no sale is invented).  A campaign opened on or with events from the day of
  the change cannot be closed before it -> BLOCKED_ACTIVE_CAMPAIGN, nothing is written.

Writing: an open-ended assignment that started before today is closed on the day before today and the new one starts today (the history is kept).
An assignment that started today and is not referenced by a campaign is corrected in place (or deleted when the strategy is removed), because the
interval model cannot express "closed before it started".  Anything else that is not a plain history (several active rows, a future-dated or
finite row, a referenced row that would have to change in place) is reported as ``ASSIGNMENT_HISTORY_UNCLEAR`` and nothing is written.

Side effect worth knowing (documented, not hidden): a not held security with ``swing`` becomes an entry candidate of the planner (still simulation
only, no order, no campaign).

With per-portfolio strategies (``portfolio_scope``) the strategy is that of ONE portfolio (``portfolio_id``; none = the default portfolio "Main"):
"held" and "open campaign" are checked in that portfolio, and the same security may have another strategy in another portfolio.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from typing import Any, Iterator, Optional

import portfolio_scope

OPERATION = "set_security_strategy"
STRATEGIES = ("swing", "long_term")  # the values that exist and may be set; None removes the assignment
SOURCE = "manual"  # the value of the existing manual assignments
RATIONALE = "set manually (Watchlist / Portfolio)"
CAMPAIGN_RATIONALE = "started with the strategy change to swing of a held position (explicit start on the day of the change)"
_EPS = 1e-9

# results
STRATEGY_SET = "STRATEGY_SET"
STRATEGY_REMOVED = "STRATEGY_REMOVED"
UNCHANGED = "UNCHANGED"
NOT_FOUND = "NOT_FOUND"
INVALID_IDENTIFIER = "INVALID_IDENTIFIER"
INVALID_STRATEGY = "INVALID_STRATEGY"
BLOCKED_HELD_POSITION = "BLOCKED_HELD_POSITION"  # no longer returned (held positions may change their strategy); kept for old answers
BLOCKED_HELD_REQUIRES_STRATEGY = "BLOCKED_HELD_REQUIRES_STRATEGY"
BLOCKED_ACTIVE_CAMPAIGN = "BLOCKED_ACTIVE_CAMPAIGN"
SWING_CAMPAIGN_REQUIRED = "SWING_CAMPAIGN_REQUIRED"
CAMPAIGN_INITIALIZATION_REQUIRED = "CAMPAIGN_INITIALIZATION_REQUIRED"
ASSIGNMENT_HISTORY_UNCLEAR = "ASSIGNMENT_HISTORY_UNCLEAR"
ERROR = "ERROR"

MESSAGES = {
    STRATEGY_SET: "Strategie gespeichert.",
    STRATEGY_REMOVED: "Strategie entfernt.",
    UNCHANGED: "Die Strategie war bereits so gesetzt.",
    NOT_FOUND: "Wertpapier nicht gefunden.",
    INVALID_IDENTIFIER: "Ungültige security_id.",
    INVALID_STRATEGY: "Ungültige Strategie (erlaubt: swing, long_term oder keine).",
    BLOCKED_HELD_POSITION: "Strategie kann bei einer gehaltenen Position nicht geändert werden.",
    BLOCKED_HELD_REQUIRES_STRATEGY: "Eine gehaltene Position braucht eine Strategie (Swing oder Long-Term); es wurde nichts geändert.",
    BLOCKED_ACTIVE_CAMPAIGN: "Für das Wertpapier läuft eine offene Swing-Kampagne; die Strategie wird nur zusammen mit dem Abschluss der Kampagne geändert. Es wurde nichts geändert.",
    SWING_CAMPAIGN_REQUIRED: "Eine gehaltene Swing-Position braucht eine offene Swing-Kampagne; der Wechsel ist nur zusammen mit dem Start der Kampagne möglich. Es wurde nichts geändert.",
    CAMPAIGN_INITIALIZATION_REQUIRED: "Die Swing-Kampagne lässt sich nicht eindeutig starten; es wurde nichts geändert.",
    ASSIGNMENT_HISTORY_UNCLEAR: "Die Strategie-Historie dieses Wertpapiers ist nicht eindeutig; es wurde nichts geändert.",
}


@contextmanager
def _transaction(conn: sqlite3.Connection) -> Iterator[None]:
    """One atomic write: ``BEGIN IMMEDIATE`` takes the write lock first, any exception rolls back."""
    if conn.in_transaction:
        conn.rollback()
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def _result(result: str, *, changed: bool = False, ok: bool = True, **fields: Any) -> dict[str, Any]:
    out = {"ok": ok, "operation": OPERATION, "result": result, "changed": changed, **fields}
    out.setdefault("message", MESSAGES.get(result, ""))
    return out


def _error(exc: BaseException) -> dict[str, Any]:
    return _result(ERROR, ok=False, error=type(exc).__name__, message=str(exc)[:200])


def check_strategy(strategy: Any) -> Optional[str]:
    """The wanted strategy: ``'swing'``, ``'long_term'`` or ``None`` (remove); raises ``ValueError`` for anything else."""
    if strategy is None:
        return None
    if isinstance(strategy, str):
        text = strategy.strip().lower()
        if text in STRATEGIES:
            return text
        if text in ("", "none", "null"):
            return None
    raise ValueError("strategy must be swing, long_term or null")


def _security(conn: sqlite3.Connection, security_id: int) -> Optional[dict[str, Any]]:
    row = conn.execute("SELECT id, symbol, name FROM security WHERE id = ?", (security_id,)).fetchone()
    return None if row is None else {"security_id": int(row[0]), "symbol": row[1], "name": row[2]}


def _held(conn: sqlite3.Connection, security_id: int) -> bool:
    return conn.execute("SELECT 1 FROM positions WHERE security_id = ? AND shares > 0 LIMIT 1", (security_id,)).fetchone() is not None


def _open_campaign(conn: sqlite3.Connection, security_id: int) -> Optional[tuple[int, str]]:
    """``(id, opened_at)`` of the open Swing campaign of the security (in the portfolio context of ``conn``), or ``None``."""
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'swing_campaign'").fetchone() is None:
        return None
    row = conn.execute("SELECT id, opened_at FROM swing_campaign WHERE security_id = ? AND status = 'open' ORDER BY id LIMIT 1", (security_id,)).fetchone()
    return None if row is None else (int(row[0]), str(row[1]))


def _assignments(conn: sqlite3.Connection, security_id: int) -> list[sqlite3.Row | tuple]:
    return conn.execute("SELECT id, strategy_type, effective_from, effective_to FROM strategy_assignment WHERE security_id = ? ORDER BY effective_from, id", (security_id,)).fetchall()


def _import_api():
    import transaction_import  # sibling module: the campaign start rule of the import (one rule, not a second one)
    return transaction_import


def _campaign_plan(conn: sqlite3.Connection, security_id: int, today: str) -> dict[str, Any]:
    """The campaign a held position needs when it becomes ``swing`` today: the explicit-start rule of the import with the start ``today``."""
    ti = _import_api()
    if not ti._lifecycle_available(conn):
        return {"status": "INITIALIZATION_REQUIRED", "reason": "SWING_LIFECYCLE_SCHEMA_MISSING"}
    return ti._plan_campaign(ti._replay_position(conn, security_id), explicit_date=today, opener_in_file=False, today=today)


def _campaign_close_problem(conn: sqlite3.Connection, campaign: tuple[int, str], yesterday: str) -> Optional[str]:
    """Why the open campaign cannot be closed on ``yesterday`` (the last day of the Swing assignment), or ``None``."""
    if str(campaign[1])[:10] > yesterday:
        return "CAMPAIGN_OPENED_ON_THE_DAY_OF_THE_CHANGE"
    later = conn.execute("SELECT 1 FROM swing_campaign_event WHERE campaign_id = ? AND substr(event_at, 1, 10) > ? LIMIT 1", (campaign[0], yesterday)).fetchone()
    return "CAMPAIGN_EVENTS_ON_THE_DAY_OF_THE_CHANGE" if later is not None else None


def _decide(conn: sqlite3.Connection, security_id: int, wanted: Optional[str], today: str, *, start_campaign: bool,
            close_campaign: bool) -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
    """``(blocking result or None, what to write)`` -- the checks 3 to 6, read-only."""
    info = _security(conn, security_id)
    rows = _assignments(conn, security_id)
    active = [r for r in rows if r[2] <= today and (r[3] is None or r[3] >= today)]
    if len(active) > 1 or any(r[2] > today for r in rows):
        return _result(ASSIGNMENT_HISTORY_UNCLEAR, **info), {}
    current = active[0] if active else None
    current_strategy = current[1] if current else None
    if current_strategy == wanted:
        return _result(UNCHANGED, strategy=wanted, previous_strategy=current_strategy, **info), {}
    held = _held(conn, security_id)
    campaign = _open_campaign(conn, security_id)
    yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    if campaign is not None:
        detail = {"campaign_id": campaign[0], "campaign_opened_at": campaign[1], "held": held, **info}
        if wanted == "swing" or not close_campaign:  # an open campaign belongs to a Swing assignment: leaving Swing closes it, or nothing happens
            return _result(BLOCKED_ACTIVE_CAMPAIGN, requires="close_campaign" if wanted != "swing" else None, **detail), {}
        problem = _campaign_close_problem(conn, campaign, yesterday)
        if problem is not None:
            return _result(BLOCKED_ACTIVE_CAMPAIGN, reason=problem, **detail), {}
    if held and wanted is None:
        return _result(BLOCKED_HELD_REQUIRES_STRATEGY, held=True, **info), {}
    plan = None
    if held and wanted == "swing":
        if not start_campaign:
            return _result(SWING_CAMPAIGN_REQUIRED, held=True, requires="start_campaign", campaign_opened_at=today, **info), {}
        plan = _campaign_plan(conn, security_id, today)
        if plan.get("status") != "CREATE":
            return _result(CAMPAIGN_INITIALIZATION_REQUIRED, held=True, reason=plan.get("reason"), **info), {}
    if current is not None and current[3] is not None:
        return _result(ASSIGNMENT_HISTORY_UNCLEAR, **info), {}  # an assignment that ends in the future
    return None, {"active": current, "previous": current_strategy, "held": held, "plan": plan,
                  "close": campaign if campaign is not None else None, "closed_at": yesterday}


def set_security_strategy(conn: sqlite3.Connection, security_id: Any, strategy: Any, *, today: Optional[str] = None, portfolio_id: Any = None,
                          start_campaign: Any = False, close_campaign: Any = False) -> dict[str, Any]:
    """Set (``swing`` / ``long_term``) or remove (``None``) the strategy of one security in the portfolio ``portfolio_id`` (none = the default
    portfolio).  ``start_campaign`` / ``close_campaign`` confirm the campaign change a held position needs (see the module docstring); without them
    such a change is refused and nothing is written.  Never raises for bad input."""
    try:
        if conn.in_transaction:
            conn.rollback()
        owner = portfolio_scope.strategy_owner(conn, portfolio_scope.parse_portfolio_id(portfolio_id))
        with portfolio_scope.scoped(conn, owner):
            result = _set_security_strategy(conn, security_id, strategy, today=today, owner=owner, start_campaign=start_campaign is True,
                                            close_campaign=close_campaign is True)
        if owner is not None:
            result["portfolio"] = {"id": owner, "name": portfolio_scope.label(conn, owner)}
        return result
    except Exception as exc:  # noqa: BLE001 - every failure is reported
        return _error(exc)


class _Refused(Exception):
    """A check under the write lock refused the change: roll back and answer ``result``."""

    def __init__(self, result: dict[str, Any]):
        super().__init__(result.get("result"))
        self.result = result


def _set_security_strategy(conn: sqlite3.Connection, security_id: Any, strategy: Any, *, today: Optional[str], owner: Optional[int],
                           start_campaign: bool = False, close_campaign: bool = False) -> dict[str, Any]:
    try:
        if isinstance(security_id, bool) or not isinstance(security_id, (int, str)) or not str(security_id).strip().lstrip("-").isdigit():
            return _result(INVALID_IDENTIFIER)
        sid = int(str(security_id).strip())
        if conn.in_transaction:
            conn.rollback()
        if _security(conn, sid) is None:
            return _result(NOT_FOUND, security_id=sid)
        try:
            wanted = check_strategy(strategy)
        except ValueError:
            return _result(INVALID_STRATEGY, security_id=sid)
        day = today or date.today().isoformat()
        flags = {"start_campaign": start_campaign, "close_campaign": close_campaign}
        blocked, _todo = _decide(conn, sid, wanted, day, **flags)  # a cheap check without the write lock first
        if blocked is not None:
            return blocked
        extra: dict[str, Any] = {}
        try:
            with _transaction(conn):
                blocked, todo = _decide(conn, sid, wanted, day, **flags)  # the same checks again under the write lock
                if blocked is not None:
                    return blocked
                info = _security(conn, sid)
                assignment_id = _write(conn, sid, todo["active"], wanted, day, owner)
                if todo["close"] is not None:
                    extra["campaign_closed"] = _close_campaign(conn, todo["close"], todo["closed_at"])
                if todo["plan"] is not None:
                    extra["campaign_started"] = _start_campaign(conn, sid, todo["plan"], assignment_id, owner)
        except HistoryUnclear:
            return _result(ASSIGNMENT_HISTORY_UNCLEAR, security_id=sid)  # the transaction was rolled back
        except _Refused as refused:
            return refused.result  # the transaction was rolled back
        return _result(STRATEGY_SET if wanted else STRATEGY_REMOVED, changed=True, strategy=wanted, previous_strategy=todo["previous"],
                       effective_from=day if wanted else None, held=todo["held"], **extra, **info)
    except Exception as exc:  # noqa: BLE001 - every failure is reported, the transaction rolled back
        return _error(exc)


class HistoryUnclear(Exception):
    """The assignment cannot be changed without rewriting history."""


def _write(conn: sqlite3.Connection, security_id: int, active: Optional[tuple], wanted: Optional[str], today: str, owner: Optional[int] = None) -> Optional[int]:
    """Write the assignment change; answers the id of the assignment active from ``today`` (``None`` when the strategy is removed)."""
    # the reads go through the portfolio context of the connection; the writes name the main table (a TEMP view of the context is read-only)
    yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    if active is not None and active[2] == today:  # started today: correct in place (or delete), unless a campaign refers to it
        if conn.execute("SELECT 1 FROM swing_campaign WHERE strategy_assignment_id = ? LIMIT 1", (active[0],)).fetchone() is not None:
            raise HistoryUnclear("the assignment of today is referenced by a campaign")
        if wanted is None:
            conn.execute("DELETE FROM main.strategy_assignment WHERE id = ?", (active[0],))
            return None
        conn.execute("UPDATE main.strategy_assignment SET strategy_type = ?, source = ?, rationale = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (wanted, SOURCE, RATIONALE, active[0]))
        return int(active[0])
    if active is not None:  # keep the history: close it yesterday, the new one starts today
        conn.execute("UPDATE main.strategy_assignment SET effective_to = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (yesterday, active[0]))
    if wanted is None:
        return None
    column, value, owner_value = (", portfolio_id", ", ?", (owner,)) if owner is not None else ("", "", ())
    cursor = conn.execute(f"INSERT INTO main.strategy_assignment (security_id, strategy_type, effective_from, effective_to, source, rationale{column}) "
                          f"VALUES (?, ?, ?, NULL, ?, ?{value})", (security_id, wanted, today, SOURCE, RATIONALE, *owner_value))
    return int(cursor.lastrowid)


def _close_campaign(conn: sqlite3.Connection, campaign: tuple[int, str], closed_at: str) -> dict[str, Any]:
    """Close the open campaign on ``closed_at`` like ``Manage-TradingSwingCampaigns.py close`` (status + closed_at, no close event)."""
    conn.execute("UPDATE main.swing_campaign SET status = 'closed', closed_at = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND status = 'open'",
                 (closed_at, campaign[0]))
    return {"campaign_id": campaign[0], "opened_at": campaign[1], "closed_at": closed_at}


def _start_campaign(conn: sqlite3.Connection, security_id: int, plan: dict[str, Any], assignment_id: Optional[int], owner: Optional[int]) -> dict[str, Any]:
    """Open the campaign of ``plan`` with the import's writer, reconcile the trades from its start and require an exact reconciliation."""
    ti = _import_api()
    if assignment_id is None:
        raise HistoryUnclear("no swing assignment to attach the campaign to")
    campaign_id = ti._create_campaign(conn, security_id, {**plan, "start_basis": CAMPAIGN_RATIONALE}, assignment_id, SOURCE, owner)
    reports = ti.reconcile_campaign_transactions(conn, [security_id], write=True, source=SOURCE)
    report = reports[0] if reports else None
    clean, delta = ti._lifecycle_clean(conn, security_id)
    if report is None or report.get("manual_review_required") or report.get("status") == "AMBIGUOUS" or not clean:
        reasons = [str(r.get("reason")) for r in (report or {}).get("manual_review_required") or []] or [f"RECONCILIATION_DELTA_{delta}"]
        raise _Refused(_result(CAMPAIGN_INITIALIZATION_REQUIRED, held=True, reason=", ".join(sorted(set(reasons))), **(_security(conn, security_id) or {})))
    return {"campaign_id": campaign_id, "opened_at": plan["opened_at"], "original_quantity": plan["original_quantity"],
            "reference_avg_cost": plan["reference_avg_cost"], "reference_currency": plan["reference_currency"],
            "reconciled_transactions": len((report or {}).get("reconciled_transactions") or [])}
