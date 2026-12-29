# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Correcting the master data of ONE existing security (the ``update_security_master`` / ``lookup_security_master`` MCP actions), the list of
master-data gaps (page "Stammdaten" of the web front end) and the one automatic write (``fill_from_listing``, called by the market-data run).

``security_onboarding`` creates a security and never changes one; this module is the editing workflow it refers to.  Web and MCP call the same
``update``: one validation, one write path.

* Editable: public symbol, name, WKN, exchange, currency (the trading currency of the listing), country (ISO 3166 alpha-2), industry, the provider
  symbols Yahoo Finance, FMP and SEC EDGAR (the CIK, ten digits) and the sector group (the local sector map, not a database field).  The ISIN and the
  asset type are the identity of the security and stay as they are (a wrong ISIN is a different instrument: create that one instead).
* ``dry_run=True`` (the default) validates everything and writes nothing (``READY`` with the plan and the ``expected`` values to send back).
  ``dry_run=False`` needs ``expected``: the values the caller saw for every field it changes.  Inside the write transaction (``BEGIN IMMEDIATE``) the
  current values are compared with them again; a field another process changed in between is ``CONCURRENT_CHANGE`` and nothing is written.
* Every written database change is recorded in ``security_master_change`` in the SAME transaction (``Migrate-TradingSecurityMasterAudit.py``); without
  that table nothing is written (``MIGRATION_REQUIRED``).  So a saved change is never reported as failed because of its audit, and an audit never
  exists without its change.
* A changed Yahoo symbol decides which price series the market-data run continues.  ``assess_listing`` fetches the new listing first (nothing is
  written), confirms its identity (ISIN search of Yahoo, provider symbol, exchange, currency, instrument type, existing history) and classifies the
  change: ``INITIAL`` / ``CORRECTION`` / ``SAME_SERIES`` / ``SYMBOL_CHANGE`` / ``OTHER_LISTING`` (and ``REFETCH`` for an explicit reload).  A
  different security (``IDENTITY_MISMATCH``), an unconfirmed one (``IDENTITY_UNCLEAR``), an unavailable listing (``LISTING_UNAVAILABLE``) or a new
  series that does not cover the needed period (``HISTORY_INCOMPLETE``) block the save.  Where the existing history belongs to another series it is
  replaced, in the same transaction as the symbol, by the series fetched and validated before; a failed fetch or check keeps symbol and history.
* The sector is written after the database transaction (a file cannot join it).  It is validated before the first write; its outcome is reported as
  a separate step (``steps.sector``), a failure after saved master data is ``PARTIAL`` and can be repeated on its own.
* ``fill_from_listing`` fills only EMPTY symbol, exchange and currency from the stored, verified Yahoo listing (conditional updates, audited as
  automatic, in one transaction).  It never overwrites a value and never changes a provider symbol.
* ``refresh_after_split``: Yahoo closes are split-adjusted, so after a split the stored history no longer matches the new closes.  The market-data
  run reloads and replaces the whole history automatically only when the stored symbol, exchange and currency are unchanged and exactly one split
  reported by Yahoo explains the difference (before the split day by its factor, from that day on equal) in the recent AND the reloaded series;
  otherwise the history stays as it is, the run reports the security and the page shows the series as not current.
* A SEC CIK is saved only when the SEC ticker index names that CIK for an issuer whose name matches the security (the rule of
  ``Discover-TradingSECIdentifiers.py``); otherwise ``CIK_MISMATCH`` / ``CIK_UNCONFIRMED``, nothing written.
* ``lookup`` only reads: suggestions from Yahoo Finance and the SEC ticker index, each with its source.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from typing import Any, Callable, Iterator, Mapping, Optional

import sector_assignment
import strategy_config
import security_aliases as sa
import security_onboarding as so
from engine_i18n import T, Texts

OPERATION = "update_security_master"
LOOKUP_OPERATION = "lookup_security_master"
AUDIT_TABLE = "security_master_change"
MANUAL, AUTOMATIC = "manual", "automatic"

# results
READY = "READY"  # dry run: valid, no conflict, nothing written
UPDATED = "UPDATED"
PARTIAL = "PARTIAL"  # master data saved, the sector step failed
UNCHANGED = "UNCHANGED"
NOT_FOUND = "NOT_FOUND"
INVALID_INPUT = "INVALID_INPUT"
SYMBOL_CONFLICT = "SYMBOL_CONFLICT"
WKN_CONFLICT = "WKN_CONFLICT"
ALIAS_CONFLICT = "ALIAS_CONFLICT"
CONCURRENT_CHANGE = "CONCURRENT_CHANGE"
IDENTITY_MISMATCH = "IDENTITY_MISMATCH"
IDENTITY_UNCLEAR = "IDENTITY_UNCLEAR"
LISTING_UNAVAILABLE = "LISTING_UNAVAILABLE"
HISTORY_INCOMPLETE = "HISTORY_INCOMPLETE"
HISTORY_NEEDS_YAHOO = "HISTORY_NEEDS_YAHOO"
SECTOR_INVALID = "SECTOR_INVALID"
CIK_MISMATCH = "CIK_MISMATCH"
CIK_UNCONFIRMED = "CIK_UNCONFIRMED"
MIGRATION_REQUIRED = "MIGRATION_REQUIRED"
ERROR = "ERROR"
CONFLICT_ORDER = (SYMBOL_CONFLICT, WKN_CONFLICT, ALIAS_CONFLICT)

# kinds of a Yahoo symbol change (assess_listing)
INITIAL, CORRECTION, SAME_SERIES, SYMBOL_CHANGE, OTHER_LISTING, REFETCH = "INITIAL", "CORRECTION", "SAME_SERIES", "SYMBOL_CHANGE", "OTHER_LISTING", "REFETCH"
KEEP, REPLACE, NONE = "KEEP", "REPLACE", "NONE"  # what happens to the stored Yahoo history

# step states (steps.masterdata / steps.sector)
SAVED, STEP_UNCHANGED, NOT_REQUESTED, FAILED, STEP_CONFLICT, NOT_RUN = "SAVED", "UNCHANGED", "NOT_REQUESTED", "FAILED", "CONFLICT", "NOT_RUN"

FIELDS = ("symbol", "name", "wkn", "exchange", "currency", "country", "industry")
PROVIDERS = {"yahoo": "Yahoo Finance", "fmp": "FMP", "sec": "SEC EDGAR"}  # request key -> data_sources.name
EDITABLE = (*FIELDS, *(f"providers.{k}" for k in PROVIDERS), "sector")
MAX_INDUSTRY = 80
MAX_SOURCE = 200

LABELS = Texts({"symbol": "Symbol", "name": "Name", "wkn": "WKN", "exchange": "Börse", "currency": "Handelswährung", "country": "Land", "industry": "Branche",
          "providers.yahoo": "Yahoo-Symbol", "providers.fmp": "FMP-Symbol", "providers.sec": "SEC-CIK", "sector": "Sektor-Gruppe", "market_data": "Kurshistorie (Yahoo)"})

# Yahoo exchange codes -> the exchange names the Security Master uses; an unknown code is never written automatically
YAHOO_EXCHANGES = {
    "NYQ": "NYSE", "NYSE": "NYSE", "NMS": "NASDAQ", "NGM": "NASDAQ", "NCM": "NASDAQ", "NAS": "NASDAQ", "NASDAQ": "NASDAQ", "ASE": "NYSE American",
    "PCX": "NYSE Arca", "PNK": "OTC Pink", "GER": "XETRA", "FRA": "FRANKFURT", "AMS": "EURONEXT_AMSTERDAM", "PAR": "EURONEXT_PARIS",
    "LSE": "LSE", "VIE": "VIENNA", "KSC": "KSE", "ASX": "ASX", "MIL": "BORSA_ITALIANA", "MCE": "BME", "EBS": "SIX", "CPH": "NASDAQ_COPENHAGEN",
    "STO": "NASDAQ_STOCKHOLM",
}
YAHOO_TYPES = {"EQUITY": "stock", "ETF": "etf"}

# history checks
SERIES_TOLERANCE = 0.02  # median relative deviation of the closes on common days: above it the series is a different one
HISTORY_YEARS_NEEDED = 2  # the period the market-data run keeps (HISTORY_RANGE "2y"): a new series must cover it, or the old range if shorter
COVERAGE_SLACK_DAYS = 10
MIN_ROW_SHARE = 0.8

MESSAGES = Texts({
    READY: "Geprüft: keine Konflikte. Mit „Speichern“ übernehmen.",
    UPDATED: "Stammdaten gespeichert.",
    PARTIAL: "Teilweise gespeichert: die Stammdaten sind gespeichert, die Sektor-Zuordnung nicht.",
    UNCHANGED: "Keine Änderung: die Werte waren bereits so gesetzt.",
    NOT_FOUND: "Wertpapier nicht gefunden.",
    INVALID_INPUT: "Die Eingaben sind ungültig.",
    SYMBOL_CONFLICT: "Das Symbol gehört bereits zu einem anderen Wertpapier.",
    WKN_CONFLICT: "Die WKN gehört zu einem anderen Wertpapier.",
    ALIAS_CONFLICT: "Ein Provider-Symbol gehört bereits zu einem anderen Wertpapier.",
    CONCURRENT_CHANGE: "Die Stammdaten wurden zwischenzeitlich geändert. Es wurde nichts gespeichert; bitte die aktuellen Werte prüfen.",
    IDENTITY_MISMATCH: "Das neue Yahoo-Symbol gehört zu einem anderen Wertpapier. Es wurde nichts gespeichert.",
    IDENTITY_UNCLEAR: "Die Identität des neuen Yahoo-Listings ist nicht eindeutig bestätigt. Es wurde nichts gespeichert.",
    LISTING_UNAVAILABLE: "Die Kursdaten des neuen Yahoo-Symbols sind nicht abrufbar. Symbol und Kurshistorie bleiben unverändert.",
    HISTORY_INCOMPLETE: "Die neue Kursreihe deckt den benötigten Zeitraum nicht ab. Symbol und Kurshistorie bleiben unverändert.",
    HISTORY_NEEDS_YAHOO: "Das Yahoo-Symbol kann nicht gelöscht werden, solange Kurshistorie besteht (der Kurs-Task würde sonst selbst ein neues Symbol suchen).",
    SECTOR_INVALID: "Die Sektor-Zuordnung ist so nicht möglich. Es wurde nichts gespeichert.",
    CIK_MISMATCH: "Die CIK gehört laut SEC zu einem anderen Emittenten. Es wurde nichts gespeichert.",
    CIK_UNCONFIRMED: "Die CIK lässt sich nicht gegen die SEC-Tickerliste bestätigen. Es wurde nichts gespeichert.",
    MIGRATION_REQUIRED: "Die Audit-Tabelle fehlt: zuerst Migrate-TradingSecurityMasterAudit.py --write ausführen. Es wurde nichts gespeichert.",
    ERROR: "Fehler beim Speichern; die Transaktion wurde zurückgerollt.",
})

