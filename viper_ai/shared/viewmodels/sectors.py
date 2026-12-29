# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""View model of the "Sektoren" page: ``get_sector_overview`` payload -> treemap data, the sector table, the position table and the ETF table.

Pure Python (no Qt, no database).  Nothing is computed here beyond formatting and the colour of a daily change; every figure (value, weight, count, daily
change, guard status, look-through split) comes from the ``get_sector_overview`` result.  A missing or malformed value shows as "—", a missing daily change
is drawn in the neutral colour.

Every entry says where it comes from: ``direct`` (a stock or an ETF held as one position), ``etf_company`` (companies inside an ETF whose own project sector is known),
``etf_company_isin_map`` (companies inside an ETF without a security of their own, assigned by their ISIN in the sector map),
``etf_company_listing_map`` (the same for a company without an ISIN, assigned by the Yahoo symbol of its listing: ticker + exchange),
``etf_lookthrough`` (the part of an ETF that its official provider allocation assigns to this sector category).  Positions without a sector form "Nicht zugeordnet"; ETF categories that fit no single sector group form their own
groups "<category> (ETF, nicht zuordenbar)" -- they are never put into a sector group.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from .portfolio import DASH, fmt_eur, fmt_pct, fmt_time, _de, _num
from .treemap import performance_color
from ..i18n import T, Texts, texts

UNASSIGNED = "Nicht zugeordnet"
SECTOR_HEADERS = ["Sektor", "Exposure €", "Exposure %", "Direkt €", "ETF-Look-through €", "Positionen / ETF-Beiträge", "Tagesperformance", "Guard / Limit"]
POSITION_HEADERS = ["Position", "Sektor", "Herkunft", "Marktwert €", "Anteil %", "Tag", "Art", "Strategie"]
ETF_HEADERS = ["ETF", "Wert €", "Look-through", "Stand", "Anbieter", "Sektor-Gruppen zugeordnet"]
GUARD_TEXT = Texts({"OK": "OK", "OVER_LIMIT": "Über Limit", "NOT_ASSESSED": "nicht bewertet"})
GUARD_TIP = Texts({
    "OK": "Der Sektor liegt unter dem Limit des Sector Guards (gerechnet auf die effektive Exposure: direkt + ETF-Look-through; der Risk Guard selbst wertet nur die direkte Zuordnung aus).",
    "OVER_LIMIT": "Die effektive Exposure (direkt + ETF-Look-through) liegt über dem Limit des Sector Guards. Der Risk Guard selbst wertet nur die direkte Zuordnung aus und blockiert deshalb nicht automatisch.",
    "NOT_ASSESSED": "Ohne eindeutige Sektor-Gruppe kann der Sector Guard nichts bewerten (er blockiert dann nicht). Direkte Zuordnung: Seite Watchlist, Spalte Sektor.",
})
LOOKTHROUGH_TEXT = Texts({"APPLIED": "angewendet", "STALE": "angewendet (veraltet)", "NO_DATA": "keine Daten", "ALLOCATION_INVALID": "Daten ungültig", "NO_ISIN": "keine ISIN"})
STRATEGY_TEXT = Texts({"swing": "Swing", "long_term": "Long-Term", "tactical": "Taktisch", "mixed": "Mixed"})
KIND_SECTOR, KIND_ETF_CATEGORY, KIND_UNASSIGNED = "sector", "etf_category", "unassigned"
COMPANY_ORIGINS = ("etf_company", "etf_company_isin_map", "etf_company_listing_map")
COMPANY_VIA = {"etf_company_isin_map": ("ISIN", "über ISIN", "Sektor über die ISIN der Holding in der Sector-Map"),
               "etf_company_listing_map": ("Börsenkürzel", "über Börsenkürzel", "Sektor über Ticker und Börse der Holding in der Sector-Map")}
ORIGINS = ("etf_lookthrough", *COMPANY_ORIGINS)


