// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Monitoring cockpit: the seven blocks of the monitoring view, composed from the existing modules.
// Everything comes from the READ tool get_monitoring_cockpit; this page computes nothing and starts no analysis.

import { DASH, dataTable, el, eur, get, notes, panel, pct, read, signed, tone } from "./core.js";
import { strategyPanel } from "./strategy.js";
import { finding } from "./construction.js";

const number = (v, digits = 1) => (typeof v === "number" && Number.isFinite(v) ? v.toLocaleString("de-DE", { maximumFractionDigits: digits }) : DASH);
const change = (v, digits = 1) => (typeof v === "number" && Number.isFinite(v) ? `${signed(v, (x) => number(x, digits))}` : DASH);
// #/analysis/<id> opens an analysis CASE (intelligence.js): link the row's last finished case, else the intelligence overview.
const caseOf = (row) => (row && row.case_id != null ? row.case_id : row && row.last_case && row.last_case.id != null ? row.last_case.id : null);
const link = (row) => {
  if (!row || row.security_id == null) return DASH;
  const caseId = caseOf(row);
  return el("a", { href: caseId != null ? `#/analysis/${caseId}` : "#/intelligence" }, row.symbol || row.name || String(row.security_id));
};
const tag = (value) => (value == null || value === "" ? DASH : el("span", { class: "chip" }, String(value)));
const list = (items, empty) => (items && items.length ? notes(items) : el("p", { class: "muted small" }, empty));
const kpi = (label, value, sub) => el("div", { class: "kpi" }, el("div", { class: "label" }, label), el("div", { class: "value" }, value), el("div", { class: "sub" }, sub || ""));

