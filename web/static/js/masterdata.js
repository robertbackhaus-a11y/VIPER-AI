// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Stammdaten (#/masterdata): the securities with master-data gaps, and the editor of one security (#/masterdata/<security_id>).
// Suggestions (from the stored Yahoo listing, or fetched with "Vorschläge holen") are only filled into the form, with their source; "Prüfen" checks the
// changes (dry run of update_security_master), "Speichern" writes them after a clean check of the unchanged form. The values the page showed are sent
// as "expected": a value changed by another process in between is reported, never overwritten. Data: /api/masterdata, /api/masterdata/<id>.

import { DASH, dataTable, el, get, panel, post } from "./core.js";

export async function render(target, arg) {
  if (arg) return editor(target, Number(arg));
  return list(target);
}

async function list(target, all = false) {
  const data = await get(`/api/masterdata${all ? "?all=true" : ""}`);
  const toggle = el("label", {}, el("input", { type: "checkbox", checked: all, onchange: (e) => list(target, e.target.checked) }), " alle aktiven Wertpapiere");
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, "Stammdaten"),
      el("div", { class: "muted small" }, `${data.rows.length} Wertpapiere mit Datenlücken${all ? "" : " (im Bestand oder auf der Watchlist)"}`)),
      el("div", { class: "right" }, toggle)),
    panel(null,
      el("p", { class: "muted small" }, "Ein Klick öffnet die Stammdaten des Wertpapiers. Leere Symbol-, Börsen- und Währungsfelder füllt der Marktdaten-Task aus dem geprüften Yahoo-Listing (nur leere Felder); alles andere wird hier geprüft und korrigiert."),
      dataTable(data.rows, [
        { key: "symbol", label: "Symbol", fmt: (v) => v || DASH },
        { key: "name", label: "Name" },
        { key: "isin", label: "ISIN", fmt: (v) => v || DASH },
        { key: "held", label: "Bezug", fmt: (v, r) => [v ? "Bestand" : null, r.watchlist ? "Watchlist" : null].filter(Boolean).join(", ") || DASH },
        { key: "gap_texts", label: "Lücken", fmt: (v) => el("span", { style: "display:flex;flex-wrap:wrap;gap:4px" }, v.map((t) => el("span", { class: "badge bad" }, t))), sort: (r) => r.gaps.length },
      ], { sortKey: "gap_texts", onRow: (r) => { location.hash = `#/masterdata/${r.security_id}`; }, empty: "Keine Lücken gefunden." })));
}

const FIELDS = [
  ["symbol", "Symbol", "z. B. GKOS (ohne Börsenkürzel)"], ["name", "Name", ""], ["wkn", "WKN", "6 Zeichen"], ["exchange", "Börse", "z. B. NYSE, NASDAQ, XETRA"],
  ["currency", "Handelswährung", "ISO-Code, z. B. USD"], ["country", "Land", "ISO-Code, z. B. US"], ["industry", "Branche", ""],
  ["providers.yahoo", "Yahoo-Symbol", "z. B. SAP.DE"], ["providers.sec", "SEC-CIK", "bis zu 10 Ziffern"], ["providers.fmp", "FMP-Symbol", ""],
];
const STEP_TEXT = { SAVED: "gespeichert", UNCHANGED: "unverändert", NOT_REQUESTED: "nicht angefordert", FAILED: "fehlgeschlagen", CONFLICT: "Konflikt – nicht gespeichert", NOT_RUN: "nicht ausgeführt" };
const show = (v) => (v === null || v === undefined || v === "" ? DASH : typeof v === "object" ? `${v.rows} Tageskurse ${v.first || "?"} – ${v.last || "?"}` : String(v));

