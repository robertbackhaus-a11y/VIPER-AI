# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Correcting the master data of ONE existing security (the ``update_security_master`` / ``lookup_security_master`` MCP actions) and the list of
master-data gaps (page "Stammdaten" of the web front end).

``security_onboarding`` creates a security and never changes one; this module is the editing workflow it refers to.  The rules:

* Only the fields a person can check are editable: public symbol, name, WKN, exchange, currency (the trading currency of the listing), country
  (ISO 3166 alpha-2) and industry, plus the provider symbols Yahoo Finance, FMP and SEC EDGAR (the CIK, ten digits).  The ISIN and the asset type are
  the identity of the security and stay as they are (a wrong ISIN is a different instrument: create that one instead).
* ``dry_run=True`` (the default) validates and checks for conflicts and writes nothing; ``dry_run=False`` repeats the checks under the write lock and
  writes every change in ONE transaction.  A symbol, WKN or provider symbol that belongs to another security is a conflict and nothing is written.
* Every written change is appended to ``<root>/logs/security-master-changes.jsonl`` with the old and the new value (``audit_path``), so a change can be
  undone by entering the old value again.
* ``lookup`` only reads: the listing that Yahoo Finance reports for the ISIN or the stored Yahoo symbol (symbol, exchange, currency, sector, industry)
  and the CIK of the SEC ticker index (only for an exact ticker whose company name matches).  It never writes; every value is a suggestion with its
  source, applied only when the person saves it.
* ``fill_from_listing`` is the one automatic write: after the market-data run has resolved a Yahoo symbol it fills the EMPTY symbol, exchange and
  currency of the security from that verified listing.  It never overwrites a value and is logged like a manual change.

The sector is not a database field: it is kept in the sector map (``sector_assignment``, ``set_security_sector``).
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping, Optional

import runtime_paths
import sector_assignment
import security_aliases as sa
import security_onboarding as so

OPERATION = "update_security_master"
LOOKUP_OPERATION = "lookup_security_master"
AUDIT_NAME = "security-master-changes.jsonl"

# results
READY = "READY"  # dry run: valid, no conflict, nothing written
UPDATED = "UPDATED"
UNCHANGED = "UNCHANGED"
NOT_FOUND = "NOT_FOUND"
INVALID_INPUT = "INVALID_INPUT"
SYMBOL_CONFLICT = "SYMBOL_CONFLICT"
WKN_CONFLICT = "WKN_CONFLICT"
ALIAS_CONFLICT = "ALIAS_CONFLICT"
ERROR = "ERROR"
CONFLICT_ORDER = (SYMBOL_CONFLICT, WKN_CONFLICT, ALIAS_CONFLICT)

FIELDS = ("symbol", "name", "wkn", "exchange", "currency", "country", "industry")
PROVIDERS = {"yahoo": "Yahoo Finance", "fmp": "FMP", "sec": "SEC EDGAR"}  # request key -> data_sources.name
MAX_INDUSTRY = 80

_CIK = re.compile(r"^[0-9]{1,10}$")

# Yahoo exchange codes -> the exchange names the Security Master uses; an unknown code is never written automatically
YAHOO_EXCHANGES = {
    "NYQ": "NYSE", "NYSE": "NYSE", "NMS": "NASDAQ", "NGM": "NASDAQ", "NCM": "NASDAQ", "NAS": "NASDAQ", "NASDAQ": "NASDAQ", "ASE": "NYSE American",
    "PCX": "NYSE Arca", "PNK": "OTC Pink", "GER": "XETRA", "FRA": "FRANKFURT", "AMS": "EURONEXT_AMSTERDAM", "PAR": "EURONEXT_PARIS",
    "LSE": "LSE", "VIE": "VIENNA", "KSC": "KSE", "ASX": "ASX", "MIL": "BORSA_ITALIANA", "MCE": "BME", "EBS": "SIX", "CPH": "NASDAQ_COPENHAGEN",
    "STO": "NASDAQ_STOCKHOLM",
}

MESSAGES = {
    READY: "Geprüft: keine Konflikte. Mit „Speichern“ übernehmen.",
    UPDATED: "Stammdaten gespeichert.",
    UNCHANGED: "Keine Änderung: die Werte waren bereits so gesetzt.",
    NOT_FOUND: "Wertpapier nicht gefunden.",
    INVALID_INPUT: "Die Eingaben sind ungültig.",
    SYMBOL_CONFLICT: "Das Symbol gehört bereits zu einem anderen Wertpapier.",
    WKN_CONFLICT: "Die WKN gehört zu einem anderen Wertpapier.",
    ALIAS_CONFLICT: "Ein Provider-Symbol gehört bereits zu einem anderen Wertpapier.",
}

