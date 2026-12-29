# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Manual transaction management (v1.8.0): document trades, dividends and depot transfers that were actually executed at a broker, and correct them.

This module adds no booking logic of its own.  A new entry is one row of the canonical import format that runs through the existing import
pipeline (``transaction_import``: security resolution, duplicate check, average-cost position rebuild, strategy assignment, Swing campaign
reconciliation, audit) with the adapter ``manual``.  A preview runs the same path on an in-memory copy (``preview_import``), so what the page shows
before saving is exactly what saving writes.  A correction changes the stored row in place and rebuilds the position with the same
``_rebuild_position``; history, performance and dividends are recomputed from the transactions anyway (``portfolio_history``).

What the import model does not know, this module records in the row's notes (JSON): the tax breakdown (KapESt, Soli, KiSt, withholding tax; the
column ``taxes`` holds their sum), the gross amount and price in the trading currency with the exchange rate, the actual net amount, reference and
note, and the realized result of a manual SELL.  That result follows the average-cost model of the position (proceeds - fees - the cost basis the
sale removes, before taxes) and is recomputed for every manual SELL of the position after each manual change, so a later correction of an earlier
buy also corrects the result of the sales after it.  Results that an import brought along (Parqet) stay as the broker reported them.

No order is placed and no broker is contacted.  Cash is only changed when the caller asks for it: then a new capital state of the depot
(``portfolio_capital_state``) records the cash after the booking.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import tempfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Optional

import portfolio_scope
import transaction_import as ti
from corporate_actions import cumulative_split_factor, load_corporate_actions
from engine_i18n import T, Texts

KINDS = ("BUY", "SELL", "DIVIDEND", "TRANSFER", "OPENING")
OPENING_FLAG = "opening_takeover"  # notes key of an opening holding (stored as TRANSFERIN): history before the takeover day is not recorded
TAX_FIELDS = ("kapest", "soli", "kist", "withholding_tax")
TAX_LABELS = Texts({"kapest": "KapESt", "soli": "Soli", "kist": "KiSt", "withholding_tax": "Quellensteuer"})
TOLERANCE = 0.02  # EUR / currency units: rounding of broker statements
CASH_SOURCE = "manual_transaction"
_EPS = 1e-9


class ManualTransactionError(ValueError):
    """The entry cannot be booked as given; the message says why (German, shown on the page)."""


# ---------------------------------------------------------------------------------------------------------------------------------
# Input -> booking values
# ---------------------------------------------------------------------------------------------------------------------------------
def _number(values: Mapping[str, Any], key: str, label: str, *, required: bool = False, positive: bool = False, minimum: Optional[float] = 0.0) -> Optional[float]:
    raw = values.get(key)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        if required:
            raise ManualTransactionError(T("{0} fehlt", label))
        return None
    try:
        number = float(str(raw).strip().replace(",", ".")) if isinstance(raw, str) else float(raw)
    except (TypeError, ValueError):
        raise ManualTransactionError(T("{0}: keine Zahl ({1})", label, f"{raw!r}")) from None
    if number != number or number in (float("inf"), float("-inf")):
        raise ManualTransactionError(T("{0}: keine Zahl", label))
    if positive and number <= 0:
        raise ManualTransactionError(T("{0} muss größer als 0 sein", label))
    if minimum is not None and number < minimum:
        raise ManualTransactionError(T("{0} darf nicht negativ sein", label))
    return number


def _text(values: Mapping[str, Any], key: str, limit: int = 500) -> Optional[str]:
    text = str(values.get(key) or "").strip()
    return text[:limit] or None


def _day(values: Mapping[str, Any]) -> str:
    text = _text(values, "trade_date", 10)
    if not text:
        raise ManualTransactionError(T("Handelstag fehlt"))
    try:
        day = date.fromisoformat(text)
    except ValueError:
        raise ManualTransactionError(T("Handelstag ungültig: {0} (JJJJ-MM-TT)", text)) from None
    if day > datetime.now(timezone.utc).date() + timedelta(days=1):
        raise ManualTransactionError(T("Der Handelstag liegt in der Zukunft: erfasst werden nur ausgeführte Transaktionen"))
    return day.isoformat()


def _clock(values: Mapping[str, Any]) -> str:
    text = _text(values, "trade_time", 8) or "00:00:00"
    try:
        parsed = datetime.strptime(text if text.count(":") == 2 else text + ":00", "%H:%M:%S")
    except ValueError:
        raise ManualTransactionError(T("Uhrzeit ungültig: {0} (HH:MM)", text)) from None
    return parsed.strftime("%H:%M:%S")


@dataclass(frozen=True)
class Booking:
    """One manual entry as the import model stores it (booking currency) plus what the notes keep."""

    kind: str  # BUY, SELL, DIVIDEND, TRANSFEROUT, TRANSFERIN, OPENING (stored as TRANSFERIN)
    portfolio_id: int
    security_id: Optional[int]
    isin: Optional[str]
    symbol: Optional[str]
    name: Optional[str]
    asset_type: Optional[str]
    day: str
    clock: str
    shares: float
    price: float  # booking currency
    amount: float  # gross in the booking currency
    fees: float
    taxes: float
    currency: str  # booking currency
    broker: Optional[str]
    details: dict[str, Any]  # notes payload

    @property
    def net(self) -> float:
        return self.details["net"]


def _security(conn: sqlite3.Connection, values: Mapping[str, Any]) -> tuple[Optional[int], Optional[str], Optional[str], Optional[str], Optional[str]]:
    """(security_id, isin, symbol, name, asset_type): an existing security by id or ISIN, or a new one (ISIN and name)."""
    security_id = values.get("security_id")
    if security_id not in (None, ""):
        row = conn.execute("SELECT id, isin, symbol, name, asset_type FROM main.security WHERE id = ?", (int(security_id),)).fetchone()
        if row is None:
            raise ManualTransactionError(T("Wertpapier {0} unbekannt", security_id))
        if not row["isin"] and not row["symbol"]:
            raise ManualTransactionError(T("Das Wertpapier hat weder ISIN noch Symbol; bitte zuerst in den Stammdaten ergänzen"))
        return int(row["id"]), row["isin"], row["symbol"], row["name"], row["asset_type"]
    isin = (_text(values, "isin", 12) or "").upper()
    if not isin:
        raise ManualTransactionError(T("Wertpapier oder ISIN fehlt"))
    row = conn.execute("SELECT id, isin, symbol, name, asset_type FROM main.security WHERE upper(isin) = ? ORDER BY id", (isin,)).fetchall()
    if len(row) == 1:
        return int(row[0]["id"]), row[0]["isin"], row[0]["symbol"], row[0]["name"], row[0]["asset_type"]
    if len(row) > 1:
        raise ManualTransactionError(T("Die ISIN {0} ist mehreren Wertpapieren zugeordnet; bitte das Wertpapier auswählen", isin))
    name = _text(values, "name", 200)
    if not name:
        raise ManualTransactionError(T("Die ISIN {0} ist noch unbekannt: für ein neues Wertpapier wird auch der Name gebraucht", isin))
    asset_type = (_text(values, "asset_type", 20) or "stock").lower()
    return None, isin, (_text(values, "symbol", 20) or "").upper() or None, name, asset_type


def _position_currency(conn: sqlite3.Connection, portfolio_id: int, security_id: Optional[int], exclude: Optional[int] = None) -> Optional[str]:
    if security_id is None:
        return None
    row = conn.execute("SELECT currency FROM main.transactions WHERE portfolio_id = ? AND security_id = ? AND currency IS NOT NULL AND id IS NOT ? "
                       "ORDER BY transaction_date DESC, id DESC LIMIT 1", (portfolio_id, security_id, exclude)).fetchone()
    return row[0] if row else None


