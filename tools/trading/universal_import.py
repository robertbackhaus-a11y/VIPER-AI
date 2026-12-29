# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0
"""Universal CSV import (v1.10.0, DM05): field mapping and format normalisation in front of the canonical import.

A broker file with any column names and order, delimiter, encoding, date and number format and its own transaction labels becomes a canonical
Trading CSV (``transaction_import.CANONICAL_COLUMNS``).  Everything after that is the existing import: security resolution, duplicate detection,
import plan, decisions, confirmation and booking (format ``canonical``, incremental: a transaction that is missing from a later file is never read
as a deletion).  This module adds no import, booking or valuation logic of its own.

Nothing is guessed.  An ambiguous number format (``1.085``), an ambiguous date format (``01/02/2026``) or an unknown transaction label has to be
decided by the user; cash movements, corporate actions and reversals are never turned into a delivery, a cost, a dividend or a buy.  A faulty row is
reported with its reason and left out; it does not stop the other rows of the file.

Also here: the per-column number format used by the table entry of the transaction page (``manual_transactions.batch``), the reusable import
profiles (JSON in the settings folder) and the downloadable VIPER CSV template.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional

import transaction_import as ti
from engine_i18n import T, Texts

ROLES: dict[str, str] = Texts({
    "transaction_date": "Datum", "transaction_type": "Transaktionsart", "isin": "ISIN", "wkn": "WKN", "symbol": "Symbol", "name": "Wertpapiername",
    "shares": "Stückzahl", "price": "Kurs", "amount": "Betrag (brutto)", "fees": "Gebühren", "taxes": "Steuern", "fx_rate": "Devisenkurs",
    "net": "Nettobetrag", "currency": "Währung", "broker": "Broker", "reference": "Transaktionsreferenz", "portfolio": "Zieldepot", "notes": "Notiz",
})
NUMBER_ROLES = ("shares", "price", "amount", "fees", "taxes", "fx_rate", "net")
# header aliases, compared in the form of _key (lower case, umlauts spelled out, letters and digits only)
ALIASES: dict[str, tuple[str, ...]] = {
    "transaction_date": ("transactiondate", "date", "datum", "tradedate", "handelstag", "handelsdatum", "buchungstag", "buchungsdatum", "ausfuehrungsdatum",
                         "schlusstag", "valuta", "valutadatum", "executiondate", "bookingdate"),
    "transaction_type": ("transactiontype", "type", "typ", "art", "transaktionsart", "vorgang", "buchungsart", "geschaeftsart", "action", "activity"),
    "isin": ("isin",),
    "wkn": ("wkn",),
    "symbol": ("symbol", "ticker", "tickersymbol"),
    "name": ("name", "wertpapier", "wertpapiername", "bezeichnung", "security", "securityname", "instrument", "titel"),
    "shares": ("shares", "stueck", "stueckzahl", "anzahl", "menge", "quantity", "units"),
    "price": ("price", "kurs", "preis", "ausfuehrungskurs", "unitprice", "pricepershare"),
    "amount": ("amount", "betrag", "bruttobetrag", "brutto", "kurswert", "gross", "grossamount"),
    "fees": ("fees", "fee", "gebuehr", "gebuehren", "provision", "kosten", "commission", "entgelt"),
    "taxes": ("taxes", "tax", "steuer", "steuern", "kapitalertragsteuer", "abgeltungsteuer"),
    "fx_rate": ("fxrate", "devisenkurs", "wechselkurs", "exchangerate", "umrechnungskurs"),
    "net": ("net", "netto", "nettobetrag", "netamount", "endbetrag", "ausmachenderbetrag"),
    "currency": ("currency", "waehrung", "ccy", "handelswaehrung"),
    "broker": ("broker", "bank"),
    "reference": ("reference", "referenz", "transaktionsreferenz", "externalid", "orderid", "ordernummer", "auftragsnummer", "transactionid"),
    "portfolio": ("portfolio", "depot", "zieldepot", "depotname", "account"),
    "notes": ("notes", "notiz", "bemerkung", "kommentar", "comment", "memo"),
}
TYPE_TEXT = Texts({"BUY": "Kauf", "SELL": "Verkauf", "DIVIDEND": "Dividende", "TRANSFERIN": "Einlieferung", "TRANSFEROUT": "Auslieferung", "COST": "Kosten",
             "SKIP": "nicht importieren"})
KNOWN_TYPES: dict[str, tuple[str, ...]] = {
    "BUY": ("buy", "kauf", "purchase", "wertpapierkauf", "sparplan", "sparplanausfuehrung", "savingsplan"),
    "SELL": ("sell", "verkauf", "sale", "teilverkauf", "wertpapierverkauf"),
    "DIVIDEND": ("dividend", "dividende", "dividendengutschrift", "ausschuettung", "distribution", "ertragsausschuettung"),
    "TRANSFERIN": ("transferin", "einlieferung", "depoteingang"),
    "TRANSFEROUT": ("transferout", "auslieferung", "depotausgang"),
}
# labels that are no security transaction of the import: never mapped to a type (in any spelling that contains the word)
NOT_IMPORTABLE: tuple[tuple[tuple[str, ...], str], ...] = (
    (("storno", "rueckabwicklung", "reversal", "cancel"), "Storno oder Rückabwicklung: die ursprüngliche Transaktion unter Transaktionen stornieren"),
    (("einzahlung", "auszahlung", "deposit", "withdraw", "einlage", "entnahme"), "Cash-Bewegung: auf der Seite Kapital als Ein- oder Auszahlung erfassen"),
    (("split", "bonus", "gratisaktie", "kapitalmassnahme", "spinoff", "abspaltung", "umtausch", "fusion", "merger"),
     "Kapitalmaßnahme: auf der Seite Kapital erfassen, nicht als Kauf, Einlieferung oder Dividende"),
    (("zins", "interest"), "Zinsen sind keine Wertpapiertransaktion"),
)
ENCODINGS = {"utf-8-sig": "UTF-8", "cp1252": "Windows-1252", "iso-8859-1": "ISO-8859-1", "utf-16": "UTF-16"}
DELIMITERS = Texts({";": "Semikolon", ",": "Komma", "\t": "Tabulator", "|": "Senkrechter Strich"})
DATE_FORMATS = Texts({"%Y-%m-%d": "JJJJ-MM-TT", "%d.%m.%Y": "TT.MM.JJJJ", "%d.%m.%y": "TT.MM.JJ", "%d/%m/%Y": "TT/MM/JJJJ", "%m/%d/%Y": "MM/TT/JJJJ",
                "%Y/%m/%d": "JJJJ/MM/TT", "%d-%m-%Y": "TT-MM-JJJJ"})
NUMBER_STYLES = Texts({"dot": "Dezimalpunkt (1,234.56)", "comma": "Dezimalkomma (1.234,56)"})
FX_DIRECTIONS = Texts({"per_eur": "1 EUR = Kurs × Handelswährung", "per_foreign": "1 Einheit Handelswährung = Kurs × EUR"})
TOLERANCE = 0.02
MAX_ROWS = 20_000


class UniversalImportError(ti.TransactionImportError):
    """A problem the user solves in the mapping (German, shown on the page)."""


def _key(text: Any) -> str:
    raw = str(text or "").strip().lower()
    for source, target in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        raw = raw.replace(source, target)
    return re.sub(r"[^a-z0-9]", "", raw)


# ---------------------------------------------------------------------------------------------------------------------------------
# Numbers: the format of a column, then each value strictly in that format
# ---------------------------------------------------------------------------------------------------------------------------------
_CLEAN = re.compile(r"[\s\u00a0\u202f'€$£]|EUR|USD|CHF|GBP", re.IGNORECASE)


def _bare(text: Any) -> str:
    """The digits and separators of a value (no blanks, currency signs or sign)."""
    raw = _CLEAN.sub("", str(text or "").strip())
    if raw.startswith("(") and raw.endswith(")"):
        raw = raw[1:-1]
    return raw.strip("+-")


def _grouped(head: str) -> bool:
    """``head`` (before the decimal separator) is a valid thousands grouping like 1, 12, 123 or 1.234.567 without the separators."""
    return bool(re.fullmatch(r"[1-9]\d{0,2}", head))


def number_style(text: Any) -> str:
    """What a single value says about its column: ``dot`` (decimal point), ``comma`` (decimal comma), ``ambiguous`` (``1.085``, ``12,345``) or
    ``none`` (no separator).  Raises for text that is no number."""
    raw = _bare(text)
    if not raw:
        return "none"
    if not re.fullmatch(r"[\d.,]+", raw) or not re.search(r"\d", raw):
        raise UniversalImportError(T("keine Zahl: {0}", f"{text!r}"))
    dots, commas = raw.count("."), raw.count(",")
    if dots and commas:
        return "dot" if raw.rfind(".") > raw.rfind(",") else "comma"
    if not dots and not commas:
        return "none"
    sep = "." if dots else ","
    if dots + commas > 1:  # 1.234.567 / 1,234,567: the repeated separator groups thousands
        return "comma" if sep == "." else "dot"
    head, tail = raw.split(sep)
    if len(tail) == 3 and _grouped(head):
        return "ambiguous"
    return "dot" if sep == "." else "comma"


def column_style(values: Iterable[Any]) -> dict[str, Any]:
    """The number format of a column: ``dot``, ``comma``, ``none`` (whole numbers only), ``ambiguous`` (must be chosen) or ``conflict``."""
    seen: dict[str, list[str]] = {"dot": [], "comma": [], "ambiguous": [], "invalid": []}
    for value in values:
        try:
            style = number_style(value)
        except UniversalImportError:
            style = "invalid"
        if style != "none":
            seen[style].append(str(value).strip())
    definite = [s for s in ("dot", "comma") if seen[s]]
    if len(definite) > 1:
        style = "conflict"
    elif definite:
        style = definite[0]
    else:
        style = "ambiguous" if seen["ambiguous"] else "none"
    return {"style": style, "examples": (seen["ambiguous"] or seen["dot"] or seen["comma"])[:3], "invalid": seen["invalid"][:3]}


def parse_number(text: Any, style: str) -> Optional[float]:
    """A value in the column's format (``dot`` or ``comma``; with ``none``/``ambiguous`` only values without separators).  The sign is dropped:
    the direction comes from the transaction type.  Raises for anything that does not fit the format."""
    raw = _bare(text)
    if not raw:
        return None
    if not re.fullmatch(r"[\d.,]+", raw):
        raise UniversalImportError(T("keine Zahl: {0}", f"{text!r}"))
    decimal, group = {"dot": (".", ","), "comma": (",", ".")}.get(style, ("", ""))
    if not decimal:
        if "." in raw or "," in raw:
            raise UniversalImportError(T("Zahlenformat nicht eindeutig: {0} (bitte das Zahlenformat der Spalte wählen)", f"{text!r}"))
        return float(raw)
    head, _, tail = raw.partition(decimal)
    if decimal in tail or group in tail or (tail == "" and raw.endswith(decimal)):
        raise UniversalImportError(T("{0} passt nicht zum Zahlenformat {1}", f"{text!r}", NUMBER_STYLES[style]))
    if group in head:
        parts = head.split(group)
        if not _grouped(parts[0]) or any(len(p) != 3 for p in parts[1:]):
            raise UniversalImportError(T("{0} passt nicht zum Zahlenformat {1}", f"{text!r}", NUMBER_STYLES[style]))
        head = "".join(parts)
    if not head.isdigit() or (tail and not tail.isdigit()):
        raise UniversalImportError(T("keine Zahl: {0}", f"{text!r}"))
    return float(f"{head}.{tail}" if tail else head)


# ---------------------------------------------------------------------------------------------------------------------------------
# Dates and transaction labels
# ---------------------------------------------------------------------------------------------------------------------------------
def _date_part(text: Any) -> str:
    raw = str(text or "").strip()
    return re.split(r"[T ]", raw, maxsplit=1)[0] if raw else ""


def date_candidates(values: Iterable[Any]) -> list[str]:
    """The date formats that read every value of the column; formats that read them all to the same days count as one."""
    days = [_date_part(v) for v in values if _date_part(v)]
    found: dict[tuple[str, ...], str] = {}
    for fmt in DATE_FORMATS:
        try:
            result = tuple(datetime.strptime(d, fmt).date().isoformat() for d in days)
        except ValueError:
            continue
        found.setdefault(result, fmt)
    return list(found.values())


def parse_date(text: Any, fmt: str) -> str:
    part = _date_part(text)
    if not part:
        raise UniversalImportError(T("Datum fehlt"))
    try:
        return datetime.strptime(part, fmt).date().isoformat()
    except ValueError:
        raise UniversalImportError(T("Datum {0} passt nicht zum Format {1}", f"{part!r}", DATE_FORMATS.get(fmt, fmt))) from None


def classify_label(label: str) -> tuple[Optional[str], Optional[str], bool]:
    """(type, reason, fixed) of a source label: a known type, ``SKIP`` with the reason for a label that is no security transaction (fixed: cannot be
    mapped to a type), or (None, None, False) for an unknown label the user has to assign."""
    key = _key(label)
    for words, reason in NOT_IMPORTABLE:
        if any(word in key for word in words):
            return "SKIP", T(reason), True
    if key.upper() in ti.SUPPORTED_TYPES:
        return key.upper(), None, False
    for kind, aliases in KNOWN_TYPES.items():
        if key in aliases:
            return kind, None, False
    return None, None, False


# ---------------------------------------------------------------------------------------------------------------------------------
# Reading the file
# ---------------------------------------------------------------------------------------------------------------------------------
def decode(raw: bytes, encoding: str = "") -> tuple[str, str]:
    if encoding:
        if encoding not in ENCODINGS:
            raise UniversalImportError(T("Zeichenkodierung nicht unterstützt: {0}", encoding))
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            raise UniversalImportError(T("Die Datei ist nicht in {0} kodiert", ENCODINGS[encoding])) from None
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16"), "utf-16"
    try:
        return raw.decode("utf-8-sig"), "utf-8-sig"
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="strict"), "cp1252"


def sniff_delimiter(text: str) -> str:
    lines = [line for line in text.splitlines() if line.strip()][:20]
    try:
        return csv.Sniffer().sniff("\n".join(lines), delimiters="".join(DELIMITERS)).delimiter
    except csv.Error:
        header = lines[0] if lines else ""
        best = max(DELIMITERS, key=header.count)
        if not header.count(best):
            raise UniversalImportError(T("Kein Trennzeichen erkannt: bitte das Trennzeichen wählen")) from None
        return best


def read_table(raw: bytes, encoding: str = "", delimiter: str = "") -> dict[str, Any]:
    """Header and rows of the file (the first non-empty row is the header; empty rows are left out)."""
    text, encoding = decode(raw, encoding)
    if delimiter and delimiter not in DELIMITERS:
        raise UniversalImportError(T("Trennzeichen nicht unterstützt"))
    delimiter = delimiter or sniff_delimiter(text)
    rows = [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter) if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise UniversalImportError(T("Die Datei hat keine Datenzeilen unter der Kopfzeile"))
    if len(rows) - 1 > MAX_ROWS:
        raise UniversalImportError(T("Mehr als {0} Zeilen: bitte die Datei teilen", MAX_ROWS))
    header, seen = [], {}
    for name in rows[0]:
        name = name.strip() or T("Spalte {0}", len(header) + 1)
        seen[name] = seen.get(name, 0) + 1
        header.append(name if seen[name] == 1 else f"{name} ({seen[name]})")
    body = [dict(zip(header, [c.strip() for c in r] + [""] * (len(header) - len(r)))) for r in rows[1:]]
    return {"encoding": encoding, "delimiter": delimiter, "header": header, "rows": body}


def propose_columns(header: Iterable[str]) -> dict[str, str]:
    by_key = {_key(name): name for name in header}
    columns: dict[str, str] = {}
    for role, aliases in ALIASES.items():
        found = next((by_key[a] for a in aliases if a in by_key and by_key[a] not in columns.values()), None)
        if found:
            columns[role] = found
    return columns


def clean_mapping(data: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    """The mapping as stored in a profile: only known keys and values."""
    data = data or {}
    return {
        "encoding": str(data.get("encoding") or "") if data.get("encoding") in ENCODINGS else "",
        "delimiter": str(data.get("delimiter") or "") if data.get("delimiter") in DELIMITERS else "",
        "columns": {r: str(c) for r, c in (data.get("columns") or {}).items() if r in ROLES and c},
        "number_styles": {r: s for r, s in (data.get("number_styles") or {}).items() if r in NUMBER_ROLES and s in NUMBER_STYLES},
        "date_format": str(data.get("date_format") or "") if data.get("date_format") in DATE_FORMATS else "",
        "type_map": {str(k): v for k, v in (data.get("type_map") or {}).items() if v in TYPE_TEXT},
        "currency": str(data.get("currency") or "").strip().upper()[:3],
        "broker": str(data.get("broker") or "").strip()[:80],
        "fx_direction": data.get("fx_direction") if data.get("fx_direction") in FX_DIRECTIONS else "per_eur",
    }


def analyse(raw: bytes, mapping: Optional[Mapping[str, Any]] = None) -> dict[str, Any]:
    """What the file is and what still has to be decided: format, sample rows, column mapping (given or proposed), the number format of each number
    column, the date format and the transaction labels with their assignment.  ``problems`` lists the open decisions."""
    m = clean_mapping(mapping)
    table = read_table(raw, m["encoding"], m["delimiter"])
    header, rows = table["header"], table["rows"]
    columns = {r: c for r, c in m["columns"].items() if c in header} if m["columns"] else propose_columns(header)
    problems: list[str] = []
    for role in ("transaction_date", "transaction_type"):
        if role not in columns:
            problems.append(T("Spalte für {0} zuordnen", ROLES[role]))
    if not any(r in columns for r in ("isin", "wkn", "symbol", "name")):
        problems.append(T("Eine Spalte für ISIN, WKN, Symbol oder Wertpapiername zuordnen"))
    if "currency" not in columns and not m["currency"]:
        problems.append(T("Spalte Währung zuordnen oder eine Währung für alle Zeilen angeben"))
    numbers: dict[str, Any] = {}
    for role in NUMBER_ROLES:
        if role not in columns:
            continue
        detected = column_style(row[columns[role]] for row in rows)
        chosen = m["number_styles"].get(role) or (detected["style"] if detected["style"] in NUMBER_STYLES else "")
        numbers[role] = {**detected, "chosen": chosen}
        if not chosen and detected["style"] in ("ambiguous", "conflict"):
            problems.append(T("Zahlenformat der Spalte {0} wählen (nicht eindeutig: {1})", columns[role], ', '.join(detected['examples'])))
    date: dict[str, Any] = {"candidates": [], "chosen": m["date_format"]}
    if "transaction_date" in columns:
        date["candidates"] = date_candidates(row[columns["transaction_date"]] for row in rows)
        if not date["chosen"] and len(date["candidates"]) == 1:
            date["chosen"] = date["candidates"][0]
        if not date["chosen"]:
            problems.append(T("Datumsformat wählen (") + (T("mehrere Formate möglich") if date["candidates"] else T("kein bekanntes Format erkannt")) + ")")
    labels: list[dict[str, Any]] = []
    if "transaction_type" in columns:
        counts: dict[str, int] = {}
        for row in rows:
            counts[row[columns["transaction_type"]]] = counts.get(row[columns["transaction_type"]], 0) + 1
        for label, count in counts.items():
            kind, reason, fixed = classify_label(label)
            chosen = "SKIP" if fixed else (m["type_map"].get(label) or kind)
            labels.append({"label": label, "count": count, "suggested": kind, "chosen": chosen, "reason": reason, "fixed": fixed})
            if not chosen:
                problems.append(T("Transaktionsart „{0}“ zuordnen ({1} Zeilen)", label, count))
    return {"encoding": table["encoding"], "delimiter": table["delimiter"], "header": header, "sample": [list(r.values()) for r in rows[:5]],
            "row_count": len(rows), "mapping": {**m, "encoding": table["encoding"], "delimiter": table["delimiter"], "columns": columns,
                                                "number_styles": {r: n["chosen"] for r, n in numbers.items() if n["chosen"]},
                                                "date_format": date["chosen"], "type_map": {x["label"]: x["chosen"] for x in labels if x["chosen"]}},
            "numbers": numbers, "date": date, "labels": labels, "problems": problems, "rows": rows}


# ---------------------------------------------------------------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------------------------------------------------------------
def _resolve_security(conn: sqlite3.Connection, values: dict[str, str]) -> None:
    """A row with only WKN or name: the ISIN/symbol of the one known security with that WKN or name (else the row is faulty)."""
    if values["isin"] or values["symbol"]:
        return
    for column, value in (("wkn", values["wkn"]), ("name", values["name"])):
        if not value:
            continue
        found = conn.execute(f"SELECT isin, symbol FROM main.security WHERE lower({column}) = lower(?)", (value,)).fetchall()
        if len(found) == 1 and (found[0]["isin"] or found[0]["symbol"]):
            values["isin"], values["symbol"] = found[0]["isin"] or "", "" if found[0]["isin"] else found[0]["symbol"]
            return
        if len(found) > 1:
            raise UniversalImportError(T("{0} {1} passt zu mehreren Wertpapieren: ISIN ergänzen", 'WKN' if column == 'wkn' else 'Name', f"{value!r}"))
    raise UniversalImportError(T("Wertpapier nicht erkannt: ISIN oder Symbol fehlt, und WKN bzw. Name sind keinem bekannten Wertpapier eindeutig zugeordnet"))


def _depots(conn: sqlite3.Connection) -> dict[str, tuple[int, str]]:
    depots: dict[str, tuple[int, str]] = {}
    for row in conn.execute("SELECT id, name FROM main.portfolio"):
        depots[_key(row["name"])] = depots[str(row["id"])] = (int(row["id"]), row["name"])
    return depots


def _row(number: int, row: Mapping[str, str], m: dict[str, Any], conn: sqlite3.Connection, portfolio_id: int,
         depots: dict[str, tuple[int, str]]) -> tuple[str, str, Optional[dict[str, str]]]:
    """(status, message, canonical values) of one source row: ``ok``, ``skipped`` (not for this import) or ``error``."""
    cols = m["columns"]
    get = lambda role: (row.get(cols[role]) or "").strip() if role in cols else ""  # noqa: E731
    label = get("transaction_type")
    kind = m["type_map"].get(label)
    if kind == "SKIP":
        return "skipped", classify_label(label)[1] or T("nicht importieren (so zugeordnet)"), None
    if kind not in ti.SUPPORTED_TYPES:
        raise UniversalImportError(T("Transaktionsart {0} ist nicht zugeordnet", f"{label!r}"))
    depot = get("portfolio")
    if depot:
        target = depots.get(_key(depot)) or depots.get(depot)
        if target is None:
            raise UniversalImportError(T("Depot {0} ist unbekannt", f"{depot!r}"))
        if target[0] != portfolio_id:
            return "skipped", T("gehört zu Depot {0}: mit diesem Depot gewählt erneut importieren", target[1]), None
    for role in ("fees", "taxes"):  # parse_number drops the sign; a refund must not turn into a payment (the canonical CSV refuses it as well)
        raw = _CLEAN.sub("", get(role))
        if raw.startswith("-") or raw.endswith("-") or (raw.startswith("(") and raw.endswith(")")):
            raise UniversalImportError(T("{0} negativ ({1}): Erstattungen werden nicht importiert, die Zeile bitte manuell erfassen", ROLES[role], get(role)))
    nums = {role: parse_number(get(role), m["number_styles"].get(role, "")) for role in NUMBER_ROLES}
    fees, taxes = nums["fees"] or 0.0, nums["taxes"] or 0.0
    currency = (get("currency") or m["currency"]).upper()
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise UniversalImportError(T("Währung fehlt oder ungültig: {0}", currency or '–'))
    shares, price, amount, net, notes = nums["shares"], nums["price"], nums["amount"], nums["net"], [get("notes")]
    if nums["fx_rate"] and currency != "EUR":  # price and gross in the trading currency; fees, taxes and net in EUR (like the transaction form)
        rate = nums["fx_rate"] if m["fx_direction"] == "per_eur" else 1 / nums["fx_rate"]
        notes.append(T("Devisenkurs 1 EUR = {0} {1}", f"{rate:.6g}", currency) + (T(", Brutto {0} {1}", f"{amount:.2f}", currency) if amount is not None else ""))
        price = price / rate if price is not None else None
        amount = round(amount / rate, 2) if amount is not None else None
        currency = "EUR"
    sign = 1 if kind == "BUY" else -1
    if kind in ("BUY", "SELL", "DIVIDEND") and net is not None:
        if amount is None:
            amount = round(net - sign * (fees + taxes), 2)
            if amount <= 0:
                raise UniversalImportError(T("Aus Nettobetrag {0} ergibt sich kein positiver Bruttobetrag", f"{net:.2f}"))
        elif abs(amount + sign * (fees + taxes) - net) > TOLERANCE + amount * 0.0005:
            raise UniversalImportError(T("Nettobetrag {0} passt nicht zu Brutto {1} {2} Gebühren {3} {4} Steuern {5}", f"{net:.2f}", f"{amount:.2f}", '+' if sign > 0 else '−', f"{fees:.2f}", '+' if sign > 0 else '−', f"{taxes:.2f}"))
    if kind in ("BUY", "SELL", "TRANSFERIN") and shares:
        if amount is None and price is not None:
            amount = round(shares * price, 2)  # leer = Stück × Kurs, never 0
        elif price is None and amount is not None:
            price = amount / shares
    values = {"transaction_date": parse_date(get("transaction_date"), m["date_format"]), "transaction_type": kind,
              "isin": get("isin").upper(), "symbol": get("symbol").upper(), "wkn": get("wkn").upper(), "name": get("name"),
              "currency": currency, "broker": get("broker") or m["broker"], "external_id": get("reference"),
              "notes": " · ".join(n for n in notes if n), "realized_gain": "", "asset_type": ""}
    _resolve_security(conn, values)
    for key, value in (("shares", shares), ("price", price), ("amount", amount), ("fees", fees), ("taxes", taxes)):
        values[key] = (f"{value:.8f}".rstrip("0").rstrip(".") or "0") if value is not None else ""
    checked = ti._canonical_row(number, values)  # the canonical validation itself: a row that passes here is a valid row of the import
    if checked.error:
        raise UniversalImportError(_german(checked.error))
    values["shares"], values["amount"] = values["shares"] or ti._canonical_number(checked.shares or 0), values["amount"] or ti._canonical_number(checked.amount or 0)
    booked = _booked(conn, portfolio_id, values)
    if booked is not None:
        return "skipped", T("bereits gebucht (Transaktion {0})", booked), None
    return "ok", "", values


_GERMAN = (  # the canonical validation speaks English (CLI); the page shows the reason in German
    (r"invalid isin: '?([^']*)'?", r"ISIN ungültig: \1"),
    (r"missing isin and symbol.*", "ISIN oder Symbol fehlt"),
    (r"unsupported transaction type.*", "Transaktionsart nicht unterstützt"),
    (r"(\w+) requires shares greater than zero", "Stückzahl fehlt (muss größer als 0 sein)"),
    (r"(\w+) requires price", "Kurs fehlt"),
    (r"TRANSFERIN requires amount.*", "Betrag fehlt: bei einer Einlieferung der übernommene Einstand"),
    (r"(\w+) requires amount greater than zero", "Betrag fehlt (muss größer als 0 sein)"),
    (r"missing or invalid currency.*", "Währung fehlt oder ungültig"),
    (r"invalid (shares|price|amount|fees|taxes|realized_gain): '?([^']*)'?.*", r"ungültige Zahl: \2"),
    (r"invalid transaction_date.*|missing datetime", "Datum fehlt oder ungültig"),
)


def _german(message: str) -> str:
    for pattern, replacement in _GERMAN:
        if re.fullmatch(pattern, message):
            return re.sub(pattern, T(replacement), message)
    return message


def _booked(conn: sqlite3.Connection, portfolio_id: int, values: dict[str, str]) -> Optional[int]:
    """A transaction the depot already holds with the same security, type, day, shares and amount, whatever way it was entered (a manual entry has
    its own time and no broker, so the import would not see it as a duplicate): the row is not imported a second time."""
    found = conn.execute("SELECT t.id FROM main.transactions t JOIN main.security s ON s.id = t.security_id WHERE t.portfolio_id = ? AND t.transaction_type = ? "
                         "AND substr(t.transaction_date, 1, 10) = ? AND (upper(s.isin) = ? OR (? = '' AND upper(s.symbol) = ?)) "
                         "AND abs(COALESCE(t.shares, 0) - ?) < 1e-9 AND abs(COALESCE(t.amount, 0) - ?) < 0.005 LIMIT 1",
                         (portfolio_id, values["transaction_type"], values["transaction_date"], values["isin"], values["isin"], values["symbol"],
                          float(values["shares"] or 0), float(values["amount"] or 0))).fetchone()
    return int(found[0]) if found else None


def _realized_results(conn: sqlite3.Connection, portfolio_id: int, rows: list[dict[str, str]]) -> None:
    """Fill the realized result of each sale the file gives none for, as for a manual sale: proceeds - fees - cost basis removed at the average cost of
    the depot's position (its stored rows and the file's rows in date order, split aware; taxes apart).  Without it the canonical import would store
    the sale with a realized result of 0."""
    import manual_transactions as mt  # local: manual_transactions uses this module for the table entry
    groups: dict[Any, list[int]] = {}
    for index, values in enumerate(rows):
        if values["transaction_type"] in ("BUY", "SELL", "TRANSFERIN", "TRANSFEROUT"):
            found = conn.execute("SELECT id FROM main.security WHERE (? <> '' AND upper(isin) = ?) OR (? = '' AND upper(symbol) = ?)",
                                 (values["isin"], values["isin"], values["isin"], values["symbol"])).fetchall()
            key = int(found[0][0]) if len(found) == 1 else (values["isin"] or values["symbol"])
            groups.setdefault(key, []).append(index)
    for key, indexes in groups.items():
        if not any(rows[i]["transaction_type"] == "SELL" and not rows[i]["realized_gain"] for i in indexes):
            continue
        extra = [{"id": None, "row": i, "transaction_type": rows[i]["transaction_type"], "transaction_date": rows[i]["transaction_date"],
                  "shares": float(rows[i]["shares"] or 0), "amount": float(rows[i]["amount"] or 0), "fees": float(rows[i]["fees"] or 0),
                  "taxes": float(rows[i]["taxes"] or 0), "currency": rows[i]["currency"], "notes": None} for i in indexes]
        for step in mt._replay(conn, portfolio_id, key if isinstance(key, int) else -1, extra=extra):
            target = rows[step["row"]] if step.get("row") is not None else None
            if target is not None and step["transaction_type"] == "SELL" and not target["realized_gain"] and step["quantity"] <= step["shares_before"] + 1e-6:
                target["realized_gain"] = f"{mt._gain(step):.2f}"


def normalize(raw: bytes, mapping: Mapping[str, Any], conn: sqlite3.Connection, portfolio_id: int) -> dict[str, Any]:
    """Every row as canonical values (or why not).  ``canonical`` holds only the valid rows, and only when no decision is open."""
    info = analyse(raw, mapping)
    m = info["mapping"]
    depots = _depots(conn)
    rows: list[dict[str, Any]] = []
    canonical: list[dict[str, str]] = []
    for number, row in enumerate(info.pop("rows"), start=2):
        try:
            status, message, values = _row(number, row, m, conn, portfolio_id, depots) if not info["problems"] else ("open", "", None)
        except (UniversalImportError, ti.TransactionImportError, ValueError, ZeroDivisionError) as exc:
            status, message, values = "error", str(exc), None
        rows.append({"row": number, "status": status, "message": message, "values": values, "source": row})
        if values is not None:
            canonical.append(values)
    if canonical and not info["problems"]:
        _realized_results(conn, portfolio_id, canonical)
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in ("ok", "skipped", "error")}
    return {**info, "rows": rows, "counts": counts, "canonical": canonical if not info["problems"] else []}


def canonical_csv(rows: list[dict[str, str]]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(ti.CANONICAL_COLUMNS), delimiter=";", lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


# ---------------------------------------------------------------------------------------------------------------------------------
# Profiles and template
# ---------------------------------------------------------------------------------------------------------------------------------
def load_profiles(path: Path) -> dict[str, dict[str, Any]]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {str(k): clean_mapping(v) for k, v in data.items()} if isinstance(data, dict) else {}


def save_profile(path: Path, name: str, mapping: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    name = str(name or "").strip()[:60]
    if not name:
        raise UniversalImportError(T("Profilname fehlt"))
    profiles = {**load_profiles(path), name: clean_mapping(mapping)}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(profiles, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return profiles


def delete_profile(path: Path, name: str) -> dict[str, dict[str, Any]]:
    profiles = load_profiles(path)
    if profiles.pop(str(name), None) is not None:
        Path(path).write_text(json.dumps(profiles, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    return profiles


TEMPLATE_ROWS = (  # fictitious securities; the canonical VIPER format (decimal point, ISO dates), readable by both CSV imports
    {"transaction_date": "2026-01-15", "transaction_type": "BUY", "isin": "XA0000000101", "name": "Beispiel Welt ETF", "shares": "10", "price": "98.40",
     "amount": "984.00", "fees": "1.00", "taxes": "0", "currency": "EUR", "broker": "Musterbank", "external_id": "MB-2026-0001", "notes": "Kauf"},
    {"transaction_date": "2026-03-02", "transaction_type": "SELL", "isin": "XA0000000101", "name": "Beispiel Welt ETF", "shares": "4", "price": "104.20",
     "amount": "416.80", "fees": "1.00", "taxes": "4.12", "currency": "EUR", "broker": "Musterbank", "external_id": "MB-2026-0002", "notes": "Teilverkauf"},
    {"transaction_date": "2026-04-20", "transaction_type": "DIVIDEND", "isin": "XA0000000101", "name": "Beispiel Welt ETF", "shares": "", "price": "",
     "amount": "6.30", "fees": "0", "taxes": "1.66", "currency": "EUR", "broker": "Musterbank", "external_id": "MB-2026-0003", "notes": "Ausschüttung"},
    {"transaction_date": "2026-05-04", "transaction_type": "BUY", "isin": "XA0000000202", "name": "Muster Technologie AG", "shares": "5", "price": "52.10",
     "amount": "260.50", "fees": "2.50", "taxes": "0", "currency": "USD", "broker": "Musterbank", "external_id": "MB-2026-0004",
     "notes": "Kauf in USD (ohne Umrechnung)"},
)


def template_csv() -> str:
    return canonical_csv([{**{c: "" for c in ti.CANONICAL_COLUMNS}, **row} for row in TEMPLATE_ROWS])
