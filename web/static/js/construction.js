// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Portfolio construction: the composition of the chosen depot and up to three what-if variants side by side.
// Everything comes from the READ tool get_portfolio_construction; the page computes nothing, sorts no variant and never creates an order.

import { DASH, dataTable, el, eur, get, kv, loading, LOCALE, panel, pct, read, signed, T } from "./core.js";

const MAX_VARIANTS = 3;
const MAX_CHANGES = 10;
export const FINDINGS = {
  SECTOR_ABOVE_LIMIT: T("Sektor über der Grenze"),
  COMPANY_ABOVE_SINGLE_NAME_LIMIT: T("Firma über der Einzelwertgrenze (inkl. ETF-Anteil)"),
  SECTOR_WEIGHT_ABOVE_LIMIT: T("Sektor über der Grenze"),
  EFFECTIVE_COMPANY_ABOVE_LIMIT: T("Firma über der Einzelwertgrenze (inkl. ETF-Anteil)"),
  CORRELATION_CLUSTER_ABOVE_LIMIT: T("Korrelationscluster über der Grenze"),
  CASH_BELOW_RESERVE: T("Cash unter der Mindestreserve"),
  CASH_NEGATIVE: T("Cash negativ"),
  SWING_ALLOCATION_ABOVE_MAX: T("Swing-Anteil über dem Zielband"),
  SWING_ALLOCATION_BELOW_MIN: T("Swing-Anteil unter dem Zielband"),
  LONG_TERM_ALLOCATION_ABOVE_MAX: T("Long-Term-Anteil über dem Zielband"),
  LONG_TERM_ALLOCATION_BELOW_MIN: T("Long-Term-Anteil unter dem Zielband"),
};
const METRICS = [
  ["invested_value_eur", T("Investiert"), eur], ["cash_available_eur", T("Cash"), eur], ["cash_share_pct", T("Cash-Anteil"), pct], ["position_count", T("Positionen"), (v) => v ?? DASH],
  ["long_term_weight_pct", T("Long-Term-Anteil"), pct], ["swing_weight_pct", T("Swing-Anteil"), pct], ["top1_position_pct", T("Größte Position"), pct],
  ["top5_position_pct", T("Größte 5 Positionen"), pct], ["top1_company_pct", T("Größte Firma (inkl. ETFs)"), pct], ["top10_company_pct", T("Größte 10 Firmen"), pct],
  ["largest_sector_pct", T("Größter Sektor"), pct], ["largest_cluster_pct", T("Größter Korrelationscluster"), pct], ["finding_count", T("Befunde"), (v) => v ?? DASH],
];
const number = (v, digits = 1) => (typeof v === "number" && Number.isFinite(v) ? v.toLocaleString(LOCALE, { maximumFractionDigits: digits }) : DASH);
export const finding = (f) => `${FINDINGS[f.code] || f.code}${f.subject && f.subject !== "allocation" ? `: ${f.subject}` : ""}` + (f.value_pct != null ? ` · ${pct(f.value_pct)}` : f.value_eur != null ? ` · ${eur(f.value_eur)}` : "")
  + (f.limit_pct != null ? T(" (Grenze {0})", pct(f.limit_pct)) : f.limit_eur != null ? T(" (Grenze {0})", eur(f.limit_eur)) : "");
const findingList = (items, empty) => (items && items.length ? el("ul", { class: "evidence" }, items.map((f) => el("li", {}, finding(f)))) : el("p", { class: "muted small" }, empty));
const kpi = (label, value, sub) => el("div", { class: "kpi" }, el("div", { class: "label" }, label), el("div", { class: "value" }, value), el("div", { class: "sub" }, sub || ""));
const band = (range) => (range ? T("Zielband {0}–{1} %", number(range[0], 0), number(range[1], 0)) : "");