def build_booking(conn: sqlite3.Connection, values: Mapping[str, Any], *, kind: Optional[str] = None, exclude: Optional[int] = None) -> Booking:
    """Validate the form values and derive the booking (no write).  ``kind`` overrides the form's type (the two halves of a transfer)."""
    kind = (kind or str(values.get("transaction_type") or "")).upper()
    if kind not in ("BUY", "SELL", "DIVIDEND", "TRANSFEROUT", "TRANSFERIN", "OPENING"):
        raise ManualTransactionError(T("Transaktionsart unbekannt: {0}", kind or '–'))
    portfolio_id = values.get("portfolio_id")
    if portfolio_id in (None, "", "all"):
        raise ManualTransactionError(T("Zieldepot fehlt: eine Transaktion gehört immer zu genau einem Depot"))
    try:
        portfolio_id = portfolio_scope.require_portfolio(conn, int(portfolio_id))
    except ValueError as exc:
        raise ManualTransactionError(str(exc)) from exc
    security_id, isin, symbol, name, asset_type = _security(conn, values)
    day, clock = _day(values), _clock(values)
    trade_currency = (_text(values, "currency", 3) or "EUR").upper()
    if len(trade_currency) != 3 or not trade_currency.isalpha():
        raise ManualTransactionError(T("Handelswährung ungültig: {0}", trade_currency))
    fx_rate = _number(values, "fx_rate", T("Devisenkurs"), positive=True)
    if trade_currency == "EUR":
        fx_rate = None
    booking_currency = "EUR" if fx_rate else trade_currency
    fees = _number(values, "fees", T("Gebühren")) or 0.0
    taxes = {key: _number(values, key, TAX_LABELS[key]) or 0.0 for key in TAX_FIELDS}
    tax_total = round(sum(taxes.values()), 2)
    shares = _number(values, "shares", T("Stückzahl"), required=kind != "DIVIDEND", positive=kind != "DIVIDEND") or 0.0
    price_trade = _number(values, "price", T("Kurs"), required=kind in ("BUY", "SELL"), positive=kind in ("BUY", "SELL", "OPENING"))
    gross_trade = _number(values, "gross", T("Bruttobetrag"), positive=kind == "OPENING")
    if kind == "OPENING":
        # takeover of an existing holding: shares and cost basis are required; the average price and the cost basis derive from each other, never 0
        if gross_trade is None:
            if price_trade is None:
                raise ManualTransactionError(T("Einstandswert fehlt: bei der Übernahme den Einstandswert oder den durchschnittlichen Kaufkurs angeben"))
            gross_trade = round(shares * price_trade, 2)
        elif price_trade is None:
            price_trade = round(gross_trade / shares, 6)
        elif abs(gross_trade - shares * price_trade) > max(TOLERANCE, abs(shares * price_trade) * 0.0005):
            raise ManualTransactionError(T("Einstandswert {0} passt nicht zu Stückzahl × Ø Kaufkurs = {1} {2}", f"{gross_trade:.2f}", f"{shares * price_trade:.2f}", trade_currency))
    if kind in ("BUY", "SELL"):
        expected = shares * price_trade
        if gross_trade is None:
            gross_trade = round(expected, 2)
        elif abs(gross_trade - expected) > max(TOLERANCE, abs(expected) * 0.0005):
            raise ManualTransactionError(T("Bruttobetrag {0} passt nicht zu Stückzahl × Kurs = {1} {2}", f"{gross_trade:.2f}", f"{expected:.2f}", trade_currency))
    elif kind == "DIVIDEND":
        if not gross_trade:
            raise ManualTransactionError(T("Bruttobetrag der Dividende fehlt"))
        price_trade = None
    if kind in ("TRANSFEROUT", "TRANSFERIN", "OPENING"):  # a takeover's cost basis already contains what the purchases cost
        fees, taxes, tax_total = 0.0, {key: 0.0 for key in TAX_FIELDS}, 0.0
    amount = round(gross_trade / fx_rate, 2) if fx_rate and gross_trade is not None else gross_trade
    price = (price_trade / fx_rate if fx_rate else price_trade) if price_trade is not None else None
    if kind == "BUY":
        net_expected = amount + fees + tax_total
    elif kind in ("SELL", "DIVIDEND"):
        net_expected = amount - fees - tax_total
    else:
        net_expected = 0.0
    net = _number(values, "net", T("Nettobetrag"), minimum=None)
    if net is None or kind in ("TRANSFEROUT", "TRANSFERIN", "OPENING"):
        net = round(net_expected, 2)
    elif abs(net - net_expected) > TOLERANCE:
        sign = "+" if kind == "BUY" else "−"
        raise ManualTransactionError(T("Nettobetrag {0} passt nicht zu Brutto {1} {2} Gebühren {3} {4} Steuern {5} = {6} {7}. Bitte Beträge prüfen (Abweichung über {8}).", f"{net:.2f}", f"{amount:.2f}", sign, f"{fees:.2f}", sign, f"{tax_total:.2f}", f"{net_expected:.2f}", booking_currency, f"{TOLERANCE:.2f}"))
    held = _position_currency(conn, portfolio_id, security_id, exclude)
    if held and held != booking_currency and kind != "TRANSFERIN":
        hint = T("ohne Devisenkurs (Buchung in der Handelswährung)") if booking_currency == "EUR" else T("mit Devisenkurs (Buchung in EUR)")
        raise ManualTransactionError(T("Die Position wird in {0} geführt, die Eingabe ergäbe eine Buchung in {1}. Bitte {2} erfassen, sonst wären Einstand und Ergebnis der Position falsch.", held, booking_currency, hint))
    details = {
        "manual_entry": True, "entry_kind": str(values.get("transaction_type") or kind).upper(),
        "trade_currency": trade_currency, "price_trade": price_trade, "gross_trade": gross_trade, "fx_rate": fx_rate,
        "booking_currency": booking_currency, "taxes": {k: round(v, 2) for k, v in taxes.items() if v}, "net": round(net, 2),
        "reference": _text(values, "reference", 120), "note": _text(values, "note", 1000),
    }
    if kind == "OPENING":
        details.update(_opening_details(values, day))
    return Booking(kind, int(portfolio_id), security_id, isin, symbol, name, asset_type, day, clock, shares, price if price is not None else 0.0,
                   amount if amount is not None else 0.0, fees, tax_total, booking_currency, _text(values, "broker", 80), details)


def _opening_details(values: Mapping[str, Any], day: str) -> dict[str, Any]:
    """The origin of an opening holding: a takeover at ``day`` (not a purchase), with the original purchase date when it is known."""
    original = _text(values, "original_purchase_date", 10)
    if original:
        try:
            original = date.fromisoformat(original).isoformat()
        except ValueError:
            raise ManualTransactionError(T("Ursprüngliches Kaufdatum ungültig: {0} (JJJJ-MM-TT)", original)) from None
        if original > day:
            raise ManualTransactionError(T("Das ursprüngliche Kaufdatum liegt nach dem Übernahmestichtag"))
    return {OPENING_FLAG: True, "takeover_date": day, "original_purchase_date": original}


def _check_opening(conn: sqlite3.Connection, booking: Booking) -> None:
    """A takeover starts the history of its position: refused when the depot already has a row of the security on or before the takeover day, or an
    earlier takeover (both would count the holding twice)."""
    if booking.security_id is None:
        return
    rows = conn.execute("SELECT transaction_date, transaction_type, notes FROM main.transactions WHERE portfolio_id = ? AND security_id = ? ORDER BY transaction_date",
                        (booking.portfolio_id, booking.security_id)).fetchall()
    if any(_notes(r["notes"]).get(OPENING_FLAG) for r in rows):
        raise ManualTransactionError(T("Für dieses Wertpapier gibt es im Depot bereits einen übernommenen Anfangsbestand; bitte diesen stornieren und neu erfassen"))
    earlier = [r for r in rows if str(r["transaction_date"])[:10] <= booking.day]
    if earlier:
        raise ManualTransactionError(T("Im Depot liegen für dieses Wertpapier schon {0} Transaktion(en) bis zum Übernahmestichtag (erste am {1}): der Bestand wäre doppelt gezählt. Den Stichtag nach der letzten erfassten Transaktion wählen oder die Position über die Transaktionen erfassen.", len(earlier), str(earlier[0]['transaction_date'])[:10]))


def _canonical_date(day: str, clock: str) -> str:
    return ti._normalize_datetime(f"{day}T{clock}", iso_only=True)  # the stored form of the import (UTC, milliseconds)


def _free_moment(conn: sqlite3.Connection, booking: Booking, exclude: Optional[int] = None) -> str:
    """The trade time of the booking; one second later while the depot already has a row of the same security, type and moment (the import would call
    that a conflict, but two partial fills on one day are normal)."""
    moment = datetime.fromisoformat(f"{booking.day}T{booking.clock}")
    for _ in range(600):
        stored = _canonical_date(booking.day, moment.strftime("%H:%M:%S")) if moment.date().isoformat() == booking.day else None
        if stored is None:
            break
        taken = booking.security_id is not None and conn.execute(
            "SELECT 1 FROM main.transactions WHERE portfolio_id = ? AND security_id = ? AND transaction_type = ? AND transaction_date = ? AND id IS NOT ?",
            (booking.portfolio_id, booking.security_id, stored_type(booking.kind), stored, exclude)).fetchone()
        if not taken:
            return stored
        moment += timedelta(seconds=1)
    raise ManualTransactionError(T("Für diesen Tag gibt es bereits zu viele gleichartige Buchungen; bitte eine Uhrzeit angeben"))


