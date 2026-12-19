// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Read-only comparison: it displays existing facts in separate lenses and never sorts or scores them.

import { DASH, el, eur, get, kv, loading, panel, pct, read } from "./core.js";

const quality = (q) => (q && q.status ? String(q.status).replaceAll("_", " ") : DASH);
const number = (value, digits = 2) => (typeof value === "number" && Number.isFinite(value) ? value.toLocaleString("de-DE", { maximumFractionDigits: digits }) : DASH);
const multiples = (metrics = {}) => [
  ["KGV (TTM)", number(metrics.pe_ttm)], ["KUV (TTM)", number(metrics.ps_ttm)], ["KBV", number(metrics.pb)],
  ["EV/Umsatz", number(metrics.ev_revenue)], ["EV/EBITDA", number(metrics.ev_ebitda)], ["P/FCF", number(metrics.p_fcf)], ["FCF-Rendite", pct(metrics.fcf_yield_pct)],
];
const fundamentals = (metrics = {}) => [
  ["Umsatzwachstum", pct(metrics.revenue_yoy_growth_pct)], ["Nettogewinnwachstum", pct(metrics.net_income_yoy_growth_pct)],
  ["Bruttomarge", pct(metrics.gross_margin_pct)], ["Operative Marge", pct(metrics.operating_margin_pct)], ["Nettomarge", pct(metrics.net_margin_pct)],
  ["FCF-Marge", pct(metrics.fcf_margin_pct)], ["Nettofinanzverschuldung", number(metrics.net_debt)], ["Cash Conversion", pct(metrics.cash_conversion_pct)],
  ["ROE", pct(metrics.roe_pct)], ["Aktienanzahl", number(metrics.shares_outstanding, 0)], ["Veränderung Aktienanzahl", pct(metrics.shares_change_pct)],
];

function comparison(items) {
  const body = el("tbody", {}, items.map((item) => {
    const q = item.company_quality || {}, v = item.valuation || {}, p = item.portfolio_fit || {}, e = item.engine_action || {};
    return el("tr", {},
      el("td", {}, el("strong", {}, item.symbol || `#${item.security_id}`), el("div", { class: "small muted" }, item.name || DASH)),
      el("td", {}, quality(q.quality), el("div", { class: "small muted" }, q.period_end || "keine Periode")),
      el("td", {}, quality(v.quality), el("div", { class: "small muted" }, v.metrics_as_of ? `Kurs: ${v.metrics_as_of}` : "keine Multiples")),
      el("td", {}, p.held ? `Gehalten · ${pct(p.weight_pct)}` : "Nicht gehalten", el("div", { class: "small muted" }, p.strategy || DASH)),
      el("td", {}, e.action || DASH, el("div", { class: "small muted" }, `Konfidenz: ${number(e.confidence)}`)));
  }));
  return el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, ["Wertpapier", "Unternehmensqualität", "Bewertung", "Portfolio-Eignung", "Engine-Aktion"].map((x) => el("th", {}, x)))), body));
}

