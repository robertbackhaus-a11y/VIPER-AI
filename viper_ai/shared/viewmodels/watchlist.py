# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""View model of the Watchlist page: ``get_watchlist`` payload -> table rows, filters, sort keys and the messages of the three watchlist actions.

Pure Python (no Qt, no database).  Nothing is computed here beyond formatting, filtering and the sort keys of the table; every figure comes from the
``get_watchlist`` result (``watchlist_metrics`` computes price, distance to the high, risk, P/E, FCF yield and debt).  A missing or malformed value shows as "—".  Statuses and codes go through ``reason_codes`` (short text, tooltip with the
original code).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from .portfolio import DASH, _de, fmt_pct, fmt_time
from .reason_codes import Presented, format_reason_code, get_reason_presentation
from ..i18n import T, Texts, parse_number, texts

# the columns of the table, in order: (key, header).  The page addresses a column by its key, never by its position.
COLUMNS = [("name", "Name"), ("price", "Kurs"), ("to_high", "Zum Hoch"), ("target", "Wunschkurs"), ("risk", "Risiko"), ("pe", "KGV"), ("fcf_yield", "FCF-Rendite"),
           ("debt", "Verschuldung"), ("strategy", "Strategie"), ("sector", "Sektor"), ("priority", "Priorität"), ("assessment", "Einstufung"), ("entry", "Einstieg"),
           ("news", "News")]
KEYS = [k for k, _ in COLUMNS]
HEADERS = [h for _, h in COLUMNS]
NUMERIC_COLUMNS = ("price", "to_high", "target", "risk", "pe", "fcf_yield", "debt", "priority")  # sort by value, right-aligned
DEFAULT_SORT = "risk"  # ascending; empty values always last
NEWS_SYMBOL = {"NEWS_CLEAR": "✓", "NEWS_ATTENTION": "!", "NEWS_HIGH_ATTENTION": "‼", "NEWS_UNAVAILABLE": "?"}
# why a figure is missing (the reason codes of watchlist_metrics.REASONS)
NA_TEXT = Texts({
    "NO_PRICE": "Kein Schlusskurs vorhanden.",
    "SHORT_HISTORY": "Zu wenige Kurse (mindestens 30).",
    "VOL_HISTORY": "Zu wenige Kurse für die Jahresschwankung (mindestens 253).",
    "ETF": "ETF oder Fonds: nicht im Risikovergleich der Aktien.",
    "FEW_STOCKS": "Weniger als 20 Aktien der Watchlist mit Jahresschwankung: kein Vergleich möglich.",
    "NO_VALUATION": "Keine berechnete Bewertung vorhanden.",
    "LOSS": "Verlust: Jahresüberschuss (TTM) nicht positiv.",
    "NO_PE": "KGV nicht berechenbar (Kurs, Aktienzahl oder Jahresüberschuss fehlt).",
    "NO_FCF_YIELD": "FCF-Rendite nicht berechenbar (Free Cashflow oder Börsenwert fehlt).",
    "NO_DEBT_DATA": "Schulden, Cash oder Free Cashflow fehlen in der Bewertung.",
    "NET_CASH": "Netto keine Schulden: Cash mindestens so hoch wie die Finanzschulden.",
    "NO_FCF": "Kein Überschuss: Free Cashflow (TTM) nicht positiv.",
    "FINANCIAL": "Bank oder Versicherer: Verschuldung in Jahren ist nicht aussagekräftig.",
})
NO_FIGURES = "Kennzahlen nicht verfügbar."
SPIN_MIN, SPIN_MAX = -(2**31), 2**31 - 1  # the range of a Qt number field (32-bit); not a business range: the schema has none
ALL = "Alle"
STRATEGY_TEXT = Texts({"swing": "Swing", "long_term": "Long-Term", "tactical": "Taktisch", "mixed": "Mixed (je Depot verschieden)"})
NO_STRATEGY = "Ohne Strategie"
MAX_NOTE_LINES = 6