# ---------------------------------------------------------------------------------------------------------------------------------
# Position replay: realized result of manual sales, shares held at a date, cost basis of a transfer
# ---------------------------------------------------------------------------------------------------------------------------------
def _notes(text: Any) -> dict[str, Any]:
    try:
        value = json.loads(text or "{}")
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _replay(conn: sqlite3.Connection, portfolio_id: int, security_id: int, extra: Any = None, exclude: Optional[int] = None) -> list[dict[str, Any]]:
    """The rows of one position in booking order with shares and cost basis before and after each row (``apply_cost_basis``, split aware).  ``extra`` is a
    hypothetical row (id None) placed at its date, or a list of them (kept in their order on the same date); ``exclude`` a row left out (the old version
    of a corrected row)."""
    rows = [dict(r) for r in conn.execute(
        "SELECT id, transaction_type, transaction_date, shares, amount, fees, taxes, currency, notes FROM main.transactions "
        "WHERE portfolio_id = ? AND security_id = ? AND id IS NOT ? ORDER BY transaction_date, id", (portfolio_id, security_id, exclude))]
    if extra is not None:
        rows.extend(extra if isinstance(extra, list) else [extra])
        rows.sort(key=lambda r: (r["transaction_date"], float("inf") if r["id"] is None else r["id"]))
    actions = load_corporate_actions(conn, security_id)
    shares = remaining = invested = 0.0
    out = []
    for row in rows:
        quantity = float(row["shares"] or 0.0) * cumulative_split_factor(actions, row["transaction_date"], None)
        before_shares, before_remaining = shares, remaining
        shares, remaining, invested = ti.apply_cost_basis(shares, remaining, invested, row["transaction_type"], quantity, float(row["amount"] or 0.0),
                                                          float(row["fees"] or 0.0), float(row["taxes"] or 0.0))
        if abs(shares) < _EPS:
            shares = remaining = 0.0
        out.append({**row, "quantity": quantity, "shares_before": before_shares, "remaining_before": before_remaining,
                    "basis_removed": before_remaining - remaining if row["transaction_type"] in ("SELL", "TRANSFEROUT") else 0.0,
                    "shares_after": shares, "remaining_after": remaining})
    return out


def _check_quantities(steps: list[dict[str, Any]], label: str) -> None:
    for step in steps:
        if step["transaction_type"] in ("SELL", "TRANSFEROUT") and step["quantity"] > step["shares_before"] + 1e-6:
            raise ManualTransactionError(T("{0}: am {1} würden {2} Stück abgehen, im Depot lagen aber nur {3} Stück. Bitte Stückzahl und Datum prüfen.", label, str(step['transaction_date'])[:10], f"{step['quantity']:g}", f"{step['shares_before']:g}"))


def _gain(step: dict[str, Any]) -> float:
    return round(float(step["amount"] or 0.0) - float(step["fees"] or 0.0) - step["basis_removed"], 2)


def realized_of_notes(notes: Mapping[str, Any]) -> float:
    """The realized result a stored row contributes to its position (manual result, canonical import or Parqet value)."""
    for key in ("realized_gain", "parqet_realizedgains"):
        if notes.get(key) is not None:
            try:
                return float(notes[key])
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def recompute_manual_results(conn: sqlite3.Connection, portfolio_id: int, security_id: int) -> float:
    """Recompute the realized result of every manual SELL of one position and move the position's realized gain by the change; returns that change.

    The position keeps its persisted realized gain (``_rebuild_position``); only the part of the manual sales is replaced, so imported results stay."""
    delta = 0.0
    for step in _replay(conn, portfolio_id, security_id):
        notes = _notes(step["notes"])
        if not notes.get("manual_entry") or step["transaction_type"] != "SELL":
            continue
        gain = _gain(step)
        old = notes.get("realized_gain")
        if old is not None and abs(float(old) - gain) < 0.005:
            continue
        delta += gain - float(old or 0.0)
        notes.update({"realized_gain": gain, "realized_basis": "average_cost", "cost_basis_removed": round(step["basis_removed"], 2)})
        conn.execute("UPDATE main.transactions SET notes = ? WHERE id = ?", (json.dumps(notes, sort_keys=True, ensure_ascii=False), step["id"]))
    if abs(delta) >= 0.005:
        conn.execute("UPDATE main.portfolio_position SET realized_gain = COALESCE(realized_gain, 0) + ? WHERE portfolio_id = ? AND security_id = ?",
                     (round(delta, 2), portfolio_id, security_id))
    return round(delta, 2)


def _position(conn: sqlite3.Connection, portfolio_id: int, security_id: Optional[int]) -> Optional[dict[str, Any]]:
    if security_id is None:
        return None
    row = conn.execute("SELECT shares, avg_cost, remaining_cost_basis, currency, invested_amount, realized_gain, transaction_count FROM main.portfolio_position "
                       "WHERE portfolio_id = ? AND security_id = ?", (portfolio_id, security_id)).fetchone()
    return {k: (round(row[k], 6) if isinstance(row[k], float) else row[k]) for k in row.keys()} if row else None


def _dividends(conn: sqlite3.Connection, portfolio_id: int, security_id: Optional[int]) -> float:
    if security_id is None:
        return 0.0
    row = conn.execute("SELECT SUM(amount - COALESCE(taxes, 0) - COALESCE(fees, 0)) FROM main.transactions WHERE portfolio_id = ? AND security_id = ? "
                       "AND transaction_type = 'DIVIDEND'", (portfolio_id, security_id)).fetchone()
    return round(float(row[0] or 0.0), 2)


# ---------------------------------------------------------------------------------------------------------------------------------
# Cash: optional new capital state of the depot
# ---------------------------------------------------------------------------------------------------------------------------------
def stored_type(kind: str) -> str:
    """The transaction_type a manual kind is stored as: an opening takeover is a TRANSFERIN row (it raises the position and its cost basis without
    being an invested purchase), every other kind keeps its own name."""
    return "TRANSFERIN" if kind == "OPENING" else kind


def cash_effect(kind: str, net: float, currency: str) -> Optional[float]:
    """Change of the depot's EUR cash by one booking; None when it cannot be booked on the EUR cash (another currency)."""
    if kind in ("TRANSFEROUT", "TRANSFERIN", "OPENING"):
        return 0.0
    if currency != "EUR":
        return None
    return round(-net if kind == "BUY" else net, 2)


def _latest_cash(conn: sqlite3.Connection, portfolio_id: int) -> Optional[sqlite3.Row]:
    if not portfolio_scope.cash_available(conn):
        return None
    return conn.execute("SELECT id, as_of, cash_available, buying_power FROM main.portfolio_capital_state WHERE portfolio_id = ? "
                        "ORDER BY as_of DESC, id DESC LIMIT 1", (portfolio_id,)).fetchone()


def cash_plan(conn: sqlite3.Connection, portfolio_id: int, day: str, effect: Optional[float]) -> dict[str, Any]:
    """What a cash adjustment would do: the latest cash state, the new value and whether the adjustment is suggested (booking not older than that state)."""
    latest = _latest_cash(conn, portfolio_id)
    if effect is None:
        return {"possible": False, "reason": T("Die Buchung ist nicht in EUR: der Cash wird nicht automatisch angepasst.")}
    if not effect:
        return {"possible": False, "reason": T("Die Buchung verändert den Cash nicht.")}
    if latest is None or latest["cash_available"] is None:
        return {"possible": False, "reason": T("Für das Depot ist noch kein Cash-Stand erfasst (Einstellungen → Depots).")}
    suggested = day >= str(latest["as_of"])[:10]
    return {"possible": True, "effect_eur": effect, "before_eur": round(float(latest["cash_available"]), 2), "after_eur": round(float(latest["cash_available"]) + effect, 2),
            "state_as_of": latest["as_of"], "suggested": suggested,
            "reason": None if suggested else T("Der letzte Cash-Stand vom {0} ist jünger als die Buchung und enthält sie vermutlich schon.", str(latest['as_of'])[:10])}


def _adjust_cash(conn: sqlite3.Connection, portfolio_id: int, effect: Optional[float], note: str) -> Optional[dict[str, Any]]:
    latest = _latest_cash(conn, portfolio_id)
    if not effect or latest is None or latest["cash_available"] is None:
        return None
    today = datetime.now(timezone.utc).date().isoformat()
    as_of = max(today, str(latest["as_of"])[:10])
    cash = round(float(latest["cash_available"]) + effect, 2)
    power = round(float(latest["buying_power"]) + effect, 2) if latest["buying_power"] is not None else None
    cursor = conn.execute("INSERT INTO main.portfolio_capital_state(as_of, base_currency, cash_available, buying_power, source, quality, notes, portfolio_id) "
                          "VALUES (?, 'EUR', ?, ?, ?, 'available', ?, ?)", (as_of, cash, power, CASH_SOURCE, note, portfolio_id))
    return {"capital_state_id": int(cursor.lastrowid), "as_of": as_of, "cash_available": cash, "effect_eur": effect}


