// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Investment review: the blocks of the review view, composed from the existing review modules.
// Everything comes from the READ tool get_investment_review_cockpit; this page computes nothing, scores nothing and starts no analysis.

import { DASH, dataTable, el, eur, get, notes, panel, pct, signed, tone } from "./core.js";
import { strategyPanel } from "./strategy.js";

const number = (v, digits = 1) => (typeof v === "number" && Number.isFinite(v) ? v.toLocaleString("de-DE", { maximumFractionDigits: digits }) : DASH);
const money = (v) => (typeof v === "number" && Number.isFinite(v) ? eur(v) : DASH);
const percent = (v) => (typeof v === "number" && Number.isFinite(v) ? pct(v) : DASH);
// Verlinkung auf die ursprüngliche Intelligence-Analyse: #/analysis/<case_id> (wie in intelligence.js).
const caseLink = (caseId) => (caseId == null ? DASH : el("a", { href: `#/analysis/${caseId}` }, `Fall ${caseId}`));
const link = (row) => (row && row.case_id != null ? el("a", { href: `#/analysis/${row.case_id}` }, row.symbol || row.name || String(row.case_id)) : (row && row.security_id != null ? el("a", { href: `#/intelligence` }, row.symbol || row.name || String(row.security_id)) : DASH));
const tag = (value) => (value == null || value === "" ? DASH : el("span", { class: "chip" }, String(value)));
const list = (items, empty) => (items && items.length ? notes(items) : el("p", { class: "muted small" }, empty));
const kpi = (label, value, sub) => el("div", { class: "kpi" }, el("div", { class: "label" }, label), el("div", { class: "value" }, value), el("div", { class: "sub" }, sub || ""));
const countRow = (counts) => {
  const keys = Object.keys(counts || {});
  if (!keys.length) return DASH;
  const chips = [];
  for (const k of keys) {
    const value = counts[k];
    if (value && typeof value === "object") {
      const inner = Object.keys(value);
      chips.push(el("span", { class: "chip" }, inner.length ? `${k}: ${inner.map((s) => `${s} ${value[s]}`).join(", ")}` : `${k}: 0`));
    } else {
      chips.push(el("span", { class: "chip" }, `${k}: ${value}`));
    }
  }
  return el("span", { class: "chip-row" }, ...chips);
};

// An opening holding (takeover without the earlier history) is named as such: the history and the result start at the takeover day.
const firstDecision = (v, r) => {
  const text = v && v.date ? `${v.date} · ${v.kind || ""}` : DASH;
  const o = r && r.opening_takeover;
  if (!o) return text;
  return el("span", { title: "Historie vor dem Übernahmestichtag nicht erfasst" },
    `Anfangsbestand ${o.takeover_date}${o.original_purchase_date ? ` (Kauf ${o.original_purchase_date})` : ""} · Historie begrenzt`, v && v.date ? el("br") : null, v && v.date ? text : null);
};

