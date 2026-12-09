// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Stammdaten (#/masterdata): the securities with master-data gaps, and the editor of one security (#/masterdata/<security_id>).
// Suggestions (from the stored Yahoo listing, or fetched with "Vorschläge holen") are only filled into the form; "Prüfen" checks the changes
// (dry run), "Speichern" writes them after a clean check of the unchanged form. Data: /api/masterdata, /api/masterdata/<id>.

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
      el("p", { class: "muted small" }, "Ein Klick öffnet die Stammdaten des Wertpapiers. Leere Symbol-, Börsen- und Währungsfelder füllt der Marktdaten-Task aus dem geprüften Yahoo-Listing; alles andere wird hier korrigiert."),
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

async function editor(target, id) {
  const d = await get(`/api/masterdata/${id}`);
  const s = d.security;
  const original = Object.fromEntries(FIELDS.map(([key]) => [key, key.startsWith("providers.") ? ((d.providers[key.split(".")[1]] || {}).symbol || "") : (s[key] ?? "")]));
  const originalSector = d.sector.source === "local" || d.sector.source === "public" ? d.sector.sector : "";
  const inputs = Object.fromEntries(FIELDS.map(([key, , hint]) => [key, el("input", { value: original[key], placeholder: hint, style: "width:100%" })]));
  const sector = el("select", {}, el("option", { value: "" }, "— nicht zugeordnet"), d.sector_groups.map((g) => el("option", { value: g, selected: g === originalSector }, g)));
  const suggestionCells = Object.fromEntries([...FIELDS.map(([key]) => key)].map((key) => [key, el("td", { class: "small" })]));
  const out = el("div");
  const notesBox = el("div");
  const saveButton = el("button", { class: "primary", disabled: true }, "Speichern");
  let checked = null;

  const changes = () => {
    const c = {}, providers = {};
    for (const [key] of FIELDS) {
      const value = inputs[key].value.trim();
      if (value === String(original[key] ?? "").trim()) continue;
      if (key.startsWith("providers.")) providers[key.split(".")[1]] = value || null; else c[key] = value || null;
    }
    if (Object.keys(providers).length) c.providers = providers;
    return c;
  };
  const request = () => {
    const body = { changes: changes() };
    if (sector.value !== originalSector) body.sector = sector.value || null;
    return body;
  };
  const invalidate = () => { checked = null; saveButton.disabled = true; };
  [...Object.values(inputs), sector].forEach((i) => i.addEventListener("input", invalidate));
  sector.addEventListener("change", invalidate);

  const showSuggestions = (suggestions) => {
    for (const [key, cellNode] of Object.entries(suggestionCells)) {
      const sug = suggestions[key];
      if (!sug || String(sug.value) === inputs[key].value.trim()) { cellNode.replaceChildren(); continue; }
      cellNode.replaceChildren(el("button", { "data-tip": sug.source, onclick: () => { inputs[key].value = sug.value; invalidate(); cellNode.replaceChildren(); } }, `← ${sug.value}`),
        el("span", { class: "muted" }, ` ${sug.source}`));
    }
  };
  let suggestions = { ...d.hints };
  showSuggestions(suggestions);

  const report = (r) => out.replaceChildren(el("div", { class: `note ${r.level}`, style: "white-space:pre-line" }, r.text));
  const check = async () => {
    const body = request();
    if (!Object.keys(body.changes).length && !("sector" in body)) { report({ level: "info", text: "Nichts geändert." }); return; }
    const r = await post(`/api/masterdata/${id}`, { ...body, save: false });
    report(r);
    checked = r.ok ? JSON.stringify(body) : null;
    saveButton.disabled = !r.ok;
  };
  saveButton.addEventListener("click", async () => {
    const body = request();
    if (checked !== JSON.stringify(body)) { invalidate(); return; }
    const r = await post(`/api/masterdata/${id}`, { ...body, save: true });
    if (!r.ok) { report(r); invalidate(); return; }
    await editor(target, id);
    target.querySelector("#md-out").replaceChildren(el("div", { class: "note info", style: "white-space:pre-line" }, r.text));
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
    for (const [key, sug] of Object.entries(suggestions)) if (inputs[key] && sug) inputs[key].value = sug.value;
    invalidate();
    showSuggestions(suggestions);
  };
  out.id = "md-out";

  const rows = FIELDS.map(([key, label]) => el("tr", {}, el("th", { style: "text-align:left;white-space:nowrap" }, label), el("td", { style: "min-width:220px" }, inputs[key]), suggestionCells[key]));
  rows.splice(FIELDS.findIndex(([k]) => k === "industry") + 1, 0, el("tr", {}, el("th", { style: "text-align:left" }, "Sektor-Gruppe"), el("td", {}, sector),
    el("td", { class: "small muted" }, d.sector.source === "public" ? "aus der öffentlichen Sector-Map" : d.sector.source === "local" ? "lokal zugeordnet" : d.sector.key ? `Schlüssel ${d.sector.key}` : "erst mit Symbol oder Yahoo-Symbol möglich")));

  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, `${s.symbol || DASH} · ${s.name}`),
      el("div", { class: "muted small" }, [s.isin ? `ISIN ${s.isin}` : null, s.asset_type, d.held ? "im Bestand" : null, d.watchlist ? "auf der Watchlist" : null].filter(Boolean).join(" · "))),
      el("div", { class: "right" }, d.held ? el("a", { href: `#/position/${id}` }, "Position") : "", " ", el("a", { href: "#/masterdata" }, "← Stammdaten"))),
    d.gap_texts.length ? el("div", { class: "note warning" }, `Lücken: ${d.gap_texts.join(", ")}`) : el("div", { class: "note info" }, "Keine Lücken."),
    panel("Stammdaten bearbeiten",
      el("p", { class: "muted small" }, "ISIN und Art bestimmen das Wertpapier und sind hier nicht änderbar. Vorschläge werden nur ins Formular übernommen; gespeichert wird erst nach „Prüfen“ mit „Speichern“. Jede Änderung wird mit altem und neuem Wert protokolliert."),
      el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, "Feld"), el("th", {}, "Wert"), el("th", {}, "Vorschlag"))), el("tbody", {}, rows))),
      el("div", { class: "head", style: "margin-top:10px" },
        el("button", { onclick: (e) => lookup(e.target) }, "Vorschläge holen"), el("button", { onclick: takeAll }, "Alle Vorschläge übernehmen"),
        el("button", { onclick: check }, "Prüfen"), saveButton),
      notesBox, out));
}