# ---------------------------------------------------------------------------------------------------------------------------------
# New entries through the import pipeline
# ---------------------------------------------------------------------------------------------------------------------------------
def _manual_notes(record: ti.NormalizedImportRecord) -> str:
    notes = _notes(record.source_notes)
    notes.update({"import_source": "manual_entry", "isin": record.identifier})
    return json.dumps(notes, sort_keys=True, ensure_ascii=False)


MANUAL_ADAPTER = ti.ImportAdapter(
    name="manual", parse=ti.parse_canonical_csv, import_type="MANUAL_ENTRY", source_label="Manuelle Erfassung", external_prefix="manual:",
    reconciliation_source="manual_reconciliation", notes=_manual_notes,
)


def _csv(booking: Booking, moment: str, extra_notes: Optional[dict[str, Any]] = None) -> Path:
    import csv

    handle, name = tempfile.mkstemp(prefix="viper-manual-", suffix=".csv")
    with os.fdopen(handle, "w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["transaction_date", "transaction_type", "isin", "symbol", "name", "asset_type", "shares", "price", "amount", "fees", "taxes", "currency",
                         "broker", "notes"])
        writer.writerow([moment, stored_type(booking.kind), booking.isin or "", "" if booking.isin else (booking.symbol or ""), booking.name or "", booking.asset_type or "",
                         ti._canonical_number(booking.shares) if booking.shares else "", ti._canonical_number(booking.price) if booking.price else "",
                         ti._canonical_number(booking.amount), ti._canonical_number(booking.fees), ti._canonical_number(booking.taxes), booking.currency,
                         booking.broker or "", json.dumps({**booking.details, **(extra_notes or {})}, sort_keys=True, ensure_ascii=False)])
    return Path(name)


def _options(booking: Booking, strategy: Optional[str], campaign: Optional[str] = None) -> ti.ImportOptions:
    key = (booking.isin or booking.symbol or "").upper()
    return ti.ImportOptions(create_securities=booking.security_id is None, include_historical=True, portfolio_id=booking.portfolio_id,
                            strategies=((key, strategy),) if strategy in ti.IMPORT_STRATEGIES and key else (),
                            campaign_opened_at=((key, campaign),) if campaign and key else ())


def _summary(conn: sqlite3.Connection, booking: Booking, security_id: Optional[int]) -> dict[str, Any]:
    return {"position": _position(conn, booking.portfolio_id, security_id), "dividends_net": _dividends(conn, booking.portfolio_id, security_id)}


def _blocked(plan: dict[str, Any]) -> Optional[str]:
    for record in plan.get("records", []):
        if record["classification"] in (ti.CLASS_INVALID, ti.CLASS_UNKNOWN_SECURITY, ti.CLASS_CONFLICT):
            return f"{record['classification']}: {record['classification_reason']}"
        if record["classification"] == ti.CLASS_DUPLICATE:
            return T("Diese Transaktion ist bereits gebucht ({0})", record['classification_reason'])
    return None


def _run(conn: sqlite3.Connection, booking: Booking, *, strategy: Optional[str], write: bool, extra_notes: Optional[dict[str, Any]] = None,
         campaign: Optional[str] = None, before_commit: Optional[Callable[[sqlite3.Connection, int, int], dict[str, Any]]] = None) -> dict[str, Any]:
    """Preview (in-memory copy) or write one booking through the import pipeline; the result has the position before and after.
    ``before_commit(conn, transaction_id, security_id)`` runs in the pipeline's write transaction (everything is saved or nothing); its dict is merged
    into the result."""
    moment = _free_moment(conn, booking)
    path = _csv(booking, moment, extra_notes)
    before = _summary(conn, booking, booking.security_id)
    try:
        options = _options(booking, strategy, campaign)
        if not write:
            seen: dict[str, Any] = {}

            def inspect(copy: sqlite3.Connection, planned: dict[str, Any]) -> None:
                sid = booking.security_id or next((c["security_id"] for c in planned.get("created_securities", [])), None)
                if sid is None or not planned.get("inserted_transaction_ids"):
                    return
                _check_quantities(_replay(copy, booking.portfolio_id, sid), T("Bestand"))
                copy.execute("BEGIN")
                recompute_manual_results(copy, booking.portfolio_id, sid)
                copy.execute("COMMIT")
                row = copy.execute("SELECT notes FROM main.transactions WHERE id = ?", (planned["inserted_transaction_ids"][0],)).fetchone()
                seen.update({"after": _summary(copy, booking, sid), "realized_gain": _notes(row[0]).get("realized_gain") if row else None})

            preview = ti.preview_import(conn, path, adapter=MANUAL_ADAPTER, options=options, include_historical=True, inspect=inspect)
            blocked = _blocked(preview)
            if blocked:
                raise ManualTransactionError(blocked)
            planned = preview["planned"]
            return {"moment": moment, "before": before, "after": seen.get("after"), "realized_gain": seen.get("realized_gain"),
                    "open_items": planned.get("open_items", []), "created_securities": planned.get("created_securities", []),
                    "strategy_assignments": planned.get("strategy_assignments", []), "campaigns_created": planned.get("campaigns_created", [])}
        plan = ti.build_import_plan(conn, path, adapter=MANUAL_ADAPTER, options=options)
        blocked = _blocked(plan.primitive())
        if blocked:
            raise ManualTransactionError(blocked)
        def finish(target: sqlite3.Connection, inserted: list[int]) -> dict[str, Any]:
            if not inserted:
                raise ManualTransactionError(T("Nichts gebucht: die Prüfung hat keine neue Transaktion ergeben"))
            sid = int(target.execute("SELECT security_id FROM main.transactions WHERE id = ?", (inserted[0],)).fetchone()[0])
            return {"transaction_id": inserted[0], "security_id": sid, **(before_commit(target, inserted[0], sid) if before_commit else {})}

        result = ti.apply_import_plan(conn, plan, expected_plan_token=plan.plan_token, include_historical=True, before_commit=finish)
        if not result["before_commit"]:
            raise ManualTransactionError(T("Nichts gebucht: die Prüfung hat keine neue Transaktion ergeben"))
        return {**result["before_commit"], "moment": moment, "before": before, "open_items": result.get("open_items", []),
                "created_securities": result.get("created_securities", []), "campaigns_created": result.get("campaigns_created", [])}
    finally:
        path.unlink(missing_ok=True)


def _finish(conn: sqlite3.Connection, portfolio_id: int, security_id: int, *, cash: Optional[float], cash_note: str,
            opening_cash: Optional[tuple[str, float]] = None) -> dict[str, Any]:
    """Inside the write transaction of the booking: check the quantities, recompute the manual results of the position, optionally record the cash.
    ``opening_cash`` = (takeover day, cash): the cash of the depot at the takeover day as its capital state (a balance, not a booking)."""
    _check_quantities(_replay(conn, portfolio_id, security_id), T("Bestand"))
    delta = recompute_manual_results(conn, portfolio_id, security_id)
    adjusted = _adjust_cash(conn, portfolio_id, cash, cash_note) if cash is not None else None
    if opening_cash is not None:
        day, amount = opening_cash
        cursor = conn.execute("INSERT INTO main.portfolio_capital_state(as_of, base_currency, cash_available, buying_power, source, quality, notes, portfolio_id) "
                              "VALUES (?, 'EUR', ?, NULL, ?, 'available', ?, ?)", (day, amount, CASH_SOURCE, cash_note, portfolio_id))
        adjusted = {"capital_state_id": int(cursor.lastrowid), "as_of": day, "cash_available": amount}
    return {"realized_change": delta, "cash": adjusted}