KIND_TEXT = Texts({
    INITIAL: "Erstzuordnung eines Yahoo-Listings",
    CORRECTION: "Korrektur eines fehlerhaften Symbols",
    SAME_SERIES: "Symbolwechsel derselben Kursreihe",
    SYMBOL_CHANGE: "Symbolwechsel desselben Wertpapiers",
    OTHER_LISTING: "Wechsel auf ein anderes Listing desselben Wertpapiers",
    REFETCH: "Kontrollierter Neuabruf der Kurshistorie",
})

IDENTITY_TEXT = Texts({
    "ISIN": "ISIN-Suche bei Yahoo nennt das Symbol", "ISIN_STEM": "ISIN-Suche nennt dieselbe Aktie an einem anderen Handelsplatz",
    "SERIES": "identische Kursreihe", "STORED_SYMBOL": "gespeichertes Symbol",
})

GAP_TEXT = Texts({
    "symbol": "Symbol fehlt", "exchange": "Börse fehlt", "currency": "Währung fehlt", "currency_mismatch": "Währung weicht von der Kursquelle ab",
    "country": "Land fehlt", "yahoo": "Yahoo-Symbol fehlt", "sector": "Sektor fehlt", "sec": "SEC-CIK fehlt",
    "history_stale": "Kurshistorie nicht aktuell",
})
STALE_AFTER_DAYS = strategy_config.DataQualityConfig().market_data_max_age_days  # the limit after which the analysis treats market data as STALE

_CIK = re.compile(r"^[0-9]{1,10}$")


def _result(result: str, *, changed: bool = False, ok: Optional[bool] = None, operation: str = OPERATION, **fields: Any) -> dict[str, Any]:
    good = result in (READY, UPDATED, UNCHANGED, "SUGGESTIONS") if ok is None else ok
    out = {"ok": good, "operation": operation, "result": result, "changed": changed, **fields}
    out.setdefault("message", MESSAGES.get(result, ""))
    return out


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


def listing_currency(value: Any) -> Optional[str]:
    """``GBp`` (pence, as Yahoo reports London prices) is the currency GBP; anything else upper-cased."""
    text = str(value or "").strip()
    if not text:
        return None
    return "GBP" if text == "GBp" else text.upper()


def exchange_name(code: Any) -> Optional[str]:
    return YAHOO_EXCHANGES.get(str(code or "").strip().upper())


def _text_value(value: Any) -> Optional[str]:
    return None if value is None or str(value).strip() == "" else str(value).strip()


def _same(a: Any, b: Any) -> bool:
    return (_text_value(a) or "").upper() == (_text_value(b) or "").upper()


# --------------------------------------------------------------------------- market access (the functions of the market-data run, loaded lazily)
_BACKFILL = None


def backfill_module():
    """``Backfill-TradingMarketData.py`` (Yahoo chart/search, history parsing and storage); loaded once, like ``Discover-TradingCandidates.py`` does."""
    global _BACKFILL
    if _BACKFILL is None:
        name = "security_master_market_data_backfill"
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent / "Backfill-TradingMarketData.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        _BACKFILL = module
    return _BACKFILL


class YahooMarket:
    """The two Yahoo requests the checks need; tests pass an object with the same two methods.  ``chart`` returns the chart result or ``None``."""

    def chart(self, symbol: str, *, period1: Optional[int] = None, range_value: str = "5d") -> Optional[dict]:
        return backfill_module().yahoo_chart(symbol, range_value, period1=period1)

    def search(self, query: str) -> list[dict]:
        return backfill_module().yahoo_search(query)


def parse_history(chart: Mapping[str, Any]) -> list[dict[str, Any]]:
    return backfill_module().parse_history(dict(chart))


# --------------------------------------------------------------------------- reading
def _source_ids(conn: sqlite3.Connection) -> dict[str, int]:
    return {str(name): int(sid) for sid, name in conn.execute("SELECT id, name FROM data_sources")}


def _providers(conn: sqlite3.Connection, security_id: int) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    names = {v: k for k, v in PROVIDERS.items()}
    for name, symbol, exchange, currency, verified in conn.execute(
        "SELECT d.name, s.symbol, s.exchange, s.currency, s.verified_at FROM source_symbols s JOIN data_sources d ON d.id = s.source_id WHERE s.security_id = ?",
        (security_id,),
    ):
        key = names.get(str(name))
        if key:
            out[key] = {"symbol": symbol, "exchange": exchange, "currency": currency, "verified_at": verified}
    return out


def _row(conn: sqlite3.Connection, security_id: int) -> Optional[dict[str, Any]]:
    row = conn.execute(
        "SELECT id, symbol, isin, wkn, name, exchange, currency, country, asset_type, industry, active FROM security WHERE id = ?", (int(security_id),)
    ).fetchone()
    if row is None:
        return None
    keys = ("security_id", "symbol", "isin", "wkn", "name", "exchange", "currency", "country", "asset_type", "industry", "active")
    return dict(zip(keys, tuple(row)))


def audit_available(conn: sqlite3.Connection) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (AUDIT_TABLE,)).fetchone() is not None


def history_state(conn: sqlite3.Connection, security_id: int) -> dict[str, Any]:
    """Count, first and last day, currency and the newest fetch time of the stored Yahoo history: the fingerprint compared again before a write."""
    source = _source_ids(conn).get(PROVIDERS["yahoo"])
    if source is None:
        return {"rows": 0, "first": None, "last": None, "currency": None, "fetched_at": None}
    count, first, last, fetched = conn.execute(
        "SELECT COUNT(*), MIN(trade_date), MAX(trade_date), MAX(fetched_at) FROM market_data WHERE security_id = ? AND source_id = ?", (int(security_id), source)
    ).fetchone()
    currency = None
    if last:
        row = conn.execute("SELECT currency FROM market_data WHERE security_id = ? AND source_id = ? AND trade_date = ?", (int(security_id), source, last)).fetchone()
        currency = row[0] if row else None
    return {"rows": int(count or 0), "first": first, "last": last, "currency": currency, "fetched_at": fetched}


def history_age(last: Optional[str], today: Optional[date] = None) -> dict[str, Any]:
    """Age of the newest stored daily close and whether it is older than the analysis accepts (``STALE_AFTER_DAYS``)."""
    if not last:
        return {"age_days": None, "stale": False}
    age = ((today or datetime.now(timezone.utc).date()) - date.fromisoformat(str(last)[:10])).days
    return {"age_days": age, "stale": age > STALE_AFTER_DAYS}


def _stored_closes(conn: sqlite3.Connection, security_id: int, since: Optional[str] = None) -> dict[str, float]:
    source = _source_ids(conn).get(PROVIDERS["yahoo"])
    if source is None:
        return {}
    sql = "SELECT trade_date, close FROM market_data WHERE security_id = ? AND source_id = ? AND close IS NOT NULL"
    args: list[Any] = [int(security_id), source]
    if since:
        sql += " AND trade_date >= ?"
        args.append(since)
    return {str(d): float(c) for d, c in conn.execute(sql, args)}


def series_matches(stored: Mapping[str, float], rows: list[Mapping[str, Any]], *, tolerance: float = SERIES_TOLERANCE) -> dict[str, Any]:
    """Whether new daily rows continue the stored series: the median relative deviation of the closes on the common days.

    ``MATCH`` (within ``tolerance``), ``MISMATCH`` (a different series: another listing, another security, a currency or a split adjustment) or
    ``NO_OVERLAP`` (no common day: nothing can be said).  Used by the editor and by the market-data run, so both decide alike."""
    deviations = []
    for row in rows:
        old = stored.get(str(row.get("trade_date")))
        new = row.get("close")
        if old is None or new is None or old <= 0:
            continue
        deviations.append(abs(float(new) - old) / old)
    if not deviations:
        return {"status": "NO_OVERLAP", "days": 0, "deviation": None}
    deviation = median(deviations)
    return {"status": "MATCH" if deviation <= tolerance else "MISMATCH", "days": len(deviations), "deviation": round(deviation, 4)}