GAP_TEXT = {
    "symbol": "Symbol fehlt", "exchange": "Börse fehlt", "currency": "Währung fehlt", "currency_mismatch": "Währung weicht von der Kursquelle ab",
    "country": "Land fehlt", "yahoo": "Yahoo-Symbol fehlt", "sector": "Sektor fehlt", "sec": "SEC-CIK fehlt",
}


def _result(result: str, *, changed: bool = False, ok: bool = True, operation: str = OPERATION, **fields: Any) -> dict[str, Any]:
    return {"ok": ok, "operation": operation, "result": result, "changed": changed, "message": MESSAGES.get(result, ""), **fields}


@contextmanager
def _transaction(conn: sqlite3.Connection) -> Iterator[None]:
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


def audit_path() -> Path:
    return runtime_paths.logs_dir() / AUDIT_NAME


def _audit(security_id: int, changes: list[dict[str, Any]], origin: str, path: Optional[Path] = None) -> None:
    """One line per written change: who (origin), when, which field, old and new value."""
    if not changes:
        return
    target = Path(path) if path is not None else audit_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with target.open("a", encoding="utf-8") as handle:
        for change in changes:
            handle.write(json.dumps({"at": stamp, "origin": origin, "security_id": security_id, **change}, ensure_ascii=False) + "\n")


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


def _sec_relevant(security: Mapping[str, Any]) -> bool:
    """Only stocks of US issuers file with the SEC in the form the fundamentals import reads (10-K / 10-Q)."""
    return str(security.get("asset_type") or "").lower() == "stock" and (
        str(security.get("country") or "").upper() == "US" or str(security.get("isin") or "").upper().startswith("US"))


def gaps_of(security: Mapping[str, Any], providers: Mapping[str, Any], sector: Optional[str]) -> list[str]:
    """The gap codes of one security (``GAP_TEXT``)."""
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
    return out


def _layers(universe_dir: Optional[Path]) -> Optional[sector_assignment.Layers]:
    folder = Path(universe_dir) if universe_dir is not None else sector_assignment.DEFAULT_UNIVERSE
    try:
        return sector_assignment.read_layers(folder / sector_assignment.PUBLIC_NAME)
    except sector_assignment.SectorMapError:
        return None


def _sector(index: sa.AliasIndex, security: Mapping[str, Any], layers: Optional[sector_assignment.Layers]) -> dict[str, Any]:
    key = index.key_for(security["security_id"]) or security.get("symbol")
    if layers is None:
        return {"sector": None, "source": "unavailable", "key": key}
    return {**sector_assignment.resolve(layers, key), "key": key}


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
            out["exchange"] = {"value": name, "source": f"Yahoo-Börse {yahoo.get('exchange')}"}
        currency = listing_currency(yahoo.get("currency"))
        stock = str(security.get("asset_type") or "").lower() == "stock"
        if currency and (not security.get("currency") or (stock and str(security["currency"]).upper() != currency)):
            out["currency"] = {"value": currency, "source": f"Kurswährung bei Yahoo ({yahoo.get('currency')})"}
    return out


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
    sector = _sector(sa.AliasIndex.from_connection(conn), security, layers)
    gaps = gaps_of(security, providers, sector.get("sector"))
    held = conn.execute("SELECT 1 FROM positions WHERE security_id = ? AND shares > 0 LIMIT 1", (sid,)).fetchone() is not None
    watch = conn.execute("SELECT 1 FROM watchlist WHERE security_id = ? LIMIT 1", (sid,)).fetchone() is not None
    return {"ok": True, "operation": "describe_security_master", "security": security, "providers": providers, "sector": sector,
            "sector_groups": list(layers.groups) if layers else [], "gaps": gaps, "gap_texts": [GAP_TEXT[g] for g in gaps], "held": held, "watchlist": watch,
            "hints": listing_hints(security, providers), "sec_relevant": _sec_relevant(security)}