def _undo_insert(conn: sqlite3.Connection, transaction_id: int) -> None:
    """Compensation for the outgoing row of a depot transfer when the incoming row failed: the row goes again and the position is rebuilt as before."""
    row = conn.execute("SELECT portfolio_id, security_id FROM main.transactions WHERE id = ?", (transaction_id,)).fetchone()
    if row is None:
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("DELETE FROM main.swing_campaign_event WHERE transaction_id = ?", (transaction_id,))
        conn.execute("DELETE FROM main.transactions WHERE id = ?", (transaction_id,))
        ti._rebuild_position(conn, int(row["security_id"]), portfolio_id=int(row["portfolio_id"]))
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def _opening_inputs(conn: sqlite3.Connection, booking: Booking, values: Mapping[str, Any]) -> tuple[str, Optional[str], Optional[float]]:
    """(strategy, Swing campaign start, cash at the takeover day) of a takeover, checked: the strategy is assigned through the import pipeline, a Swing
    position only with an explicitly given campaign start (a takeover is never a campaign start by itself)."""
    _check_opening(conn, booking)
    strategy = (_text(values, "strategy", 12) or "").lower()
    if strategy not in ti.IMPORT_STRATEGIES:
        raise ManualTransactionError(T("Strategie fehlt: einen übernommenen Bestand als Long-Term oder Swing zuordnen"))
    campaign = _text(values, "campaign_opened_at", 10)
    if strategy == "swing":
        if not campaign:
            raise ManualTransactionError(T("Swing braucht einen ausdrücklichen Kampagnenstart (frühestens der Übernahmestichtag)"))
        try:
            campaign = date.fromisoformat(campaign).isoformat()
        except ValueError:
            raise ManualTransactionError(T("Kampagnenstart ungültig: {0} (JJJJ-MM-TT)", campaign)) from None
        if campaign < booking.day:
            raise ManualTransactionError(T("Der Kampagnenstart liegt vor dem Übernahmestichtag: davor ist kein Bestand erfasst"))
    else:
        campaign = None
    cash = _number(values, "opening_cash", T("Cash zum Stichtag"))
    if cash is not None and not portfolio_scope.cash_available(conn):
        raise ManualTransactionError(T("Der Cash je Depot ist in dieser Datenbank nicht eingerichtet (Migration Migrate-TradingPortfolioCash.py)"))
    latest = _latest_cash(conn, booking.portfolio_id) if cash is not None else None
    if latest is not None and str(latest["as_of"])[:10] > booking.day:
        raise ManualTransactionError(T("Für das Depot gibt es schon einen jüngeren Cash-Stand vom {0}: den Cash zum Stichtag leer lassen oder auf der Seite Kapital pflegen", str(latest['as_of'])[:10]))
    return strategy, campaign, cash


def _refuse_open_campaign(result: dict[str, Any], strategy: str) -> None:
    if strategy == "swing" and any(item.get("code") == ti.CAMPAIGN_INITIALIZATION_REQUIRED for item in result.get("open_items", [])):
        raise ManualTransactionError(T("Die Swing-Kampagne lässt sich zu diesem Kampagnenstart nicht eindeutig anlegen; bitte den Kampagnenstart prüfen"))


def preview(conn: sqlite3.Connection, values: Mapping[str, Any]) -> dict[str, Any]:
    """The financial effect of a new entry before it is saved (nothing is written)."""
    if str(values.get("transaction_type") or "").upper() == "TRANSFER":
        return _transfer(conn, values, write=False)
    booking = build_booking(conn, values)
    if booking.kind in ("SELL",) and booking.security_id is None:
        raise ManualTransactionError(T("Ein Verkauf braucht ein Wertpapier, das im Depot liegt"))
    if booking.kind == "OPENING":
        strategy, campaign, cash = _opening_inputs(conn, booking, values)
        result = _run(conn, booking, strategy=strategy, write=False, campaign=campaign)
        _refuse_open_campaign(result, strategy)
        plan = {"possible": False, "reason": T("Die Übernahme verändert den Cash nicht.")}
        if cash is not None:
            plan = {"possible": False, "opening_cash": cash, "reason": T("Cash des Depots zum Stichtag {0}: {1} EUR (wird als Kapitalstand erfasst).", booking.day, f"{cash:.2f}")}
        return {"ok": True, "kind": booking.kind, "booking": _booking_view(booking), **result, "cash_effect_eur": 0.0, "cash": plan}
    result = _run(conn, booking, strategy=_text(values, "strategy", 12), write=False)
    effect = cash_effect(booking.kind, booking.net, booking.currency)
    return {"ok": True, "kind": booking.kind, "booking": _booking_view(booking), **result, "cash_effect_eur": effect,
            "cash": cash_plan(conn, booking.portfolio_id, booking.day, effect)}


def create(conn: sqlite3.Connection, values: Mapping[str, Any]) -> dict[str, Any]:
    """Save a new entry (one or, for a transfer, two rows)."""
    if str(values.get("transaction_type") or "").upper() == "TRANSFER":
        return _transfer(conn, values, write=True)
    booking = build_booking(conn, values)
    if booking.kind == "SELL" and booking.security_id is None:
        raise ManualTransactionError(T("Ein Verkauf braucht ein Wertpapier, das im Depot liegt"))
    if booking.security_id is not None and booking.kind in ("SELL",):
        _check_quantities(_replay(conn, booking.portfolio_id, booking.security_id, extra=_hypothetical(booking)), T("Verkauf"))
    strategy, campaign, opening_cash = _text(values, "strategy", 12), None, None
    if booking.kind == "OPENING":
        strategy, campaign, opening_cash = _opening_inputs(conn, booking, values)
        _refuse_open_campaign(_run(conn, booking, strategy=strategy, write=False, campaign=campaign), strategy)
    effect = cash_effect(booking.kind, booking.net, booking.currency)

    def finish(target: sqlite3.Connection, transaction_id: int, security_id: int) -> dict[str, Any]:
        return _finish(target, booking.portfolio_id, security_id, cash=effect if values.get("adjust_cash") and booking.kind != "OPENING" else None,
                       cash_note=T("Manuelle Transaktion {0} ({1} {2})", transaction_id, booking.kind, booking.day),
                       opening_cash=(booking.day, opening_cash) if opening_cash is not None else None)

    result = _run(conn, booking, strategy=strategy, write=True, campaign=campaign, before_commit=finish)
    return {"ok": True, **result, "after": _summary(conn, booking, result["security_id"])}


def _hypothetical(booking: Booking, moment: Optional[str] = None) -> dict[str, Any]:
    return {"id": None, "transaction_type": stored_type(booking.kind), "transaction_date": moment or _canonical_date(booking.day, booking.clock), "shares": booking.shares,
            "amount": booking.amount, "fees": booking.fees, "taxes": booking.taxes, "currency": booking.currency, "notes": None}


def _booking_view(booking: Booking) -> dict[str, Any]:
    return {"kind": booking.kind, "portfolio_id": booking.portfolio_id, "security_id": booking.security_id, "isin": booking.isin, "name": booking.name,
            "day": booking.day, "shares": booking.shares, "price": round(booking.price, 6), "amount": booking.amount, "fees": booking.fees, "taxes": booking.taxes,
            "currency": booking.currency, "net": booking.net, "details": booking.details}


# ---------------------------------------------------------------------------------------------------------------------------------
# Depot transfer: TRANSFEROUT in the source depot, TRANSFERIN in the target depot, at the source's average cost
# ---------------------------------------------------------------------------------------------------------------------------------
def _transfer(conn: sqlite3.Connection, values: Mapping[str, Any], *, write: bool) -> dict[str, Any]:
    target = values.get("target_portfolio_id")
    if target in (None, ""):
        raise ManualTransactionError(T("Ziel des Depotübertrags fehlt"))
    out = build_booking(conn, values, kind="TRANSFEROUT")
    if out.security_id is None:
        raise ManualTransactionError(T("Übertragen werden kann nur ein Wertpapier, das im Quelldepot liegt"))
    try:
        target = portfolio_scope.require_portfolio(conn, int(target))
    except ValueError as exc:
        raise ManualTransactionError(str(exc)) from exc
    if target == out.portfolio_id:
        raise ManualTransactionError(T("Quell- und Zieldepot sind gleich"))
    moment = _free_moment(conn, out)
    steps = _replay(conn, out.portfolio_id, out.security_id, extra=_hypothetical(out, moment))
    _check_quantities(steps, T("Depotübertrag"))
    step = next(s for s in steps if s["id"] is None)
    basis = round(step["basis_removed"], 2)
    if basis <= 0:
        raise ManualTransactionError(T("Die übertragenen Stücke haben keinen Einstand im Quelldepot"))
    link = {"transfer_from": out.portfolio_id, "transfer_to": target, "transfer_cost_basis": basis}
    out = Booking(**{**out.__dict__, "amount": basis, "price": basis / out.shares, "details": {**out.details, **link, "net": 0.0}})
    held = _position_currency(conn, target, out.security_id)
    if held and held != out.currency:
        raise ManualTransactionError(T("Im Zieldepot wird die Position in {0} geführt, im Quelldepot in {1}: ein Übertrag würde Einstände vermischen", held, out.currency))
    inn = Booking(**{**out.__dict__, "kind": "TRANSFERIN", "portfolio_id": target})
    strategy = _text(values, "strategy", 12) or _strategy_of(conn, out.portfolio_id, out.security_id)
    if not write:
        source = _run(conn, out, strategy=None, write=False)
        target_result = _run(conn, inn, strategy=strategy, write=False)
        return {"ok": True, "kind": "TRANSFER", "cost_basis": basis, "currency": out.currency, "source": source, "target": target_result,
                "booking": _booking_view(out), "cash_effect_eur": 0.0, "cash": {"possible": False, "reason": T("Ein Depotübertrag verändert den Cash nicht.")}}
    first = _run(conn, out, strategy=None, write=True)

    def pair(target: sqlite3.Connection, transaction_id: int, _security_id: int) -> dict[str, Any]:
        for own, other in ((first["transaction_id"], transaction_id), (transaction_id, first["transaction_id"])):
            notes = _notes(target.execute("SELECT notes FROM main.transactions WHERE id = ?", (own,)).fetchone()[0])
            notes["transfer_pair_id"] = other
            target.execute("UPDATE main.transactions SET notes = ? WHERE id = ?", (json.dumps(notes, sort_keys=True, ensure_ascii=False), own))
        return {}

    try:  # the incoming row and the link of both rows in one transaction; the outgoing row (no strategy, no campaign) goes again if that fails
        second = _run(conn, inn, strategy=strategy, write=True, extra_notes={"transfer_out_id": first["transaction_id"]}, before_commit=pair)
    except Exception:
        _undo_insert(conn, first["transaction_id"])
        raise
    return {"ok": True, "kind": "TRANSFER", "cost_basis": basis, "source": first, "target": second,
            "after": {"source": _position(conn, out.portfolio_id, out.security_id), "target": _position(conn, target, out.security_id)}}


