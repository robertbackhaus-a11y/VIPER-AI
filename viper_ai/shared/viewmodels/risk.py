# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""View model for the "Risiko & Szenarien" page: risk payload -> display strings.

Pure Python (no Qt, no database, no web).  Nothing is computed here: every figure comes from the
read-only MCP tool ``get_risk_scenarios`` with ``detail=True`` (``risk_cockpit.build``: ``portfolio_risk_profile``,
``portfolio_stress`` and ``historical_stress_phases``).  This module only formats, counts and labels.
A missing value shows as "—".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from ..i18n import T, number, Texts, texts

DASH = "—"
PHASE_STATUS = Texts({"yes": "vollständig", "partial": "teilweise", "no": "nicht rekonstruierbar"})


def _num(value: Any, digits: int = 2) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return DASH
    return number(value, digits)


def _eur(value: Any, digits: int = 0) -> str:
    return DASH if _num(value) == DASH else f"{_num(value, digits)} €"


def _pct(value: Any, digits: int = 1) -> str:
    return DASH if _num(value) == DASH else f"{_num(value, digits)} %"


def _signed(value: Any, digits: int = 1, unit: str = " %") -> str:
    if _num(value) == DASH:
        return DASH
    text = f"{_num(value, digits)}{unit}"
    return text if text.startswith("-") else "+" + text


def _signed_eur(value: Any) -> str:
    return _signed(value, 0, " €")


def _text(value: Any) -> str:
    if value is None or value == "":
        return DASH
    if isinstance(value, bool):
        return T("ja") if value else T("nein")
    return str(value)


def _shocks(shocks: dict[str, Any]) -> Any:
    """The shocks of a scenario in one short line (Markt -20 %, 4 Sektoren -30 %, Titel Y -40 %, USD -10 %); several sector labels
    with the same shock are counted, their names go into the tooltip."""
    parts, full = [], []
    if isinstance(shocks.get("market_pct"), (int, float)):
        parts.append(T("Markt {0}", _signed(shocks['market_pct'], 0)))
        full.append(parts[-1])
    by_pct: dict[Any, list[str]] = {}
    for name, pct in (shocks.get("sector_pct") or {}).items():
        by_pct.setdefault(pct, []).append(str(name))
    for pct, names in by_pct.items():
        parts.append(T("Sektor {0} {1}", names[0], _signed(pct, 0)) if len(names) == 1 else T("{0} Sektoren {1}", len(names), _signed(pct, 0)))
        full.append(T("Sektor {0} {1}", ', '.join(names), _signed(pct, 0)))
    for key, label in (("symbol_pct", "Titel "), ("fx_pct", "")):
        for name, pct in (shocks.get(key) or {}).items():
            parts.append(f"{label}{name} {_signed(pct, 0)}")
            full.append(parts[-1])
    if not parts:
        return DASH
    text = ", ".join(parts)
    return text if len(full) == len(parts) and text == ", ".join(full) else {"t": text, "tip": "; ".join(full)}


@dataclass
class Table:
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    levels: list[str] = field(default_factory=list)  # "", "warning", "blocker"

    def as_dict(self) -> dict[str, Any]:
        return {"headers": self.headers, "rows": self.rows, "levels": self.levels}


@dataclass
class RiskVM:
    available: bool = False
    error: str = ""
    scope: str = DASH
    as_of: str = DASH
    base_currency: str = DASH
    simulation: bool = True
    kpis: list[tuple[str, str, str]] = field(default_factory=list)  # (label, value, sub)
    volatility: Table = field(default_factory=Table)
    drawdown: Table = field(default_factory=Table)
    concentration: Table = field(default_factory=Table)
    risk_contributions: Table = field(default_factory=Table)
    contributions_by_sector: Table = field(default_factory=Table)
    contributions_by_strategy: Table = field(default_factory=Table)
    currency: Table = field(default_factory=Table)
    strategy: Table = field(default_factory=Table)
    scenarios: Table = field(default_factory=Table)
    scenario_positions: Table = field(default_factory=Table)
    scenario_allocation: Table = field(default_factory=Table)
    scenario_findings: Table = field(default_factory=Table)
    phases: Table = field(default_factory=Table)
    phase_positions: Table = field(default_factory=Table)
    options: dict[str, list[str]] = field(default_factory=dict)  # sectors, symbols, currencies, presets for the scenario form
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        tables = ("volatility", "drawdown", "concentration", "risk_contributions", "contributions_by_sector", "contributions_by_strategy",
                  "currency", "strategy", "scenarios", "scenario_positions", "scenario_allocation", "scenario_findings", "phases", "phase_positions")
        return {"available": self.available, "error": self.error, "scope": self.scope, "as_of": self.as_of,
                "base_currency": self.base_currency, "simulation": self.simulation,
                "kpis": [{"label": a, "value": b, "sub": c} for a, b, c in self.kpis],
                **{name: getattr(self, name).as_dict() for name in tables},
                "options": dict(self.options), "notes": list(self.notes)}