def split_events(chart: Optional[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The splits Yahoo reports in a chart (``events.splits``, requested by ``yahoo_chart``): day, numerator, denominator; reverse splits included."""
    raw = ((chart or {}).get("events") or {}).get("splits") or {}
    out = []
    for item in raw.values() if isinstance(raw, Mapping) else []:
        try:
            numerator, denominator, stamp = float(item["numerator"]), float(item["denominator"]), int(item["date"])
        except (KeyError, TypeError, ValueError):
            continue
        if numerator > 0 and denominator > 0 and numerator != denominator:
            out.append({"date": datetime.fromtimestamp(stamp, tz=timezone.utc).date().isoformat(), "numerator": numerator, "denominator": denominator,
                        "ratio": str(item.get("splitRatio") or f"{numerator:g}:{denominator:g}")})
    return sorted(out, key=lambda e: e["date"])


def split_explains(stored: Mapping[str, float], rows: list[Mapping[str, Any]], chart: Optional[Mapping[str, Any]], *,
                   tolerance: float = SERIES_TOLERANCE) -> Optional[dict[str, Any]]:
    """The ONE split reported by Yahoo that explains why ``rows`` differ from the stored closes, else ``None``.

    Yahoo adjusts all closes before a split by its factor (numerator / denominator; below 1 for a reverse split).  So the stored closes before the
    split day must be the new ones times that factor and the stored closes from that day on equal to the new ones, both within ``tolerance``.  No
    reported split, more than one, no common day before the split or any other ratio (another listing, currency, security) gives ``None``."""
    events = split_events(chart)
    if len(events) != 1:
        return None
    event = events[0]
    factor = event["numerator"] / event["denominator"]
    before, after = [], []
    for row in rows:
        old, new = stored.get(str(row.get("trade_date"))), row.get("close")
        if old is None or new is None or old <= 0 or float(new) <= 0:
            continue
        (before if str(row["trade_date"]) < event["date"] else after).append(old / float(new))
    if not before or abs(median(before) / factor - 1) > tolerance:
        return None
    if after and abs(median(after) - 1) > tolerance:
        return None
    return {**event, "factor": round(factor, 6), "days_before": len(before), "days_after": len(after)}


def _sec_relevant(security: Mapping[str, Any]) -> bool:
    """Only stocks of US issuers file with the SEC in the form the fundamentals import reads (10-K / 10-Q)."""
    return str(security.get("asset_type") or "").lower() == "stock" and (
        str(security.get("country") or "").upper() == "US" or str(security.get("isin") or "").upper().startswith("US"))


def gaps_of(security: Mapping[str, Any], providers: Mapping[str, Any], sector: Optional[str], history_last: Optional[str] = None) -> list[str]:
    """The gap codes of one security (``GAP_TEXT``); ``history_stale``: the newest stored Yahoo close is older than the analysis accepts."""
    out = [field for field in ("symbol", "exchange", "currency", "country") if not security.get(field)]
    yahoo = providers.get("yahoo") or {}
    quoted = listing_currency(yahoo.get("currency"))
    is_stock = str(security.get("asset_type") or "").lower() == "stock"  # an ETF may legitimately carry its fund currency next to a listing in another currency
    if is_stock and security.get("currency") and quoted and str(security["currency"]).upper() != quoted:
        out.append("currency_mismatch")
    if not yahoo.get("symbol"):
        out.append("yahoo")
    if not sector:
        out.append("sector")
    if _sec_relevant(security) and not (providers.get("sec") or {}).get("symbol"):
        out.append("sec")
    if yahoo.get("symbol") and history_age(history_last)["stale"]:
        out.append("history_stale")
    return out


def _universe(universe_dir: Optional[Path]) -> Path:
    return Path(universe_dir) if universe_dir is not None else sector_assignment.DEFAULT_UNIVERSE


def _layers(universe_dir: Optional[Path]) -> Optional[sector_assignment.Layers]:
    try:
        return sector_assignment.read_layers(_universe(universe_dir) / sector_assignment.PUBLIC_NAME)
    except sector_assignment.SectorMapError:
        return None


def _sector_of(layers: Optional[sector_assignment.Layers], key: Optional[str]) -> dict[str, Any]:
    if layers is None:
        return {"sector": None, "source": "unavailable", "key": key}
    return {**sector_assignment.resolve(layers, key), "key": key}


def _key(conn: sqlite3.Connection, security_id: int) -> Optional[str]:
    return sector_assignment.listing_key(conn, security_id)


def listing_hints(security: Mapping[str, Any], providers: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Values the stored Yahoo listing (verified by the market-data run) gives for EMPTY or differing fields; suggestions only."""
    yahoo = providers.get("yahoo") or {}
    out: dict[str, dict[str, Any]] = {}
    if yahoo.get("symbol"):
        stem = sa.split_symbol(yahoo["symbol"])[0]
        if not security.get("symbol") and so._SYMBOL.match(stem):
            out["symbol"] = {"value": stem, "source": f"Yahoo-Symbol {yahoo['symbol']}"}
        name = exchange_name(yahoo.get("exchange"))
        if name and not security.get("exchange"):
            out["exchange"] = {"value": name, "source": T("Yahoo-Börse {0}", yahoo.get('exchange'))}
        currency = listing_currency(yahoo.get("currency"))
        stock = str(security.get("asset_type") or "").lower() == "stock"
        if currency and (not security.get("currency") or (stock and str(security["currency"]).upper() != currency)):
            out["currency"] = {"value": currency, "source": T("Kurswährung bei Yahoo ({0})", yahoo.get('currency'))}
    return out


def snapshot(conn: sqlite3.Connection, security_id: int, *, universe_dir: Optional[Path] = None, layers: Any = "read") -> dict[str, Any]:
    """The current value of every editable field (``EDITABLE`` keys): what a caller sends back as ``expected``."""
    security = _row(conn, security_id) or {}
    providers = _providers(conn, security_id)
    if layers == "read":
        layers = _layers(universe_dir)
    out = {k: security.get(k) for k in FIELDS}
    out.update({f"providers.{k}": (providers.get(k) or {}).get("symbol") for k in PROVIDERS})
    out["sector"] = _sector_of(layers, _key(conn, security_id)).get("sector")
    return out


def recent_changes(conn: sqlite3.Connection, security_id: int, limit: int = 20) -> list[dict[str, Any]]:
    if not audit_available(conn):
        return []
    rows = conn.execute(
        f"SELECT changed_at, field, old_value, new_value, source, origin, mode, detail FROM {AUDIT_TABLE} WHERE security_id = ? ORDER BY id DESC LIMIT ?",
        (int(security_id), int(limit)),
    ).fetchall()
    keys = ("changed_at", "field", "old_value", "new_value", "source", "origin", "mode", "detail")
    return [{**dict(zip(keys, tuple(r))), "label": LABELS.get(r[1], r[1])} for r in rows]


def describe(conn: sqlite3.Connection, security_id: Any, *, universe_dir: Optional[Path] = None) -> dict[str, Any]:
    """Everything the editor shows for one security.  Read-only."""
    try:
        sid = int(str(security_id).strip())
    except (TypeError, ValueError):
        return _result(NOT_FOUND, ok=False, operation="describe_security_master")
    security = _row(conn, sid)
    if security is None:
        return _result(NOT_FOUND, ok=False, operation="describe_security_master", security_id=sid)
    providers = _providers(conn, sid)
    layers = _layers(universe_dir)
    sector = _sector_of(layers, _key(conn, sid))
    history = history_state(conn, sid)
    history.update(history_age(history["last"]), stale_after_days=STALE_AFTER_DAYS)
    gaps = gaps_of(security, providers, sector.get("sector"), history["last"])
    held = conn.execute("SELECT 1 FROM positions WHERE security_id = ? AND shares > 0 LIMIT 1", (sid,)).fetchone() is not None
    watch = conn.execute("SELECT 1 FROM watchlist WHERE security_id = ? LIMIT 1", (sid,)).fetchone() is not None
    return {"ok": True, "operation": "describe_security_master", "security": security, "providers": providers, "sector": sector,
            "sector_groups": list(layers.groups) if layers else [], "sector_map_ok": layers is not None, "gaps": gaps, "gap_texts": [GAP_TEXT[g] for g in gaps],
            "held": held, "watchlist": watch, "hints": listing_hints(security, providers), "sec_relevant": _sec_relevant(security),
            "expected": snapshot(conn, sid, layers=layers), "history": history, "changes": recent_changes(conn, sid),
            "audit_available": audit_available(conn), "labels": LABELS}


def master_gaps(conn: sqlite3.Connection, *, universe_dir: Optional[Path] = None, relevant_only: bool = True) -> list[dict[str, Any]]:
    """Every active security (held or on the watchlist, unless ``relevant_only=False``) with at least one gap.  Read-only."""
    held = {int(r[0]) for r in conn.execute("SELECT DISTINCT security_id FROM positions WHERE shares > 0")}
    watch = {int(r[0]) for r in conn.execute("SELECT DISTINCT security_id FROM watchlist")}
    index = sa.AliasIndex.from_connection(conn)
    layers = _layers(universe_dir)
    yahoo_source = _source_ids(conn).get(PROVIDERS["yahoo"])
    last_close = {int(r[0]): r[1] for r in conn.execute("SELECT security_id, MAX(trade_date) FROM market_data WHERE source_id = ? GROUP BY security_id", (yahoo_source,))}
    out = []
    for (sid,) in conn.execute("SELECT id FROM security WHERE active = 1 ORDER BY name COLLATE NOCASE"):
        sid = int(sid)
        if relevant_only and sid not in held and sid not in watch:
            continue
        security = _row(conn, sid)
        providers = _providers(conn, sid)
        gaps = gaps_of(security, providers, _sector_of(layers, index.key_for(sid) or security.get("symbol")).get("sector"), last_close.get(sid))
        if gaps:
            out.append({"security_id": sid, "symbol": security["symbol"], "name": security["name"], "isin": security["isin"], "asset_type": security["asset_type"],
                        "held": sid in held, "watchlist": sid in watch, "gaps": gaps, "gap_texts": [GAP_TEXT[g] for g in gaps]})
    return out


# --------------------------------------------------------------------------- validation
def _clean(changes: Mapping[str, Any], current: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Optional[str]], list[dict[str, str]]]:
    """``(field changes, provider changes, errors)``; only keys present in ``changes`` are touched, ``""`` / ``None`` clears a field."""
    errors: list[dict[str, str]] = []
    for key in changes:
        if key not in FIELDS and key not in ("providers", "sector", "refetch_history"):
            errors.append({"field": str(key), "reason": "NOT_EDITABLE"})
    merged = {k: (changes[k] if k in changes else current.get(k)) for k in ("symbol", "name", "wkn", "exchange", "currency", "country")}
    clean, problems = so.normalize(merged["symbol"], merged["name"], current["asset_type"] or "stock", None, merged["wkn"], merged["exchange"], merged["currency"],
                                   merged["country"], symbol_required=False, isin_checksum=False)
    errors += [p for p in problems if p["field"] in changes]
    fields: dict[str, Any] = {k: clean[k] for k in ("symbol", "name", "wkn", "exchange", "currency", "country") if k in changes}
    if "industry" in changes:
        try:
            industry = so._text(changes["industry"])
        except TypeError:
            industry = None
            errors.append({"field": "industry", "reason": "TEXT_EXPECTED"})
        if industry is not None and (len(industry) > MAX_INDUSTRY or so._CONTROL.search(industry)):
            errors.append({"field": "industry", "reason": "BAD_FORMAT"})
        fields["industry"] = industry
    providers: dict[str, Optional[str]] = {}
    raw = changes.get("providers") or {}
    if not isinstance(raw, Mapping):
        errors.append({"field": "providers", "reason": "MAPPING_EXPECTED"})
        raw = {}
    for key, value in raw.items():
        if key not in PROVIDERS:
            errors.append({"field": f"providers.{key}", "reason": "UNKNOWN_PROVIDER"})
            continue
        try:
            text = so._text(value)
        except TypeError:
            errors.append({"field": f"providers.{key}", "reason": "TEXT_EXPECTED"})
            continue
        if text is None:
            providers[key] = None
        elif key == "sec":
            if not _CIK.match(text):
                errors.append({"field": "providers.sec", "reason": "BAD_CIK"})
                continue
            providers[key] = text.zfill(10)
        else:
            text = text.upper()
            if not so._PROVIDER_SYMBOL.match(text):
                errors.append({"field": f"providers.{key}", "reason": "BAD_PROVIDER_SYMBOL"})
                continue
            providers[key] = text
    if "refetch_history" in changes and not isinstance(changes["refetch_history"], bool):
        errors.append({"field": "refetch_history", "reason": "BOOLEAN_EXPECTED"})
    return fields, providers, errors


REASON_TEXT = Texts({
    "NOT_EDITABLE": "nicht änderbar", "BAD_SYMBOL": "ungültiges Symbol", "REQUIRED": "Pflichtfeld", "TOO_LONG": "zu lang", "BAD_WKN": "WKN: 6 Zeichen",
    "BAD_CURRENCY": "ISO-Währungscode mit 3 Buchstaben", "BAD_COUNTRY": "ISO-Ländercode mit 2 Buchstaben", "CONTROL_CHARACTERS": "Steuerzeichen",
    "TEXT_EXPECTED": "Text erwartet", "BAD_FORMAT": "ungültiges Format", "MAPPING_EXPECTED": "Objekt erwartet", "UNKNOWN_PROVIDER": "unbekannter Provider",
    "BAD_CIK": "CIK: bis zu 10 Ziffern", "BAD_PROVIDER_SYMBOL": "ungültiges Provider-Symbol", "BOOLEAN_EXPECTED": "true oder false erwartet",
    "EXPECTED_REQUIRED": "Ausgangswert fehlt (zuerst prüfen)", "INTEGER_EXPECTED": "Zahl erwartet", "UNKNOWN_SECTOR": "keine vorhandene Sektor-Gruppe",
    "NO_MAP_KEY": "weder Yahoo-Symbol noch Symbol vorhanden", "SECTOR_MAP_UNAVAILABLE": "Sector-Map nicht lesbar", "NO_YAHOO_SYMBOL": "kein Yahoo-Symbol gespeichert",
})


def _errors(errors: list[dict[str, str]]) -> list[dict[str, str]]:
    return [{**e, "label": LABELS.get(e["field"], e["field"]), "text": REASON_TEXT.get(e["reason"], e["reason"])} for e in errors]


def _conflicts(conn: sqlite3.Connection, sid: int, fields: Mapping[str, Any], providers: Mapping[str, Optional[str]]) -> list[dict[str, Any]]:
    index = sa.AliasIndex.from_connection(conn)
    out: list[dict[str, Any]] = []

    def add(code: str, field: str, value: str, others: Any, match: str = "EXACT") -> None:
        for other in sorted(set(others) - {sid}):
            out.append({"code": code, "field": field, "label": LABELS.get(field, field), "value": value, "match": match, **so._security(conn, other)})

    if fields.get("symbol"):
        exact = index.candidates(sa.ALIAS, fields["symbol"])
        add(SYMBOL_CONFLICT, "symbol", fields["symbol"], exact)
        add(SYMBOL_CONFLICT, "symbol", fields["symbol"], index.candidates(sa.SYMBOL_STEM, fields["symbol"]) - exact, "STEM")
    if fields.get("wkn"):
        add(WKN_CONFLICT, "wkn", fields["wkn"], index.candidates(sa.WKN, fields["wkn"]))
    for key, value in providers.items():
        if value and key != "sec":
            add(ALIAS_CONFLICT, f"providers.{key}", value, index.candidates(sa.ALIAS, value))
        elif value:
            source = _source_ids(conn).get(PROVIDERS[key])
            rows = conn.execute("SELECT security_id FROM source_symbols WHERE source_id = ? AND symbol = ?", (source, value)).fetchall() if source else []
            add(ALIAS_CONFLICT, "providers.sec", value, [int(r[0]) for r in rows])
    return out


# --------------------------------------------------------------------------- identity of a Yahoo listing
def _significant(name: Any) -> set[str]:
    return {t for t in sa.name_tokens(name) if len(t) >= 3 and t not in sa.NAME_GENERIC}


def assess_listing(conn: sqlite3.Connection, security: Mapping[str, Any], old: Optional[str], new: str, *, market: Any, refetch: bool = False,
                   today: Optional[date] = None) -> dict[str, Any]:
    """Fetch and check the Yahoo listing ``new`` for ``security`` (whose stored Yahoo symbol is ``old``).  Writes nothing.

    Returns ``{"ok", "result", "kind", "action", "reasons", "meta", "history_before", "history_after", "rows"}``: ``action`` says what happens to the
    stored Yahoo history (``KEEP``, ``REPLACE`` with ``rows`` or ``NONE``); ``ok=False`` carries the blocking ``result`` and its ``reasons``."""
    sid = int(security["security_id"])
    today = today or datetime.now(timezone.utc).date()
    before = history_state(conn, sid)
    out: dict[str, Any] = {"ok": False, "symbol": new, "old_symbol": old, "kind": None, "action": NONE, "reasons": [], "meta": {}, "history_before": before,
                           "history_after": None, "rows": None, "identity": None, "series": None}

    def block(result: str, reason: str) -> dict[str, Any]:
        out.update(result=result, reasons=[*out["reasons"], reason], rows=None)
        return out

    period1 = None
    if before["rows"]:
        start = date.fromisoformat(before["first"]) - timedelta(days=7)
        period1 = int(datetime(start.year, start.month, start.day, tzinfo=timezone.utc).timestamp())
    try:
        chart = market.chart(new, period1=period1, range_value="5d") if period1 else market.chart(new, range_value="5d")
    except Exception as exc:  # noqa: BLE001 - a network failure blocks the change, nothing is written
        chart = None
        out["reasons"].append(T("Abruf fehlgeschlagen: {0}", type(exc).__name__))
    if not chart:
        return block(LISTING_UNAVAILABLE, T("Yahoo liefert für {0} keine Kursdaten.", new))
    meta = chart.get("meta") or {}
    out["meta"] = {k: meta.get(k) for k in ("symbol", "currency", "exchangeName", "fullExchangeName", "instrumentType", "longName", "shortName")}
    if meta.get("symbol") and str(meta["symbol"]).upper() != new.upper():
        return block(IDENTITY_UNCLEAR, T("Yahoo liefert für {0} das Symbol {1}.", new, meta['symbol']))
    kind_wanted = str(security.get("asset_type") or "").lower()
    yahoo_kind = YAHOO_TYPES.get(str(meta.get("instrumentType") or "").upper())
    if yahoo_kind and kind_wanted and yahoo_kind != kind_wanted:
        return block(IDENTITY_MISMATCH, T("{0} ist bei Yahoo ein {1}, das Wertpapier ist als {2} geführt.", new, meta.get('instrumentType'), kind_wanted))
    yahoo_name = meta.get("longName") or meta.get("shortName")
    name_ok = bool(_significant(security.get("name")) & _significant(yahoo_name))

    # the existing history: does the new listing continue it?
    rows: list[dict[str, Any]] = []
    if before["rows"]:
        rows = [r for r in parse_history(chart) if r.get("close") is not None and r["close"] > 0]
        out["series"] = series_matches(_stored_closes(conn, sid), rows)
    stored_listing = (_providers(conn, sid).get("yahoo") or {})
    same_venue = _same(stored_listing.get("exchange"), meta.get("exchangeName")) and _same(listing_currency(stored_listing.get("currency")), listing_currency(meta.get("currency")))
    same_series = bool(before["rows"]) and out["series"]["status"] == "MATCH" and _same(before["currency"], meta.get("currency")) and same_venue

    # identity: the ISIN search of Yahoo names the listing (or a listing of the same stem on another venue); a name alone is never enough (share classes, ADRs)
    isin = str(security.get("isin") or "").upper()
    identity = None
    if refetch and old and old.upper() == new.upper():
        identity = "STORED_SYMBOL"
    elif same_series:
        identity = "SERIES"  # the new symbol delivers the very series already stored: same listing, only the symbol differs
    elif isin:
        try:
            hits = [str(q.get("symbol")).upper() for q in (market.search(isin) or []) if isinstance(q, dict) and q.get("symbol")]
        except Exception:  # noqa: BLE001
            hits = []
        stem, suffix = sa.split_symbol(new)
        if new.upper() in hits:
            identity = "ISIN"
        elif suffix and name_ok and any(sa.split_symbol(h)[0] == stem for h in hits):
            identity = "ISIN_STEM"  # e.g. SAP.F next to SAP.DE: the same share on another venue
        elif not name_ok and yahoo_name:
            return block(IDENTITY_MISMATCH, T("{0} heißt bei Yahoo „{1}“ und passt nicht zu „{2}“ (ISIN {3}).", new, yahoo_name, security.get('name'), isin))
        else:
            listed = ", ".join(hits) if hits else T("keine Treffer")
            return block(IDENTITY_UNCLEAR, T("Die ISIN-Suche bei Yahoo bestätigt {0} nicht ({1}: {2}); ein gleicher Name reicht nicht (Aktiengattung, ADR).", new, isin, listed))
    elif not name_ok and yahoo_name:
        return block(IDENTITY_MISMATCH, T("{0} heißt bei Yahoo „{1}“ und passt nicht zu „{2}“.", new, yahoo_name, security.get('name')))
    else:
        return block(IDENTITY_UNCLEAR, T("Das Wertpapier hat keine ISIN; die Identität des neuen Listings lässt sich nicht bestätigen."))
    out["identity"] = identity

    # the kind of change and what happens to the history
    if not before["rows"]:
        out.update(ok=True, result=READY, kind=REFETCH if refetch else (INITIAL if not old else CORRECTION), action=NONE)
        return out
    if same_series and not refetch:
        out.update(ok=True, result=READY, kind=SAME_SERIES, action=KEEP)
        return out
    if refetch:
        kind = REFETCH
    else:
        old_ok = False
        if old:
            try:
                old_chart = market.chart(old, range_value="5d")
            except Exception:  # noqa: BLE001
                old_chart = None
            old_meta = (old_chart or {}).get("meta") or {}
            old_ok = bool(old_chart) and bool(_significant(security.get("name")) & _significant(old_meta.get("longName") or old_meta.get("shortName")))
        if not old_ok:
            kind = CORRECTION
        elif not same_venue:
            kind = OTHER_LISTING
        else:
            kind = SYMBOL_CHANGE
    # completeness of the replacing series: the needed period is the stored one, at most the period the market-data run keeps
    if not rows:
        return block(HISTORY_INCOMPLETE, T("Yahoo liefert für {0} keine Tageskurse.", new))
    needed_start = max(date.fromisoformat(before["first"]), today - timedelta(days=365 * HISTORY_YEARS_NEEDED))
    needed_end = date.fromisoformat(before["last"])
    first, last = date.fromisoformat(rows[0]["trade_date"]), date.fromisoformat(rows[-1]["trade_date"])
    window = [r for r in rows if needed_start.isoformat() <= r["trade_date"] <= needed_end.isoformat()]
    stored_window = [d for d in _stored_closes(conn, sid, needed_start.isoformat()) if d <= needed_end.isoformat()]
    if first > needed_start + timedelta(days=COVERAGE_SLACK_DAYS):
        return block(HISTORY_INCOMPLETE, T("Die neue Reihe beginnt erst am {0}, benötigt ab {1}.", first.isoformat(), needed_start.isoformat()))
    if last < needed_end - timedelta(days=COVERAGE_SLACK_DAYS):
        return block(HISTORY_INCOMPLETE, T("Die neue Reihe endet am {0}, die gespeicherte reicht bis {1}.", last.isoformat(), needed_end.isoformat()))
    if stored_window and len(window) < MIN_ROW_SHARE * len(stored_window):
        return block(HISTORY_INCOMPLETE, T("Die neue Reihe hat im benötigten Zeitraum {0} Tageskurse, gespeichert sind {1}.", len(window), len(stored_window)))
    out.update(ok=True, result=READY, kind=kind, action=REPLACE, rows=rows, chart=chart,
               history_after={"rows": len(rows), "first": rows[0]["trade_date"], "last": rows[-1]["trade_date"], "currency": meta.get("currency")})
    return out


def _listing_public(listing: Optional[Mapping[str, Any]]) -> Optional[dict[str, Any]]:
    """The listing check without the fetched rows (for the answer)."""
    if not listing:
        return None
    out = {k: v for k, v in listing.items() if k not in ("rows", "chart")}
    if listing.get("kind"):
        out["kind_text"] = KIND_TEXT.get(listing["kind"], listing["kind"])
    if listing.get("identity"):
        out["identity_text"] = IDENTITY_TEXT.get(listing["identity"], listing["identity"])
    return out


# --------------------------------------------------------------------------- planning
def _plan(conn: sqlite3.Connection, sid: int, current: Mapping[str, Any], fields: Mapping[str, Any], providers: Mapping[str, Optional[str]]) -> list[dict[str, Any]]:
    """The database changes that would actually be written (equal values are dropped)."""
    plan = [{"field": k, "from": current.get(k), "to": v} for k, v in fields.items() if (current.get(k) or None) != (v or None)]
    stored = _providers(conn, sid)
    for key, value in providers.items():
        before = (stored.get(key) or {}).get("symbol")
        if (before or None) != (value or None):
            plan.append({"field": f"providers.{key}", "from": before, "to": value})
    return [{**p, "label": LABELS.get(p["field"], p["field"])} for p in plan]


def _key_after(conn: sqlite3.Connection, sid: int, current: Mapping[str, Any], plan: list[dict[str, Any]]) -> Optional[str]:
    """The sector-map key after the planned changes: the Yahoo symbol, else the public symbol (``sector_assignment.listing_key``)."""
    changes = {p["field"]: p["to"] for p in plan}
    yahoo = changes["providers.yahoo"] if "providers.yahoo" in changes else (_providers(conn, sid).get("yahoo") or {}).get("symbol")
    if yahoo:
        return yahoo
    return changes["symbol"] if "symbol" in changes else current.get("symbol")


def _sources(raw: Any, keys: list[str]) -> tuple[dict[str, str], list[dict[str, str]]]:
    if raw is None:
        raw = {}
    if not isinstance(raw, Mapping):
        return {}, [{"field": "sources", "reason": "MAPPING_EXPECTED"}]
    out, errors = {}, []
    for key in keys:
        value = raw.get(key)
        if value is None or str(value).strip() == "":
            out[key] = "manuell"
        elif not isinstance(value, str) or len(value) > MAX_SOURCE or so._CONTROL.search(value):
            errors.append({"field": f"sources.{key}", "reason": "BAD_FORMAT"})
        else:
            out[key] = value.strip()
    return out, errors


def _stale(expected: Mapping[str, Any], now: Mapping[str, Any], keys: list[str]) -> list[dict[str, Any]]:
    return [{"field": k, "label": LABELS.get(k, k), "expected": expected.get(k), "current": now.get(k)} for k in keys if not _same(expected.get(k), now.get(k))]


def _audit(conn: sqlite3.Connection, change_set: str, security_id: int, field: str, old: Any, new: Any, source: str, origin: str, mode: str,
           detail: Optional[Mapping[str, Any]] = None) -> None:
    conn.execute(
        f"INSERT INTO {AUDIT_TABLE} (change_set, security_id, field, old_value, new_value, source, origin, mode, detail, changed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (change_set, int(security_id), field, None if old is None else str(old), None if new is None else str(new), source, origin, mode,
         json.dumps(detail, ensure_ascii=False) if detail else None, datetime.now(timezone.utc).isoformat(timespec="seconds")),
    )