def master_gaps(conn: sqlite3.Connection, *, universe_dir: Optional[Path] = None, relevant_only: bool = True) -> list[dict[str, Any]]:
    """Every active security (held or on the watchlist, unless ``relevant_only=False``) with at least one gap.  Read-only."""
    held = {int(r[0]) for r in conn.execute("SELECT DISTINCT security_id FROM positions WHERE shares > 0")}
    watch = {int(r[0]) for r in conn.execute("SELECT DISTINCT security_id FROM watchlist")}
    index = sa.AliasIndex.from_connection(conn)
    layers = _layers(universe_dir)
    out = []
    for (sid,) in conn.execute("SELECT id FROM security WHERE active = 1 ORDER BY name COLLATE NOCASE"):
        sid = int(sid)
        if relevant_only and sid not in held and sid not in watch:
            continue
        security = _row(conn, sid)
        providers = _providers(conn, sid)
        gaps = gaps_of(security, providers, _sector(index, security, layers).get("sector"))
        if gaps:
            out.append({"security_id": sid, "symbol": security["symbol"], "name": security["name"], "isin": security["isin"], "asset_type": security["asset_type"],
                        "held": sid in held, "watchlist": sid in watch, "gaps": gaps, "gap_texts": [GAP_TEXT[g] for g in gaps]})
    return out


# --------------------------------------------------------------------------- validation
def _clean(changes: Mapping[str, Any], current: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Optional[str]], list[dict[str, str]]]:
    """``(field changes, provider changes, errors)``; only keys present in ``changes`` are touched, ``""`` / ``None`` clears a field."""
    errors: list[dict[str, str]] = []
    unknown = [k for k in changes if k not in FIELDS and k != "providers"]
    for key in unknown:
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
    return fields, providers, errors


def _conflicts(conn: sqlite3.Connection, sid: int, fields: Mapping[str, Any], providers: Mapping[str, Optional[str]]) -> list[dict[str, Any]]:
    index = sa.AliasIndex.from_connection(conn)
    out: list[dict[str, Any]] = []

    def add(code: str, field: str, value: str, others: Any, match: str = "EXACT") -> None:
        for other in sorted(set(others) - {sid}):
            out.append({"code": code, "field": field, "value": value, "match": match, **so._security(conn, other)})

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


def _plan(conn: sqlite3.Connection, sid: int, current: Mapping[str, Any], fields: Mapping[str, Any], providers: Mapping[str, Optional[str]]) -> list[dict[str, Any]]:
    """The changes that would actually be written (equal values are dropped)."""
    plan = [{"field": k, "from": current.get(k), "to": v} for k, v in fields.items() if (current.get(k) or None) != (v or None)]
    stored = _providers(conn, sid)
    for key, value in providers.items():
        before = (stored.get(key) or {}).get("symbol")
        if (before or None) != (value or None):
            plan.append({"field": f"providers.{key}", "from": before, "to": value})
    return plan


