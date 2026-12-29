// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// "Risiko & Szenarien": risk profile, stress scenarios and historical stress phases of the depot in the header (or the total).
// Everything comes from the READ tool get_risk_scenarios via /api/views/risk; this page computes nothing and starts no analysis.
// Scenarios are simulations: they change no holdings, transactions or cash values.

import { DASH, el, get, notes, panel, T, vmTable } from "./core.js";

const kpi = (label, value, sub) => el("div", { class: "kpi" }, el("div", { class: "label" }, label), el("div", { class: "value" }, value), el("div", { class: "sub" }, sub || ""));
const table = (t, numeric = [], empty = T("Keine Einträge")) => vmTable(t, { numeric, empty });
const input = (attrs) => el("input", { ...attrs, "aria-label": attrs.placeholder || attrs["aria-label"] });
const select = (label, values, first) => el("select", { "aria-label": label }, el("option", { value: "" }, first), (values || []).map((v) => el("option", { value: v }, v)));
const number = (node) => (node.value === "" ? null : Number(node.value));

// The query of the page: own scenarios and the free window live in the URL hash, so a reload shows the same result.
function query(params) {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => { if (v) q.set(k, v); });
  return q.toString();
}

function profileBlock(vm) {
  const blocks = [
    el("div", { class: "kpis" }, (vm.kpis || []).map((k) => kpi(k.label, k.value, k.sub))),
    panel(T("Volatilität"), table(vm.volatility, [1])),
    panel(T("Maximaler Drawdown und Erholung"), table(vm.drawdown, [1])),
    panel(T("Risikobeiträge je Position"), table(vm.risk_contributions, [1, 2, 3, 4], T("Risikobeiträge nicht berechenbar (fehlende Kurshistorie)")),
      el("p", { class: "muted small" }, T("Risikobeitrag: Anteil an der Varianz des Depots aus Volatilität und Korrelationen. Marginal: Änderung der Depotvolatilität in Prozentpunkten je Prozentpunkt mehr Gewicht."))),
    panel(T("Risikobeiträge nach Sektor"), table(vm.contributions_by_sector, [1, 2, 3, 4, 5], T("Keine Sektorzuordnung"))),
    panel(T("Risikobeiträge nach Strategie"), table(vm.contributions_by_strategy, [1, 2, 3, 4, 5], T("Keine Strategiezuordnung"))),
    panel(T("Konzentration"), table(vm.concentration, [2, 3], T("Keine Positionen"))),
    panel(T("Währungsexposure"), table(vm.currency, [1, 2, 3, 4], T("Kein Währungsexposure"))),
    panel(T("Abweichungen von der Depotstrategie"), table(vm.strategy, [3, 4], T("Keine Abweichungen"))),
  ];
  return el("section", {}, ...blocks);
}

// The form for own scenarios (market, sector, single name, currency) and the free historical window.
function scenarioForm(vm, params) {
  const name = input({ type: "text", placeholder: T("Name"), style: "width:12em" });
  const market = input({ type: "number", step: "any", placeholder: T("Markt %"), style: "width:7em" });
  const sector = select(T("Sektor"), vm.options.sectors, T("Sektor …"));
  const sectorPct = input({ type: "number", step: "any", placeholder: T("Sektor %"), style: "width:7em" });
  const symbol = select(T("Einzelwert"), vm.options.symbols, T("Einzelwert …"));
  const symbolPct = input({ type: "number", step: "any", placeholder: T("Einzelwert %"), style: "width:8em" });
  const currency = select(T("Währung"), vm.options.currencies, T("Währung …"));
  const fxPct = input({ type: "number", step: "any", placeholder: T("Währung %"), style: "width:8em" });
  const start = input({ type: "date", "aria-label": T("Beginn freier Zeitraum"), value: params.get("phase_start") || "" });
  const end = input({ type: "date", "aria-label": T("Ende freier Zeitraum"), value: params.get("phase_end") || "" });
  const own = JSON.parse(params.get("scenarios") || "[]");
  const go = (scenarios) => { location.hash = `#/risk?${query({ scenarios: scenarios.length ? JSON.stringify(scenarios) : "", phase_start: start.value, phase_end: end.value })}`; };
  const add = () => {
    const s = { name: name.value || T("Eigenes Szenario {0}", own.length + 1) };
    if (number(market) !== null) s.market_pct = number(market);
    if (sector.value && number(sectorPct) !== null) s.sector_pct = { [sector.value]: number(sectorPct) };
    if (symbol.value && number(symbolPct) !== null) s.symbol_pct = { [symbol.value]: number(symbolPct) };
    if (currency.value && number(fxPct) !== null) s.fx_pct = { [currency.value]: number(fxPct) };
    if (Object.keys(s).length > 1) go([...own, s]);
  };
  return panel(T("Eigene Szenarien und freier Zeitraum"),
    el("div", { class: "head" }, name, market, sector, sectorPct, symbol, symbolPct, currency, fxPct,
      el("button", { class: "btn primary", type: "button", onclick: add }, T("Szenario hinzufügen")),
      own.length ? el("button", { class: "btn", type: "button", onclick: () => go([]) }, T("Eigene Szenarien entfernen")) : ""),
    el("div", { class: "head", style: "margin-top:8px" }, el("span", { class: "muted small" }, T("Freier historischer Zeitraum")), start, end,
      el("button", { class: "btn", type: "button", onclick: () => go(own) }, T("Zeitraum auswerten"))),
    el("p", { class: "muted small" }, T("Prozentwerte sind Kursänderungen (−99 bis +500). Mehrere Schocks eines Szenarios wirken zusammen, multiplikativ. Sektor- und Einzelwertschocks erreichen ETFs über ihre Bestandteile (Look-through); ein Bestandteil wird nur einmal geschockt. Währung: Änderung gegenüber EUR.")));
}