@dataclass
class PositionVM:
    security_id: int
    symbol: str
    name: str
    sector: Optional[str]  # the sector group, None = not in a group
    value: float
    weight_pct: float
    change_pct: Optional[float]
    is_etf: bool
    strategy: str
    color: str
    origin: str = "direct"  # "direct", one of COMPANY_ORIGINS or "etf_lookthrough"
    category: str = ""  # the provider category of an etf_lookthrough entry
    etf_weight_pct: Optional[float] = None  # share of the ETF in that category
    etf_value: Optional[float] = None
    etf_as_of: str = ""
    group: str = ""
    companies: str = ""  # the largest companies of an etf_company entry

    @property
    def lookthrough(self) -> bool:
        return self.origin in ORIGINS

    @property
    def by_isin(self) -> bool:
        return self.origin == "etf_company_isin_map"

    @property
    def via(self) -> tuple[str, str, str]:
        return tuple(texts(COMPANY_VIA.get(self.origin, ("", "", "Sektor der Firma bekannt"))))

    @property
    def table_label(self) -> str:
        if self.origin in COMPANY_ORIGINS:
            return f"{self.symbol} ETF · {T("Einzelfirmen")}{f' ({self.via[0]})' if self.via[0] else ''}"
        return f"{self.symbol} ETF · {self.category}" if self.lookthrough else self.label

    @property
    def label(self) -> str:
        return f"{self.symbol} ETF" if self.is_etf else self.symbol

    @property
    def origin_text(self) -> str:
        if self.origin in COMPANY_ORIGINS:
            return T("ETF-Einzelfirmen{0} ({1}; {2} des ETF)", f' {self.via[1]}' if self.via[1] else '', self.companies, fmt_pct(self.etf_weight_pct))
        if self.lookthrough:
            return T("ETF-Look-through ({0}, {1} des ETF)", self.category, fmt_pct(self.etf_weight_pct))
        return T("direkt (ETF als eine Position)") if self.is_etf else T("direkt")

    @property
    def tip(self) -> str:
        change = DASH if self.change_pct is None else fmt_signed_pct(self.change_pct, 2)
        if self.origin in COMPANY_ORIGINS:
            known = self.via[2]
            origin = (T("Beitrag aus ETF-Einzelfirmen ({0}): {1} = {2} des ETF ({3} gesamt), Stand {4}", known, self.companies, fmt_pct(self.etf_weight_pct), fmt_eur(self.etf_value), self.etf_as_of or DASH))
        elif self.lookthrough:
            origin = (T("Beitrag aus ETF-Look-through: Anbieter-Kategorie „{0}“ = {1} des ETF ({2} gesamt), Stand {3}", self.category, fmt_pct(self.etf_weight_pct), fmt_eur(self.etf_value), self.etf_as_of or DASH))
        elif self.is_etf:
            origin = T("Direkte Position (ETF ohne Look-through-Daten: als eine Position gezählt)")
        else:
            origin = T("Direkte Position (Einzelaktie)")
        return (T("{0}\n{1}\nSektor-Gruppe: {2}\nMarktwert: {3} ({4})\nTagesperformance: {5}{6}\nStrategie: {7}", self.name or self.symbol, origin, self.group, fmt_eur(self.value), fmt_pct(self.weight_pct), change, T(" (des ETF)") if self.lookthrough else '', self.strategy))


@dataclass
class SectorVM:
    sector: Optional[str]
    kind: str
    label: str
    value: float
    weight_pct: float
    direct_value: float
    etf_value: float
    count: int
    direct_count: int
    etf_count: int
    change_pct: Optional[float]
    coverage_pct: Optional[float]
    guard: str
    limit_pct: Optional[float]
    headroom_pct: Optional[float]
    positions: list[PositionVM] = field(default_factory=list)
    color: str = ""

    @property
    def title(self) -> str:
        if self.kind == KIND_SECTOR:
            return self.label or self.sector or T(UNASSIGNED)
        if self.kind == KIND_ETF_CATEGORY:
            return T("{0} (ETF, nicht zuordenbar)", self.label)
        return T(UNASSIGNED)


@dataclass
class SectorsVM:
    available: bool = False
    error: str = ""
    refreshed: str = DASH
    summary: list[tuple[str, str]] = field(default_factory=list)
    sectors: list[SectorVM] = field(default_factory=list)
    sector_rows: list[list[str]] = field(default_factory=list)
    sector_levels: list[str] = field(default_factory=list)
    position_rows: list[list[str]] = field(default_factory=list)
    etf_rows: list[list[str]] = field(default_factory=list)
    etf_levels: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def treemap_groups(self) -> list[tuple[str, float, list[tuple[str, float]]]]:
        """The input of ``treemap.layout``: the group key is the index into ``sectors``, the position key the index into its ``positions`` (as text)."""
        return [(str(i), s.value, [(str(j), p.value) for j, p in enumerate(s.positions)]) for i, s in enumerate(self.sectors)]


def fmt_signed_pct(value: Any, digits: int = 2) -> str:
    n = _num(value)
    return DASH if n is None else f"{'+' if n > 0 else ''}{_de(n, digits)} %"


