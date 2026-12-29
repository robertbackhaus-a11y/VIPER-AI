# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""View model of the inline editing on the Watchlist page: the strategy options, which rows may be edited, the pending (unsaved) changes and the messages.

Pure Python (no Qt, no database).  Three fields are editable: the strategy, the priority and the sector (each is written by its own narrow MCP action,
called by the app).  A change stays local ("pending") until the user presses "Änderung übernehmen"; nothing is written by selecting a value.
The backend decides: the GUI only hides the strategy editor for rows it already knows are blocked (held, or a value it does not offer) and shows the
backend's answer for the rest.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional

from .reason_codes import format_reason_code
from .watchlist import ActionMessage, WatchRow, sector_text, strategy_text
from ..i18n import T, Texts, texts

# the strategies that exist and may be chosen: (shown text, backend value); None = no strategy
STRATEGY_OPTIONS: list[tuple[str, Optional[str]]] = [("Keine", None), ("Swing", "swing"), ("Long-Term", "long_term")]
EDITABLE_VALUES = {None, "swing", "long_term"}
STRATEGY_SUCCESS = {"STRATEGY_SET", "STRATEGY_REMOVED", "UNCHANGED"}
HELD_HINT = "Bei einer gehaltenen Position wird die Strategie auf der Seite Portfolio im jeweiligen Depot geändert."
TOTAL_HINT = "In der Gesamtansicht ist die Strategie nicht änderbar (sie kann je Depot verschieden sein); bitte oben ein Depot wählen."
OTHER_HINT = "Dieser Strategiewert wird hier nicht bearbeitet."
PENDING_TEXT = "Geändert"
PENDING_TIP = "Noch nicht gespeichert: „Änderung übernehmen“ speichert, „Änderung verwerfen“ macht die Änderung rückgängig."

MESSAGE_TEXT = Texts({
    "STRATEGY_SET": "Strategie gespeichert.",
    "STRATEGY_REMOVED": "Strategie entfernt.",
    "UNCHANGED": "Die Strategie war bereits so gesetzt.",
    "BLOCKED_HELD_POSITION": "Strategie kann bei einer gehaltenen Position nicht geändert werden.",
    "BLOCKED_ACTIVE_CAMPAIGN": "Für das Wertpapier läuft eine offene Swing-Kampagne; die Strategie wird nur zusammen mit dem Abschluss der Kampagne geändert. Es wurde nichts geändert.",
    "BLOCKED_HELD_REQUIRES_STRATEGY": "Eine gehaltene Position braucht eine Strategie (Swing oder Long-Term); es wurde nichts geändert.",
    "SWING_CAMPAIGN_REQUIRED": "Eine gehaltene Swing-Position braucht eine offene Swing-Kampagne; der Wechsel ist nur zusammen mit dem Start der Kampagne möglich. Es wurde nichts geändert.",
    "CAMPAIGN_INITIALIZATION_REQUIRED": "Die Swing-Kampagne lässt sich nicht eindeutig starten; es wurde nichts geändert.",
    "NOT_FOUND": "Das Wertpapier wurde nicht gefunden.",
    "INVALID_IDENTIFIER": "Das Wertpapier konnte nicht eindeutig bestimmt werden.",
    "INVALID_STRATEGY": "Ungültige Strategie.",
    "ASSIGNMENT_HISTORY_UNCLEAR": "Die Strategie-Historie dieses Wertpapiers ist nicht eindeutig; es wurde nichts geändert.",
})


def strategy_editable(row: WatchRow) -> tuple[bool, str]:
    """``(editable, hint)``: the strategy cell of a held row, or one holding a value that is not offered, has no editor."""
    if row.held:
        return False, T(HELD_HINT)
    if row.strategy_value not in EDITABLE_VALUES:
        return False, T(OTHER_HINT)
    return True, ""


def option_index(value: Optional[str]) -> int:
    return next((i for i, (_, v) in enumerate(STRATEGY_OPTIONS) if v == value), 0)


def prune(pending: Mapping[int, Mapping[str, Any]], rows: Mapping[int, WatchRow]) -> dict[int, dict[str, Any]]:
    """The pending changes that still differ from the backend (a row that vanished, or a value that now equals the pending one, drops out)."""
    out: dict[int, dict[str, Any]] = {}
    for sid, edits in pending.items():
        row = rows.get(sid)
        if row is None:
            continue
        kept = {}
        if "strategy" in edits and edits["strategy"] != row.strategy_value and strategy_editable(row)[0]:
            kept["strategy"] = edits["strategy"]
        if "priority" in edits and edits["priority"] != row.priority:
            kept["priority"] = edits["priority"]
        if "sector" in edits and edits["sector"] != row.sector_value:
            kept["sector"] = edits["sector"]
        if kept:
            out[sid] = kept
    return out


