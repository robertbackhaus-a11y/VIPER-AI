// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Portfolio construction: the composition of the chosen depot and up to three what-if variants side by side.
// Everything comes from the READ tool get_portfolio_construction; the page computes nothing, sorts no variant and never creates an order.

import { DASH, dataTable, el, eur, get, kv, loading, panel, pct, read, signed } from "./core.js";

const MAX_VARIANTS = 3;
const MAX_CHANGES = 10;
export const FINDINGS = {
  SECTOR_ABOVE_LIMIT: "Sektor über der Grenze",
  COMPANY_ABOVE_SINGLE_NAME_LIMIT: "Firma über der Einzelwertgrenze (inkl. ETF-Anteil)",
  SECTOR_WEIGHT_ABOVE_LIMIT: "Sektor über der Grenze",
  EFFECTIVE_COMPANY_ABOVE_LIMIT: "Firma über der Einzelwertgrenze (inkl. ETF-Anteil)",
  CORRELATION_CLUSTER_ABOVE_LIMIT: "Korrelationscluster über der Grenze",
  CASH_BELOW_RESERVE: "Cash unter der Mindestreserve",
  CASH_NEGATIVE: "Cash negativ",
  SWING_ALLOCATION_ABOVE_MAX: "Swing-Anteil über dem Zielband",
  SWING_ALLOCATION_BELOW_MIN: "Swing-Anteil unter dem Zielband",
  LONG_TERM_ALLOCATION_ABOVE_MAX: "Long-Term-Anteil über dem Zielband",
  LONG_TERM_ALLOCATION_BELOW_MIN: "Long-Term-Anteil unter dem Zielband",
};
const METRICS = [
  ["invested_value_eur", "Investiert", eur], ["cash_available_eur", "Cash", eur], ["cash_share_pct", "Cash-Anteil", pct], ["position_count", "Positionen", (v) => v ?? DASH],
  ["long_term_weight_pct", "Long-Term-Anteil", pct], ["swing_weight_pct", "Swing-Anteil", pct], ["top1_position_pct", "Größte Position", pct],
  ["top5_position_pct", "Größte 5 Positionen", pct], ["top1_company_pct", "Größte Firma (inkl. ETFs)", pct], ["top10_company_pct", "Größte 10 Firmen", pct],
  ["largest_sector_pct", "Größter Sektor", pct], ["largest_cluster_pct", "Größter Korrelationscluster", pct], ["finding_count", "Befunde", (v) => v ?? DASH],
];
const number = (v, digits = 1) => (typeof v === "number" && Number.isFinite(v) ? v.toLocaleString("de-DE", { maximumFractionDigits: digits }) : DASH);
export const finding = (f) => `${FINDINGS[f.code] || f.code}${f.subject && f.subject !== "allocation" ? `: ${f.subject}` : ""}` + (f.value_pct != null ? ` · ${pct(f.value_pct)}` : f.value_eur != null ? ` · ${eur(f.value_eur)}` : "")
  + (f.limit_pct != null ? ` (Grenze ${pct(f.limit_pct)})` : f.limit_eur != null ? ` (Grenze ${eur(f.limit_eur)})` : "");
const findingList = (items, empty) => (items && items.length ? el("ul", { class: "evidence" }, items.map((f) => el("li", {}, finding(f)))) : el("p", { class: "muted small" }, empty));
const kpi = (label, value, sub) => el("div", { class: "kpi" }, el("div", { class: "label" }, label), el("div", { class: "value" }, value), el("div", { class: "sub" }, sub || ""));
const band = (range) => (range ? `Zielband ${number(range[0], 0)}–${number(range[1], 0)} %` : "");