function itemPanels(item) {
  const q = item.company_quality || {}, v = item.valuation || {}, p = item.portfolio_fit || {}, e = item.engine_action || {};
  const history = q.historical_periods || [];
  return el("section", { class: "panel" }, el("h2", {}, `${item.symbol || item.security_id} · ${item.name || ""}`),
    el("div", { class: "grid cols-3" },
      panel("Unternehmensqualität", kv([["Datenstatus", quality(q.quality)], ["Periode", q.period_end || DASH], ["Quelle", q.source || DASH], ["Veröffentlichung", q.publication_date || DASH], ...fundamentals(q.metrics)]),
        (q.trend_findings || []).length ? el("details", { class: "more" }, el("summary", {}, "Historische Trendbefunde"), el("ul", { class: "evidence" }, q.trend_findings.map((x) => el("li", {}, x)))) : null,
        history.length ? el("p", { class: "small muted" }, `${history.length} historische Perioden verfügbar.`) : el("p", { class: "small muted" }, "Keine historischen Perioden verfügbar.")),
      panel("Bewertung", kv([["Datenstatus", quality(v.quality)], ["Quelle", v.source || DASH], ["Kurs-Stichtag", v.metrics_as_of || DASH], ["TTM bis", v.ttm_period_end || DASH], ...multiples(v.metrics)]),
        (v.historical_multiples || []).length ? el("p", { class: "small muted" }, `${v.historical_multiples.length} historische Multiple-Stichtage verfügbar.`) : el("p", { class: "small muted" }, "Keine historischen Multiple-Stichtage verfügbar.")),
      panel("Portfolio-Eignung", kv([["Gehalten", p.held ? "ja" : "nein"], ["Strategie", p.strategy || DASH], ["Marktwert", eur(p.market_value_eur)], ["Depotanteil", pct(p.weight_pct)], ["Long-Term-Anteil", pct(p.long_term_weight_pct)], ["Allokationsstatus", quality(p.allocation_quality)], ["Guardrails", (p.allocation_guardrails || []).join(", ") || DASH], ["Sektor/Korrelation", (p.sector_correlation_projection || {}).status || DASH]]),
        el("p", { class: "small muted" }, (p.sector_correlation_projection || {}).reason || ""),
        el("a", { class: "btn", href: `#/construction/buy-${item.security_id}` }, "Kauf als Szenario prüfen")),
    ),
    panel("Bestehende Engine-Aktion", kv([["Aktion", e.action || DASH], ["Konfidenz", number(e.confidence)], ["Gründe", (e.reasons || []).join(", ") || DASH], ["Risiken", (e.risks || []).join(", ") || DASH], ["Datenlücken", (e.blocking_data_gaps || []).join(", ") || DASH]]),
      el("p", { class: "small muted" }, "Diese technische Engine-Aktion bleibt von der langfristigen Vergleichsdarstellung getrennt.")));
}

export async function render(target) {
  loading(target);
  const securities = await get("/api/intelligence/securities");
  const options = Array.isArray(securities) ? securities : (securities.securities || []);
  const select = el("select", { multiple: true, size: Math.min(12, Math.max(5, options.length)), "aria-label": "Wertpapiere für den Vergleich" },
    options.map((s) => el("option", { value: s.id }, `${s.symbol || s.id} · ${s.name || ""}`)));
  const results = el("div");
  const message = el("div");
  const run = async () => {
    const ids = [...select.selectedOptions].map((option) => Number(option.value));
    if (ids.length < 2 || ids.length > 5) { message.replaceChildren(el("div", { class: "note warning" }, "Bitte zwei bis fünf Wertpapiere auswählen.")); return; }
    message.replaceChildren(el("div", { class: "loading" }, "Vergleich wird aus bestehenden Analysen zusammengestellt …"));
    try {
      const response = await read("get_investment_decision_support", { security_ids: ids });
      const data = response.result || response;
      message.replaceChildren(el("div", { class: "note" }, data.notice || ""));
      results.replaceChildren(comparison(data.items || []), ...(data.items || []).map(itemPanels));
    } catch (error) { message.replaceChildren(el("div", { class: "note error" }, `Fehler: ${error.message || error}`)); }
  };
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, "Entscheidungsunterstützung"), el("div", { class: "muted small" }, "Vergleich bestehender Fakten für langfristige Investments. Keine Rangfolge, kein Gesamtscore und keine automatische Empfehlung."))),
    panel("Wertpapiere vergleichen", el("p", { class: "muted small" }, "Zwei bis fünf Wertpapiere in eigener Reihenfolge auswählen. Unternehmensqualität, Bewertung, Portfolio-Eignung und die vorhandene Engine-Aktion bleiben getrennt."), select,
      el("div", { style: "margin-top:12px" }, el("button", { onclick: run }, "Vergleich anzeigen"))), message, results);
}