def _replace_history(conn: sqlite3.Connection, sid: int, listing: Mapping[str, Any], change_set: str, *, stored_symbol: Optional[str], source: str, origin: str,
                     mode: str, refresh_listing: bool, kind: Optional[str] = None, extra: Optional[Mapping[str, Any]] = None) -> int:
    """Inside the caller's write transaction: replace the stored Yahoo history by the series ``assess_listing`` fetched and validated, store its
    snapshot and audit the replacement.  ``refresh_listing`` also stores exchange and currency of the reloaded listing (same symbol)."""
    backfill = backfill_module()
    yahoo_source = _source_ids(conn)[PROVIDERS["yahoo"]]
    now = datetime.now(timezone.utc).isoformat()
    if refresh_listing:
        conn.execute("UPDATE source_symbols SET exchange = ?, currency = ?, verified_at = ? WHERE security_id = ? AND source_id = ?",
                     (listing["meta"].get("exchangeName"), listing["meta"].get("currency"), now, sid, yahoo_source))
    removed = conn.execute("DELETE FROM market_data WHERE security_id = ? AND source_id = ?", (sid, yahoo_source)).rowcount
    written = backfill.store_market_history(conn, sid, yahoo_source, listing["meta"].get("currency"), listing["rows"])
    backfill.store_snapshot(conn, sid, yahoo_source, listing["chart"], listing["rows"])
    before, after = listing["history_before"], listing["history_after"]
    _audit(conn, change_set, sid, "market_data", f"{removed} Tageskurse {before['first']}..{before['last']} ({stored_symbol})",
           f"{written} Tageskurse {after['first']}..{after['last']} ({listing['symbol']})", source, origin, mode,
           {"kind": kind or listing["kind"], "identity": listing["identity"], "series": listing["series"], "before": before, "after": after, **(extra or {})})
    return written