function composition(c) {
  const t = c.totals, a = c.allocation, k = c.concentration;
  const kpis = el("div", { class: "kpis" },
    kpi("Investiert", eur(t.invested_value_eur), `${t.position_count} Positionen`),
    kpi("Cash", eur(t.cash_available_eur), `Anteil ${pct(t.cash_share_pct)} · Reserve ${eur(t.minimum_cash_reserve_eur)}`),
    kpi("Long-Term", pct(a.long_term_weight_pct), band(a.targets_pct.long_term)),
    kpi("Swing", pct(a.swing_weight_pct), band(a.targets_pct.swing)));
  const sectors = dataTable(c.sectors.groups, [
    { key: "label", label: "Sektor", fmt: (v, r) => v || (r.kind === "unassigned" ? "nicht zugeordnet" : DASH) },
    { key: "weight_pct", label: "Anteil", num: true, fmt: (v) => pct(v) },
    { key: "etf_weight_pct", label: "davon ETF", num: true, fmt: (v) => pct(v) },
    { key: "guard_status", label: "Grenze", fmt: (v) => (v === "OVER_LIMIT" ? "über der Grenze" : v === "OK" ? "ok" : "nicht bewertet"),
      cls: (v) => (v === "OVER_LIMIT" ? "down" : "") },
  ], { sortKey: "weight_pct" });
  const companies = dataTable(k.largest_companies, [
    { key: "name", label: "Firma" }, { key: "direct_weight_pct", label: "direkt", num: true, fmt: (v) => pct(v) },
    { key: "etf_weight_pct", label: "über ETFs", num: true, fmt: (v) => pct(v) },
    { key: "effective_weight_pct", label: "effektiv", num: true, fmt: (v) => pct(v), cls: (v) => (k.single_name_limit_pct != null && v > k.single_name_limit_pct ? "down" : "") },
    { key: "etfs", label: "ETFs", fmt: (v) => (v || []).join(", ") || DASH },
  ], { sortKey: "effective_weight_pct" });
  const corr = c.correlation;
  const clusters = corr.clusters.length
    ? el("ul", { class: "evidence" }, corr.clusters.map((x) => el("li", { class: x.weight_pct > corr.limit_pct ? "down" : "" }, `${x.members.join(", ")}: ${pct(x.weight_pct)}`)))
    : el("p", { class: "muted small" }, "Keine Positionen korrelieren an oder über der Schwelle.");
  const overlap = c.etf_overlap.pairs.length
    ? dataTable(c.etf_overlap.pairs, [{ key: "a", label: "ETF" }, { key: "b", label: "ETF" }, { key: "overlap_pct", label: "Überschneidung", num: true, fmt: (v) => pct(v) },
      { key: "common_companies", label: "gemeinsame Firmen", num: true }], { sortKey: "overlap_pct" })
    : el("p", { class: "muted small" }, "Keine zwei ETFs mit verwertbaren Holdings im Depot.");
  const blocks = [kpis,
    el("div", { class: "grid cols-2", style: "margin-top:16px" },
      panel("Befunde", findingList(c.findings, "Keine Grenze überschritten."), el("p", { class: "muted small" }, "Ein Befund nennt eine bestehende Grenze und den Wert; er ist keine Empfehlung.")),
      panel("Konzentration", kv([["Größte Position", pct(k.positions.top1_pct)], ["Größte 5 Positionen", pct(k.positions.top5_pct)], ["Größte 10 Positionen", pct(k.positions.top10_pct)],
        ["Größte Firma (inkl. ETFs)", pct(k.companies.top1_pct)], ["Größte 5 Firmen", pct(k.companies.top5_pct)], ["Größte 10 Firmen", pct(k.companies.top10_pct)],
        ["Einzelwertgrenze", pct(k.single_name_limit_pct)], ["Basis", k.company_basis]]))),
    el("div", { class: "grid cols-2", style: "margin-top:16px" }, panel(`Sektoren (Grenze ${pct(c.sectors.limit_pct)})`, sectors), panel("Größte Firmen", companies)),
    el("div", { class: "grid cols-2", style: "margin-top:16px" },
      panel(`Korrelationscluster (r ≥ ${number(corr.threshold, 2)}, Grenze ${pct(corr.limit_pct)})`, clusters,
        el("p", { class: "muted small" }, `${corr.pairs_assessed} Paare bewertet, ${corr.pairs_unavailable} ohne ausreichende gemeinsame Historie (mindestens ${corr.min_common_days} Tage).`)),
      panel("ETF-Überschneidung", overlap, el("p", { class: "muted small" }, "Summe der kleineren Gewichte gemeinsamer Firmen, je Paar gehaltener ETFs.")))];
  if (c.holdings) {
    blocks.push(panel("Positionen: Qualität und Bewertung", dataTable(c.holdings, [
      { key: "symbol", label: "Wertpapier", fmt: (v, r) => el("span", {}, el("strong", {}, v || DASH), el("div", { class: "small muted" }, r.name || "")) },
      { key: "weight_pct", label: "Anteil", num: true, fmt: (v) => pct(v) }, { key: "strategy", label: "Strategie" }, { key: "sector", label: "Sektor", fmt: (v) => v || DASH },
      { key: "company_quality", label: "Unternehmensqualität", fmt: (v) => (v ? v.status : DASH), sort: (r) => r.company_quality && r.company_quality.status },
      { key: "valuation", label: "Bewertung", fmt: (v) => (v ? v.status : DASH), sort: (r) => r.valuation && r.valuation.status },
      { key: "pe", label: "KGV (TTM)", num: true, fmt: (v, r) => number(r.valuation && r.valuation.metrics.pe_ttm), sort: (r) => r.valuation && r.valuation.metrics.pe_ttm },
      { key: "fcf", label: "FCF-Rendite", num: true, fmt: (v, r) => pct(r.valuation && r.valuation.metrics.fcf_yield_pct), sort: (r) => r.valuation && r.valuation.metrics.fcf_yield_pct },
      { key: "margin", label: "Operative Marge", num: true, fmt: (v, r) => pct(r.company_quality && r.company_quality.metrics.operating_margin_pct),
        sort: (r) => r.company_quality && r.company_quality.metrics.operating_margin_pct },
    ], { sortKey: "weight_pct" })));
  }
  if ((c.warnings || []).length) {
    blocks.push(el("details", { class: "more" }, el("summary", {}, `Datenhinweise (${c.warnings.length})`), el("ul", { class: "evidence small" }, c.warnings.map((w) => el("li", {}, w)))));
  }
  return blocks;
}