function scenarioBlock(vm, params) {
  return el("section", {},
    scenarioForm(vm, params),
    panel(T("Stressszenarien im Vergleich (Simulation)"), table(vm.scenarios, [2, 3, 4, 5], T("Kein Szenario berechnet")),
      el("p", { class: "muted small" }, T("Simulation auf den heutigen Beständen, Wert ohne Cash. Keine Prognose; Bestände, Transaktionen und Cash bleiben unverändert."))),
    panel(T("Wirkung je Position"), el("details", {}, el("summary", {}, T("{0} Positionswirkungen anzeigen", (vm.scenario_positions.rows || []).length)),
      table(vm.scenario_positions, [3, 4], T("Keine Positionswirkung")))),
    panel(T("Verschiebung der Aufteilung"), table(vm.scenario_allocation, [2, 3, 4], T("Keine Verschiebung"))),
    panel(T("Neue Befunde gegen die Depotstrategie"), table(vm.scenario_findings, [3, 4], T("Keine neuen Befunde"))));
}

function phaseBlock(vm) {
  return el("section", {},
    panel(T("Historische Stressphasen"), table(vm.phases, [], T("Keine Phase ausgewertet")),
      el("p", { class: "muted small" }, T("(a) zeigt die tatsächliche Entwicklung des damaligen Depots (zeitgewichtet, flussbereinigt). (b) wendet die damaligen Kursänderungen auf die heutigen Bestände an – nur für Positionen, deren Kurse den ganzen Zeitraum abdecken. Fehlende Historie wird benannt, nicht ersetzt."))),
    el("details", {}, el("summary", {}, T("Datenabdeckung je Phase und Position")), table(vm.phase_positions, [2], T("Keine Abdeckungsdaten"))));
}

export async function render(target, arg, name) {
  const params = new URLSearchParams((location.hash.split("?")[1]) || "");
  const data = await get(`/api/views/risk?${query({ scenarios: params.get("scenarios"), phase_start: params.get("phase_start"), phase_end: params.get("phase_end") })}`);
  const head = el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Risiko & Szenarien")),
    el("div", { class: "muted small" }, T("{0} · Stand {1} · Basiswährung {2} · Simulation, keine Prognose, keine Orderausführung", data && data.scope ? data.scope : DASH, data && data.as_of ? data.as_of : DASH, data && data.base_currency ? data.base_currency : DASH))));
  if (!data || data.available === false) {
    target.replaceChildren(head, el("div", { class: "note warning" }, data && data.error ? T("Risiko & Szenarien nicht verfügbar: {0}", data.error) : T("Risiko & Szenarien nicht verfügbar")),
      params.toString() ? el("p", {}, el("a", { href: "#/risk" }, T("Ohne eigene Szenarien und Zeitraum neu laden"))) : "");
    return;
  }
  target.replaceChildren(head, profileBlock(data), scenarioBlock(data, params), phaseBlock(data),
    data.notes && data.notes.length ? panel(T("Hinweise und Datenlücken"), notes(data.notes)) : "");
}