// one answer of update_security_master as readable lines (the texts come from the backend; only the layout is done here)
function answerView(r) {
  const level = r.ok ? (r.result === "READY" || r.result === "UPDATED" ? "ok" : "info") : r.result === "PARTIAL" ? "warning" : "error";
  const parts = [el("div", { style: "font-weight:600" }, r.message || r.result)];
  if (r.listing && r.listing.kind_text) parts.push(el("div", {}, `Yahoo-Listing: ${r.listing.kind_text}${r.listing.identity ? ` (Identität: ${r.listing.identity_text || r.listing.identity})` : ""}`));
  for (const reason of r.reasons || []) parts.push(el("div", {}, `• ${reason}`));
  for (const e of r.errors || []) parts.push(el("div", {}, `• ${e.label}: ${e.text}`));
  for (const c of r.conflicts || []) parts.push(el("div", {}, `• ${c.label} ${c.value} gehört zu #${c.security_id} ${c.symbol || ""} ${c.name || ""}${c.match === "STEM" ? " (gleicher Symbolstamm)" : ""}`));
  for (const s of r.stale || []) parts.push(el("div", {}, `• ${s.label}: angezeigt ${show(s.expected)}, jetzt ${show(s.current)}`));
  if ((r.plan || []).length) parts.push(el("div", { class: "small", style: "margin-top:4px" }, ...r.plan.map((p) => el("div", {}, `${p.label}: ${show(p.from)} → ${show(p.to)}`))));
  for (const w of r.warnings || []) parts.push(el("div", { class: "small" }, `⚠ ${w}`));
  if (r.steps) parts.push(el("div", { class: "small", style: "margin-top:4px" },
    el("div", {}, `Stammdaten (Datenbank): ${STEP_TEXT[r.steps.masterdata.status] || r.steps.masterdata.status}`),
    el("div", {}, `Sektor (lokale Sector-Map): ${STEP_TEXT[r.steps.sector.status] || r.steps.sector.status}${r.steps.sector.message ? ` – ${r.steps.sector.message}` : ""}`),
    r.steps.sector.audit_warning ? el("div", {}, `⚠ ${r.steps.sector.audit_warning}`) : ""));
  return el("div", { class: `note ${level}` }, ...parts);
}

