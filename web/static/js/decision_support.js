// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Read-only comparison: it displays existing facts in separate lenses and never sorts or scores them.

import { DASH, el, eur, get, kv, loading, LOCALE, panel, pct, read, T } from "./core.js";

const quality = (q) => (q && q.status ? String(q.status).replaceAll("_", " ") : DASH);
const number = (value, digits = 2) => (typeof value === "number" && Number.isFinite(value) ? value.toLocaleString(LOCALE, { maximumFractionDigits: digits }) : DASH);
const multiples = (metrics = {}) => [
  [T("KGV (TTM)"), number(metrics.pe_ttm)], [T("KUV (TTM)"), number(metrics.ps_ttm)], ["KBV", number(metrics.pb)],
  [T("EV/Umsatz"), number(metrics.ev_revenue)], [T("EV/EBITDA"), number(metrics.ev_ebitda)], [T("P/FCF"), number(metrics.p_fcf)], [T("FCF-Rendite"), pct(metrics.fcf_yield_pct)],
];
const fundamentals = (metrics = {}) => [
  [T("Umsatzwachstum"), pct(metrics.revenue_yoy_growth_pct)], [T("Nettogewinnwachstum"), pct(metrics.net_income_yoy_growth_pct)],
  [T("Bruttomarge"), pct(metrics.gross_margin_pct)], [T("Operative Marge"), pct(metrics.operating_margin_pct)], [T("Nettomarge"), pct(metrics.net_margin_pct)],
  [T("FCF-Marge"), pct(metrics.fcf_margin_pct)], [T("Nettofinanzverschuldung"), number(metrics.net_debt)], [T("Cash Conversion"), pct(metrics.cash_conversion_pct)],
  ["ROE", pct(metrics.roe_pct)], [T("Aktienanzahl"), number(metrics.shares_outstanding, 0)], [T("Veränderung Aktienanzahl"), pct(metrics.shares_change_pct)],
];

function comparison(items) {
  const body = el("tbody", {}, items.map((item) => {
    const q = item.company_quality || {}, v = item.valuation || {}, p = item.portfolio_fit || {}, e = item.engine_action || {};
    return el("tr", {},
      el("td", {}, el("strong", {}, item.symbol || `#${item.security_id}`), el("div", { class: "small muted" }, item.name || DASH)),
      el("td", {}, quality(q.quality), el("div", { class: "small muted" }, q.period_end || T("keine Periode"))),
      el("td", {}, quality(v.quality), el("div", { class: "small muted" }, v.metrics_as_of ? T("Kurs: {0}", v.metrics_as_of) : T("keine Multiples"))),
      el("td", {}, p.held ? T("Gehalten · {0}", pct(p.weight_pct)) : T("Nicht gehalten"), el("div", { class: "small muted" }, p.strategy || DASH)),
      el("td", {}, e.action || DASH, el("div", { class: "small muted" }, T("Konfidenz: {0}", number(e.confidence)))));
  }));
  return el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, [T("Wertpapier"), T("Unternehmensqualität"), T("Bewertung"), T("Portfolio-Eignung"), T("Engine-Aktion")].map((x) => el("th", {}, x)))), body));
}