@dataclass
class WatchRow:
    security_id: int
    symbol: str
    name: str
    held: bool
    annotated: bool
    priority: Optional[int]
    status: str  # filter keys: the presented texts
    strategy: str
    quality: str
    cells: dict[str, Any] = field(default_factory=dict)  # column key -> text (a Presented text carries its tooltip)
    sort_keys: dict[str, Any] = field(default_factory=dict)  # column key -> sort value; None = empty (always last)
    search: str = ""
    level: str = ""  # "", "warning" (needs a look) -- only a colour, never a decision
    strategy_value: Optional[str] = None  # the backend value (swing / long_term / ...), None = no active strategy; the table shows strategy_text of it
    sector_value: Optional[str] = None  # the effective sector group (sector map: the local entry overrides the public one), None = not assigned
    sector_source: str = "none"  # "public" (sector_map_v1.json), "local" (sector_map_local.json) or "none"
    sector_public: Optional[str] = None  # the public value, also when a local entry replaces it
    target_entry: Optional[float] = None  # the target entry price (trading currency), None = not set
    target_gap: Any = DASH  # (price / target - 1) x 100 as text, "erreicht" at or below the target
    target_reached: bool = False
    quality_warning: str = ""  # the data quality is not OK: the reason (tooltip of the warning sign)
    news_label: str = ""  # the news status as text (accessible label of the news symbol)


@dataclass
class WatchlistVM:
    available: bool = False
    error: str = ""
    refreshed: str = DASH
    rows: list[WatchRow] = field(default_factory=list)
    summary: str = DASH
    notes: list[str] = field(default_factory=list)
    sector_groups: list[str] = field(default_factory=list)  # the existing sector groups a sector may be chosen from
    truncated: bool = False


@dataclass
class ActionMessage:
    level: str  # "info" | "warning" | "blocker"
    text: str
    done: bool  # the operation did what was asked (the list is refreshed)
    result: str = ""  # set where the dialog offers a follow-up: "SECURITY_NOT_FOUND" shows the button "Neues Wertpapier aufnehmen"
    tip: str = ""  # the original code and its explanation (tooltip only)