function composition(c) {
  const t = c.totals, a = c.allocation, k = c.concentration;
  const kpis = el("div", { class: "kpis" },
    kpi(T("Investiert"), eur(t.invested_value_eur), T("{0} Positionen", t.position_count)),
    kpi(T("Cash"), eur(t.cash_available_eur), T("Anteil {0} · Reserve {1}", pct(t.cash_share_pct), eur(t.minimum_cash_reserve_eur))),
    kpi(T("Long-Term"), pct(a.long_term_weight_pct), band(a.targets_pct.long_term)),
    kpi(T("Swing"), pct(a.swing_weight_pct), band(a.targets_pct.swing)));
  const sectors = dataTable(c.sectors.groups, [
    { key: "label", label: T("Sektor"), fmt: (v, r) => v || (r.kind === "unassigned" ? T("nicht zugeordnet") : DASH) },
    { key: "weight_pct", label: T("Anteil"), num: true, fmt: (v) => pct(v) },
    { key: "etf_weight_pct", label: T("davon ETF"), num: true, fmt: (v) => pct(v) },
    { key: "guard_status", label: T("Grenze"), fmt: (v) => (v === "OVER_LIMIT" ? T("über der Grenze") : v === "OK" ? "ok" : T("nicht bewertet")),
      cls: (v) => (v === "OVER_LIMIT" ? "down" : "") },
  ], { sortKey: "weight_pct" });
  const companies = dataTable(k.largest_companies, [
    { key: "name", label: T("Firma") }, { key: "direct_weight_pct", label: T("direkt"), num: true, fmt: (v) => pct(v) },
    { key: "etf_weight_pct", label: T("über ETFs"), num: true, fmt: (v) => pct(v) },
    { key: "effective_weight_pct", label: T("effektiv"), num: true, fmt: (v) => pct(v), cls: (v) => (k.single_name_limit_pct != null && v > k.single_name_limit_pct ? "down" : "") },
    { key: "etfs", label: T("ETFs"), fmt: (v) => (v || []).join(", ") || DASH },
  ], { sortKey: "effective_weight_pct" });
  const corr = c.correlation;
  const clusters = corr.clusters.length
    ? el("ul", { class: "evidence" }, corr.clusters.map((x) => el("li", { class: x.weight_pct > corr.limit_pct ? "down" : "" }, `${x.members.join(", ")}: ${pct(x.weight_pct)}`)))
    : el("p", { class: "muted small" }, T("Keine Positionen korrelieren an oder über der Schwelle."));
  const overlap = c.etf_overlap.pairs.length
    ? dataTable(c.etf_overlap.pairs, [{ key: "a", label: "ETF" }, { key: "b", label: "ETF" }, { key: "overlap_pct", label: T("Überschneidung"), num: true, fmt: (v) => pct(v) },
      { key: "common_companies", label: T("gemeinsame Firmen"), num: true }], { sortKey: "overlap_pct" })
    : el("p", { class: "muted small" }, T("Keine zwei ETFs mit verwertbaren Holdings im Depot."));
  const blocks = [kpis,
    el("div", { class: "grid cols-2", style: "margin-top:16px" },
      panel(T("Befunde"), findingList(c.findings, T("Keine Grenze überschritten.")), el("p", { class: "muted small" }, T("Ein Befund nennt eine bestehende Grenze und den Wert; er ist keine Empfehlung."))),
      panel(T("Konzentration"), kv([[T("Größte Position"), pct(k.positions.top1_pct)], [T("Größte 5 Positionen"), pct(k.positions.top5_pct)], [T("Größte 10 Positionen"), pct(k.positions.top10_pct)],
        [T("Größte Firma (inkl. ETFs)"), pct(k.companies.top1_pct)], [T("Größte 5 Firmen"), pct(k.companies.top5_pct)], [T("Größte 10 Firmen"), pct(k.companies.top10_pct)],
        [T("Einzelwertgrenze"), pct(k.single_name_limit_pct)], [T("Basis"), k.company_basis]]))),
    el("div", { class: "grid cols-2", style: "margin-top:16px" }, panel(T("Sektoren (Grenze {0})", pct(c.sectors.limit_pct)), sectors), panel(T("Größte Firmen"), companies)),
    el("div", { class: "grid cols-2", style: "margin-top:16px" },
      panel(T("Korrelationscluster (r ≥ {0}, Grenze {1})", number(corr.threshold, 2), pct(corr.limit_pct)), clusters,
        el("p", { class: "muted small" }, T("{0} Paare bewertet, {1} ohne ausreichende gemeinsame Historie (mindestens {2} Tage).", corr.pairs_assessed, corr.pairs_unavailable, corr.min_common_days))),
      panel(T("ETF-Überschneidung"), overlap, el("p", { class: "muted small" }, T("Summe der kleineren Gewichte gemeinsamer Firmen, je Paar gehaltener ETFs."))))];
  if (c.holdings) {
    blocks.push(panel(T("Positionen: Qualität und Bewertung"), dataTable(c.holdings, [
      { key: "symbol", label: T("Wertpapier"), fmt: (v, r) => el("span", {}, el("strong", {}, v || DASH), el("div", { class: "small muted" }, r.name || "")) },
      { key: "weight_pct", label: T("Anteil"), num: true, fmt: (v) => pct(v) }, { key: "strategy", label: T("Strategie") }, { key: "sector", label: T("Sektor"), fmt: (v) => v || DASH },
      { key: "company_quality", label: T("Unternehmensqualität"), fmt: (v) => (v ? v.status : DASH), sort: (r) => r.company_quality && r.company_quality.status },
      { key: "valuation", label: T("Bewertung"), fmt: (v) => (v ? v.status : DASH), sort: (r) => r.valuation && r.valuation.status },
      { key: "pe", label: T("KGV (TTM)"), num: true, fmt: (v, r) => number(r.valuation && r.valuation.metrics.pe_ttm), sort: (r) => r.valuation && r.valuation.metrics.pe_ttm },
      { key: "fcf", label: T("FCF-Rendite"), num: true, fmt: (v, r) => pct(r.valuation && r.valuation.metrics.fcf_yield_pct), sort: (r) => r.valuation && r.valuation.metrics.fcf_yield_pct },
      { key: "margin", label: T("Operative Marge"), num: true, fmt: (v, r) => pct(r.company_quality && r.company_quality.metrics.operating_margin_pct),
        sort: (r) => r.company_quality && r.company_quality.metrics.operating_margin_pct },
    ], { sortKey: "weight_pct" })));
  }
  if ((c.warnings || []).length) {
    blocks.push(el("details", { class: "more" }, el("summary", {}, T("Datenhinweise ({0})", c.warnings.length)), el("ul", { class: "evidence small" }, c.warnings.map((w) => el("li", {}, w)))));
  }
  return blocks;
}