function itemPanels(item) {
  const q = item.company_quality || {}, v = item.valuation || {}, p = item.portfolio_fit || {}, e = item.engine_action || {};
  const history = q.historical_periods || [];
  return el("section", { class: "panel" }, el("h2", {}, `${item.symbol || item.security_id} · ${item.name || ""}`),
    el("div", { class: "grid cols-3" },
      panel(T("Unternehmensqualität"), kv([[T("Datenstatus"), quality(q.quality)], [T("Periode"), q.period_end || DASH], [T("Quelle"), q.source || DASH], [T("Veröffentlichung"), q.publication_date || DASH], ...fundamentals(q.metrics)]),
        (q.trend_findings || []).length ? el("details", { class: "more" }, el("summary", {}, T("Historische Trendbefunde")), el("ul", { class: "evidence" }, q.trend_findings.map((x) => el("li", {}, x)))) : null,
        history.length ? el("p", { class: "small muted" }, T("{0} historische Perioden verfügbar.", history.length)) : el("p", { class: "small muted" }, T("Keine historischen Perioden verfügbar."))),
      panel(T("Bewertung"), kv([[T("Datenstatus"), quality(v.quality)], [T("Quelle"), v.source || DASH], [T("Kurs-Stichtag"), v.metrics_as_of || DASH], [T("TTM bis"), v.ttm_period_end || DASH], ...multiples(v.metrics)]),
        (v.historical_multiples || []).length ? el("p", { class: "small muted" }, T("{0} historische Multiple-Stichtage verfügbar.", v.historical_multiples.length)) : el("p", { class: "small muted" }, T("Keine historischen Multiple-Stichtage verfügbar."))),
      panel(T("Portfolio-Eignung"), kv([[T("Gehalten"), p.held ? T("ja") : T("nein")], [T("Strategie"), p.strategy || DASH], [T("Marktwert"), eur(p.market_value_eur)], [T("Depotanteil"), pct(p.weight_pct)], [T("Long-Term-Anteil"), pct(p.long_term_weight_pct)], [T("Allokationsstatus"), quality(p.allocation_quality)], [T("Guardrails"), (p.allocation_guardrails || []).join(", ") || DASH], [T("Sektor/Korrelation"), (p.sector_correlation_projection || {}).status || DASH]]),
        el("p", { class: "small muted" }, (p.sector_correlation_projection || {}).reason || ""),
        el("a", { class: "btn", href: `#/construction/buy-${item.security_id}` }, T("Kauf als Szenario prüfen"))),
    ),
    panel(T("Bestehende Engine-Aktion"), kv([[T("Aktion"), e.action || DASH], [T("Konfidenz"), number(e.confidence)], [T("Gründe"), (e.reasons || []).join(", ") || DASH], [T("Risiken"), (e.risks || []).join(", ") || DASH], [T("Datenlücken"), (e.blocking_data_gaps || []).join(", ") || DASH]]),
      el("p", { class: "small muted" }, T("Diese technische Engine-Aktion bleibt von der langfristigen Vergleichsdarstellung getrennt."))));
}

export async function render(target) {
  loading(target);
  const securities = await get("/api/intelligence/securities");
  const options = Array.isArray(securities) ? securities : (securities.securities || []);
  const select = el("select", { multiple: true, size: Math.min(12, Math.max(5, options.length)), "aria-label": T("Wertpapiere für den Vergleich") },
    options.map((s) => el("option", { value: s.id }, `${s.symbol || s.id} · ${s.name || ""}`)));
  const results = el("div");
  const message = el("div");
  const run = async () => {
    const ids = [...select.selectedOptions].map((option) => Number(option.value));
    if (ids.length < 2 || ids.length > 5) { message.replaceChildren(el("div", { class: "note warning" }, T("Bitte zwei bis fünf Wertpapiere auswählen."))); return; }
    message.replaceChildren(el("div", { class: "loading" }, T("Vergleich wird aus bestehenden Analysen zusammengestellt …")));
    try {
      const response = await read("get_investment_decision_support", { security_ids: ids });
      const data = response.result || response;
      message.replaceChildren(el("div", { class: "note" }, data.notice || ""));
      results.replaceChildren(comparison(data.items || []), ...(data.items || []).map(itemPanels));
    } catch (error) { message.replaceChildren(el("div", { class: "note error" }, T("Fehler: {0}", error.message || error))); }
  };
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Entscheidungsunterstützung")), el("div", { class: "muted small" }, T("Vergleich bestehender Fakten für langfristige Investments. Keine Rangfolge, kein Gesamtscore und keine automatische Empfehlung.")))),
    panel(T("Wertpapiere vergleichen"), el("p", { class: "muted small" }, T("Zwei bis fünf Wertpapiere in eigener Reihenfolge auswählen. Unternehmensqualität, Bewertung, Portfolio-Eignung und die vorhandene Engine-Aktion bleiben getrennt.")), select,
      el("div", { style: "margin-top:12px" }, el("button", { onclick: run }, T("Vergleich anzeigen")))), message, results);
}