# --------------------------------------------------------------------------- the operation
def update(conn: sqlite3.Connection, security_id: Any, changes: Any, *, expected: Any = None, sources: Any = None, dry_run: Any = True, origin: str = OPERATION,
           universe_dir: Optional[Path] = None, market: Any = None, today: Optional[date] = None, sec_index: Optional[Callable[[], Any]] = None,
           _before_write: Optional[Callable[[], None]] = None) -> dict[str, Any]:
    """Check (``dry_run=True``) or write the changes of ONE security.  Never raises for bad input.

    ``changes``: ``{field: value}`` for ``FIELDS``, ``"providers": {"yahoo"|"fmp"|"sec": value}``, ``"sector": group | None`` and
    ``"refetch_history": true`` (reload the Yahoo history of the stored symbol under the same checks).  ``expected``: ``{key: value}`` with the keys of
    ``EDITABLE`` as the caller saw them; required for a write, for every changed key.  ``sources``: ``{key: text}`` where a value came from (default
    ``manuell``).  ``_before_write`` is a test hook between the checks and the write transaction."""
    market = market or YahooMarket()
    try:
        if not isinstance(dry_run, bool):
            return _result(INVALID_INPUT, errors=_errors([{"field": "dry_run", "reason": "BOOLEAN_EXPECTED"}]))
        try:
            sid = int(str(security_id).strip())
        except (TypeError, ValueError):
            return _result(INVALID_INPUT, errors=_errors([{"field": "security_id", "reason": "INTEGER_EXPECTED"}]))
        if not isinstance(changes, Mapping):
            return _result(INVALID_INPUT, errors=_errors([{"field": "changes", "reason": "MAPPING_EXPECTED"}]))
        if expected is not None and not isinstance(expected, Mapping):
            return _result(INVALID_INPUT, errors=_errors([{"field": "expected", "reason": "MAPPING_EXPECTED"}]))
        if conn.in_transaction:
            conn.rollback()

        current = _row(conn, sid)
        if current is None:
            return _result(NOT_FOUND, security_id=sid)
        fields, providers, errors = _clean(changes, current)
        refetch = changes.get("refetch_history") is True
        if errors:
            return _result(INVALID_INPUT, security_id=sid, errors=_errors(errors))
        plan = _plan(conn, sid, current, fields, providers)
        stored_yahoo = (_providers(conn, sid).get("yahoo") or {}).get("symbol")
        if refetch and not stored_yahoo and not any(p["field"] == "providers.yahoo" for p in plan):
            return _result(INVALID_INPUT, security_id=sid, errors=_errors([{"field": "refetch_history", "reason": "NO_YAHOO_SYMBOL"}]))

        # the sector: validated completely before anything is written
        layers = None
        sector_plan = None
        warnings: list[str] = []
        key_before = _key(conn, sid)
        key_after = _key_after(conn, sid, current, plan)
        if "sector" in changes or key_after != key_before:
            try:
                layers = sector_assignment.read_layers(_universe(universe_dir) / sector_assignment.PUBLIC_NAME)
            except sector_assignment.SectorMapError as exc:
                if "sector" in changes:
                    return _result(SECTOR_INVALID, security_id=sid, errors=_errors([{"field": "sector", "reason": "SECTOR_MAP_UNAVAILABLE"}]), detail=str(exc)[:200])
        if "sector" in changes:
            try:
                wanted = sector_assignment.check_sector(changes["sector"])
            except ValueError:
                return _result(INVALID_INPUT, security_id=sid, errors=_errors([{"field": "sector", "reason": "TEXT_EXPECTED"}]))
            if wanted is not None and wanted not in layers.groups:
                return _result(SECTOR_INVALID, security_id=sid, errors=_errors([{"field": "sector", "reason": "UNKNOWN_SECTOR"}]), valid=list(layers.groups))
            if not key_after:
                return _result(SECTOR_INVALID, security_id=sid, errors=_errors([{"field": "sector", "reason": "NO_MAP_KEY"}]))
            at_new_key = _sector_of(layers, key_after)
            target = wanted or at_new_key.get("public")  # None removes the local entry: the public sector (or none) applies again
            if (target or None) != (at_new_key.get("sector") or None):
                sector_plan = {"field": "sector", "label": LABELS["sector"], "from": at_new_key.get("sector"), "to": target, "key": key_after, "requested": wanted}
        elif layers is not None and key_after != key_before:
            old_sector, new_sector = _sector_of(layers, key_before).get("sector"), _sector_of(layers, key_after).get("sector")
            if (old_sector or None) != (new_sector or None):
                warnings.append(T("Der Sektor-Schlüssel wechselt von {0} zu {1}: Sektor dort {2} (bisher {3}). Bei Bedarf die Sektor-Gruppe mit ändern.", key_before or '—', key_after, new_sector or T('nicht zugeordnet'), old_sector or T('nicht zugeordnet')))
        if not plan and sector_plan is None and not refetch:
            return _result(UNCHANGED, security_id=sid, plan=[])

        # what the caller saw, compared with the current values (the same check runs again inside the write transaction)
        changed_keys = [p["field"] for p in plan] + (["sector"] if sector_plan else [])
        now = snapshot(conn, sid, layers=layers if layers is not None else _layers(universe_dir))
        if not dry_run:
            if expected is None or any(k not in expected for k in changed_keys):
                return _result(INVALID_INPUT, security_id=sid, errors=_errors([{"field": "expected", "reason": "EXPECTED_REQUIRED"}]))
        if expected is not None:
            stale = _stale(expected, now, [k for k in changed_keys if k in expected])
            if stale:
                return _result(CONCURRENT_CHANGE, security_id=sid, stale=stale, current=now)
        source_texts, source_errors = _sources(sources, changed_keys + (["market_data"] if refetch else []))
        if source_errors:
            return _result(INVALID_INPUT, security_id=sid, errors=_errors(source_errors))

        conflicts = _conflicts(conn, sid, {k: v for k, v in fields.items() if any(p["field"] == k for p in plan)},
                               {k: v for k, v in providers.items() if any(p["field"] == f"providers.{k}" for p in plan)})
        if conflicts:
            code = next(c for c in CONFLICT_ORDER if any(x["code"] == c for x in conflicts))
            return _result(code, security_id=sid, conflicts=conflicts, plan=plan)

        # a new SEC CIK: the SEC ticker index must name it for an issuer of this name (the fundamentals import then reads that issuer)
        cik_change = next((p for p in plan if p["field"] == "providers.sec" and p["to"]), None)
        if cik_change is not None:
            cik = verify_cik(current, cik_change["to"], sec_index=sec_index)
            if not cik["ok"]:
                return _result(cik["result"], security_id=sid, plan=plan, reasons=[cik["reason"]])
            warnings.append(T("{0} Die SEC-Fundamentaldaten werden beim nächsten Fundamentaldaten-Lauf vollständig aus dieser CIK neu aufgebaut", cik['reason'])
                            + (T(" (bisher CIK {0}).", cik_change['from']) if cik_change["from"] else "."))

        # a changed Yahoo symbol (or an explicit reload): the new listing is fetched and checked before anything is written
        listing = None
        yahoo_change = next((p for p in plan if p["field"] == "providers.yahoo"), None)
        if yahoo_change is not None and yahoo_change["to"] is None and history_state(conn, sid)["rows"]:
            return _result(HISTORY_NEEDS_YAHOO, security_id=sid, plan=plan)
        if (yahoo_change is not None and yahoo_change["to"]) or refetch:
            target = yahoo_change["to"] if yahoo_change is not None else stored_yahoo
            listing = assess_listing(conn, current, stored_yahoo, target, market=market, refetch=refetch and yahoo_change is None, today=today)
            if not listing["ok"]:
                return _result(listing["result"], security_id=sid, plan=plan, listing=_listing_public(listing), reasons=listing["reasons"])
            if listing["action"] == REPLACE:
                warnings.append(T("Die Yahoo-Kurshistorie wird ersetzt: {0} gespeicherte Tageskurse ({1} bis {2}) durch {3} geprüfte Tageskurse von {4} ({5} bis {6}).", listing['history_before']['rows'], listing['history_before']['first'], listing['history_before']['last'], listing['history_after']['rows'], target, listing['history_after']['first'], listing['history_after']['last']))
        if "currency" in fields and fields["currency"] and str(current.get("asset_type") or "").lower() == "stock":
            quoted = listing_currency((listing or {}).get("meta", {}).get("currency") if listing else (_providers(conn, sid).get("yahoo") or {}).get("currency"))
            if quoted and quoted != fields["currency"]:
                warnings.append(T("Die Handelswährung {0} weicht von der Kurswährung {1} des Yahoo-Listings ab.", fields['currency'], quoted))

        full_plan = plan + ([sector_plan] if sector_plan else []) + ([{"field": "market_data", "label": LABELS["market_data"], "from": listing["history_before"],
                                                                         "to": listing["history_after"]}] if listing and listing["action"] == REPLACE else [])
        expected_out = {k: now.get(k) for k in changed_keys}
        if not audit_available(conn):
            warnings.append(MESSAGES[MIGRATION_REQUIRED].replace(T(" Es wurde nichts gespeichert."), T(" Ohne sie wird nichts gespeichert.")))
        if dry_run:
            return _result(READY, security_id=sid, plan=full_plan, expected=expected_out, listing=_listing_public(listing), warnings=warnings)

        # ---- write
        if not audit_available(conn):  # every write is audited (sector included): without the table nothing is written, not even a part
            return _result(MIGRATION_REQUIRED, ok=False, security_id=sid, plan=full_plan)
        if _before_write is not None:
            _before_write()
        steps = {"masterdata": {"status": NOT_REQUESTED}, "sector": {"status": NOT_REQUESTED}}
        change_set = uuid.uuid4().hex
        if plan or (listing and listing["action"] == REPLACE):
            with _transaction(conn):
                again = _row(conn, sid)
                if again is None:
                    return _result(NOT_FOUND, security_id=sid)
                now_db = snapshot(conn, sid, layers=None)
                stale = _stale(expected, now_db, [p["field"] for p in plan])
                state = history_state(conn, sid)
                if listing is not None and {k: state[k] for k in ("rows", "first", "last", "fetched_at")} != {k: listing["history_before"][k] for k in ("rows", "first", "last", "fetched_at")}:
                    stale.append({"field": "market_data", "label": LABELS["market_data"], "expected": listing["history_before"], "current": state})
                if listing is not None and not _same((_providers(conn, sid).get("yahoo") or {}).get("symbol"), stored_yahoo):
                    stale.append({"field": "providers.yahoo", "label": LABELS["providers.yahoo"], "expected": stored_yahoo, "current": now_db.get("providers.yahoo")})
                if stale:
                    conn.rollback()
                    return _result(CONCURRENT_CHANGE, security_id=sid, stale=stale, current=snapshot(conn, sid, universe_dir=universe_dir))
                conflicts = _conflicts(conn, sid, {k: v for k, v in fields.items() if any(p["field"] == k for p in plan)},
                                       {k: v for k, v in providers.items() if any(p["field"] == f"providers.{k}" for p in plan)})
                if conflicts:
                    conn.rollback()
                    code = next(c for c in CONFLICT_ORDER if any(x["code"] == c for x in conflicts))
                    return _result(code, security_id=sid, conflicts=conflicts, plan=plan)
                columns = [p["field"] for p in plan if not p["field"].startswith("providers.")]
                if columns:
                    conn.execute(f"UPDATE security SET {', '.join(f'{c} = ?' for c in columns)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                                 (*[fields[c] for c in columns], sid))
                ids = _source_ids(conn)
                for p in plan:
                    if not p["field"].startswith("providers."):
                        continue
                    key = p["field"].split(".", 1)[1]
                    source = ids.get(PROVIDERS[key])
                    if source is None:
                        raise so.Rollback(f"data source {PROVIDERS[key]} is not available")
                    if p["to"] is None:
                        conn.execute("DELETE FROM source_symbols WHERE security_id = ? AND source_id = ?", (sid, source))
                    else:
                        meta = (listing or {}).get("meta") or {} if key == "yahoo" else {}
                        conn.execute("INSERT INTO source_symbols (security_id, source_id, symbol, exchange, currency, verified_at) VALUES (?, ?, ?, ?, ?, ?) "
                                     "ON CONFLICT (security_id, source_id) DO UPDATE SET symbol = excluded.symbol, exchange = excluded.exchange, "
                                     "currency = excluded.currency, verified_at = excluded.verified_at",
                                     (sid, source, p["to"], meta.get("exchangeName"), meta.get("currency"), datetime.now(timezone.utc).isoformat()))
                    _audit(conn, change_set, sid, p["field"], p["from"], p["to"], source_texts[p["field"]], origin, MANUAL,
                           {"kind": listing["kind"], "identity": listing["identity"], "action": listing["action"]} if key == "yahoo" and listing else None)
                for column in columns:
                    p = next(x for x in plan if x["field"] == column)
                    _audit(conn, change_set, sid, column, p["from"], p["to"], source_texts[column], origin, MANUAL)
                if listing is not None and listing["action"] == REPLACE:
                    _replace_history(conn, sid, listing, change_set, stored_symbol=stored_yahoo, origin=origin, mode=MANUAL, refresh_listing=refetch and yahoo_change is None,
                                     source=source_texts.get("market_data", f"Yahoo Finance {listing['symbol']}"))
            steps["masterdata"] = {"status": SAVED, "changes": len(plan) + (1 if listing and listing["action"] == REPLACE else 0)}

        if sector_plan is not None:
            steps["sector"] = _write_sector(conn, sid, sector_plan, expected.get("sector"), key_before, source_texts.get("sector", "manuell"), origin, change_set, universe_dir)
        sector_failed = steps["sector"]["status"] in (FAILED, STEP_CONFLICT)
        saved = steps["masterdata"]["status"] == SAVED or steps["sector"]["status"] == SAVED
        if sector_failed:
            result = PARTIAL if steps["masterdata"]["status"] == SAVED else (CONCURRENT_CHANGE if steps["sector"]["status"] == STEP_CONFLICT else ERROR)
            message = MESSAGES[PARTIAL] if result == PARTIAL else steps["sector"].get("message") or MESSAGES[result]
            return _result(result, ok=False, changed=saved, security_id=sid, plan=full_plan, steps=steps, message=message, warnings=warnings,
                           retry={"changes": {"sector": sector_plan["requested"]}, "expected": {"sector": snapshot(conn, sid, universe_dir=universe_dir).get("sector")}})
        return _result(UPDATED, changed=saved, security_id=sid, plan=full_plan, steps=steps, warnings=warnings, listing=_listing_public(listing))
    except so.Rollback as exc:
        return _result(ERROR, ok=False, error="Rollback", message=str(exc)[:200])
    except Exception as exc:  # noqa: BLE001 - reported; the transaction rolled back
        return _result(ERROR, ok=False, error=type(exc).__name__, message=f"{MESSAGES[ERROR]} {type(exc).__name__}: {str(exc)[:160]}")


def _write_sector(conn: sqlite3.Connection, sid: int, sector_plan: Mapping[str, Any], expected_sector: Any, key_before: Optional[str], source: str, origin: str,
                  change_set: str, universe_dir: Optional[Path]) -> dict[str, Any]:
    """The sector step after the database transaction: compared again, written by ``sector_assignment``, audited in its own small transaction."""
    try:
        layers = sector_assignment.read_layers(_universe(universe_dir) / sector_assignment.PUBLIC_NAME)
    except sector_assignment.SectorMapError as exc:
        return {"status": FAILED, "message": T("Sector-Map nicht lesbar: {0}", str(exc)[:160])}
    key = _key(conn, sid)
    now = _sector_of(layers, key).get("sector")
    if key != sector_plan["key"] or not _same(now, sector_plan["from"]):
        return {"status": STEP_CONFLICT, "message": T("Die Sektor-Zuordnung von {0} wurde zwischenzeitlich geändert (jetzt {1}); nichts überschrieben.", key, now or T('nicht zugeordnet')),
                "current": now}
    answer = sector_assignment.set_security_sector(conn, sid, sector_plan["requested"], universe_dir=universe_dir)
    if answer.get("result") not in (sector_assignment.SECTOR_SET, sector_assignment.SECTOR_OVERRIDE_REMOVED, sector_assignment.UNCHANGED):
        return {"status": FAILED, "message": answer.get("message") or answer.get("result"), "result": answer.get("result")}
    status = SAVED if answer.get("changed") else STEP_UNCHANGED
    out = {"status": status, "message": answer.get("message"), "sector": answer.get("sector"), "key": answer.get("key")}
    if status == SAVED:
        try:  # the file is saved; its audit row is a separate transaction and a failure there is reported, never turned into a failed save
            if audit_available(conn):
                with _transaction(conn):
                    _audit(conn, change_set, sid, "sector", sector_plan["from"], answer.get("sector"), source, origin, MANUAL, {"key": answer.get("key"), "file": "sector_map_local.json"})
            else:
                out["audit_warning"] = T("Sektor gespeichert, Audit-Tabelle fehlt (Migration).")
        except Exception as exc:  # noqa: BLE001
            out["audit_warning"] = T("Sektor gespeichert, Audit-Eintrag nicht geschrieben: {0}", type(exc).__name__)
    return out


# --------------------------------------------------------------------------- automatic history reload after a confirmed split (market-data run)
def refresh_after_split(conn: sqlite3.Connection, security_id: int, recent_chart: Mapping[str, Any], *, market: Any = None, origin: str = "MarketData-Backfill",
                        today: Optional[date] = None) -> dict[str, Any]:
    """Called by the market-data run when ``recent_chart`` (the stored symbol, fetched now) does not continue the stored history.

    Replaces the whole Yahoo history by a reloaded one, audited as ``automatic`` in one transaction, only if everything is confirmed: the chart is
    the stored symbol on the stored exchange in the stored currency, ``split_explains`` finds the one reported split in the recent rows AND in the
    reloaded series (same split day), the reloaded series is complete (``assess_listing``) and nothing changed symbol or history in between.
    Returns ``{"status", "reason", "split", "rows"}``; any status but ``REPLACED`` has written nothing."""
    sid = int(security_id)
    market = market or YahooMarket()
    security = _row(conn, sid)
    listing_row = _providers(conn, sid).get("yahoo") or {}
    symbol = listing_row.get("symbol")
    if security is None or not symbol:
        return {"status": "NO_LISTING", "reason": T("kein Yahoo-Symbol gespeichert")}
    if not audit_available(conn):
        return {"status": MIGRATION_REQUIRED, "reason": T("Audit-Tabelle fehlt (Migrate-TradingSecurityMasterAudit.py)")}
    stored = _stored_closes(conn, sid)
    split = split_explains(stored, parse_history(dict(recent_chart)), recent_chart)
    if split is None:
        reported = ", ".join(f"{e['ratio']} am {e['date']}" for e in split_events(recent_chart)) or "keiner"
        return {"status": "NOT_A_SPLIT", "reason": T("kein von Yahoo gemeldeter Split erklärt die Abweichung (gemeldet: {0})", reported)}
    meta = recent_chart.get("meta") or {}
    state = history_state(conn, sid)
    if not (_same(meta.get("symbol"), symbol) and _same(meta.get("exchangeName"), listing_row.get("exchange"))
            and _same(listing_currency(meta.get("currency")), listing_currency(listing_row.get("currency"))) and _same(state["currency"], meta.get("currency"))):
        return {"status": "LISTING_CHANGED", "split": split, "reason": T("Listing weicht ab ({0}, {1}, {2}; gespeichert {3}, {4}, {5})", meta.get('symbol'), meta.get('exchangeName'), meta.get('currency'), symbol, listing_row.get('exchange'), listing_row.get('currency'))}
    listing = assess_listing(conn, security, symbol, symbol, market=market, refetch=True, today=today)
    if not listing["ok"] or listing["action"] != REPLACE:
        return {"status": listing.get("result") or "NOT_RELOADED", "split": split, "reason": "; ".join(listing["reasons"]) or T("keine neue Reihe")}
    full_meta = listing["meta"]
    full = split_explains(stored, listing["rows"], listing["chart"])
    if full is None or full["date"] != split["date"] or not (_same(full_meta.get("exchangeName"), listing_row.get("exchange"))
                                                            and _same(full_meta.get("currency"), meta.get("currency"))):
        return {"status": "NOT_CONFIRMED", "split": split, "reason": T("die neu geladene Reihe bestätigt den Split nicht")}
    change_set = uuid.uuid4().hex
    with _transaction(conn):
        now_symbol = (_providers(conn, sid).get("yahoo") or {}).get("symbol")
        now_state = history_state(conn, sid)
        if not _same(now_symbol, symbol) or {k: now_state[k] for k in ("rows", "first", "last", "fetched_at")} != {k: state[k] for k in ("rows", "first", "last", "fetched_at")}:
            conn.rollback()
            return {"status": CONCURRENT_CHANGE, "split": split, "reason": T("Symbol oder Kurshistorie wurden zwischenzeitlich geändert")}
        written = _replace_history(conn, sid, listing, change_set, stored_symbol=symbol, origin=origin, mode=AUTOMATIC, refresh_listing=False, kind="SPLIT",
                                   source=f"Yahoo Finance {symbol}: Split {split['ratio']} am {split['date']}", extra={"split": split})
    return {"status": "REPLACED", "split": split, "rows": written, "reason": T("Split {0} am {1} bestätigt", split['ratio'], split['date'])}


# --------------------------------------------------------------------------- automatic fill after the market-data run
def fill_from_listing(conn: sqlite3.Connection, security_id: int, *, origin: str = "MarketData-Backfill") -> dict[str, Any]:
    """Fill the EMPTY symbol, exchange and currency of one security from its stored, verified Yahoo listing, in ONE transaction with its audit.

    Only a listing the market-data run verified (exchange and currency stored) counts; a symbol another security uses, an unknown exchange code or a
    field that is no longer empty when the write runs (another process filled it) is left alone.  Never overwrites, never touches a provider symbol.
    Returns ``{"status", "changes", "skipped"}``; skipped values stay suggestions of the editor."""
    sid = int(security_id)
    if not audit_available(conn):
        return {"status": MIGRATION_REQUIRED, "changes": [], "skipped": []}
    current = _row(conn, sid)
    yahoo = _providers(conn, sid).get("yahoo") or {}
    if current is None or not (yahoo.get("symbol") and yahoo.get("exchange") and yahoo.get("currency")):
        return {"status": "NO_VERIFIED_LISTING", "changes": [], "skipped": []}
    hints = listing_hints(current, {"yahoo": yahoo})
    wanted = {k: hints[k] for k in ("symbol", "exchange", "currency") if k in hints and not current.get(k)}
    skipped = []
    if "symbol" in wanted and _conflicts(conn, sid, {"symbol": wanted["symbol"]["value"]}, {}):
        skipped.append({"field": "symbol", "value": wanted.pop("symbol")["value"], "reason": "SYMBOL_CONFLICT"})
    changes = []
    if not wanted:
        return {"status": "NOTHING_TO_FILL", "changes": [], "skipped": skipped}
    change_set = uuid.uuid4().hex
    with _transaction(conn):
        for field, hint in wanted.items():
            cursor = conn.execute(f"UPDATE security SET {field} = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND ({field} IS NULL OR {field} = '')", (hint["value"], sid))
            if cursor.rowcount == 1:
                _audit(conn, change_set, sid, field, None, hint["value"], hint["source"], origin, AUTOMATIC)
                changes.append({"field": field, "from": None, "to": hint["value"], "source": hint["source"]})
            else:
                skipped.append({"field": field, "value": hint["value"], "reason": "FILLED_MEANWHILE"})
    return {"status": "FILLED" if changes else "NOTHING_TO_FILL", "changes": changes, "skipped": skipped}


# --------------------------------------------------------------------------- online suggestions (read-only)
SEC_TICKERS = "https://www.sec.gov/files/company_tickers.json"
TIMEOUT = 10


def _sec_index() -> Any:
    agent = os.environ.get("SEC_USER_AGENT") or "Trading-Agent contact@example.com"
    request = urllib.request.Request(SEC_TICKERS, headers={"Accept": "application/json", "User-Agent": agent})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 - fixed https host
        return json.loads(response.read().decode("utf-8", errors="replace"))


_DISCOVER = None


def sec_rules():
    """``Discover-TradingSECIdentifiers.py``: its ``evaluate_candidate`` is the one rule for "this SEC issuer is this security" (name evidence required,
    a ticker alone is never enough); loaded once."""
    global _DISCOVER
    if _DISCOVER is None:
        name = "security_master_sec_identifiers"
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent / "Discover-TradingSECIdentifiers.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        _DISCOVER = module
    return _DISCOVER


def verify_cik(security: Mapping[str, Any], cik: str, *, sec_index: Optional[Callable[[], Any]] = None) -> dict[str, Any]:
    """Whether the SEC ticker index names ``cik`` (ten digits) for an issuer whose name matches ``security``.  ``{"ok", "result", "reason", "entry"}``."""
    try:
        index = (sec_index or _sec_index)()
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        return {"ok": False, "result": CIK_UNCONFIRMED, "reason": T("Die SEC-Tickerliste ist nicht erreichbar ({0}); die CIK {1} kann nicht geprüft werden.", type(exc).__name__, cik)}
    entries = [e for e in (index or {}).values() if isinstance(e, Mapping) and str(e.get("cik_str") or "").zfill(10) == cik]
    if not entries:
        return {"ok": False, "result": CIK_UNCONFIRMED, "reason": T("Die CIK {0} steht nicht in der SEC-Tickerliste; der Emittent lässt sich nicht bestätigen.", cik)}
    probe = {"name": security.get("name"), "symbol": security.get("symbol")}
    for entry in entries:
        if sec_rules().evaluate_candidate(probe, entry)["name_evidence"]:
            return {"ok": True, "result": READY, "entry": entry, "reason": T("CIK {0} = {1} ({2}) laut SEC-Tickerliste.", cik, entry.get('title'), entry.get('ticker'))}
    entry = entries[0]
    return {"ok": False, "result": CIK_MISMATCH, "entry": entry,
            "reason": T("Die CIK {0} gehört laut SEC-Tickerliste zu „{1}“ ({2}) und passt nicht zu „{3}“.", cik, entry.get('title'), entry.get('ticker'), security.get('name'))}


def _yahoo_quote(security: Mapping[str, Any], stored: Optional[str], market: Any) -> Optional[dict[str, Any]]:
    """The Yahoo search hit of the stored Yahoo symbol, else the first hit of the ISIN with the asset type of the security."""
    query = stored or security.get("isin")
    if not query:
        return None
    quotes = [q for q in (market.search(query) or []) if isinstance(q, dict) and q.get("symbol")]
    if stored:
        return next((q for q in quotes if str(q["symbol"]).upper() == stored.upper()), None)
    kind = "ETF" if str(security.get("asset_type") or "").lower() == "etf" else "EQUITY"
    hits = [q for q in quotes if q.get("quoteType") == kind]
    return hits[0] if hits else None


def lookup(conn: sqlite3.Connection, security_id: Any, *, market: Any = None, sec_index: Optional[Callable[[], Any]] = None) -> dict[str, Any]:
    """Suggestions for one security from Yahoo Finance and the SEC ticker index.  Writes nothing; each value names its source."""
    market = market or YahooMarket()
    sec_index = sec_index or _sec_index
    try:
        sid = int(str(security_id).strip())
    except (TypeError, ValueError):
        return _result(INVALID_INPUT, operation=LOOKUP_OPERATION)
    security = _row(conn, sid)
    if security is None:
        return _result(NOT_FOUND, operation=LOOKUP_OPERATION, security_id=sid)
    providers = _providers(conn, sid)
    suggestions: dict[str, dict[str, Any]] = dict(listing_hints(security, providers))
    notes: list[str] = []
    stored = (providers.get("yahoo") or {}).get("symbol")
    quote = None
    try:
        quote = _yahoo_quote(security, stored, market)
    except Exception as exc:  # noqa: BLE001 - shown as a note
        notes.append(T("Yahoo Finance nicht erreichbar: {0}", type(exc).__name__))
    if quote:
        symbol = str(quote["symbol"]).upper()
        source = f"Yahoo Finance ({quote.get('longname') or quote.get('shortname') or symbol})"
        if not stored:
            suggestions["providers.yahoo"] = {"value": symbol, "source": T("{0}, Treffer der ISIN-Suche", source)}
        stem = sa.split_symbol(symbol)[0]
        if not security.get("symbol") and so._SYMBOL.match(stem):
            suggestions.setdefault("symbol", {"value": stem, "source": source})
        name = exchange_name(quote.get("exchange"))
        if name and name != security.get("exchange"):
            suggestions["exchange"] = {"value": name, "source": T("{0}, Börse {1}", source, quote.get('exchDisp') or quote.get('exchange'))}
        industry = quote.get("industryDisp") or quote.get("industry")
        if industry and industry != security.get("industry"):
            suggestions["industry"] = {"value": industry, "source": source}
        if quote.get("sectorDisp") or quote.get("sector"):
            notes.append(T("Yahoo-Sektor: {0} (zur Orientierung bei der Sektor-Gruppe)", quote.get('sectorDisp') or quote.get('sector')))
        try:
            chart = market.chart(symbol, range_value="5d")
            meta = (chart or {}).get("meta") or {}
            currency = listing_currency(meta.get("currency"))
            stock = str(security.get("asset_type") or "").lower() == "stock"
            if currency and (not security.get("currency") or (stock and currency != str(security["currency"]).upper())):
                suggestions["currency"] = {"value": currency, "source": T("{0}, Kurswährung {1}", source, meta.get('currency'))}
            if not chart:
                notes.append(T("Yahoo-Kursdaten für {0} nicht lesbar.", symbol))
        except Exception as exc:  # noqa: BLE001
            notes.append(T("Yahoo-Kursdaten nicht lesbar: {0}", type(exc).__name__))
    elif not notes:
        notes.append(T("Yahoo Finance kennt zu dieser ISIN keinen eindeutigen Treffer."))
    isin = str(security.get("isin") or "").upper()
    if not security.get("country") and re.match(r"^[A-Z]{2}", isin) and isin[:2] not in ("XS", "EU"):
        suggestions["country"] = {"value": isin[:2], "source": T("Länderkennung der ISIN {0} (Sitz des Emittenten; bei ADRs bitte prüfen)", isin)}
    ticker = (suggestions.get("symbol") or {}).get("value") or security.get("symbol")
    if _sec_relevant({**security, "country": security.get("country") or (suggestions.get("country") or {}).get("value")}) and not (providers.get("sec") or {}).get("symbol") and ticker:
        try:
            index = sec_index()
            probe = {"name": security.get("name"), "symbol": ticker}
            hits = [e for e in (index or {}).values() if str(e.get("ticker") or "").upper() == str(ticker).upper()]
            hit = next((e for e in hits if sec_rules().evaluate_candidate(probe, e)["name_evidence"]), None)  # the exact ticker AND the name rule of the save check
            if hit:
                suggestions["providers.sec"] = {"value": str(hit["cik_str"]).zfill(10), "source": f"SEC-Tickerliste: {hit['ticker']} = {hit['title']}"}
            elif hits:
                notes.append(T("SEC-Tickerliste: {0} gehört zu {1}; der Name passt nicht, keine CIK vorgeschlagen.", ticker, hits[0].get('title')))
            else:
                notes.append(T("SEC-Tickerliste: kein Eintrag für {0}.", ticker))
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            notes.append(T("SEC nicht erreichbar: {0}", type(exc).__name__))
    for key, item in suggestions.items():
        item["label"] = LABELS.get(key, key)
    return {"ok": True, "operation": LOOKUP_OPERATION, "result": "SUGGESTIONS", "changed": False, "security_id": sid, "suggestions": suggestions, "notes": notes}