def display(row: WatchRow, edits: Optional[Mapping[str, Any]]) -> tuple[str, str]:
    """The strategy and the priority text of a row including its pending change."""
    edits = edits or {}
    strategy = strategy_text(edits["strategy"]) if "strategy" in edits else row.cells["strategy"]
    priority = ("—" if edits["priority"] is None else str(edits["priority"])) if "priority" in edits else row.cells["priority"]
    return strategy, priority


def describe_strategy(res_ok: bool, data: Any, fallback_error: str = "") -> ActionMessage:
    """The German message of one ``set_security_strategy`` answer.  ``res_ok`` is the technical outcome of the call (``McpResult.tool_ok``)."""
    d = data if isinstance(data, dict) else {}
    result = str(d.get("result") or "")
    if not res_ok or not result:
        return ActionMessage("blocker", T("Die Strategie wurde nicht gespeichert: {0}", d.get('message') or fallback_error or T("unbekannter Fehler")), False, result, format_reason_code(d.get("error")).tip if d.get("error") else "")
    tip = format_reason_code(result).tip
    text = MESSAGE_TEXT.get(result)
    if result in STRATEGY_SUCCESS:
        lines = [text or ""]
        started, closed = d.get("campaign_started"), d.get("campaign_closed")
        if isinstance(started, dict):
            lines.append(T("Swing-Kampagne gestartet am {0} (Basis {1} Stück).", started.get('opened_at'), started.get('original_quantity')))
        if isinstance(closed, dict):
            lines.append(T("Swing-Kampagne (seit {0}) zum {1} abgeschlossen.", str(closed.get('opened_at'))[:10], closed.get('closed_at')))
        return ActionMessage("info", "\n".join(lines), result != "UNCHANGED", result, tip)
    if result == "ERROR":
        return ActionMessage("blocker", T("Die Strategie wurde nicht gespeichert: {0}", d.get('message') or T("unbekannter Fehler")), False, result, tip)
    level = "warning" if result in ("BLOCKED_HELD_POSITION", "BLOCKED_HELD_REQUIRES_STRATEGY", "BLOCKED_ACTIVE_CAMPAIGN", "SWING_CAMPAIGN_REQUIRED",
                                    "CAMPAIGN_INITIALIZATION_REQUIRED", "ASSIGNMENT_HISTORY_UNCLEAR", "INVALID_STRATEGY", "NOT_FOUND", "INVALID_IDENTIFIER") else "blocker"
    text = text or T("Die Strategie wurde nicht gespeichert ({0}).", format_reason_code(result))
    if d.get("reason"):
        text += T(" Grund: {0}", d.get('reason'))
    return ActionMessage(level, text, False, result, tip)


def priority_saved(res_ok: bool, data: Any) -> bool:
    """The priority write succeeded (also when the value was already set)."""
    return bool(res_ok and isinstance(data, dict) and data.get("result") == "PRIORITY_SET")


def strategy_saved(res_ok: bool, data: Any) -> bool:
    return bool(res_ok and isinstance(data, dict) and data.get("result") in STRATEGY_SUCCESS)


# -- sector ---------------------------------------------------------------------------------------------------------------------
NO_SECTOR_LABEL = "Nicht zugeordnet"
REMOVE_OVERRIDE_LABEL = "Lokale Zuordnung entfernen"
SECTOR_SUCCESS = {"SECTOR_SET", "SECTOR_OVERRIDE_REMOVED", "UNCHANGED"}
SECTOR_MESSAGE_TEXT = Texts({
    "SECTOR_SET": "Sektor gespeichert.",
    "SECTOR_OVERRIDE_REMOVED": "Lokale Sektor-Zuordnung entfernt.",
    "UNCHANGED": "Die Sektor-Zuordnung war bereits so gesetzt.",
    "INVALID_SECTOR": "Unbekannter Sektor: erlaubt sind nur vorhandene Sektor-Gruppen.",
    "NOT_FOUND": "Das Wertpapier wurde nicht gefunden.",
    "INVALID_IDENTIFIER": "Das Wertpapier konnte nicht eindeutig bestimmt werden.",
    "NO_MAP_KEY": "Das Wertpapier hat weder ein Yahoo-Symbol noch ein Symbol und kann nicht in der Sector-Map geführt werden.",
    "SECTOR_MAP_UNAVAILABLE": "Die öffentliche Sector-Map ist nicht lesbar; es wurde nichts geändert.",
    "LOCAL_MAP_INVALID": "Die lokale Sector-Map ist ungültig; es wurde nichts geändert.",
})


