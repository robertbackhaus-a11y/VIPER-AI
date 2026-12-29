# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0
"""Reconciliation of one depot with the broker (v1.10.0, DM06): what the broker statement says against what VIPER-AI rebuilt from its transactions.

The user enters the positions (shares, cost basis) and the cash of the broker statement; the result lists every difference in shares, cost basis and
cash, positions that only one side knows, and transactions of the depot that look like the same booking entered twice (same security, type, day,
shares and amount, e.g. once by hand and once from a file).  Nothing is written and nothing is corrected: a difference is solved by recording the
missing transaction, correcting or cancelling the wrong one, or setting the cash on the page Kapital.
"""
from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any, Iterable, Mapping, Optional

import capital_state
from engine_i18n import T

SHARES_TOLERANCE = 1e-6
MONEY_TOLERANCE = 0.02  # EUR / position currency: rounding of broker statements


def _number(value: Any, label: str) -> Optional[float]:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        return float(str(value).strip().replace(",", ".")) if isinstance(value, str) else float(value)
    except ValueError:
        raise ValueError(T("{0}: keine Zahl ({1})", label, repr(value))) from None


def _security(conn: sqlite3.Connection, key: str) -> Optional[sqlite3.Row]:
    found = conn.execute("SELECT id, isin, symbol, name FROM main.security WHERE upper(isin) = ?1 OR upper(symbol) = ?1 OR upper(wkn) = ?1 ORDER BY id", (key.upper(),)).fetchall()
    return found[0] if len(found) == 1 else None


def viper_positions(conn: sqlite3.Connection, portfolio_id: int) -> dict[int, dict[str, Any]]:
    rows = conn.execute("SELECT p.security_id, p.shares, p.remaining_cost_basis, p.currency, s.isin, s.symbol, s.name FROM main.portfolio_position p "
                        "JOIN main.security s ON s.id = p.security_id WHERE p.portfolio_id = ? AND p.shares > ?", (portfolio_id, SHARES_TOLERANCE))
    return {int(r["security_id"]): dict(r) for r in rows}


def possible_duplicates(conn: sqlite3.Connection, portfolio_id: int) -> list[dict[str, Any]]:
    """Groups of transactions of the depot with the same security, type, day, shares and amount (a real second partial fill can look the same)."""
    rows = conn.execute(
        "SELECT t.security_id, s.name, t.transaction_type, substr(t.transaction_date, 1, 10) AS day, ROUND(COALESCE(t.shares, 0), 8) AS shares, "
        "ROUND(COALESCE(t.amount, 0), 2) AS amount, GROUP_CONCAT(t.id) AS ids, COUNT(*) AS n FROM main.transactions t JOIN main.security s ON s.id = t.security_id "
        "WHERE t.portfolio_id = ? GROUP BY t.security_id, t.transaction_type, day, ROUND(COALESCE(t.shares, 0), 8), ROUND(COALESCE(t.amount, 0), 2) "
        "HAVING COUNT(*) > 1 ORDER BY day", (portfolio_id,))
    return [{"security_id": r["security_id"], "name": r["name"], "transaction_type": r["transaction_type"], "day": r["day"], "shares": r["shares"],
             "amount": r["amount"], "transaction_ids": [int(i) for i in str(r["ids"]).split(",")]} for r in rows]


def reconcile(conn: sqlite3.Connection, portfolio_id: int, positions: Iterable[Mapping[str, Any]], *, cash: Any = None,
              as_of: Optional[str] = None) -> dict[str, Any]:
    """Compare the broker's positions and cash of the depot with VIPER-AI's (read only).  ``positions``: {security (ISIN, symbol or WKN), shares,
    cost_basis}; an empty list answers VIPER-AI's positions only (to fill in the statement)."""
    day = as_of or date.today().isoformat()
    positions = list(positions)
    viper = viper_positions(conn, portfolio_id)
    lines: list[dict[str, Any]] = []
    seen: set[int] = set()
    for number, entry in enumerate(positions, start=1):
        key = str(entry.get("security") or "").strip()
        shares, cost = _number(entry.get("shares"), T("Zeile {0} Stück", number)), _number(entry.get("cost_basis"), T("Zeile {0} Einstand", number))
        if not key and shares is None and cost is None:
            continue
        security = _security(conn, key) if key else None
        if security is None:
            lines.append({"security": key or "–", "status": "unbekannt", "broker_shares": shares, "broker_cost": cost,
                          "message": "Wertpapier nicht eindeutig bekannt: ISIN prüfen oder in den Stammdaten anlegen"})
            continue
        sid = int(security["id"])
        if sid in seen:
            raise ValueError(T("Zeile {0}: {1} steht zweimal in der Broker-Liste", number, key))
        seen.add(sid)
        own = viper.get(sid)
        line = {"security_id": sid, "security": security["isin"] or security["symbol"], "name": security["name"], "currency": own and own["currency"],
                "viper_shares": own["shares"] if own else 0.0, "viper_cost": own["remaining_cost_basis"] if own else 0.0, "broker_shares": shares, "broker_cost": cost}
        line["shares_diff"] = round((shares or 0.0) - line["viper_shares"], 8) + 0.0  # + 0.0: never -0
        line["cost_diff"] = round(cost - (line["viper_cost"] or 0.0), 2) + 0.0 if cost is not None else None
        problems = []
        if abs(line["shares_diff"]) > SHARES_TOLERANCE:
            problems.append("Stückzahl")
        if line["cost_diff"] is not None and abs(line["cost_diff"]) > MONEY_TOLERANCE:
            problems.append("Einstand")
        line["status"] = "nur beim Broker" if own is None and (shares or 0) > 0 else ("Abweichung: " + ", ".join(problems) if problems else "stimmt")
        lines.append(line)
    entered = any(line.get("broker_shares") is not None or line.get("broker_cost") is not None for line in lines)
    for sid, own in viper.items():
        if sid not in seen:
            lines.append({"security_id": sid, "security": own["isin"] or own["symbol"], "name": own["name"], "currency": own["currency"],
                          "viper_shares": own["shares"], "viper_cost": own["remaining_cost_basis"], "broker_shares": None, "broker_cost": None,
                          "shares_diff": None, "cost_diff": None, "status": "nur in VIPER-AI" if entered else "offen"})
    context = capital_state.resolve_capital_state(conn, day, portfolio_id=portfolio_id)
    broker_cash = _number(cash, "Cash")
    viper_cash = context.cash_available
    cash_line = {"viper": viper_cash, "as_of": context.as_of, "broker": broker_cash,
                 "diff": round(broker_cash - viper_cash, 2) + 0.0 if broker_cash is not None and viper_cash is not None else None}
    cash_line["status"] = ("offen" if broker_cash is None else "kein Cash-Stand in VIPER-AI" if viper_cash is None
                           else "stimmt" if abs(cash_line["diff"]) <= MONEY_TOLERANCE else "Abweichung")
    differences = sum(1 for line in lines if line["status"] not in ("stimmt", "offen")) + (cash_line["status"] in ("Abweichung", "kein Cash-Stand in VIPER-AI"))
    return {"portfolio_id": portfolio_id, "as_of": day, "positions": lines, "cash": cash_line, "duplicates": possible_duplicates(conn, portfolio_id),
            "differences": differences}
