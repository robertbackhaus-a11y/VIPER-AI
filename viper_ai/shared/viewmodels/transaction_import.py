# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""View model of the "Import" page: form values -> ``check_transaction_import`` / ``import_transactions`` arguments, and the answer -> readable German tables and sentences.

Pure Python (no Qt, no database).  The page never imports anything itself: a check (dry run) shows the difference to the database and the reconciliation of the file against
the simulated end state; "Importieren" is only possible after a check that would change something, and with the token of exactly that check.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from .portfolio import DASH
from .reason_codes import format_reason_code
from ..i18n import T, number, Texts, texts

FORMATS = {"Parqet-Export": "parqet", "Kanonisches CSV": "canonical"}  # shown text -> value of the tool
STRATEGY_CHOICES = {"Offen": None, "Swing": "swing", "Long-Term": "long_term", "Keine": "none"}  # shown text -> value; "none" is a decision (stay without a strategy), not sent to the tool
ALIAS_CHOICES = {"Offen": None, "Alias übernehmen": "accept"}
ALIAS_STATUS = Texts({"NEW": "wird übernommen", "EXISTS": "bereits gespeichert", "REFUSED": "abgelehnt"})
TYPE_TEXT = Texts({"BUY": "Kauf", "SELL": "Verkauf", "DIVIDEND": "Dividende", "COST": "Kosten", "TRANSFERIN": "Einlieferung", "TRANSFEROUT": "Auslieferung"})
KIND_TEXT = Texts({"new": "neu", "changed": "geändert", "closed": "geschlossen"})
FIELD_TEXT = {"isin": "ISIN", "wkn": "WKN"}
CLASS_TEXT = Texts({"CONFLICT": "Konflikt", "UNKNOWN_SECURITY": "Wertpapier unbekannt", "INVALID": "ungültig"})

SECURITY_HEADERS = ["Name", "ISIN", "WKN", "Art", "Hinweis"]
MASTERDATA_HEADERS = ["Wertpapier", "Feld", "Datenbank", "Datei", "Bewertung"]
POSITION_HEADERS = ["Wertpapier", "Änderung", "Stück vorher", "Stück nachher"]
PROBLEM_HEADERS = ["Zeile", "Wertpapier", "Problem", "Grund"]
OPEN_HEADERS = ["Wertpapier", "Offener Punkt", "Detail"]
DIFFERENCE_HEADERS = ["Wertpapier", "Datei (Stück)", "Datenbank (Stück)", "Hinweis"]
DECISION_HEADERS = ["Art", "Wertpapier", "Angaben", "Entscheidung", "Stand"]


@dataclass
class ImportView:
    ok: bool
    level: str  # "info" | "warning" | "blocker"
    headline: str
    can_import: bool = False
    plan_token: Optional[str] = None
    written: bool = False
    lines: list[str] = field(default_factory=list)
    securities: list[list[str]] = field(default_factory=list)
    masterdata: list[list[str]] = field(default_factory=list)
    positions: list[list[str]] = field(default_factory=list)
    problems: list[list[str]] = field(default_factory=list)
    open_items: list[list[str]] = field(default_factory=list)
    differences: list[list[str]] = field(default_factory=list)
    alias_infos: dict[str, dict[str, Any]] = field(default_factory=dict)  # Parqet identifier -> what the user needs to decide on it (this check)
    strategy_infos: dict[str, dict[str, Any]] = field(default_factory=dict)  # strategy key -> the newly held position without a strategy (this check)
    removal_infos: dict[str, dict[str, Any]] = field(default_factory=dict)  # transaction id -> a row the export no longer contains (this check)
    refused: list[str] = field(default_factory=list)  # identifiers whose alias the server refused (the import is then not possible)
    closing: list[str] = field(default_factory=list)
    tooltip: str = ""


def request_arguments(path: str, format_text: str, create_securities: bool, include_historical: bool, strategies: Optional[dict[str, str]] = None,
                      aliases: Optional[dict[str, str]] = None, removals: Optional[list[Any]] = None, portfolio_id: Optional[int] = None) -> dict[str, Any]:
    """Exactly what the user chose; nothing is filled in.  ``strategies`` maps a strategy key to ``swing`` / ``long_term`` / ``none`` (``none`` is not sent: the position simply
    stays without a strategy), ``aliases`` maps a Parqet identifier to the security key, ``removals`` lists the transaction ids the export no longer contains that the user
    chose to remove.  ``portfolio_id`` is the target depot chosen on the page (``None``: the default depot).  No campaign is ever started by the page
    (``start_campaigns`` false)."""
    return {"file_path": path.strip(), "format": FORMATS.get(format_text, "parqet"), "create_securities": bool(create_securities), "include_historical": bool(include_historical),
            "strategies": [f"{key}={value}" for key, value in sorted((strategies or {}).items()) if value in ("swing", "long_term")],
            "accept_aliases": [f"{identifier}={security}" for identifier, security in sorted((aliases or {}).items())], "start_campaigns": False,
            "remove_transactions": sorted({int(item) for item in (removals or [])}), "portfolio_id": None if portfolio_id in (None, "") else int(portfolio_id)}