def _d(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _l(value: Any) -> list:
    return value if isinstance(value, list) else []


def _text(value: Any) -> str:
    return DASH if value in (None, "") else str(value)


def _int(value: Any) -> Optional[int]:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _num(value: Any) -> Optional[float]:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _day(value: Any) -> str:
    """An ISO date as 28.12.2026."""
    text = str(value or "")[:10]
    parts = text.split("-")
    return DASH if not text else (f"{parts[2]}.{parts[1]}.{parts[0]}" if len(parts) == 3 else text)


def sector_text(value: Optional[str], source: str) -> str:
    """The sector cell: the group, marked "(lokal)" when it comes from the local map; "—" when not assigned."""
    if not value:
        return DASH
    return T("{0} (lokal)", value) if source == "local" else value


def strategy_text(value: Any) -> str:
    return T(NO_STRATEGY) if not value else STRATEGY_TEXT.get(str(value), str(value).replace("_", " ").capitalize())


def _entry(row: dict) -> Presented:
    """The planner's entry status; for an entry without one the promotion verdict (both come from the engines, nothing is derived)."""
    status = row.get("entry_status") or row.get("promotion")
    return format_reason_code(status) if status else Presented(DASH)


def _na(item: dict, key: str, prefix: str = "") -> Presented:
    """"—" with the reason of the missing figure as its tooltip."""
    code = _d(item.get("na")).get(key)
    reason = NA_TEXT.get(code, T("Kein Wert ({0}).", code) if code else T(NO_FIGURES))
    return Presented(DASH, (prefix + " " if prefix else "") + reason)


def _figure(item: dict, key: str, text: Any, tip: str = "", prefix: str = "") -> Presented:
    value = _num(item.get(key))
    return _na(item, key, prefix) if value is None else Presented(text(value), tip)


def _valued(item: dict) -> str:
    return T("Bewertung vom {0}.", _day(item.get('valuation_date'))) if item.get("valuation_date") else ""


def _risk(item: dict) -> Presented:
    risk, volatility = _int(item.get("risk")), _num(item.get("volatility_pct"))
    swing = T("Jahresschwankung {0}.", fmt_pct(volatility)) if volatility is not None else ""
    if risk is not None:
        return Presented(str(risk), swing + T(" Rang unter den Aktien der Watchlist, 1 = ruhigste."))
    shown = _na(item, "risk")
    return Presented(DASH, " ".join(x for x in (swing, shown.tip) if x))


def _pe(item: dict) -> tuple[Presented, Optional[float]]:
    value = _num(item.get("pe"))
    if value is not None:
        return Presented(_de(value, 1), _valued(item)), value
    if _d(item.get("na")).get("pe") == "LOSS":
        return Presented(T("Verlust"), " ".join(x for x in (NA_TEXT["LOSS"], _valued(item)) if x)), None
    return _na(item, "pe"), None


def _debt(item: dict) -> tuple[Presented, Optional[float]]:
    value = _num(item.get("debt_years"))
    if value is not None:
        return Presented(f"{_de(value, 1)} J.", T("(Finanzschulden - Cash) / Free Cashflow (TTM). ") + _valued(item)), value
    code = _d(item.get("na")).get("debt_years")
    if code == "NET_CASH":
        return Presented(T("netto keine"), " ".join(x for x in (NA_TEXT[code], _valued(item)) if x)), 0.0  # no net debt sorts first
    if code == "NO_FCF":
        return Presented(T("kein Überschuss"), " ".join(x for x in (NA_TEXT[code], _valued(item)) if x)), None
    return _na(item, "debt_years"), None


def _price(item: dict) -> Presented:
    value, currency = _num(item.get("price")), item.get("price_currency")
    if value is None:
        return _na(item, "price")
    return Presented(f"{_de(value, 2)} {currency or ''}".strip(), T("Schlusskurs vom {0}", _day(item.get('price_date'))) + ("" if currency else T("; Währung unbekannt")) + ".")


def _target(item: dict) -> tuple[Optional[float], Any, bool]:
    """The target entry price, the distance text and whether it is reached (price <= target)."""
    target, gap = _num(item.get("target_entry")), _num(item.get("target_gap_pct"))
    if target is None or target <= 0:
        return None, DASH, False
    if gap is None:
        return target, Presented(DASH, T("Kein Kurs: Abstand nicht berechenbar.")), False
    if gap <= 0:
        return target, Presented(T("erreicht"), T("Kurs liegt {0} unter dem Wunschkurs.", fmt_pct(-gap))), True
    return target, Presented(f"+{fmt_pct(gap)}", T("Abstand = (Kurs / Wunschkurs - 1) x 100.")), False


def build_row(item: dict) -> WatchRow:
    sid = _int(item.get("security_id")) or 0
    symbol, name = _text(item.get("symbol")), _text(item.get("name"))
    priority = _int(item.get("priority"))
    status = format_reason_code(item.get("status"))
    quality = format_reason_code(item.get("quality")) if item.get("quality") else Presented(DASH)
    news = format_reason_code(item.get("news_status")) if item.get("news_status") else Presented(DASH)
    assessment = format_reason_code(item.get("assessment")) if item.get("assessment") else Presented(DASH)
    entry = _entry(item)
    strategy = strategy_text(item.get("strategy"))
    held = bool(item.get("held"))
    sector = item.get("sector") if isinstance(item.get("sector"), str) else None
    source = item.get("sector_source") if item.get("sector_source") in ("public", "local") and sector else "none"
    public = item.get("sector_public") if isinstance(item.get("sector_public"), str) else None
    target, gap, reached = _target(item)
    pe, pe_key = _pe(item)
    debt, debt_key = _debt(item)
    news_cell = Presented(NEWS_SYMBOL.get(str(item.get("news_status")), DASH), news.tip or str(news)) if item.get("news_status") else Presented(DASH, T("Kein News-Status."))
    cells: dict[str, Any] = {
        "name": Presented(name, f"ISIN {item['isin']}" if item.get("isin") else T("Keine ISIN hinterlegt.")),
        "price": _price(item),
        "to_high": _figure(item, "to_high_pct", fmt_pct, T("Abstand zum höchsten Schlusskurs der letzten 52 Wochen (bereinigte Kurse).")),
        "target": DASH if target is None else _de(target, 2),
        "risk": _risk(item),
        "pe": pe,
        "fcf_yield": _figure(item, "fcf_yield_pct", fmt_pct, _valued(item)),
        "debt": debt,
        "strategy": strategy,
        "sector": sector_text(sector, source),
        "priority": DASH if priority is None else str(priority),
        "assessment": assessment,
        "entry": entry,
        "news": news_cell,
    }
    sort_keys: dict[str, Any] = {
        "name": name.lower(), "price": _num(item.get("price")), "to_high": _num(item.get("to_high_pct")), "target": _num(item.get("target_gap_pct")) if target is not None else None,
        "risk": _int(item.get("risk")), "pe": pe_key, "fcf_yield": _num(item.get("fcf_yield_pct")), "debt": debt_key, "strategy": strategy.lower(),
        "sector": None if sector is None else sector.lower(), "priority": priority, "assessment": None if assessment == DASH else str(assessment).lower(),
        "entry": None if entry == DASH else str(entry).lower(), "news": None if not item.get("news_status") else str(news).lower(),
    }
    needs_a_look = item.get("news_status") in ("NEWS_ATTENTION", "NEWS_HIGH_ATTENTION")
    warning = T("Datenqualität: {0}. {1}", quality, get_reason_presentation(item['quality']).description).strip() if item.get("quality") and item.get("quality") != "OK" else ""
    return WatchRow(sid, symbol, name, held, bool(item.get("annotated")), priority, str(status), strategy, str(quality), cells, sort_keys,
                    " ".join(str(x) for x in (item.get("symbol"), item.get("name"), item.get("isin")) if x).lower(), "warning" if needs_a_look else "",
                    item.get("strategy") if isinstance(item.get("strategy"), str) else None, sector, source, public,
                    target, gap, reached, warning, str(news) if item.get("news_status") else T("Kein News-Status"))


def _notes(payload: dict) -> list[str]:
    out = []
    for warning in _l(payload.get("warnings")):
        if isinstance(warning, dict) and warning.get("code"):
            shown = format_reason_code(warning["code"])
            out.append(f"{shown}")
    if payload.get("truncated"):
        out.append(T("Gekürzt: {0} von {1} Einträgen", _int(payload.get('returned')) or 0, _int(payload.get('matching')) or 0))
    return out[:MAX_NOTE_LINES]


def build_watchlist(envelope: Any, refreshed: Optional[datetime] = None) -> WatchlistVM:
    vm = WatchlistVM(refreshed=fmt_time(refreshed))
    env = _d(envelope)
    if not env:
        vm.error = T("Keine Daten")
        return vm
    if env.get("ok") is False:
        vm.error = str(env.get("message") or env.get("error") or T("get_watchlist meldet einen Fehler"))
        return vm
    if not isinstance(env.get("rows"), list):
        vm.error = T("Antwort ohne Watchlist-Zeilen")
        return vm
    vm.available = True
    vm.rows = [build_row(item) for item in env["rows"] if isinstance(item, dict)]
    vm.truncated = bool(env.get("truncated"))
    vm.sector_groups = [g for g in _l(env.get("sector_groups")) if isinstance(g, str)]
    counts = _d(env.get("counts"))
    held = _int(counts.get("held"))
    vm.summary = T("{0} Einträge", len(vm.rows)) + (T(" · davon {0} im Bestand", held) if held else "")
    vm.notes = _notes(env)
    return vm


def filter_options(rows: list[WatchRow]) -> dict[str, list[str]]:
    """Distinct values of the filter combos (sorted, with 'Alle' first)."""
    return {
        "status": [ALL, *sorted({r.status for r in rows})],
        "strategy": [ALL, *sorted({r.strategy for r in rows})],
        "quality": [ALL, *sorted({r.quality for r in rows})],
    }


def apply_filter(rows: list[WatchRow], text: str = "", status: str = ALL, strategy: str = ALL, quality: str = ALL) -> list[WatchRow]:
    needle = (text or "").strip().lower()
    return [r for r in rows if (not needle or needle in r.search) and status in (ALL, r.status, "") and strategy in (ALL, r.strategy, "") and quality in (ALL, r.quality, "")]


def check_priority(value: Any) -> Optional[str]:
    """``None`` when ``value`` is a usable priority (a whole number in range, or empty for 'no priority'), else a short reason."""
    if value in (None, ""):
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        return T("Die Priorität muss eine ganze Zahl sein.")
    if not SPIN_MIN <= value <= SPIN_MAX:
        return T("Die Zahl ist für die Eingabe zu groß.")
    return None


def parse_target_entry(value: Any) -> tuple[Optional[float], Optional[str]]:
    """``(price, None)`` for a usable target entry price (a finite number > 0, text with a decimal comma or point; empty = ``None``, i.e. clear it),
    else ``(None, reason)``."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, None
    reason = T("Der Wunschkurs muss eine Zahl größer als 0 sein (Komma oder Punkt als Dezimaltrennzeichen).")
    if isinstance(value, bool):
        return None, reason
    try:
        number = parse_number(value) if isinstance(value, str) else float(value)
    except (TypeError, ValueError):
        return None, reason
    return (number, None) if math.isfinite(number) and number > 0 else (None, reason)


def _who(data: dict) -> str:
    symbol, name = data.get("symbol"), data.get("name")
    return " – ".join(str(x) for x in (symbol, name) if x) or T("Wertpapier")


def describe_action(res_ok: bool, data: Any, fallback_error: str = "") -> ActionMessage:
    """The German message of one action result.  ``res_ok`` is the technical outcome of the call (``McpResult.tool_ok``)."""
    d = _d(data)
    result = d.get("result")
    if not res_ok or not result:
        return ActionMessage("blocker", T("Aktion fehlgeschlagen: {0}", d.get('message') or fallback_error or T("unbekannter Fehler")), False)
    who = _who(d)
    if result == "ADDED":
        return ActionMessage("info", T("{0} wurde zur Watchlist hinzugefügt.", who), True)
    if result == "WOULD_ADD":
        isin = f" · ISIN {d['isin']}" if d.get("isin") else ""
        return ActionMessage("info", T("Gefunden: {0}{1}", who, isin), False)
    if result == "ALREADY_EXISTS":
        return ActionMessage("warning", T("{0} steht bereits auf der Watchlist – nichts geändert.", who), False)
    if result == "SECURITY_NOT_FOUND":
        if d.get("reason") == "SECURITY_INACTIVE":  # it exists: a second one must not be created
            return ActionMessage("blocker", T("Das Wertpapier ist im Security Master deaktiviert.\nDie Aufnahme eines vollständig neuen Wertpapiers ist ein separater Workflow."), False)
        return ActionMessage("blocker", T("Wertpapier ist noch nicht im Security Master.\nÜber „Neues Wertpapier aufnehmen“ kann es mit eigenen Angaben angelegt werden."), False, result)
    if result == "AMBIGUOUS_IDENTIFIER":
        names = "; ".join(_who(c) + (f" (ID {c['security_id']})" if isinstance(c, dict) and c.get("security_id") else "") for c in _l(d.get("candidates")) if isinstance(c, dict))
        return ActionMessage("warning", T("Der Identifier ist mehrdeutig – bitte security_id oder ISIN verwenden.") + (T("\nTreffer: {0}", names) if names else ""), False)
    if result == "INVALID_IDENTIFIER":
        return ActionMessage("warning", T("Bitte einen gültigen Identifier angeben (Symbol, ISIN, WKN, security_id oder vollständiger Firmenname)."), False)
    if result == "INVALID_PRIORITY":
        return ActionMessage("warning", str(d.get("message") or T("Ungültige Priorität.")), False)
    if result == "REMOVED":
        held = T(" Die Position bleibt unverändert.") if d.get("still_held") else ""
        notes = T(" Einstiegsgrund, These oder Notizen des Eintrags wurden mit entfernt.") if d.get("had_notes") else ""
        return ActionMessage("info", T("{0} wurde von der Watchlist entfernt.{1}{2}", who, held, notes), True)
    if result == "NOT_FOUND":
        return ActionMessage("warning", T("Das Wertpapier steht nicht (mehr) auf der Watchlist."), True)
    if result == "TARGET_ENTRY_SET":
        value = _num(d.get("target_entry"))
        text = T("Wunschkurs gelöscht.") if value is None else T("Wunschkurs gesetzt: {0}.", _de(value, 2))
        return ActionMessage("info", text if d.get("changed") else T("Der Wunschkurs war bereits so gesetzt."), bool(d.get("changed")))
    if result == "INVALID_TARGET_ENTRY":
        return ActionMessage("warning", T("Ungültiger Wunschkurs: eine Zahl größer als 0 oder leer zum Löschen."), False)
    if result == "PRIORITY_SET":
        changed = bool(d.get("changed"))
        value = d.get("priority")
        return ActionMessage("info", (T("Priorität gesetzt: {0}.", DASH if value is None else value) if changed else T("Die Priorität war bereits so gesetzt.")), changed)
    return ActionMessage("blocker", T("Unerwartetes Ergebnis: {0}", result), False)