async function editor(target, id, notice = null) {
  const d = await get(`/api/masterdata/${id}`);
  const s = d.security;
  const original = d.expected; // the values shown; sent back as "expected"
  const asText = (v) => (v === null || v === undefined ? "" : String(v));
  const inputs = Object.fromEntries(FIELDS.map(([key, , hint]) => [key, el("input", { value: asText(original[key]), placeholder: hint, style: "width:100%", "data-field": key })]));
  const sector = el("select", { "data-field": "sector" }, el("option", { value: "" }, "— nicht zugeordnet"), d.sector_groups.map((g) => el("option", { value: g, selected: g === original.sector }, g)));
  if (!d.sector_map_ok) sector.disabled = true;
  const suggestionCells = Object.fromEntries(FIELDS.map(([key]) => [key, el("td", { class: "small" })]));
  const out = el("div", { id: "md-out" });
  const notesBox = el("div");
  const saveButton = el("button", { class: "primary", disabled: true }, "Speichern");
  const taken = {}; // field -> source of a suggestion taken into the form
  let checked = null;

  const changes = () => {
    const c = {}, providers = {};
    for (const [key] of FIELDS) {
      const value = inputs[key].value.trim();
      if (value === asText(original[key]).trim()) continue;
      if (key.startsWith("providers.")) providers[key.split(".")[1]] = value || null; else c[key] = value || null;
    }
    if (Object.keys(providers).length) c.providers = providers;
    if ((sector.value || "") !== (original.sector || "")) c.sector = sector.value || null;
    return c;
  };
  const request = (extra = {}) => {
    const c = { ...changes(), ...extra };
    const keys = [...Object.keys(c).filter((k) => k !== "providers" && k !== "refetch_history"), ...Object.keys(c.providers || {}).map((k) => `providers.${k}`)];
    const expected = Object.fromEntries(keys.map((k) => [k, original[k] ?? null]));
    const sources = Object.fromEntries(keys.filter((k) => taken[k] && inputs[k] && inputs[k].value.trim() === taken[k].value).map((k) => [k, taken[k].source]));
    return { changes: c, expected, sources };
  };
  const invalidate = () => { checked = null; saveButton.disabled = true; };
  [...Object.values(inputs), sector].forEach((i) => i.addEventListener("input", invalidate));
  sector.addEventListener("change", invalidate);

  const showSuggestions = (suggestions) => {
    for (const [key, cellNode] of Object.entries(suggestionCells)) {
      const sug = suggestions[key];
      if (!sug || String(sug.value) === inputs[key].value.trim()) { cellNode.replaceChildren(); continue; }
      cellNode.replaceChildren(el("button", { "data-tip": sug.source, onclick: () => { inputs[key].value = sug.value; taken[key] = sug; invalidate(); cellNode.replaceChildren(); } }, `← ${sug.value}`),
        el("span", { class: "muted" }, ` ${sug.source}`));
    }
  };
  let suggestions = { ...d.hints };
  showSuggestions(suggestions);

  const report = (r) => out.replaceChildren(answerView(r));
  const run = async (body, save) => {
    try { return await post(`/api/masterdata/${id}`, { ...body, save }); } catch (e) { return { ok: false, result: "ERROR", message: String(e.message || e) }; }
  };
  const check = async (extra = {}) => {
    const body = request(extra);
    if (!Object.keys(body.changes).length) { report({ ok: true, result: "UNCHANGED", message: "Nichts geändert." }); return; }
    out.replaceChildren(el("div", { class: "note info" }, body.changes.providers?.yahoo || body.changes.refetch_history ? "prüfe … (das Yahoo-Listing wird abgerufen)" : "prüfe …"));
    const r = await run(body, false);
    report(r);
    checked = r.ok && r.result === "READY" ? JSON.stringify(body) : null;
    saveButton.disabled = !checked;
    saveButton.textContent = extra.refetch_history ? "Neuabruf speichern" : "Speichern";
  };
  saveButton.addEventListener("click", async () => {
    const body = JSON.parse(checked || "null");
    if (!body) { invalidate(); return; }
    saveButton.disabled = true;
    const r = await run(body, true);
    if (r.result === "UPDATED" || r.result === "PARTIAL") { await editor(target, id, r); return; }
    report(r);
    invalidate();
    if (r.result === "CONCURRENT_CHANGE") out.append(el("button", { onclick: () => editor(target, id) }, "Aktuelle Werte neu laden"));
  });
  const lookup = async (button) => {
    button.disabled = true;
    button.textContent = "frage Yahoo / SEC …";
    try {
      const r = await post(`/api/masterdata/${id}/lookup`);
      suggestions = { ...suggestions, ...(r.suggestions || {}) };
      showSuggestions(suggestions);
      notesBox.replaceChildren(...(r.notes || []).map((n) => el("div", { class: "note info" }, n)), r.ok === false ? el("div", { class: "note warning" }, r.message) : "");
    } finally {
      button.disabled = false;
      button.textContent = "Vorschläge holen";
    }
  };
  const takeAll = () => {
    for (const [key, sug] of Object.entries(suggestions)) if (inputs[key] && sug) { inputs[key].value = sug.value; taken[key] = sug; }
    invalidate();
    showSuggestions(suggestions);
  };

  const rows = FIELDS.map(([key, label]) => el("tr", {}, el("th", { style: "text-align:left;white-space:nowrap" }, label), el("td", { style: "min-width:220px" }, inputs[key]), suggestionCells[key]));
  rows.splice(FIELDS.findIndex(([k]) => k === "industry") + 1, 0, el("tr", {}, el("th", { style: "text-align:left" }, "Sektor-Gruppe"), el("td", {}, sector),
    el("td", { class: "small muted" }, !d.sector_map_ok ? "Sector-Map nicht lesbar" : d.sector.source === "public" ? `aus der öffentlichen Sector-Map (Schlüssel ${d.sector.key})` : d.sector.source === "local" ? `lokal zugeordnet (Schlüssel ${d.sector.key})` : d.sector.key ? `Schlüssel ${d.sector.key}` : "erst mit Symbol oder Yahoo-Symbol möglich")));

  const h = d.history;
  const historyLine = h.rows ? `Yahoo-Kurshistorie: ${h.rows} Tageskurse ${h.first} – ${h.last} (${h.currency || DASH})` : "Keine Yahoo-Kurshistorie gespeichert.";
  const staleNote = h.stale ? el("div", { class: "note warning" }, `Nicht aktuell: der letzte gespeicherte Kurs ist vom ${h.last} (${h.age_days} Tage alt; die Analyse wertet Kurse über ${h.stale_after_days} Tage als veraltet). `
    + "Meist hat der Kurs-Task eine abweichende Reihe erkannt (anderes Listing, Währung, nicht bestätigter Split) und nichts geschrieben; sein Protokoll nennt den Grund. Hier „Kurshistorie neu abrufen (prüfen)“.") : "";
  const yahoo = d.providers.yahoo || {};
  const changeTable = d.changes.length
    ? dataTable(d.changes, [
      { key: "changed_at", label: "Zeitpunkt", fmt: (v) => (v || "").replace("T", " ").slice(0, 19) },
      { key: "label", label: "Feld" },
      { key: "old_value", label: "Alt", fmt: (v) => v ?? DASH },
      { key: "new_value", label: "Neu", fmt: (v) => v ?? DASH },
      { key: "source", label: "Quelle" },
      { key: "mode", label: "Art", fmt: (v) => (v === "automatic" ? "automatisch" : "manuell") },
    ], { sortKey: "changed_at" })
    : el("p", { class: "muted small" }, d.audit_available ? "Noch keine protokollierten Änderungen." : "Audit-Tabelle fehlt: Migrate-TradingSecurityMasterAudit.py --write ausführen, vorher wird nichts gespeichert.");

  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, `${s.symbol || DASH} · ${s.name}`),
      el("div", { class: "muted small" }, [s.isin ? `ISIN ${s.isin}` : "ohne ISIN", s.asset_type, d.held ? "im Bestand" : null, d.watchlist ? "auf der Watchlist" : null].filter(Boolean).join(" · "))),
      el("div", { class: "right" }, d.held ? el("a", { href: `#/position/${id}` }, "Position") : "", " ", el("a", { href: "#/masterdata" }, "← Stammdaten"))),
    d.audit_available ? "" : el("div", { class: "note error" }, "Upgrade-Schritt fehlt: die Audit-Tabelle security_master_change gibt es noch nicht. Prüfen ist möglich, gespeichert wird erst nach „viper-ai run Migrate-TradingSecurityMasterAudit.py --write“."),
    notice ? answerView(notice) : "",
    notice && notice.result === "PARTIAL" && notice.retry ? el("div", {}, el("button", { onclick: async (e) => {
      e.target.disabled = true;
      const r = await run({ changes: notice.retry.changes, expected: notice.retry.expected, sources: {} }, true);
      await editor(target, id, r);
    } }, "Sektor erneut speichern")) : "",
    d.gap_texts.length ? el("div", { class: "note warning" }, `Lücken: ${d.gap_texts.join(", ")}`) : el("div", { class: "note ok" }, "Keine Lücken."),
    panel("Stammdaten bearbeiten",
      el("p", { class: "muted small" }, "ISIN und Art bestimmen das Wertpapier und sind hier nicht änderbar. Vorschläge werden nur ins Formular übernommen (mit Herkunft); gespeichert wird erst nach „Prüfen“ mit „Speichern“. Ein neues Yahoo-Symbol wird vorher abgerufen und geprüft. Jede Änderung wird mit altem und neuem Wert protokolliert."),
      el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, "Feld"), el("th", {}, "Wert"), el("th", {}, "Vorschlag (Herkunft)"))), el("tbody", {}, rows))),
      el("div", { class: "head", style: "margin-top:10px" },
        el("button", { onclick: (e) => lookup(e.target) }, "Vorschläge holen"), el("button", { onclick: takeAll }, "Alle Vorschläge übernehmen"),
        el("button", { onclick: () => check() }, "Prüfen"), saveButton),
      notesBox, out),
    panel("Kurshistorie",
      el("p", { class: "small" }, historyLine, yahoo.symbol ? ` · Listing ${yahoo.symbol}${yahoo.exchange ? ` (${yahoo.exchange}, ${yahoo.currency || DASH})` : ""}` : ""),
      staleNote,
      el("p", { class: "muted small" }, "Der Kurs-Task ergänzt nur dieselbe Kursreihe. Einen von Yahoo gemeldeten Split, der die Abweichung genau erklärt (gleiches Symbol, gleiche Börse und Währung), lädt er selbst vollständig neu (protokolliert als automatisch). Jede andere Abweichung (anderes Listing, Währung, unklarer Split) schreibt er nicht; dann hier kontrolliert neu abrufen: die neue Reihe wird erst geprüft, dann in einem Schritt ersetzt."),
      yahoo.symbol && h.rows ? el("button", { onclick: () => check({ refetch_history: true }) }, "Kurshistorie neu abrufen (prüfen)") : ""),
    panel("Änderungsprotokoll", changeTable));
}