def _profile(vm: RiskVM, profile: dict[str, Any]) -> None:
    """The risk profile: volatility, drawdown, concentration, risk contributions, currency, strategy."""
    volatility = profile.get("volatility") or {}
    drawdown = profile.get("drawdown") or {}
    concentration = profile.get("concentration") or {}
    contributions = profile.get("risk_contributions") or {}
    currency = profile.get("currency") or {}
    strategy = profile.get("strategy") or {}
    findings = strategy.get("findings") or []
    all_findings = len(findings) + sum(len(d.get("findings") or []) for d in strategy.get("depots") or [])

    vm.scope = _text(profile.get("portfolio"))
    vm.as_of = _text(profile.get("as_of"))
    vm.base_currency = _text(profile.get("base_currency"))
    vm.kpis = [
        (T("Marktwert (investiert)"), _eur(profile.get("total_market_value_eur")), T("{0} Positionen", _text(profile.get('position_count')))),
        (T("Annualisierte Volatilität"), _pct(volatility.get("annualized_pct")),
         T("{0} Handelstage", _text(volatility.get('window_days')))),
        (T("Maximaler Drawdown"), _pct(drawdown.get("depth_pct")),
         f"{_text(drawdown.get('peak_date'))} → {_text(drawdown.get('trough_date'))}" if drawdown.get("available") else _text(drawdown.get("reason"))),
        (T("Nicht-EUR-Anteil"), _pct(currency.get("non_eur_weight_pct")), T("nach Notierungswährung")),
        (T("Größte Einzelposition"), _pct(concentration.get("largest_position_weight_pct")),
         T("Top-10 zusammen {0}", _pct(concentration.get('top_n_weight_pct')))),
        (T("Depotstrategie"), T("Abweichungen") if all_findings else (T("eingehalten") if strategy.get("within_strategy") else DASH),
         (T("{0} Befunde", all_findings) if all_findings != 1 else T("1 Befund")) if all_findings else ""),
    ]
    vm.volatility = Table([T("Kennzahl"), T("Wert"), T("Hinweis")], [
        [T("Annualisierte Volatilität"), _pct(volatility.get("annualized_pct")), _text(volatility.get("reason") or volatility.get("basis"))],
        [T("Fenster"), T("{0} Handelstage", _text(volatility.get('window_days'))), T("{0} Renditetage in der Historie", _text(volatility.get('return_days')))],
    ])
    recovery = drawdown.get("days_trough_to_recovery")
    vm.drawdown = Table([T("Kennzahl"), T("Wert"), T("Hinweis")], [
        [T("Tiefe"), _pct(drawdown.get("depth_pct")), T("Hoch {0} / Tief {1}", _text(drawdown.get('peak_date')), _text(drawdown.get('trough_date')))],
        [T("Hoch → Tief"), T("{0} Tage", _text(drawdown.get('days_peak_to_trough'))), ""],
        [T("Tief → Erholung"), T("{0} Tage", _text(recovery)) if recovery is not None else (T("noch nicht erholt") if drawdown.get("open") and drawdown.get("available") else DASH),
         _text(drawdown.get("recovery_date"))],
        [T("Grundlage"), _text(drawdown.get("basis")), T("Fenster {0} Handelstage", _text(drawdown.get('window_days')))],
    ])
    vm.concentration = Table([T("Position"), T("Name"), T("Marktwert"), T("Kapitalgewicht"), T("Strategie")],
                             [[_text(r.get("symbol")), _text(r.get("name")), _eur(r.get("market_value_eur")),
                               _pct(r.get("weight_pct")), _text(r.get("strategy"))] for r in concentration.get("top_positions") or []])
    rows = contributions.get("positions") or []
    vm.risk_contributions = Table(
        [T("Position"), T("Kapitalgewicht"), T("Volatilität (Handelswährung)"), T("Risikobeitrag"), "Marginal (pp je pp)", T("Gewicht vs. Risiko")],
        [[_text(r.get("symbol")), _pct(r.get("weight_pct")), _pct(r.get("volatility_pct")),
          _pct(r.get("risk_contribution_pct")) if r.get("risk_contribution_pct") is not None else _text(r.get("reason")),
          _num(r.get("marginal_contribution_pct_per_pp"), 2),
          {"UEBERGEWICHTET_IM_RISIKO": T("Risiko > Gewicht"), "UNTERGEWICHTET_IM_RISIKO": T("Risiko < Gewicht"),
           "RISIKOBEITRAG_ENTSPRICHT_GEWICHT": T("Risiko ≈ Gewicht")}.get(r.get("weight_vs_risk"), DASH)] for r in rows],
        levels=["warning" if (r.get("risk_contribution_pct") or 0) > (r.get("weight_pct") or 0) * 1.5 else "" for r in rows])
    for name, key in (("contributions_by_sector", "sector"), ("contributions_by_strategy", "strategy")):
        setattr(vm, name, Table([(T("Sektor") if key == "sector" else T("Strategie")), T("Positionen"), T("Marktwert"), T("Kapitalgewicht"), T("Risikobeitrag"), T("Differenz")],
                                [[_text(r.get(key)), _text(r.get("positions")), _eur(r.get("market_value_eur")), _pct(r.get("weight_pct")),
                                  _pct(r.get("risk_contribution_pct")), _signed(r.get("risk_contribution_minus_weight_pct"), 1, " pp")]
                                 for r in contributions.get(f"by_{key}") or []]))
    vm.currency = Table([T("Währung"), T("Positionen"), T("Marktwert"), T("Gewicht"), T("EZB-Kurs"), T("Kursdatum")],
                        [[_text(r.get("currency")), _text(r.get("positions")), _eur(r.get("market_value_eur")), _pct(r.get("weight_pct")),
                          _num(r.get("rate"), 4), _text(r.get("rate_date"))] for r in currency.get("currencies") or []])
    depots = strategy.get("depots") or []
    vm.strategy = Table([T("Depot"), T("Befund"), T("Gegenstand"), T("Wert"), T("Grenze")],
                        [[_text(strategy.get("portfolio")), _text(f.get("code")), _text(f.get("subject")), _pct(f.get("value_pct")), _pct(f.get("limit_pct"))]
                         for f in findings]
                        + [[_text(d.get("portfolio")), _text(f.get("code")), _text(f.get("subject")), _pct(f.get("value_pct")), _pct(f.get("limit_pct"))]
                           for d in depots for f in d.get("findings") or []])
    vm.strategy.levels = ["warning" for _ in vm.strategy.rows]

    basis = contributions.get("basis") or {}
    if contributions.get("complete") is False:
        vm.notes.append(T("Risikobeiträge beziehen sich auf {0} Positionen mit {1} des Marktwerts; den übrigen fehlen Kurshistorie oder Korrelationen.", _text(basis.get('positions')), _pct(basis.get('weight_of_total_pct'))))
    unknown = (contributions.get("data_gaps") or {}).get("sectors_unknown") or []
    if unknown:
        vm.notes.append(T("Sektor unbekannt: ") + ", ".join(str(s) for s in unknown))
    if currency.get("unresolved"):
        vm.notes.append(T("Ohne aktuellen EZB-Kurs: ") + ", ".join(currency["unresolved"]))
    vm.notes.append(T("Volatilität der Positionen in ihrer Handelswährung, ohne Wechselkurseffekt; Währungsexposure nach Notierungswährung."))