function changeRow(securities, preset = {}) {
  const action = el("select", { "aria-label": "Art" }, [["buy", "Kauf"], ["sell", "Verkauf"], ["cash", "Cash ±"]].map(([v, l]) => el("option", { value: v }, l)));
  const security = el("select", { "aria-label": "Wertpapier" }, el("option", { value: "" }, "Wertpapier …"),
    securities.map((s) => el("option", { value: s.id }, `${s.symbol || s.id} · ${s.name || ""}`)));
  const amount = el("input", { type: "number", step: "any", placeholder: "Betrag €", "aria-label": "Betrag in Euro", style: "width:9em" });
  const quantity = el("input", { type: "number", step: "1", min: "0", placeholder: "Stück", "aria-label": "Stückzahl", style: "width:6em" });
  const strategy = el("select", { "aria-label": "Strategie" }, [["", "Strategie wie bisher"], ["long_term", "Long-Term"], ["swing", "Swing"]].map(([v, l]) => el("option", { value: v }, l)));
  const all = el("input", { type: "checkbox", "aria-label": "ganze Position" });
  const remove = el("button", { class: "btn", type: "button", title: "Zeile entfernen" }, "×");
  const row = el("div", { class: "wrap", style: "display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:4px 0" },
    action, security, amount, quantity, strategy, el("label", { class: "small" }, all, " ganze Position"), remove);
  const sync = () => {
    const kind = action.value;
    security.disabled = kind === "cash"; quantity.disabled = kind === "cash" || all.checked; strategy.disabled = kind !== "buy";
    all.disabled = kind !== "sell"; amount.disabled = kind === "sell" && all.checked;
  };
  action.onchange = sync; all.onchange = sync;
  if (preset.action) action.value = preset.action;
  if (preset.security_id) security.value = String(preset.security_id);
  sync();
  row.change = () => {
    const kind = action.value, out = { action: kind };
    if (kind !== "cash") out.security_id = security.value ? Number(security.value) : null;
    if (kind === "sell" && all.checked) out.all = true;
    else if (quantity.value && !quantity.disabled) out.quantity = Number(quantity.value);
    else if (amount.value) out.amount_eur = Number(amount.value);
    if (kind === "buy" && strategy.value) out.strategy = strategy.value;
    return out;
  };
  remove.onclick = () => row.remove();
  return row;
}

function variantEditor(securities, index, preset) {
  const name = el("input", { type: "text", value: `Variante ${index}`, "aria-label": "Name der Variante", style: "width:14em" });
  const rows = el("div");
  const add = (p) => { if (rows.children.length < MAX_CHANGES) rows.append(changeRow(securities, p)); };
  if (preset) add(preset);
  const box = el("div", { class: "panel", style: "margin:8px 0" }, el("div", { style: "display:flex;gap:8px;align-items:center" }, name,
    el("button", { class: "btn", type: "button", onclick: () => add() }, "Änderung hinzufügen")), rows);
  box.variant = () => ({ name: name.value || `Variante ${index}`, changes: [...rows.children].map((r) => r.change()) });
  return box;
}

const guardText = (g) => Object.entries(g || {}).filter(([, v]) => v && typeof v === "object" && v.status && !["OK", "NO_OTHER_POSITION"].includes(v.status))
  .map(([k, v]) => `${k}: ${v.reason || v.status}`).join(", ") || "ohne Befund";

function changeLine(x) {
  if (!x.applied) return el("li", { class: "down" }, `${x.index}. ${x.action} ${x.symbol || ""}: nicht angewendet (${x.reason})`);
  if (x.action === "cash") return el("li", {}, `${x.index}. Cash ${signed(x.amount_eur, (v) => eur(v))}`);
  if (x.action === "buy") return el("li", {}, `${x.index}. Kauf ${number(x.quantity, 0)} × ${x.symbol} zu ${eur(x.price_eur, 2)} = ${eur(x.value_eur)} (${x.strategy}); Prüfungen: ${guardText(x.guards)}`);
  return el("li", {}, `${x.index}. Verkauf ${number(x.quantity, 2)} × ${x.symbol}: brutto ${eur(x.gross_proceeds_eur)}, geschätzte Steuer ${eur(x.estimated_tax_eur)}, netto ${eur(x.net_proceeds_eur)}`);
}