// Block 1 + 2: current theses and the relevant changes since the last finished case.
function thesisBlock(rows) {
  const table = dataTable(rows, [
    { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
    { key: "name", label: "Name" },
    { key: "comparison", label: "Veränderung" },
    { key: "note", label: "Befund" },
    { key: "staleness", label: "Alter", fmt: (v) => (v == null ? DASH : String(v)) },
    { key: "last_case", label: "Letzte Analyse", fmt: (v) => (v && v.id != null ? `Fall ${v.id} · ${v.status || ""}` : DASH) },
  ], { rowClass: (r) => (r.comparison === "changed" ? "warn" : ""), empty: "Keine Investmentthesen im gewählten Bereich" });
  const detail = rows.map((r) => {
    const items = (r.changes || []).map((c) => `${c.key}: ${c.before == null ? DASH : c.before} → ${c.after == null ? DASH : c.after} (${c.kind})`);
    return items.length ? el("details", {}, el("summary", {}, `${r.symbol || r.name} – ${items.length} Veränderung${items.length > 1 ? "en" : ""}`), notes(items)) : null;
  }).filter(Boolean);
  return panel("Investmentthesen und Veränderungen seit der letzten Analyse", table, detail.length ? el("details", {}, el("summary", {}, "Einzelheiten"), ...detail) : null);
}

// Block 3: fundamental and valuation findings against the last analysed stand.
function fundamentalBlock(rows) {
  return panel("Fundamental- und Bewertungsbefund", dataTable(rows, [
    { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
    { key: "name", label: "Name" },
    { key: "comparison", label: "Veränderung" },
    { key: "note", label: "Befund" },
    { key: "quality", label: "Datenqualität", fmt: (v) => qualityTags(v) },
    { key: "current", label: "Stand", fmt: (v) => (v && v.as_of ? String(v.as_of) : DASH) },
  ], { rowClass: (r) => (r.comparison === "changed" ? "warn" : ""), empty: "Keine Fundamentaldaten im gewählten Bereich" }));
}

// Data quality arrives as an object (levels per data area); show the levels as chips.
const qualityTags = (v) => {
  if (!v || typeof v !== "object") return tag(v);
  const chips = ["fundamental", "valuation"].filter((k) => v[k] != null && v[k] !== "").map((k) => el("span", { class: "chip" }, `${k}: ${v[k]}`));
  return chips.length ? el("span", { class: "chip-row" }, ...chips) : DASH;
};
const capitalOf = (v) => (v && typeof v === "object" ? (v.after != null ? v.after.total_with_cash_eur : v.before != null ? v.before.total_with_cash_eur : null) : v);

// Block 4: exposure change of one depot or of the whole book.
function exposureBlock(block) {
  const scopes = block && block.scopes ? block.scopes : [];
  const total = block && block.total ? block.total : null;
  const kpis = el("div", { class: "kpis" },
    kpi("Kapital", total ? eur(capitalOf(total.capital)) : DASH, total ? `Stand ${block.as_of || ""}` : ""),
    kpi("Vergleichsstand", total && total.has_reference ? (block.reference_as_of || DASH) : "kein Vergleichsstand", total && total.has_reference ? "" : "Erstvergleich nach der nächsten Analyse"));
  const table = dataTable(scopes, [
    { key: "scope_label", label: "Bereich" },
    { key: "current", label: "Aktuell", fmt: (v) => (v && v.totals != null ? eur(v.totals.total_with_cash_eur) : v && v.capital != null ? eur(v.capital) : DASH) },
    { key: "has_reference", label: "Vorher", fmt: (v) => (v ? "ja" : "nein") },
    { key: "findings", label: "Befunde", fmt: (v) => (v && v.length ? String(v.length) : "0") },
  ], { empty: "Kein Bereich gewählt" });
  const findings = scopes.flatMap((s) => (s.findings || []).map((f) => `${s.scope_label}: ${finding(f)}`));
  return panel("Exposure-Veränderung", kpis, table, list(findings, "Keine Exposure-Befunde"));
}

// Block 5: corporate events, deduplicated, with the roles they play.
function eventBlock(block) {
  const byRole = block && block.by_role ? block.by_role : {};
  const kpis = el("div", { class: "kpis" },
    kpi("Ereignisse", number((block && block.messages) || 0, 0), `Zeitraum ab ${block && block.since ? block.since : ""}`),
    kpi("Zugeordnet", String((block && block.deduplicated ? block.deduplicated : 0) || 0), "doppelte Meldungen zusammengefasst"),
    kpi("Nicht zugeordnet", String((block && block.unassigned ? block.unassigned : 0) || 0), "keine Position/These/Watchlist"));
  const roles = Object.keys(byRole).map((role) => `${role}: ${number(byRole[role], 0)}`);
  return panel("Unternehmensereignisse", kpis, list(roles, "Keine Ereignisrollen im Zeitraum"));
}

// Block 6: open revaluations with their trigger.
function revaluationBlock(block) {
  const rows = block && block.rows ? block.rows : [];
  const byKind = block && block.summary ? block.summary.by_kind : null;
  const kinds = byKind ? Object.keys(byKind).map((k) => `${k}: ${byKind[k]}`) : [];
  return panel("Offene Neubewertungen", el("div", { class: "kpis" },
    kpi("Offen", String((block && block.open) || 0), `von ${number((block && block.securities) || 0, 0)} Wertpapier`)),
    dataTable(rows, [
      { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
      { key: "name", label: "Name" },
      { key: "kinds", label: "Auslöser", fmt: (v) => (Array.isArray(v) ? v.join(", ") : String(v || DASH)) },
      { key: "note", label: "Begründung" },
    ], { empty: "Keine Neubewertung erforderlich" }),
    list(kinds, ""));
}

// Block 7: the entry point into the existing intelligence analysis.
function linkBlock(rows) {
  return panel("Einstieg in die Intelligence-Analyse", dataTable(rows, [
    { key: "symbol", label: "Wertpapier", fmt: (v, r) => link(r) },
    { key: "name", label: "Name" },
    { key: "case_id", label: "Fall", fmt: (v) => (v == null ? DASH : String(v)) },
    { key: "status", label: "Status", fmt: (v) => tag(v) },
    { key: "as_of", label: "Stand", fmt: (v) => (v == null ? DASH : String(v)) },
    { key: "analysis", label: "Analyse", fmt: (v, r) => el("a", { href: v }, "Intelligence-Analyse öffnen") },
  ], { empty: "Keine bestehende Analyse im gewählten Bereich" }));
}

export async function render(target, arg) {
  const path = arg ? `/api/views/monitoring?portfolio_id=${encodeURIComponent(arg)}` : "/api/views/monitoring";
  try {
    const data = await get(path);
    if (!data || data.ok === false) throw new Error((data && (data.message || data.error)) || "keine Daten");
    target.replaceChildren(
      el("div", { class: "note small" }, `Stand ${data.generated_at || ""} · Bereich ${data.portfolio_id == null ? "Gesamtportfolio" : `Depot ${data.portfolio_id}`}`),
      strategyPanel(data.strategy),
      thesisBlock(data.thesises || []),
      fundamentalBlock(data.fundamentals || []),
      exposureBlock(data.exposure || {}),
      eventBlock(data.events || {}),
      revaluationBlock(data.revaluations || {}),
      linkBlock(data.links || []));
  } catch (error) {
    target.replaceChildren(el("div", { class: "note error" }, `Monitoring nicht verfügbar: ${error.message || error}`));
  }
}