def _d(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _l(value: Any) -> list:
    return value if isinstance(value, list) else []


def _day(value: Any) -> str:
    text = str(value or "")
    return f"{text[8:10]}.{text[5:7]}.{text[:4]}" if len(text) >= 10 and text[4] == "-" else (text or DASH)


def _companies_text(p: dict) -> str:
    names = [str(_d(c).get("name") or "") for c in _l(p.get("companies")) if _d(c).get("name")]
    more = int(p.get("company_count") or 0) - len(names)
    return ", ".join(names) + (f" +{more}" if names and more > 0 else "")


def guard_text(group: SectorVM) -> str:
    if group.guard == "NOT_ASSESSED" or group.limit_pct is None:
        return GUARD_TEXT["NOT_ASSESSED"]
    text = GUARD_TEXT.get(group.guard, group.guard)
    return f"{text} (Limit {fmt_pct(group.limit_pct, 0)}, " + (f"frei {fmt_pct(group.headroom_pct)})" if (group.headroom_pct or 0) >= 0 else T("über um {0})", fmt_pct(-(group.headroom_pct or 0))))


def build_sectors(envelope: Any, refreshed: Optional[datetime] = None) -> SectorsVM:
    vm = SectorsVM(refreshed=fmt_time(refreshed))
    env = _d(envelope)
    if not env:
        vm.error = T("Keine Daten")
        return vm
    if env.get("ok") is False or not isinstance(env.get("sectors"), list):
        vm.error = str(env.get("message") or env.get("error") or T("Sektor-Übersicht nicht verfügbar"))
        return vm
    vm.available = True
    total = _num(env.get("total_market_value_eur")) or 0.0
    etf_info = {_d(e).get("security_id"): _d(e) for e in _l(env.get("etfs"))}  # an ETF contribution names its ETF only by security_id; symbol, name, strategy, value, stand, daily change are in ``etfs``
    for raw in _l(env["sectors"]):
        group = _d(raw)
        sector = group.get("sector") if isinstance(group.get("sector"), str) and group.get("sector") else None
        kind = group.get("kind") if group.get("kind") in (KIND_SECTOR, KIND_ETF_CATEGORY, KIND_UNASSIGNED) else (KIND_SECTOR if sector else KIND_UNASSIGNED)
        label = str(group.get("label") or sector or "")
        title = label if kind == KIND_SECTOR else T("{0} (ETF, nicht zuordenbar)", label) if kind == KIND_ETF_CATEGORY else T(UNASSIGNED)
        positions = []
        for p in _l(group.get("positions")):
            p = _d(p)
            if p.get("origin") in ORIGINS:
                etf = etf_info.get(p.get("security_id"), {})
                p = {"symbol": etf.get("symbol"), "name": etf.get("name"), "strategy": etf.get("strategy"), "is_etf": True, "etf_value_eur": etf.get("market_value_eur"),
                     "etf_as_of": etf.get("as_of"), "day_change_pct": etf.get("day_change_pct"),
                     "weight_pct": (_num(p.get("market_value_eur")) or 0.0) / total * 100.0 if total > 0 else None, **p}
            value = _num(p.get("market_value_eur"))
            if value is None:
                continue
            change = _num(p.get("day_change_pct"))
            positions.append(PositionVM(int(p.get("security_id") or 0), str(p.get("symbol") or DASH), str(p.get("name") or ""), sector, value, _num(p.get("weight_pct")) or 0.0, change,
                                        bool(p.get("is_etf")), STRATEGY_TEXT.get(str(p.get("strategy")), str(p.get("strategy") or DASH)), performance_color(change),
                                        p.get("origin") if p.get("origin") in ORIGINS else "direct", str(p.get("category") or ""), _num(p.get("etf_weight_pct")),
                                        _num(p.get("etf_value_eur")), _day(p.get("etf_as_of")) if p.get("etf_as_of") else "", title, _companies_text(p)))
        change = _num(group.get("day_change_pct"))
        vm.sectors.append(SectorVM(sector, kind, label, _num(group.get("market_value_eur")) or 0.0, _num(group.get("weight_pct")) or 0.0,
                                   _num(group.get("direct_value_eur")) or 0.0, _num(group.get("etf_value_eur")) or 0.0, int(group.get("position_count") or len(positions)),
                                   int(group.get("direct_count") or 0), int(group.get("etf_count") or 0), change, _num(group.get("day_coverage_pct")),
                                   str(group.get("guard_status") or "NOT_ASSESSED"), _num(group.get("limit_pct")), _num(group.get("headroom_pct")), positions, performance_color(change)))
    for group in vm.sectors:
        count = T("{0} direkt", group.direct_count) + (f", {group.etf_count} ETF" if group.etf_count else "")
        change = fmt_signed_pct(group.change_pct)
        if group.change_pct is not None and group.coverage_pct is not None and group.coverage_pct < 99.5:
            change += T(" ({0} des Werts)", fmt_pct(group.coverage_pct, 0))
        vm.sector_rows.append([group.title, fmt_eur(group.value), fmt_pct(group.weight_pct), fmt_eur(group.direct_value) if group.direct_value else DASH,
                               fmt_eur(group.etf_value) if group.etf_value else DASH, count, change, guard_text(group)])
        vm.sector_levels.append("blocker" if group.guard == "OVER_LIMIT" else "info" if group.kind != KIND_SECTOR else "")
        for p in group.positions:
            vm.position_rows.append([p.table_label, group.title, p.origin_text, fmt_eur(p.value), fmt_pct(p.weight_pct),
                                     fmt_signed_pct(p.change_pct), "ETF" if p.is_etf else T("Aktie"), p.strategy])
    share = lambda v: fmt_pct(v / total * 100.0 if total > 0 else None)  # noqa: E731 - a display helper of this function
    change = fmt_signed_pct(env.get("day_change_pct"))
    coverage = _num(env.get("day_coverage_pct"))
    if _num(env.get("day_change_pct")) is not None and coverage is not None and coverage < 99.5:
        change += T(" ({0} des Werts)", fmt_pct(coverage, 0))
    lt = _d(env.get("lookthrough"))
    direct, etf = _num(env.get("direct_value_eur")) or 0.0, _num(env.get("etf_value_eur")) or 0.0
    assigned = _num(env.get("assigned_value_eur")) or 0.0
    summary = [
        (T("Bewertungsdatum"), str(env.get("as_of") or DASH)),
        (T("Investierter Wert"), fmt_eur(total)),
        (T("Direkt"), f"{fmt_eur(direct)} ({share(direct)})"),
        (T("Über ETF-Look-through"), f"{fmt_eur(etf)} ({share(etf)})"),
        (T("Sektor-Gruppen zugeordnet"), f"{fmt_eur(assigned)} ({share(assigned)})"),
        (T("Davon ETF-Einzelfirmen (Sektor der Firma bekannt)"), f"{fmt_eur(env.get('etf_company_value_eur'))} ({share(_num(env.get('etf_company_value_eur')) or 0.0)})"),
        (T("Davon über die ISIN der Holding"), f"{fmt_eur(env.get('etf_company_isin_value_eur'))} ({share(_num(env.get('etf_company_isin_value_eur')) or 0.0)})"),
        (T("Davon über Ticker und Börse der Holding"), f"{fmt_eur(env.get('etf_company_listing_value_eur'))} ({share(_num(env.get('etf_company_listing_value_eur')) or 0.0)})"),
        (T("ETF-Kategorien nicht zuordenbar"), fmt_eur(env.get("etf_category_value_eur")) + f" ({share(_num(env.get('etf_category_value_eur')) or 0.0)})"),
        (T(UNASSIGNED), f"{fmt_eur(env.get('unassigned_value_eur'))} ({share(_num(env.get('unassigned_value_eur')) or 0.0)})"),
        (T("Look-through-Abdeckung"), (T("{0} des ETF-Werts ({1} ETFs), davon {2} einer Sektor-Gruppe zugeordnet", fmt_pct(lt.get('coverage_pct'), 0), int(lt.get('etf_count') or 0), fmt_pct(lt.get('mapped_pct'), 0))
                                    if lt.get("etf_count") else T("keine ETFs")) if env.get("lookthrough_enabled", True) else T("aus")),
        (T("Tagesperformance"), change),
        (T("Sektor-Limit (Guard)"), fmt_pct(env.get("limit_pct"), 0)),
    ]
    vm.summary = summary
    for item in _l(env.get("etfs")):
        item = _d(item)
        status = str(item.get("status") or "")
        vm.etf_rows.append([str(item.get("symbol") or DASH), fmt_eur(item.get("market_value_eur")), LOOKTHROUGH_TEXT.get(status, status or DASH), _day(item.get("as_of")) if item.get("as_of") else DASH,
                            str(item.get("provider") or DASH), fmt_pct(item.get("mapped_pct"), 0) if item.get("mapped_pct") is not None else DASH])
        vm.etf_levels.append("" if status in ("APPLIED",) else "warning")
    for item in _l(env.get("unvalued")):
        vm.notes.append(T("{0}: ohne EUR-Bewertung, nicht in den Werten enthalten", _d(item).get('symbol', DASH)))
    for warning in _l(env.get("warnings")):
        vm.notes.append(str(warning))
    vm.notes.append(T("Firmen in ETFs, deren Sektor bekannt ist, zählen in diesem Sektor (Herkunft „ETF-Einzelfirmen“, gleiche Zuordnung wie eine direkte Position). Der Rest der ETFs mit offizieller Anbieter-Sektorverteilung wird in die Kategorien aufgeteilt (Herkunft „ETF-Look-through“); Kategorien, die zu keiner einzelnen Sektor-Gruppe passen, bleiben eigene Gruppen. Der Risk Guard wertet weiter nur die direkte Zuordnung aus. Die Tagesperformance ist die Kursänderung in Handelswährung (ohne Währungseffekt)."))
    return vm