def _strategy_of(conn: sqlite3.Connection, portfolio_id: int, security_id: int) -> Optional[str]:
    try:
        row = conn.execute("SELECT strategy_type FROM main.strategy_assignment WHERE portfolio_id = ? AND security_id = ? AND effective_to IS NULL "
                           "ORDER BY effective_from DESC LIMIT 1", (portfolio_id, security_id)).fetchone()
    except sqlite3.Error:
        return None
    return row[0] if row and row[0] in ti.IMPORT_STRATEGIES else None


# ---------------------------------------------------------------------------------------------------------------------------------
# Corrections of stored rows
# ---------------------------------------------------------------------------------------------------------------------------------
def _stored(conn: sqlite3.Connection, transaction_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT t.*, s.isin, s.symbol, s.name FROM main.transactions t JOIN main.security s ON s.id = t.security_id WHERE t.id = ?",
                       (int(transaction_id),)).fetchone()
    if row is None:
        raise ManualTransactionError(T("Transaktion {0} gibt es nicht", transaction_id))
    return row


def _campaign_events(conn: sqlite3.Connection, transaction_id: int, own_events: bool = True) -> int:
    """Campaign events linked to the transaction; ``own_events=False`` counts only those the campaign reconciliation did not derive from it
    (an opening baseline or an event recorded with the campaign CLI)."""
    derived = "" if own_events else " AND NOT (event_type IN ('add', 'manual_reduction') AND source LIKE '%_reconciliation')"
    try:
        return int(conn.execute(f"SELECT COUNT(*) FROM main.swing_campaign_event WHERE transaction_id = ?{derived}", (transaction_id,)).fetchone()[0])
    except sqlite3.Error:
        return 0


def form_values(conn: sqlite3.Connection, transaction_id: int) -> dict[str, Any]:
    """The stored row as form values (to correct it): manual details where they exist, otherwise the booked values."""
    row = _stored(conn, transaction_id)
    notes = _notes(row["notes"])
    taxes = notes.get("taxes") if notes.get("manual_entry") else None
    kind = row["transaction_type"]
    values = {
        "transaction_id": int(row["id"]), "portfolio_id": int(row["portfolio_id"]), "security_id": int(row["security_id"]), "isin": row["isin"], "name": row["name"],
        "transaction_type": kind, "trade_date": str(row["transaction_date"])[:10], "trade_time": str(row["transaction_date"])[11:19] or None,
        "shares": row["shares"] or None, "price": notes.get("price_trade") if notes.get("manual_entry") else (row["price"] or None),
        "currency": notes.get("trade_currency") or row["currency"], "gross": notes.get("gross_trade") if notes.get("manual_entry") else row["amount"],
        "fx_rate": notes.get("fx_rate"), "fees": row["fees"] or 0.0, "net": notes.get("net"), "broker": row["broker"],
        "reference": notes.get("reference"), "note": notes.get("note"), "manual": bool(notes.get("manual_entry")),
        "imported_from": None if notes.get("manual_entry") else (notes.get("import_source") or ("parqet" if "parqet_realizedgains" in notes or str(row["external_id"] or "").startswith("parqet") else "import")),
        "campaign_events": _campaign_events(conn, int(row["id"])), "transfer_pair_id": notes.get("transfer_pair_id"),
        "opening_takeover": bool(notes.get(OPENING_FLAG)), "original_purchase_date": notes.get("original_purchase_date"),
    }
    if taxes is not None:
        values.update({key: taxes.get(key, 0.0) for key in TAX_FIELDS})
    else:  # an imported row knows only the sum: it is shown as KapESt (or withholding tax for a dividend) and can be split up
        values.update({key: 0.0 for key in TAX_FIELDS})
        values["withholding_tax" if kind == "DIVIDEND" else "kapest"] = row["taxes"] or 0.0
    return values


def _correction(conn: sqlite3.Connection, transaction_id: int, values: Mapping[str, Any]) -> tuple[sqlite3.Row, Booking, str]:
    row = _stored(conn, transaction_id)
    kind = row["transaction_type"]
    if kind in ("TRANSFERIN", "TRANSFEROUT", "COST"):
        raise ManualTransactionError(T("Depotüberträge und Kostenbuchungen werden storniert und neu erfasst, nicht geändert"))
    merged = {**form_values(conn, transaction_id), **{k: v for k, v in values.items() if k not in ("portfolio_id", "security_id", "isin", "transaction_type")}}
    booking = build_booking(conn, merged, kind=kind, exclude=int(row["id"]))
    events = _campaign_events(conn, int(row["id"]))
    if events and (abs(float(row["shares"] or 0.0) - booking.shares) > _EPS or str(row["transaction_date"])[:10] != booking.day):
        raise ManualTransactionError(T("Die Transaktion ist mit einer Swing-Kampagne verknüpft: Stückzahl und Datum bleiben, damit die Kampagne stimmt. Andere Angaben können geändert werden."))
    moment = row["transaction_date"] if str(row["transaction_date"])[:10] == booking.day and not values.get("trade_time") else _free_moment(conn, booking, exclude=int(row["id"]))
    return row, booking, moment


def _apply_correction(conn: sqlite3.Connection, row: sqlite3.Row, booking: Booking, moment: str) -> dict[str, Any]:
    """Inside an open transaction: update the row, take back an imported result, rebuild and recompute; returns the change of the realized gain."""
    old = _notes(row["notes"])
    history = list(old.get("corrections") or [])
    history.append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "before": {k: row[k] for k in ("transaction_date", "shares", "price", "amount", "fees", "taxes", "currency", "broker")}})
    imported_result = 0.0 if old.get("manual_entry") else realized_of_notes(old)
    notes = {k: v for k, v in old.items() if k not in ("realized_gain", "parqet_realizedgains", "cost_basis_removed", "realized_basis")}
    if old.get("manual_entry") and old.get("realized_gain") is not None:
        notes["realized_gain"] = old["realized_gain"]  # recomputed below against the stored value
    notes.update(booking.details)
    notes["corrections"] = history
    if imported_result:
        notes["imported_realized_gain"] = imported_result  # kept for the record; the result is now the average-cost result of the corrected row
    conn.execute("UPDATE main.transactions SET transaction_date = ?, shares = ?, price = ?, amount = ?, fees = ?, taxes = ?, currency = ?, broker = ?, notes = ? "
                 "WHERE id = ?", (moment, booking.shares, booking.price, booking.amount, booking.fees, booking.taxes, booking.currency, booking.broker,
                                  json.dumps(notes, sort_keys=True, ensure_ascii=False), int(row["id"])))
    ti._rebuild_position(conn, int(row["security_id"]), portfolio_id=int(row["portfolio_id"]))
    if imported_result:
        conn.execute("UPDATE main.portfolio_position SET realized_gain = COALESCE(realized_gain, 0) - ? WHERE portfolio_id = ? AND security_id = ?",
                     (imported_result, int(row["portfolio_id"]), int(row["security_id"])))
    _check_quantities(_replay(conn, int(row["portfolio_id"]), int(row["security_id"])), T("Bestand nach der Korrektur"))
    return {"realized_change": recompute_manual_results(conn, int(row["portfolio_id"]), int(row["security_id"])) - imported_result}


def _simulate(conn: sqlite3.Connection, work: Any) -> Any:
    """Run ``work(copy)`` on an in-memory copy of the database (the preview of a correction or a cancellation)."""
    copy = sqlite3.connect(":memory:", isolation_level=None)
    copy.row_factory = sqlite3.Row
    try:
        conn.backup(copy)
        copy.execute("BEGIN")
        result = work(copy)
        copy.execute("COMMIT")
        return result
    finally:
        copy.close()