function changeRow(securities, preset = {}) {
  const action = el("select", { "aria-label": T("Art") }, [["buy", T("Kauf")], ["sell", T("Verkauf")], ["cash", T("Cash ±")]].map(([v, l]) => el("option", { value: v }, l)));
  const security = el("select", { "aria-label": T("Wertpapier") }, el("option", { value: "" }, T("Wertpapier …")),
    securities.map((s) => el("option", { value: s.id }, `${s.symbol || s.id} · ${s.name || ""}`)));
  const amount = el("input", { type: "number", step: "any", placeholder: T("Betrag €"), "aria-label": T("Betrag in Euro"), style: "width:9em" });
  const quantity = el("input", { type: "number", step: "1", min: "0", placeholder: T("Stück"), "aria-label": T("Stückzahl"), style: "width:6em" });
  const strategy = el("select", { "aria-label": T("Strategie") }, [["", T("Strategie wie bisher")], ["long_term", T("Long-Term")], ["swing", T("Swing")]].map(([v, l]) => el("option", { value: v }, l)));
  const all = el("input", { type: "checkbox", "aria-label": T("ganze Position") });
  const remove = el("button", { class: "btn", type: "button", title: T("Zeile entfernen") }, "×");
  const row = el("div", { class: "wrap", style: "display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:4px 0" },
    action, security, amount, quantity, strategy, el("label", { class: "small" }, all, T(" ganze Position")), remove);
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
  const name = el("input", { type: "text", value: `Variante ${index}`, "aria-label": T("Name der Variante"), style: "width:14em" });
  const rows = el("div");
  const add = (p) => { if (rows.children.length < MAX_CHANGES) rows.append(changeRow(securities, p)); };
  if (preset) add(preset);
  const box = el("div", { class: "panel", style: "margin:8px 0" }, el("div", { style: "display:flex;gap:8px;align-items:center" }, name,
    el("button", { class: "btn", type: "button", onclick: () => add() }, T("Änderung hinzufügen"))), rows);
  box.variant = () => ({ name: name.value || T("Variante {0}", index), changes: [...rows.children].map((r) => r.change()) });
  return box;
}

const guardText = (g) => Object.entries(g || {}).filter(([, v]) => v && typeof v === "object" && v.status && !["OK", "NO_OTHER_POSITION"].includes(v.status))
  .map(([k, v]) => `${k}: ${v.reason || v.status}`).join(", ") || T("ohne Befund");