// Block 1: the reconstructed historical investment decisions (IR02) - recommendation and transaction stay separate.
function decisionBlock(rows) {
  const table = dataTable(rows, [
    { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
    { key: "portfolio", label: "Depot" },
    { key: "state", label: "Zustand", fmt: (v) => tag(v) },
    { key: "shares", label: "Stück", fmt: (v) => number(v, 2) },
    { key: "first_decision", label: "Erste Entscheidung", fmt: firstDecision },
    { key: "thesis", label: "These", fmt: (v) => (v && v.case_id != null ? el("span", {}, caseLink(v.case_id), ` · ${v.status || ""}`) : "nicht zuordenbar") },
  ], { rowClass: (r) => (r.state === "abgeschlossen" ? "warn" : ""), empty: "Keine Investmententscheidung im gewählten Bereich" });
  const detail = rows.map((r) => {
    const items = (r.events || []).map((e) => `${e.date || DASH} ${e.kind || e.transaction_type || ""} · ${number(e.shares, 2)} Stück${e.price != null ? ` @ ${number(e.price, 2)} ${e.currency || ""}` : ""}${e.deviation ? ` · Abweichung: ${e.deviation}` : ""}`);
    return items.length ? el("details", {}, el("summary", {}, `${r.symbol || r.name} – ${items.length} Entscheidung${items.length > 1 ? "en" : ""}`), notes(items)) : null;
  }).filter(Boolean);
  return panel("Historische Investmententscheidungen", table, detail.length ? el("details", {}, el("summary", {}, "Einzelheiten"), ...detail) : null);
}

// Block 2: original thesis, revaluations and the status of each assumption (IR03).
function thesisBlock(rows) {
  const table = dataTable(rows, [
    { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
    { key: "name", label: "Name" },
    { key: "status", label: "Bezug", fmt: (v) => tag(v) },
    { key: "original", label: "Ursprüngliche These", fmt: (v) => (v && v.case_id != null ? el("span", {}, caseLink(v.case_id), ` · ${v.as_of || ""}`) : DASH) },
    { key: "revaluations", label: "Neubewertungen", fmt: (v) => (v && v.length ? el("span", { class: "chip-row" }, ...v.map((r) => caseLink(r.case_id))) : "keine") },
    { key: "portfolio_suitability", label: "Eignung", fmt: (v) => (v && typeof v === "object" ? countRow(v) : tag(v)) },
  ], { empty: "Keine Investmentthese im gewählten Bereich" });
  const detail = rows.map((r) => {
    // an assumption is never marked confirmed or refuted; the reason and the stored evidence of both stands are shown instead
    const assumptions = (r.assumptions || []).map((a) => `${a.assumption || DASH}: ${a.status || DASH}${a.reason ? ` (${a.reason})` : ""}`
      + (a.evidence || []).map((e) => ` · ${e.key}: ${e.original == null ? DASH : e.original} → ${e.latest == null ? DASH : e.latest}`).join(""));
    const changes = (r.changes || []).map((c) => `${c.key}: ${c.before == null ? DASH : c.before} → ${c.after == null ? DASH : c.after} (${c.kind})`);
    const parts = [];
    if (assumptions.length) parts.push(el("p", { class: "small" }, "Annahmen:"), notes(assumptions));
    if (changes.length) parts.push(el("p", { class: "small" }, "Veränderungen:"), notes(changes));
    return parts.length ? el("details", {}, el("summary", {}, `${r.symbol || r.name}`), ...parts) : null;
  }).filter(Boolean);
  return panel("Entwicklung der Investmentthesen", table, detail.length ? el("details", {}, el("summary", {}, "Einzelheiten"), ...detail) : null);
}

// Block 3: performance and result contributions per position, sector and strategy (IR04).
function performanceBlock(block) {
  const positions = (block && block.positions) || [];
  const sectors = (block && block.by_sector) || [];
  const summary = (block && block.by_strategy_summary) || {};
  const kpis = el("div", { class: "kpis" },
    kpi("Positionen", number((block && block.securities) || 0, 0), `Stand ${block && block.until ? block.until : ""}`),
    kpi("Long-Term", number((summary.long_term || {}).positions || 0, 0), `Ergebnis ${money((summary.long_term || {}).result_eur)}`),
    kpi("Swing", number((summary.swing || {}).positions || 0, 0), `Ergebnis ${money((summary.swing || {}).result_eur)}`),
    kpi("Nicht zugeordnet", number((summary.nicht_zugeordnet || {}).positions || 0, 0), "keine Strategiezuordnung zum Entscheidungszeitpunkt"));
  const table = dataTable(positions, [
    { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
    { key: "portfolio", label: "Depot" },
    { key: "state", label: "Zustand", fmt: (v) => tag(v) },
    { key: "strategy_bucket", label: "Strategie" },
    { key: "result_eur", label: "Ergebnis EUR", fmt: (v) => money(v) },
    { key: "cost_basis_eur", label: "Kostenbasis EUR", fmt: (v) => money(v) },
    // a realized gain stored in another currency is shown in that currency, never as EUR
    { key: "realized_eur", label: "realisiert", fmt: (v, r) => (typeof v === "number" ? money(v) : r.realized_local != null ? `${number(r.realized_local, 2)} ${r.realized_currency || ""} (nicht in EUR)` : DASH) },
    { key: "unrealized_eur", label: "unrealisiert", fmt: (v) => money(v) },
    { key: "dividends_eur", label: "Dividenden netto", fmt: (v) => money(v) },
    { key: "fx_effect_eur", label: "Währungseffekt", fmt: (v, r) => (typeof v === "number" ? money(v) : el("span", { class: "muted", title: r.fx_effect_basis || "" }, "nicht verfügbar")) },
    { key: "twr_pct", label: "TWR %", fmt: (v) => percent(v) },
  ], { empty: "Keine Position im gewählten Bereich" });
  const gaps = positions.map((r) => (r.data_gaps && r.data_gaps.length ? el("details", {}, el("summary", {}, `${r.symbol || r.security_id} · ${r.portfolio || ""}`),
    notes([...(r.fx_effect_basis ? [`Währungseffekt: ${r.fx_effect_basis}`] : []), ...r.data_gaps])) : null)).filter(Boolean);
  const sectorTable = dataTable(sectors, [
    { key: "group", label: "Sektor" },
    { key: "positions", label: "Positionen", fmt: (v) => number(v, 0) },
    { key: "result_eur", label: "Ergebnis EUR", fmt: (v) => money(v) },
    { key: "share_of_absolute_result_pct", label: "Anteil am Ergebnis", fmt: (v) => percent(v) },
  ], { empty: "Keine Sektoren im gewählten Bereich" });
  return panel("Performance und Ergebnisbeiträge", kpis, el("p", { class: "note small" }, (block && block.basis) || ""), table,
    gaps.length ? el("details", {}, el("summary", {}, "Datenlücken je Position"), ...gaps) : null,
    el("p", { class: "small" }, "Beitrag je Sektor (Sektorzuordnung)"), sectorTable);
}

// Block 4: decision quality per decision and the recurring observations (IR05) - no score, no rating.
function qualityBlock(block) {
  const rows = (block && block.decisions) || [];
  const patterns = (block && block.patterns) || [];
  const table = dataTable(rows, [
    { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
    { key: "portfolio", label: "Depot" },
    { key: "date", label: "Datum" },
    { key: "kind", label: "Art" },
    { key: "deviation", label: "Abweichung", fmt: (v) => tag(v) },
    { key: "criteria", label: "Kriterien", fmt: (v) => (Array.isArray(v) ? el("span", { class: "chip-row" }, ...v.map((c) => el("span", { class: `chip ${c.status === "erfuellt" ? "ok" : c.status === "nicht_pruefbar" ? "warn" : "err"}` }, `${c.criterion}: ${c.status}`))) : DASH) },
  ], { empty: "Keine Entscheidung im gewählten Bereich" });
  const patternList = patterns.length ? dataTable(patterns, [
    { key: "pattern", label: "Muster" },
    { key: "beschreibung", label: "Beschreibung" },
    { key: "anzahl", label: "Häufigkeit", fmt: (v) => number(v, 0) },
    { key: "von_bis", label: "Zeitraum", fmt: (v) => (Array.isArray(v) ? v.join(" – ") : DASH) },
    { key: "wiederkehrend", label: "wiederkehrend", fmt: (v) => (v ? "ja" : "nein") },
  ], { empty: "Keine wiederkehrende Beobachtung" }) : el("p", { class: "muted small" }, "Keine wiederkehrende Beobachtung");
  return panel("Entscheidungsqualität", el("p", { class: "note small" }, (block && block.note) || ""),
    el("p", { class: "small" }, "Kriterien je Entscheidung"), countRow(block && block.criteria_counts),
    table, el("p", { class: "small" }, "Wiederkehrende Beobachtungen"), patternList);
}

// Block 5: which reconstructed investments are closed and which are still held.
function positionBlock(block) {
  const counts = (block && block.counts) || {};
  const rows = [...(block && block.open || []), ...(block && block.closed || []), ...(block && block.ohne_position || [])];
  const kpis = el("div", { class: "kpis" },
    kpi("Offen", number(counts.offen || 0, 0), "laufende Position"),
    kpi("Abgeschlossen", number(counts.abgeschlossen || 0, 0), "vollständig verkauft"),
    kpi("Ohne Position", number(counts.ohne_position || 0, 0), "nicht belegbar"));
  return panel("Abgeschlossene und laufende Investments", kpis, dataTable(rows, [
    { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
    { key: "portfolio", label: "Depot" },
    { key: "state", label: "Zustand", fmt: (v) => tag(v) },
    { key: "shares", label: "Stück", fmt: (v) => number(v, 2) },
    { key: "first_decision", label: "Erste Entscheidung", fmt: firstDecision },
    { key: "case_id", label: "Fall", fmt: (v) => caseLink(v) },
  ], { empty: "Keine Position im gewählten Bereich" }));
}

// Block 6: recommendation vs. actual transaction, per decision and counted.
function deviationBlock(block) {
  const rows = (block && block.rows) || [];
  return panel("Abweichungen Empfehlung vs. Transaktion", el("p", { class: "small" }, "Zählung:"), countRow(block && block.counts),
    dataTable(rows, [
      { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
      { key: "portfolio", label: "Depot" },
      { key: "date", label: "Datum" },
      { key: "kind", label: "Art" },
      { key: "deviation", label: "Abweichung", fmt: (v) => tag(v) },
      { key: "engine_action", label: "Empfehlung", fmt: (v) => tag(v) },
      { key: "case_id", label: "Fall", fmt: (v) => caseLink(v) },
      { key: "assignable", label: "zuordenbar", fmt: (v) => (v ? "ja" : "nein") },
    ], { empty: "Keine Entscheidung mit zuordenbarem Analysefall im gewählten Bereich" }),
    el("p", { class: "note small" }, "Entscheidungen ohne zuordenbaren Analysefall sind nur gezählt („nicht zuordenbar“)."));
}

// Block 7: the entry point into the intelligence analysis each decision was based on.
function linkBlock(rows) {
  return panel("Einstieg in die Intelligence-Analyse", dataTable(rows, [
    { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
    { key: "name", label: "Name" },
    { key: "case_ids", label: "Fälle", fmt: (v) => (Array.isArray(v) && v.length ? el("span", { class: "chip-row" }, ...v.map((id) => caseLink(id))) : "keine") },
    { key: "analysis", label: "Analyse", fmt: (v) => el("a", { href: v }, "Intelligence-Analyse öffnen") },
  ], { empty: "Keine bestehende Analyse im gewählten Bereich" }));
}

export async function render(target, arg) {
  const path = arg ? `/api/views/review?portfolio_id=${encodeURIComponent(arg)}` : "/api/views/review";
  try {
    const data = await get(path);
    if (!data || data.ok === false) throw new Error((data && (data.message || data.error)) || "keine Daten");
    target.replaceChildren(
      el("div", { class: "note small" }, `Stand ${data.generated_at || ""} · Bereich ${data.portfolio_id == null ? "Gesamtportfolio" : `Depot ${data.portfolio_id}`}${data.portfolio ? ` · ${data.portfolio}` : ""}`),
      el("div", { class: "note small" }, (data && data.note) || ""),
      strategyPanel(data.strategy),
      decisionBlock(data.decisions || []),
      thesisBlock(data.thesis_development || []),
      performanceBlock(data.performance || {}),
      qualityBlock(data.quality || {}),
      positionBlock(data.positions || {}),
      deviationBlock(data.deviations || {}),
      linkBlock(data.links || []),
      panel("Datenlücken", list(data.data_gaps || [], "Keine Data Gap im gewählten Bereich")));
  } catch (error) {
    target.replaceChildren(el("div", { class: "note error" }, `Review nicht verfügbar: ${error.message || error}`));
  }
}