def correct(conn: sqlite3.Connection, transaction_id: int, values: Mapping[str, Any], *, write: bool) -> dict[str, Any]:
    """Preview or save the correction of a stored row (same id; position, results, dividends and performance follow)."""
    row, booking, moment = _correction(conn, transaction_id, values)
    pid, sid = int(row["portfolio_id"]), int(row["security_id"])
    before = {"position": _position(conn, pid, sid), "dividends_net": _dividends(conn, pid, sid)}
    old_effect = cash_effect(row["transaction_type"], _stored_net(row), row["currency"] or "EUR")
    new_effect = cash_effect(booking.kind, booking.net, booking.currency)
    effect = None if old_effect is None or new_effect is None else round(new_effect - old_effect, 2)

    def work(target: sqlite3.Connection) -> dict[str, Any]:
        change = _apply_correction(target, _stored(target, transaction_id), booking, moment)
        stored = _notes(target.execute("SELECT notes FROM main.transactions WHERE id = ?", (int(transaction_id),)).fetchone()[0])
        return {**change, "after": {"position": _position(target, pid, sid), "dividends_net": _dividends(target, pid, sid)}, "realized_gain": stored.get("realized_gain")}

    imported = not _notes(row["notes"]).get("manual_entry")
    warning = (T("Die Transaktion stammt aus einem Import. Nach der Korrektur weicht sie von der Importdatei ab: ein erneuter Import derselben Datei meldet sie als Konflikt, bis die Quelle ebenfalls korrigiert ist.")) if imported else None
    if not write:
        result = _simulate(conn, work)
        return {"ok": True, "transaction_id": int(transaction_id), "booking": _booking_view(booking), "before": before, **result, "cash_effect_eur": effect,
                "cash": cash_plan(conn, pid, booking.day, effect), "warning": warning}
    conn.execute("BEGIN IMMEDIATE")
    try:
        result = work(conn)
        cash = _adjust_cash(conn, pid, effect, T("Korrektur Transaktion {0}", transaction_id)) if values.get("adjust_cash") else None
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return {"ok": True, "transaction_id": int(transaction_id), "before": before, **result, "cash": cash, "warning": warning}


def _stored_net(row: sqlite3.Row) -> float:
    notes = _notes(row["notes"])
    if notes.get("net") is not None:
        return float(notes["net"])
    amount, fees, taxes = float(row["amount"] or 0.0), float(row["fees"] or 0.0), float(row["taxes"] or 0.0)
    return amount + fees + taxes if row["transaction_type"] == "BUY" else amount - fees - taxes


def cancel(conn: sqlite3.Connection, transaction_id: int, *, write: bool, adjust_cash: bool = False) -> dict[str, Any]:
    """Preview or delete a manual entry (Storno); a transfer goes with its counterpart.  Imported rows are corrected, not deleted: the source would bring
    them back."""
    row = _stored(conn, transaction_id)
    notes = _notes(row["notes"])
    if not notes.get("manual_entry"):
        raise ManualTransactionError(T("Nur manuell erfasste Transaktionen können storniert werden; eine importierte wird in der Quelle korrigiert oder hier geändert"))
    ids = [int(row["id"])] + ([int(notes["transfer_pair_id"])] if notes.get("transfer_pair_id") else [])
    for tid in ids:
        if _campaign_events(conn, tid, own_events=False):
            raise ManualTransactionError(T("Transaktion {0} hat die Swing-Kampagne eröffnet oder ist mit einem eigens erfassten Kampagnenereignis verknüpft; erst die Kampagne bearbeiten (viper-ai run Manage-TradingSwingCampaigns.py)", tid))
    effect = cash_effect(row["transaction_type"], _stored_net(row), row["currency"] or "EUR")
    effect = -effect if effect else effect
    pairs = [(int(r["portfolio_id"]), int(r["security_id"])) for r in (_stored(conn, tid) for tid in ids)]

    def work(target: sqlite3.Connection) -> dict[str, Any]:
        for tid in ids:
            stored = _notes(target.execute("SELECT notes FROM main.transactions WHERE id = ?", (tid,)).fetchone()[0])
            located = target.execute("SELECT portfolio_id, security_id FROM main.transactions WHERE id = ?", (tid,)).fetchone()
            pid, sid = int(located[0]), int(located[1])
            if _campaign_events(target, tid):  # the add/reduction the campaign reconciliation derived from this entry goes with it
                target.execute("DELETE FROM main.swing_campaign_event WHERE transaction_id = ?", (tid,))
            target.execute("DELETE FROM main.transactions WHERE id = ?", (tid,))
            ti._rebuild_position(target, sid, portfolio_id=pid)
            if stored.get("realized_gain"):
                target.execute("UPDATE main.portfolio_position SET realized_gain = COALESCE(realized_gain, 0) - ? WHERE portfolio_id = ? AND security_id = ?",
                               (float(stored["realized_gain"]), pid, sid))
        for pid, sid in sorted(set(pairs)):
            _check_quantities(_replay(target, pid, sid), T("Bestand nach dem Storno"))
            recompute_manual_results(target, pid, sid)
        return {"after": {f"{pid}:{sid}": _position(target, pid, sid) for pid, sid in sorted(set(pairs))}}

    before = {f"{pid}:{sid}": _position(conn, pid, sid) for pid, sid in sorted(set(pairs))}
    if not write:
        return {"ok": True, "transaction_ids": ids, "before": before, **_simulate(conn, work), "cash_effect_eur": effect,
                "cash": cash_plan(conn, pairs[0][0], str(row["transaction_date"])[:10], effect)}
    conn.execute("BEGIN IMMEDIATE")
    try:
        result = work(conn)
        cash = _adjust_cash(conn, pairs[0][0], effect, T("Storno Transaktion {0}", transaction_id)) if adjust_cash else None
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return {"ok": True, "transaction_ids": ids, "before": before, **result, "cash": cash}


# ---------------------------------------------------------------------------------------------------------------------------------
# Several entries at once (v1.10.0 DM04): the table of the transaction page
# ---------------------------------------------------------------------------------------------------------------------------------
BATCH_LIMIT = 200
BATCH_NUMBERS = ("shares", "price", "gross", "fees", "taxes", "fx_rate", "net")
BATCH_KINDS = {"BUY": "BUY", "KAUF": "BUY", "SELL": "SELL", "VERKAUF": "SELL", "TEILVERKAUF": "SELL", "DIVIDEND": "DIVIDEND", "DIVIDENDE": "DIVIDEND",
               "AUSSCHÜTTUNG": "DIVIDEND", "OPENING": "OPENING", "ANFANGSBESTAND": "OPENING", "ANFANGSBESTAND (ÜBERNAHME)": "OPENING"}
BATCH_STRATEGIES = {"": None, "LONG_TERM": "long_term", "LONG-TERM": "long_term", "LONGTERM": "long_term", "SWING": "swing"}


def _batch_date(text: Any) -> Any:
    raw = str(text or "").strip()
    found = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", raw)
    return f"{found[3]}-{int(found[2]):02d}-{int(found[1]):02d}" if found else raw


def _batch_values(rows: list[Mapping[str, Any]], common: Mapping[str, Any]) -> list[tuple[dict[str, Any], Optional[str]]]:
    """(form values, error) of every table row: the depot, broker and currency of the batch (a row's own broker or currency wins), German kinds and
    dates, and the numbers read in the format of their column (``universal_import.column_style``: an ambiguous 1.085 is an error, never a guess)."""
    import universal_import as ui

    styles = {key: ui.column_style(row.get(key) for row in rows)["style"] for key in BATCH_NUMBERS}
    out: list[tuple[dict[str, Any], Optional[str]]] = []
    for row in rows:
        values: dict[str, Any] = {key: row.get(key) for key in ("isin", "name", "trade_date", "reference", "original_purchase_date", "campaign_opened_at")}
        values.update(portfolio_id=common.get("portfolio_id"), broker=row.get("broker") or common.get("broker"),
                      currency=row.get("currency") or common.get("currency") or "EUR", adjust_cash=bool(common.get("adjust_cash")))
        try:
            kind = BATCH_KINDS.get(str(row.get("transaction_type") or "").strip().upper())
            if kind is None:
                raise ManualTransactionError(T("Art unbekannt: {0} (Kauf, Verkauf, Dividende oder Anfangsbestand; Depotüberträge einzeln erfassen)", row.get('transaction_type') or '–'))
            strategy = str(row.get("strategy") or "").strip().upper()
            if strategy not in BATCH_STRATEGIES:
                raise ManualTransactionError(T("Strategie unbekannt: {0} (Long-Term oder Swing)", row.get('strategy')))
            values.update(transaction_type=kind, strategy=BATCH_STRATEGIES[strategy])
            values["trade_date"], values["original_purchase_date"] = _batch_date(values["trade_date"]), _batch_date(values["original_purchase_date"]) or None
            for key in BATCH_NUMBERS:
                try:
                    values[key] = ui.parse_number(row.get(key), styles[key] if styles[key] in ui.NUMBER_STYLES else "")
                except ui.UniversalImportError as exc:
                    raise ManualTransactionError(f"{key}: {exc}") from None
            taxes = values.pop("taxes")  # the table has one tax column: the sum, kept like an imported sum (withholding tax of a dividend, else KapESt)
            values["withholding_tax" if kind == "DIVIDEND" else "kapest"] = taxes
            out.append((values, None))
        except ManualTransactionError as exc:
            out.append((values, str(exc)))
    return out