def _num(value: Any, digits: int = 2) -> str:
    try:
        return number(float(value), digits)
    except (TypeError, ValueError):
        return DASH


def _shares(value: Any) -> str:
    try:
        text = f"{float(value):.6f}".rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return DASH
    return (text or "0").replace(".", ",")


def _date(value: Any) -> str:
    text = str(value or "")[:10]
    return f"{text[8:10]}.{text[5:7]}.{text[:4]}" if len(text) == 10 else DASH


def _types(by_type: dict[str, int]) -> str:
    return ", ".join(f"{count} {TYPE_TEXT.get(kind, kind)}" for kind, count in sorted(by_type.items()))


def failure(message: str) -> ImportView:
    return ImportView(False, "blocker", T("Nicht möglich: {0}", message or T("unbekannter Fehler")))


def build(res_ok: bool, data: Any, message: str = "") -> ImportView:
    """The view of one answer of ``check_transaction_import`` or ``import_transactions``."""
    if not res_ok or not isinstance(data, dict) or data.get("ok") is False or not isinstance(data.get("diff"), dict):
        return failure(message or (data.get("message") if isinstance(data, dict) else "") or T("ungültige Antwort"))
    diff, closing = data["diff"], data.get("closing") or {}
    written, mode = bool(data.get("written")), data.get("mode")
    new_tx = diff["new_transactions"]
    counts = diff.get("classification_counts") or {}
    created, updates, conflicts = diff["new_securities"], diff["masterdata_updates"], diff["masterdata_conflicts"]
    changes = diff["position_changes"]
    would_write = bool(data.get("would_write"))
    results = {a["identifier"]: a for a in diff.get("identifier_aliases", [])}
    refused = sorted(i for i, a in results.items() if a["status"] == "REFUSED")
    view = ImportView(True, "info", "", can_import=(mode == "check" and would_write and bool(data.get("plan_token")) and not refused), plan_token=data.get("plan_token"), written=written)
    view.refused = refused
    for candidate in diff.get("alias_candidates", []):
        view.alias_infos[candidate["identifier"]] = {"security": candidate["security"], "name": candidate.get("name"), "wkn": candidate.get("wkn"),
                                                       "database_isin": candidate.get("database_isin"), "same_wkn": bool(candidate.get("same_wkn")), "status": T("OFFEN"), "reason": ""}
    for identifier, alias in results.items():  # an alias already chosen: the result of the server (accepted, already stored or refused with the reason)
        info = view.alias_infos.setdefault(identifier, {"security": alias["security"], "name": alias.get("symbol"), "wkn": None, "database_isin": None, "same_wkn": None})
        info.update(status=alias["status"], reason=alias.get("reason") or "")
    for item in diff.get("removed_in_source", []):
        view.removal_infos[str(item["transaction_id"])] = {"symbol": item.get("symbol"), "name": item.get("name"), "date": _date(item.get("transaction_date")),
                                                            "text": T("{0} {1} Stück zu {2} {3}", TYPE_TEXT.get(item['transaction_type'], item['transaction_type']), _shares(item.get('shares')), _num(item.get('price')), item.get('currency') or '').rstrip(),
                                                            "remove": bool(item.get("remove")), "linked": bool(item.get("campaign_events"))}
    for needed in diff.get("strategy_needed", []):
        view.strategy_infos[needed["key"]] = {"name": needed.get("name") or needed.get("symbol"), "symbol": needed.get("symbol"), "shares": needed.get("shares")}

    nothing = not (new_tx["count"] or created or updates)
    prefix = T("Import abgeschlossen") if written else T("Prüfung")
    gone = diff.get("removed_in_source", [])
    if written:
        view.headline = T("Import abgeschlossen: {0} neue Transaktionen, {1} neue Wertpapiere, {2} geänderte Positionen.", new_tx['count'], len(created), len(changes))
    elif nothing and not would_write and gone:
        view.headline = T("Nichts Neues in der Datei, aber {0} früher importierte Buchung(en) fehlen im Export. Bitte unten entscheiden.", len(gone))
    elif nothing and not would_write and diff.get("historical_skipped"):
        view.headline = (T("Keine Änderungen: {0} Zeile(n) liegen vor der letzten Buchung des Depots und wurden übersprungen. Zum Übernehmen „historische Zeilen einbeziehen“ wählen und erneut prüfen.", diff['historical_skipped']))
    elif nothing and not would_write:
        view.headline = T("Keine Änderungen: Alles aus der Datei ist bereits in der Datenbank.")
    else:
        view.headline = T("{0}: {1} neue Transaktionen, {2} neue Wertpapiere, {3} ergänzte Stammdaten, {4} geänderte Positionen. Es wurde nichts geschrieben.", prefix, new_tx['count'], len(created), len(updates), len(changes))
    problems = diff["problem_row_count"]
    summary = data.get("summary") if isinstance(data.get("summary"), dict) else {}
    rows = next((v for v in (data.get("source_row_count"), data.get("records_total"), summary.get("records_total")) if v is not None), DASH)  # a run reports records_total
    view.lines = [
        T("Datei: {0} Zeilen, {1} davon bereits in der Datenbank", rows, counts.get('duplicate', diff['existing_transactions'])),
        T("Neue Transaktionen: {0}", new_tx['count']) + (f" ({_types(new_tx['by_type'])})" if new_tx["by_type"] else ""),
        T("Neue Wertpapiere: {0}; ergänzte Stammdaten: {1}; Stammdaten-Konflikte: {2}", len(created), len(updates), len(conflicts)),
        T("Historische Zeilen übersprungen: {0}; Zeilen mit Problem: {1}", diff['historical_skipped'], problems),
    ]
    removed = diff.get("removed_in_source", [])
    if removed:
        chosen = sum(bool(item.get("remove")) for item in removed)
        view.lines.append(T("Nicht mehr im Export: {0} früher importierte Buchung(en)", len(removed)) + (T(", davon {0} ", chosen) + (T("entfernt") if written else T("zum Entfernen gewählt")) if chosen else ""))
    if data.get("backup_path"):
        view.lines.append(T("Sicherung der Datenbank: ") + str(data["backup_path"]))

    view.securities = [[c.get("name") or DASH, c.get("isin") or DASH, c.get("wkn") or DASH, T("Aktie (Standard)") if c.get("asset_type_defaulted") else str(c.get("asset_type") or DASH),
                        T("Parqet nennt keine Art; angelegt als Aktie") if c.get("asset_type_defaulted") else ""] for c in created]
    view.masterdata = [[u.get("symbol") or DASH, FIELD_TEXT.get(u["field"], u["field"]), DASH, str(u["to"]), T("wird ergänzt")] for u in updates]
    view.masterdata += [[c.get("symbol") or DASH, FIELD_TEXT.get(c["field"], c["field"]), str(c.get("database") or DASH), str(c.get("file") or DASH), T("Konflikt – nicht überschrieben")]
                        for c in conflicts]
    view.positions = [[c["symbol"], KIND_TEXT.get(c["kind"], c["kind"]), _shares(c["shares_before"]), _shares(c["shares_after"])] for c in changes]
    view.problems = [[str(p["row"]), str(p.get("holding") or p.get("identifier") or DASH), CLASS_TEXT.get(p["classification"], p["classification"]), str(p["reason"])] for p in diff["problem_rows"]]
    view.open_items = [[str(i.get("symbol") or DASH), str(format_reason_code(i["code"])), str(i.get("detail") or "")] for i in diff.get("open_items", [])]

    if closing:
        counts_c, value, fvd = closing["counts"], closing.get("portfolio_value") or {}, closing["file_vs_database"]
        where = T("nach dem Import") if written else T("für den simulierten Stand nach dem Import")
        view.closing = [
            T("Abgleich Datei ↔ Datenbank ({0}): ", where) + (T("Übereinstimmung") if closing["status"] == "MATCH" else T("Abweichungen")),
            T("Wertpapiere {0}, Transaktionen {1}, gehaltene Positionen {2}, Zeilen der Datei {3}", counts_c['securities'], counts_c['transactions'], counts_c['positions_held'], counts_c['file_rows']),
            T("Depotwert: ") + (f"{_num(value['total_market_value_eur'])} EUR ({value.get('as_of') or DASH})" if value.get("total_market_value_eur") is not None else T("nicht verfügbar")),
            T("Stückzahl-Unterschiede {0}, Dateizeilen nicht in der Datenbank {1}, Datenbankzeilen nicht in der Datei {2}, nicht zugeordnet {3}, Positionen ungleich ihren Transaktionen {4}", fvd['share_difference_count'], fvd['file_rows_not_in_database_count'], fvd['database_rows_not_in_file'], closing['unresolved_count'], closing['positions_vs_transactions']['drift_count']),
            T("Datenbankprüfung: integrity_check ") + ("ok" if closing["integrity_check"] == ["ok"] else T("FEHLER")) + ", foreign_key_check " + ("ok" if not closing["foreign_key_check"] else T("FEHLER")),
        ]
        view.differences = [[d["security"], _shares(d["file_net_shares"]), _shares(d["database_shares"]),
                             T("Die Datei verkauft mehr Stücke, als sie kauft; die Position wird nie negativ.") if d.get("note") else ""] for d in fvd["share_differences"]]
        if closing["integrity_check"] != ["ok"] or closing["foreign_key_check"]:
            view.level = "blocker"
        elif closing["status"] != "MATCH" or conflicts or problems:
            view.level = "warning"
    elif conflicts or problems:
        view.level = "warning"
    if refused:
        view.level = "blocker" if view.level != "blocker" else view.level
        view.headline = T("Zuordnung abgelehnt – bitte die Auswahl ändern. ") + view.headline
    if view.open_items and view.level == "info":
        view.level = "warning"
    if isinstance(data.get("portfolio"), dict):  # the target depot: duplicates and positions are judged within it
        view.headline = T("Depot {0}: ", data['portfolio'].get('name')) + view.headline
    view.tooltip = T("Prüfen schreibt nichts: Der Import wird auf einer Kopie im Speicher simuliert.")
    return view