function changeLine(x) {
  if (!x.applied) return el("li", { class: "down" }, T("{0}. {1} {2}: nicht angewendet ({3})", x.index, x.action, x.symbol || "", x.reason));
  if (x.action === "cash") return el("li", {}, T("{0}. Cash {1}", x.index, signed(x.amount_eur, (v) => eur(v))));
  if (x.action === "buy") return el("li", {}, T("{0}. Kauf {1} × {2} zu {3} = {4} ({5}); Prüfungen: {6}", x.index, number(x.quantity, 0), x.symbol, eur(x.price_eur, 2), eur(x.value_eur), x.strategy, guardText(x.guards)));
  return el("li", {}, T("{0}. Verkauf {1} × {2}: brutto {3}, geschätzte Steuer {4}, netto {5}", x.index, number(x.quantity, 2), x.symbol, eur(x.gross_proceeds_eur), eur(x.estimated_tax_eur), eur(x.net_proceeds_eur)));
}

function sectorShift(diff) {
  const moved = Object.entries(diff || {}).filter(([, v]) => Math.abs(v) >= 0.05).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  return moved.length ? el("ul", { class: "evidence small" }, moved.map(([k, v]) => el("li", {}, `${k}: ${signed(v, (x) => pct(x))}`)))
    : el("p", { class: "muted small" }, T("Keine Verschiebung ab 0,05 Prozentpunkten."));
}

function comparison(data) {
  const scenarios = data.scenarios || [];
  const head = el("tr", {}, el("th", {}, T("Kennzahl")), el("th", { class: "num" }, T("Heute")), ...scenarios.map((s) => el("th", { class: "num" }, s.name)));
  const body = METRICS.map(([key, label, fmt]) => el("tr", {}, el("td", {}, label), el("td", { class: "num" }, fmt(data.metrics[key])),
    ...scenarios.map((s) => { const d = s.difference[key]; return el("td", { class: "num" }, fmt(s.metrics[key]), d && Math.abs(d) >= 0.05 ? el("div", { class: "small muted" }, signed(d, fmt)) : null); })));
  const table = panel(T("Vergleich (keine Rangfolge)"), el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, head), el("tbody", {}, body))));
  const details = scenarios.map((s) => panel(s.name,
    el("h3", {}, T("Änderungen")), el("ul", { class: "evidence" }, s.changes.map(changeLine)),
    el("div", { class: "grid cols-2" },
      el("div", {}, el("h3", {}, T("Neue Befunde")), findingList(s.new_findings, T("keine"))),
      el("div", {}, el("h3", {}, T("Entfallene Befunde")), findingList(s.resolved_findings, T("keine")))),
    el("h3", {}, T("Sektorverschiebung")), sectorShift(s.sector_difference_pct)));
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
    if (!variants.length) { results.replaceChildren(el("div", { class: "note warning" }, T("Bitte mindestens eine Änderung eintragen."))); return; }
    results.replaceChildren(el("div", { class: "loading" }, T("Varianten werden gerechnet …")));
    try {
      const answer = await read("get_portfolio_construction", { variants, detail: false });
      if (answer.ok === false) throw new Error(answer.message || answer.error);
      results.replaceChildren(...comparison(answer));
    } catch (error) { results.replaceChildren(el("div", { class: "note error" }, T("Fehler: {0}", error.message || error))); }
  };
  const body = data.ok === false ? [el("div", { class: "note error" }, T("Zusammensetzung nicht verfügbar: {0}", data.message || data.error))] : composition(data);
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Portfolio-Konstruktion")),
      el("div", { class: "muted small" }, T("{0} · Stand {1}. Zusammensetzung und Was-wäre-wenn auf Grundlage der bestehenden Planungslogik. Simulation: keine Order, keine Buchung, keine Rangfolge.", data.portfolio ? data.portfolio.name : "", data.as_of || DASH)))),
    ...body,
    panel(T("Was-wäre-wenn"), el("p", { class: "muted small" }, T("Bis drei Varianten mit je bis zehn Änderungen. Käufe in ganzen Stück zum aktuellen EUR-Kurs; Verkäufe netto nach der Steuerschätzung des Planers. Jeder Kauf wird mit den Sektor-, Korrelations- und Kapitalregeln des Planers geprüft; eine verletzte Regel ist ein Befund, keine Sperre.")),
      editors, el("div", { style: "display:flex;gap:8px;margin-top:8px" },
        el("button", { class: "btn", type: "button", onclick: () => addVariant() }, T("Variante hinzufügen")), el("button", { class: "btn primary", type: "button", onclick: run }, T("Varianten vergleichen")))),
    results);
}