def _scenarios(vm: RiskVM, stress: dict[str, Any]) -> None:
    scenarios = stress.get("scenarios") or []
    vm.simulation = bool(stress.get("simulation", True))
    vm.scenarios = Table([T("Szenario"), T("Schocks"), T("Depotwert (investiert)"), T("Δ Wert"), "Δ %", T("Neue Befunde")],
                         [[_text(s.get("name")), _shocks(s.get("shocks") or {}), _eur((s.get("scenario") or {}).get("total_market_value_eur")),
                           _signed_eur(s.get("value_change_eur")), _signed(s.get("value_change_pct")),
                           str(len((s.get("strategy_limits") or {}).get("new_findings") or []))] for s in scenarios],
                         levels=["warning" if (s.get("strategy_limits") or {}).get("new_findings") else "" for s in scenarios])
    positions = Table([T("Szenario"), T("Position"), T("Methode"), T("Δ Wert"), "Δ %", T("Gewicht vorher → nachher")])
    allocation = Table([T("Szenario"), T("Bereich"), T("vorher"), T("nachher"), "Δ"])
    findings = Table([T("Szenario"), T("Befund"), T("Gegenstand"), T("Wert"), T("Grenze")])
    for s in scenarios:
        name = _text(s.get("name"))
        for row in s.get("positions") or []:
            if not row.get("change_eur"):
                continue
            positions.rows.append([name, _text(row.get("symbol")), _text(row.get("method")), _signed_eur(row.get("change_eur")),
                                   _signed(row.get("change_pct")), f"{_pct(row.get('base_weight_pct'))} → {_pct(row.get('scenario_weight_pct'))}"])
        for block, label in (("strategy", T("Strategie")), ("sectors", T("Sektor"))):
            data = (s.get("allocation") or {}).get(block) or {}
            for key, diff in (data.get("difference_pp") or {}).items():
                if abs(diff or 0.0) >= 0.05:
                    allocation.rows.append([name, f"{label} {key}", _pct((data.get("base") or {}).get(key)), _pct((data.get("scenario") or {}).get(key)),
                                            _signed(diff, 1, " pp")])
        for f in (s.get("strategy_limits") or {}).get("new_findings") or []:
            findings.rows.append([name, _text(f.get("code")), _text(f.get("subject")), _pct(f.get("value_pct")), _pct(f.get("limit_pct"))])
    findings.levels = ["warning" for _ in findings.rows]
    vm.scenario_positions, vm.scenario_allocation, vm.scenario_findings = positions, allocation, findings
    first = scenarios[0] if scenarios else {}
    vm.options["sectors"] = list(first.get("available_sectors") or [])
    vm.options["symbols"] = sorted({str(r.get("symbol")) for r in first.get("positions") or [] if r.get("symbol")})
    vm.options["currencies"] = sorted({str(r.get("currency")) for r in first.get("positions") or [] if r.get("currency") and r.get("currency") != "EUR"})
    # the look-through warnings are the same for every scenario: once, in plain words
    for warning in sorted({str(w) for s in scenarios for w in s.get("warnings") or [] if str(w).startswith("ETF ")}):
        vm.notes.append(warning)