def _copy(conn: sqlite3.Connection) -> sqlite3.Connection:
    copy = sqlite3.connect(":memory:", isolation_level=None)
    copy.row_factory = sqlite3.Row
    conn.backup(copy)
    return copy


def _batch_book(target: sqlite3.Connection, entries: list[tuple[dict[str, Any], Optional[str]]]) -> list[dict[str, Any]]:
    """Book the rows one after the other with ``create`` (each later row sees the earlier ones); a faulty row is reported and the others go on."""
    results = []
    for number, (values, error) in enumerate(entries, start=1):
        line: dict[str, Any] = {"row": number, "ok": False, "message": error}
        if error is None:
            try:
                created = create(target, values)
                booked = _stored(target, created["transaction_id"])
                line.update(ok=True, transaction_id=created["transaction_id"], security_id=created["security_id"], name=booked["name"], kind=values["transaction_type"],
                            day=str(booked["transaction_date"])[:10], shares=booked["shares"], amount=booked["amount"], currency=booked["currency"],
                            cash=(created.get("cash") or {}).get("cash_available"))
            except (ManualTransactionError, ti.TransactionImportError, ValueError) as exc:
                line["message"] = str(exc)
        results.append(line)
    return results


def _refuse_rebooking(conn: sqlite3.Connection, portfolio_id: int, lines: list[dict[str, Any]]) -> None:
    """A row the depot already holds before the batch (same security, type, day, shares and amount) is an error: a table sent twice books nothing
    twice.  A real second partial fill of the same size is entered on its own (with its time)."""
    for line in lines:
        if not line["ok"]:
            continue
        found = conn.execute("SELECT id FROM main.transactions WHERE portfolio_id = ? AND security_id = ? AND transaction_type = ? AND substr(transaction_date, 1, 10) = ? "
                             "AND abs(COALESCE(shares, 0) - ?) < 1e-9 AND abs(COALESCE(amount, 0) - ?) < 0.005 LIMIT 1",
                             (portfolio_id, line["security_id"], stored_type(line["kind"]), line["day"], line["shares"] or 0.0, line["amount"] or 0.0)).fetchone()
        if found:
            line.update(ok=False, message=T("bereits gebucht (Transaktion {0}): eine gleich große zweite Teilausführung einzeln mit Uhrzeit erfassen", found[0]))


def batch(conn: sqlite3.Connection, rows: list[Mapping[str, Any]], common: Mapping[str, Any], *, write: bool = False) -> dict[str, Any]:
    """Check (``write`` False) or book several entries of the table through the same path as one entry, all or nothing.

    The check books every row on an in-memory copy and reports each row's result or error, and the positions after all rows.  A write checks again
    the same way and books only when every row is bookable; if a row still fails on the real database, the booking tables are restored to their state
    before the batch (``_restore_booking``; what scheduled tasks wrote meanwhile stays).  The depot is that of the batch, always named explicitly."""
    if common.get("portfolio_id") in (None, "", "all"):
        raise ManualTransactionError(T("Zieldepot fehlt: die Mehrfacherfassung bucht immer in genau ein gewähltes Depot"))
    rows = [r for r in rows if any(str(v or "").strip() for v in r.values())]
    if not rows:
        raise ManualTransactionError(T("Keine Zeilen erfasst"))
    if len(rows) > BATCH_LIMIT:
        raise ManualTransactionError(T("Höchstens {0} Zeilen auf einmal", BATCH_LIMIT))
    entries = _batch_values(rows, common)
    copy = _copy(conn)
    try:
        lines = _batch_book(copy, entries)
        _refuse_rebooking(conn, int(common["portfolio_id"]), lines)
        touched = sorted({(int(common["portfolio_id"]), line["security_id"]) for line in lines if line["ok"]})
        positions = [{"security_id": sid, "name": _security_label(copy, sid), "before": _position(conn, pid, sid), "after": _position(copy, pid, sid)}
                     for pid, sid in touched]
    finally:
        copy.close()
    ok = all(line["ok"] for line in lines)
    result = {"ok": ok, "written": False, "rows": lines, "positions": positions, "count": len(lines), "errors": sum(not line["ok"] for line in lines)}
    if not write or not ok:
        return result
    snapshot = _copy(conn)
    try:
        for number, (values, _) in enumerate(entries, start=1):
            try:
                lines[number - 1]["transaction_id"] = create(conn, values)["transaction_id"]
            except Exception as exc:
                _restore_booking(conn, snapshot)  # all or nothing: the rows booked before this one go again
                raise ManualTransactionError(T("Zeile {0}: {1} – nichts gebucht", number, exc)) from exc
    finally:
        snapshot.close()
    return {**result, "written": True}


# The tables a booking writes; no scheduled task writes them.  Market data, FX rates, news, fundamentals and valuations a task writes meanwhile stay.
BOOKING_TABLES = ("transactions", "portfolio_position", "strategy_assignment", "swing_campaign", "swing_campaign_event", "portfolio_capital_state", "imports")


def _restore_booking(conn: sqlite3.Connection, snapshot: sqlite3.Connection) -> None:
    """Undo a batch that failed halfway: the booking tables as in ``snapshot`` (taken right before the batch), securities the batch created removed
    (with their provider symbols) and ISIN / WKN the batch filled in emptied again, in one transaction.  Unlike a restore of the whole database
    this keeps what scheduled tasks wrote in the meantime."""
    def ids(table: str, source: sqlite3.Connection) -> set[int]:
        return {int(r[0]) for r in source.execute(f"SELECT id FROM main.{table}")}

    if conn.in_transaction:
        conn.execute("ROLLBACK")
    keys = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    conn.execute("PRAGMA foreign_keys = OFF")  # the rows are put back exactly; a cascade must not run while a table is emptied
    conn.execute("BEGIN IMMEDIATE")
    try:
        for table in BOOKING_TABLES:
            columns = [r[1] for r in snapshot.execute(f"PRAGMA main.table_info({table})")]
            if not columns:
                continue
            conn.execute(f"DELETE FROM main.{table}")
            names = ", ".join(columns)
            conn.executemany(f"INSERT INTO main.{table} ({names}) VALUES ({', '.join('?' * len(columns))})",
                             [tuple(r) for r in snapshot.execute(f"SELECT {names} FROM main.{table}")])
        new = sorted(ids("security", conn) - ids("security", snapshot))
        for sid in new:
            conn.execute("DELETE FROM main.source_symbols WHERE security_id = ?", (sid,))
            conn.execute("DELETE FROM main.security WHERE id = ?", (sid,))
        for sid, isin, wkn in snapshot.execute("SELECT id, isin, wkn FROM main.security WHERE isin IS NULL OR wkn IS NULL"):
            conn.execute("UPDATE main.security SET isin = CASE WHEN ? IS NULL THEN NULL ELSE isin END, wkn = CASE WHEN ? IS NULL THEN NULL ELSE wkn END WHERE id = ?",
                         (isin, wkn, sid))
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.execute(f"PRAGMA foreign_keys = {'ON' if keys else 'OFF'}")


def _security_label(conn: sqlite3.Connection, security_id: int) -> str:
    row = conn.execute("SELECT name, symbol, isin FROM main.security WHERE id = ?", (security_id,)).fetchone()
    return (row["name"] or row["symbol"] or row["isin"] or str(security_id)) if row else str(security_id)


def choices(conn: sqlite3.Connection) -> dict[str, Any]:
    """What the form offers: the active depots and the securities (held ones first)."""
    depots = [dict(r) for r in conn.execute("SELECT id, name FROM main.portfolio WHERE active = 1 ORDER BY id")]
    securities = [dict(r) for r in conn.execute(
        "SELECT s.id, s.symbol, s.isin, s.name, s.currency, COALESCE((SELECT SUM(p.shares) FROM main.portfolio_position p WHERE p.security_id = s.id), 0) AS held "
        "FROM main.security s ORDER BY held > 0 DESC, s.name COLLATE NOCASE")]
    held = [dict(r) for r in conn.execute("SELECT portfolio_id, security_id, shares, currency FROM main.portfolio_position WHERE shares > 0")]
    return {"depots": depots, "securities": securities, "held": held, "kinds": list(KINDS), "tax_fields": TAX_LABELS}