def update(conn: sqlite3.Connection, security_id: Any, changes: Any, *, dry_run: Any = True, origin: str = "web", audit_file: Optional[Path] = None) -> dict[str, Any]:
    """Check (``dry_run=True``) or write the changes of ONE security.  Never raises for bad input."""
    try:
        if not isinstance(dry_run, bool):
            return _result(INVALID_INPUT, errors=[{"field": "dry_run", "reason": "BOOLEAN_EXPECTED"}])
        try:
            sid = int(str(security_id).strip())
        except (TypeError, ValueError):
            return _result(INVALID_INPUT, errors=[{"field": "security_id", "reason": "INTEGER_EXPECTED"}])
        if not isinstance(changes, Mapping):
            return _result(INVALID_INPUT, errors=[{"field": "changes", "reason": "MAPPING_EXPECTED"}])

        def evaluate() -> dict[str, Any]:
            current = _row(conn, sid)
            if current is None:
                return _result(NOT_FOUND, security_id=sid)
            fields, providers, errors = _clean(changes, current)
            if errors:
                return _result(INVALID_INPUT, security_id=sid, errors=errors)
            plan = _plan(conn, sid, current, fields, providers)
            if not plan:
                return _result(UNCHANGED, security_id=sid, plan=[])
            conflicts = _conflicts(conn, sid, {k: v for k, v in fields.items() if any(p["field"] == k for p in plan)},
                                   {k: v for k, v in providers.items() if any(p["field"] == f"providers.{k}" for p in plan)})
            if conflicts:
                code = next(c for c in CONFLICT_ORDER if any(x["code"] == c for x in conflicts))
                return _result(code, security_id=sid, conflicts=conflicts, plan=plan)
            return _result(READY, security_id=sid, plan=plan, _fields=fields, _providers=providers)

        if dry_run:
            if conn.in_transaction:
                conn.rollback()
            out = evaluate()
            return {k: v for k, v in out.items() if not k.startswith("_")}
        with _transaction(conn):
            out = evaluate()
            if out["result"] != READY:
                return {k: v for k, v in out.items() if not k.startswith("_")}
            plan = out["plan"]
            columns = [p["field"] for p in plan if not p["field"].startswith("providers.")]
            if columns:
                conn.execute(f"UPDATE security SET {', '.join(f'{c} = ?' for c in columns)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                             (*[out["_fields"][c] for c in columns], sid))
            sources = _source_ids(conn)
            for p in plan:
                if not p["field"].startswith("providers."):
                    continue
                key = p["field"].split(".", 1)[1]
                source = sources.get(PROVIDERS[key])
                if source is None:
                    raise so.Rollback(f"data source {PROVIDERS[key]} is not available")
                if p["to"] is None:
                    conn.execute("DELETE FROM source_symbols WHERE security_id = ? AND source_id = ?", (sid, source))
                else:  # a changed symbol is a new, unverified listing: exchange and currency of the old one do not carry over
                    conn.execute("INSERT INTO source_symbols (security_id, source_id, symbol, verified_at) VALUES (?, ?, ?, ?) ON CONFLICT (security_id, source_id) "
                                 "DO UPDATE SET symbol = excluded.symbol, exchange = NULL, currency = NULL, verified_at = excluded.verified_at",
                                 (sid, source, p["to"], datetime.now(timezone.utc).isoformat()))
        _audit(sid, plan, origin, audit_file)
        return _result(UPDATED, changed=True, security_id=sid, plan=plan)
    except so.Rollback as exc:
        return _result(ERROR, ok=False, error="Rollback", message=str(exc)[:200])
    except Exception as exc:  # noqa: BLE001 - reported; the transaction rolled back
        return _result(ERROR, ok=False, error=type(exc).__name__, message=str(exc)[:200])


# --------------------------------------------------------------------------- automatic fill after the market-data run
def fill_from_listing(conn: sqlite3.Connection, security_id: int, *, origin: str = "MarketData-Backfill", audit_file: Optional[Path] = None) -> list[dict[str, Any]]:
    """Fill the EMPTY symbol, exchange and currency of one security from its stored, verified Yahoo listing.  Runs inside the caller's transaction;
    never overwrites a value, never takes a symbol another security already uses.  Returns the changes (also logged)."""
    current = _row(conn, security_id)
    if current is None:
        return []
    hints = listing_hints(current, _providers(conn, int(security_id)))
    wanted = {k: hints[k]["value"] for k in ("symbol", "exchange", "currency") if k in hints and not current.get(k)}
    if "symbol" in wanted and _conflicts(conn, int(security_id), {"symbol": wanted["symbol"]}, {}):
        del wanted["symbol"]
    changes = []
    for field, value in wanted.items():
        cursor = conn.execute(f"UPDATE security SET {field} = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND ({field} IS NULL OR {field} = '')", (value, int(security_id)))
        if cursor.rowcount == 1:
            changes.append({"field": field, "from": None, "to": value, "source": hints[field]["source"]})
    _audit(int(security_id), changes, origin, audit_file)
    return changes


# --------------------------------------------------------------------------- online suggestions (read-only)
YAHOO_SEARCH = "https://query1.finance.yahoo.com/v1/finance/search"
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/"
SEC_TICKERS = "https://www.sec.gov/files/company_tickers.json"
TIMEOUT = 10
_BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36"  # the header of the market-data run


def _get_json(url: str, headers: Mapping[str, str]) -> Any:
    request = urllib.request.Request(url, headers={"Accept": "application/json", **headers})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 - fixed https hosts
        return json.loads(response.read().decode("utf-8", errors="replace"))


def _sec_agent() -> str:
    return os.environ.get("SEC_USER_AGENT") or "Trading-Agent contact@example.com"


def _yahoo_quote(security: Mapping[str, Any], stored: Optional[str], fetch) -> Optional[dict[str, Any]]:
    """The Yahoo search hit of the stored Yahoo symbol, else the only equity hit of the ISIN."""
    query = stored or security.get("isin")
    if not query:
        return None
    data = fetch(f"{YAHOO_SEARCH}?{urllib.parse.urlencode({'q': query, 'quotesCount': 10, 'newsCount': 0, 'enableFuzzyQuery': 'false'})}", {"User-Agent": _BROWSER})
    quotes = [q for q in (data or {}).get("quotes") or [] if isinstance(q, dict) and q.get("symbol")]
    if stored:
        return next((q for q in quotes if str(q["symbol"]).upper() == stored.upper()), None)
    kind = "ETF" if str(security.get("asset_type") or "").lower() == "etf" else "EQUITY"
    hits = [q for q in quotes if q.get("quoteType") == kind]
    return hits[0] if hits else None


def _name_words(name: Any) -> set[str]:
    return set(sa.name_tokens(name))


def lookup(conn: sqlite3.Connection, security_id: Any, *, fetch=None) -> dict[str, Any]:
    """Suggestions for one security from Yahoo Finance and the SEC ticker index.  Writes nothing; each value names its source."""
    fetch = fetch or _get_json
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
        quote = _yahoo_quote(security, stored, fetch)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        notes.append(f"Yahoo Finance nicht erreichbar: {exc}")
    if quote:
        symbol = str(quote["symbol"]).upper()
        source = f"Yahoo Finance ({quote.get('longname') or quote.get('shortname') or symbol})"
        if not stored:
            suggestions["providers.yahoo"] = {"value": symbol, "source": source}
        stem = sa.split_symbol(symbol)[0]
        if not security.get("symbol") and so._SYMBOL.match(stem):
            suggestions.setdefault("symbol", {"value": stem, "source": source})
        name = exchange_name(quote.get("exchange"))
        if name and name != security.get("exchange"):
            suggestions["exchange"] = {"value": name, "source": f"{source}, Börse {quote.get('exchDisp') or quote.get('exchange')}"}
        industry = quote.get("industryDisp") or quote.get("industry")
        if industry and industry != security.get("industry"):
            suggestions["industry"] = {"value": industry, "source": source}
        if quote.get("sectorDisp") or quote.get("sector"):
            notes.append(f"Yahoo-Sektor: {quote.get('sectorDisp') or quote.get('sector')} (zur Orientierung bei der Sektor-Gruppe)")
        try:
            chart = fetch(f"{YAHOO_CHART}{urllib.parse.quote(symbol)}?range=5d&interval=1d", {"User-Agent": _BROWSER})
            meta = (((chart or {}).get("chart") or {}).get("result") or [{}])[0].get("meta") or {}
            currency = listing_currency(meta.get("currency"))
            stock = str(security.get("asset_type") or "").lower() == "stock"
            if currency and (not security.get("currency") or (stock and currency != str(security["currency"]).upper())):
                suggestions["currency"] = {"value": currency, "source": f"{source}, Kurswährung {meta.get('currency')}"}
        except (urllib.error.URLError, TimeoutError, ValueError, OSError, IndexError, AttributeError) as exc:
            notes.append(f"Yahoo-Kursdaten nicht lesbar: {exc}")
    elif not notes:
        notes.append("Yahoo Finance kennt zu dieser ISIN keinen eindeutigen Treffer.")
    isin = str(security.get("isin") or "").upper()
    if not security.get("country") and re.match(r"^[A-Z]{2}", isin) and isin[:2] not in ("XS", "EU"):
        suggestions["country"] = {"value": isin[:2], "source": f"Länderkennung der ISIN {isin} (Sitz des Emittenten; bei ADRs bitte prüfen)"}
    ticker = (suggestions.get("symbol") or {}).get("value") or security.get("symbol")
    if _sec_relevant({**security, "country": security.get("country") or (suggestions.get("country") or {}).get("value")}) and not (providers.get("sec") or {}).get("symbol") and ticker:
        try:
            index = fetch(SEC_TICKERS, {"User-Agent": _sec_agent()})
            words = _name_words(security.get("name"))
            hits = [e for e in (index or {}).values() if str(e.get("ticker") or "").upper() == str(ticker).upper()]
            hit = next((e for e in hits if words & _name_words(e.get("title"))), None)  # the exact ticker AND a shared name word: a ticker alone is never enough
            if hit:
                suggestions["providers.sec"] = {"value": str(hit["cik_str"]).zfill(10), "source": f"SEC-Tickerliste: {hit['ticker']} = {hit['title']}"}
            elif hits:
                notes.append(f"SEC-Tickerliste: {ticker} gehört zu {hits[0].get('title')}; der Name passt nicht, keine CIK vorgeschlagen.")
            else:
                notes.append(f"SEC-Tickerliste: kein Eintrag für {ticker}.")
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            notes.append(f"SEC nicht erreichbar: {exc}")
    return {"ok": True, "operation": LOOKUP_OPERATION, "result": "SUGGESTIONS", "changed": False, "security_id": sid, "suggestions": suggestions, "notes": notes}