def sector_options(row: WatchRow, groups: list[str]) -> list[tuple[str, Optional[str]]]:
    """``(shown text, group or None)``.  ``None`` means "no local entry": for a row with a local entry it removes it (the public value applies again), for an
    unassigned row it is the current state, and for a row that has only a public value it is not offered (there is nothing local to remove)."""
    options: list[tuple[str, Optional[str]]] = []
    if row.sector_source == "local":
        options.append((T(REMOVE_OVERRIDE_LABEL), None))
    elif row.sector_source == "none":
        options.append((T(NO_SECTOR_LABEL), None))
    options.extend((group, group) for group in groups)
    return options


def sector_editable(groups: list[str]) -> tuple[bool, str]:
    """A sector can be chosen when the sector map has groups; a held position or an open campaign does not matter (a classification, not a lifecycle state)."""
    if not groups:
        return False, T("Die Sector-Map ist nicht verfügbar; der Sektor kann hier nicht gewählt werden.")
    return True, ""


def sector_tooltip(row: WatchRow, editable_hint: str = "") -> str:
    if row.sector_source == "local":
        replaced = T(" Sie ersetzt den öffentlichen Wert „{0}“ der sector_map_v1.json.", row.sector_public) if row.sector_public and row.sector_public != row.sector_value else T(" Sie entspricht dem öffentlichen Wert.")
        text = T("Lokale Zuordnung aus sector_map_local.json.{0}", replaced)
    elif row.sector_source == "public":
        text = T("Zuordnung aus der öffentlichen sector_map_v1.json.")
    else:
        text = T("Nicht zugeordnet: Der Sector-Guard bewertet dieses Wertpapier nicht (er blockiert nie wegen eines fehlenden Sektors).")
    return text + (" " + editable_hint if editable_hint else "")


def display_sector(row: WatchRow, edits: Optional[Mapping[str, Any]]) -> str:
    """The sector cell including a pending change (a pending local choice is shown as local, ``None`` as "Nicht zugeordnet" or the public value)."""
    if not edits or "sector" not in edits:
        return row.cells["sector"]
    value = edits["sector"]
    if value is None:
        return sector_text(row.sector_public, "public") if row.sector_source == "local" else sector_text(None, "none")
    return sector_text(value, "local" if value != row.sector_public else "public")


def describe_sector(res_ok: bool, data: Any, fallback_error: str = "") -> ActionMessage:
    """The German message of one ``set_security_sector`` answer.  ``res_ok`` is the technical outcome of the call (``McpResult.tool_ok``)."""
    d = data if isinstance(data, dict) else {}
    result = str(d.get("result") or "")
    if not res_ok or not result:
        return ActionMessage("blocker", T("Der Sektor wurde nicht gespeichert: {0}", d.get('message') or fallback_error or T("unbekannter Fehler")), False, result, format_reason_code(d.get("error")).tip if d.get("error") else "")
    tip = format_reason_code(result).tip
    if result in SECTOR_SUCCESS:
        return ActionMessage("info", SECTOR_MESSAGE_TEXT[result], result != "UNCHANGED", result, tip)
    if result == "ERROR":
        return ActionMessage("blocker", T("Der Sektor wurde nicht gespeichert: {0}", d.get('message') or T("unbekannter Fehler")), False, result, tip)
    level = "warning" if result in ("INVALID_SECTOR", "NOT_FOUND", "INVALID_IDENTIFIER", "NO_MAP_KEY") else "blocker"
    return ActionMessage(level, SECTOR_MESSAGE_TEXT.get(result) or T("Der Sektor wurde nicht gespeichert ({0}).", format_reason_code(result)), False, result, tip)


def sector_saved(res_ok: bool, data: Any) -> bool:
    return bool(res_ok and isinstance(data, dict) and data.get("result") in SECTOR_SUCCESS)