function sectorShift(diff) {
  const moved = Object.entries(diff || {}).filter(([, v]) => Math.abs(v) >= 0.05).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  return moved.length ? el("ul", { class: "evidence small" }, moved.map(([k, v]) => el("li", {}, `${k}: ${signed(v, (x) => pct(x))}`)))
    : el("p", { class: "muted small" }, "Keine Verschiebung ab 0,05 Prozentpunkten.");
}

function comparison(data) {
  const scenarios = data.scenarios || [];
  const head = el("tr", {}, el("th", {}, "Kennzahl"), el("th", { class: "num" }, "Heute"), ...scenarios.map((s) => el("th", { class: "num" }, s.name)));
  const body = METRICS.map(([key, label, fmt]) => el("tr", {}, el("td", {}, label), el("td", { class: "num" }, fmt(data.metrics[key])),
    ...scenarios.map((s) => { const d = s.difference[key]; return el("td", { class: "num" }, fmt(s.metrics[key]), d && Math.abs(d) >= 0.05 ? el("div", { class: "small muted" }, signed(d, fmt)) : null); })));
  const table = panel("Vergleich (keine Rangfolge)", el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, head), el("tbody", {}, body))));
  const details = scenarios.map((s) => panel(s.name,
    el("h3", {}, "Änderungen"), el("ul", { class: "evidence" }, s.changes.map(changeLine)),
    el("div", { class: "grid cols-2" },
      el("div", {}, el("h3", {}, "Neue Befunde"), findingList(s.new_findings, "keine")),
      el("div", {}, el("h3", {}, "Entfallene Befunde"), findingList(s.resolved_findings, "keine"))),
    el("h3", {}, "Sektorverschiebung"), sectorShift(s.sector_difference_pct)));
  return [table, ...details];
}

export async function render(target, arg = "") {
  loading(target);
  const [data, list] = await Promise.all([read("get_portfolio_construction", { detail: true }), get("/api/intelligence/securities")]);
  const securities = Array.isArray(list) ? list : (list.securities || []);
  const preset = /^buy-(\d+)$/.test(arg) ? { action: "buy", security_id: Number(arg.slice(4)) } : null;
  const editors = el("div");
  const addVariant = (p) => { if (editors.children.length < MAX_VARIANTS) editors.append(variantEditor(securities, editors.children.length + 1, p)); };
  addVariant(preset);
  const results = el("div");
  const run = async () => {
    const variants = [...editors.children].map((e) => e.variant()).filter((v) => v.changes.length);
    if (!variants.length) { results.replaceChildren(el("div", { class: "note warning" }, "Bitte mindestens eine Änderung eintragen.")); return; }
    results.replaceChildren(el("div", { class: "loading" }, "Varianten werden gerechnet …"));
    try {
      const answer = await read("get_portfolio_construction", { variants, detail: false });
      if (answer.ok === false) throw new Error(answer.message || answer.error);
      results.replaceChildren(...comparison(answer));
    } catch (error) { results.replaceChildren(el("div", { class: "note error" }, `Fehler: ${error.message || error}`)); }
  };
  const body = data.ok === false ? [el("div", { class: "note error" }, `Zusammensetzung nicht verfügbar: ${data.message || data.error}`)] : composition(data);
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, "Portfolio-Konstruktion"),
      el("div", { class: "muted small" }, `${data.portfolio ? data.portfolio.name : ""} · Stand ${data.as_of || DASH}. Zusammensetzung und Was-wäre-wenn auf Grundlage der bestehenden Planungslogik. Simulation: keine Order, keine Buchung, keine Rangfolge.`))),
    ...body,
    panel("Was-wäre-wenn", el("p", { class: "muted small" }, "Bis drei Varianten mit je bis zehn Änderungen. Käufe in ganzen Stück zum aktuellen EUR-Kurs; Verkäufe netto nach der Steuerschätzung des Planers. Jeder Kauf wird mit den Sektor-, Korrelations- und Kapitalregeln des Planers geprüft; eine verletzte Regel ist ein Befund, keine Sperre."),
      editors, el("div", { style: "display:flex;gap:8px;margin-top:8px" },
        el("button", { class: "btn", type: "button", onclick: () => addVariant() }, "Variante hinzufügen"), el("button", { class: "btn primary", type: "button", onclick: run }, "Varianten vergleichen"))),
    results);
}