def _phases(vm: RiskVM, payload: dict[str, Any]) -> None:
    phases = payload.get("phases") or []
    rows, levels = [], []
    for p in phases:
        coverage = p.get("coverage") or {}
        actual = p.get("actual_development") or {}
        hypo = p.get("hypothetical_on_current_holdings") or {}
        actual_text = (T("TWR {0} · Rückgang {1}", _signed(actual.get('twr_pct')), _pct(actual.get('max_drawdown_pct')))
                       if actual.get("twr_pct") is not None else _text(actual.get("reason")) if actual.get("reason") else T("nicht rekonstruierbar"))
        hypo_text = (T("{0} ({1} des Werts)", _signed(hypo.get('hypothetical_change_pct')), _pct(hypo.get('covered_value_pct'), 0))
                     if hypo.get("usable_positions") else T("keine abgedeckte Position"))
        rows.append([_text(p.get("label")), f"{_text(p.get('start'))} – {_text(p.get('end'))}", PHASE_STATUS.get(p.get("reconstructable"), DASH),
                     f"{_text(coverage.get('covered_positions'))}/{len(coverage.get('positions') or [])} · {_pct(coverage.get('covered_value_pct'), 0)}",
                     actual_text, hypo_text])
        levels.append("" if p.get("reconstructable") == "yes" else "warning")
    vm.phases = Table([T("Phase"), T("Zeitraum"), T("Rekonstruierbar"), T("Abgedeckt"), T("(a) Tatsächliches Depot"),
                       T("(b) Heutige Bestände")], rows, levels)
    detail = Table([T("Phase"), T("Position"), T("Kurse im Zeitraum"), T("erster Kurs"), T("Abdeckung"), "FX"])
    for p in phases:
        for row in (p.get("coverage") or {}).get("positions") or []:
            eur = str(row.get("currency") or "EUR").upper() == "EUR"
            state = ("abgedeckt" if row.get("covered") else T("Teilfenster") if row.get("partial_window")
                     else T("keine Kurse") if not row.get("bars_in_window") else T("kein EZB-Kurs"))
            detail.rows.append([_text(p.get("label")), _text(row.get("symbol")), _text(row.get("bars_in_window")), _text(row.get("first_bar")),
                                state, "EUR" if eur else (T("ja") if row.get("fx_rate_available") else T("fehlt"))])
    vm.phase_positions = detail


def build_risk_view(payload: Any) -> RiskVM:
    """Turn the ``get_risk_scenarios`` payload (``detail=True``) into display strings.  Never raises."""
    vm = RiskVM()
    if not isinstance(payload, dict):
        vm.error = T("Keine Daten")
        return vm
    vm.options["presets"] = list(payload.get("preset_keys") or [])
    if payload.get("ok") is False:
        vm.error = _text(payload.get("message") or payload.get("error"))
        return vm
    profile = payload.get("profile") or {}
    if not isinstance(profile, dict) or profile.get("error"):
        vm.error = _text(profile.get("message") if isinstance(profile, dict) else None)
        return vm
    vm.available = True
    _profile(vm, profile)
    _scenarios(vm, payload.get("scenarios") if isinstance(payload.get("scenarios"), dict) else {})
    _phases(vm, payload.get("phases") if isinstance(payload.get("phases"), dict) else {})
    return vm
