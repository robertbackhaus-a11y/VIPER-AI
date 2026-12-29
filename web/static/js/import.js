// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Import: a transaction export (Parqet, canonical CSV or any CSV through the mapping of the universal import). "Prüfen" is a dry run (difference
// and reconciliation, nothing written); open points are decided here and need a new check; "Importieren" only after a valid check of the unchanged
// form, with its token and a confirmation. The universal import first turns the file into a canonical one; check and import are the same.

import { el, get, panel, portfolioHeaders, portfolioId, post, T, vmTable } from "./core.js";
import { universalPanel } from "./universal.js";

const UNIVERSAL = T("Universelles CSV (Feldzuordnung)");

export async function render(target) {
  const [options, depotList] = await Promise.all([get("/api/import/options"), get("/api/portfolios")]);
  const file = el("input", { type: "file", accept: ".csv,text/csv" });
  // target depot: the depot of the header, otherwise the default depot; duplicates and positions are judged within it
  const activeDepots = (depotList.portfolios || []).filter((p) => p.active);
  // with "alle Depots" in the header the depot has to be chosen here: an import never goes silently to the default depot
  const depot = el("select", { title: T("Zieldepot: neue Transaktionen werden diesem Depot zugeordnet") },
    el("option", { value: "" }, T("– Depot wählen –")), activeDepots.map((p) => el("option", { value: String(p.id) }, p.name)));
  depot.value = activeDepots.some((p) => String(p.id) === portfolioId()) ? portfolioId() : activeDepots.length === 1 ? String(activeDepots[0].id) : "";
  const format = el("select", {}, [...options.formats, UNIVERSAL].map((f) => el("option", { value: f }, T(f))));
  const create = el("input", { type: "checkbox" });
  const historical = el("input", { type: "checkbox" });
  const checkBtn = el("button", { class: "primary" }, T("Prüfen"));
  const importBtn = el("button", { class: "danger", disabled: true }, T("Importieren"));
  const out = el("div");
  const decisions = { strategies: {}, aliases: {}, removals: new Set() };
  let uploaded = null, checked = null, canonical = null;
  const universal = () => format.value === UNIVERSAL;
  const upload = async () => {
    if (!file.files.length) throw new Error(T("Bitte zuerst eine Datei wählen."));
    if (!uploaded) {
      const f = file.files[0];
      uploaded = await (await fetch(`/api/import/upload?name=${encodeURIComponent(f.name)}`, { method: "POST", body: f, headers: portfolioHeaders() })).json();
      if (!uploaded.file_id) { const message = uploaded.detail || T("Upload fehlgeschlagen"); uploaded = null; throw new Error(message); }
    }
    return uploaded.file_id;
  };
  const mapping = universalPanel({ upload, depotId: () => (depot.value ? Number(depot.value) : null), ready: (id) => { canonical = id; decisions.strategies = {}; decisions.aliases = {}; decisions.removals = new Set(); invalidate(); } });
  const mappingBox = el("div", { hidden: true }, mapping.node);

  const form = () => ({ file_id: universal() ? canonical : uploaded && uploaded.file_id, portfolio_id: depot.value ? Number(depot.value) : null,
    format_text: universal() ? T("Kanonisches CSV") : format.value,
    create_securities: create.checked, include_historical: historical.checked,
    strategies: { ...decisions.strategies }, aliases: { ...decisions.aliases }, removals: [...decisions.removals].sort() });
  const invalidate = () => { checked = null; importBtn.disabled = true; };
  [depot, format, create, historical].forEach((i) => i.addEventListener("change", invalidate));
  depot.addEventListener("change", () => { if (universal()) mapping.reset(); });  // rows of another depot are judged again
  format.addEventListener("change", () => { mappingBox.hidden = !universal(); mapping.reset(); });
  file.addEventListener("change", () => { uploaded = null; mapping.reset(); invalidate(); decisions.strategies = {}; decisions.aliases = {}; decisions.removals = new Set(); });

  const show = (view) => {
    const tables = [[T("Neue Wertpapiere"), "securities"], [T("Stammdaten"), "masterdata"], [T("Positionen"), "positions"], [T("Probleme"), "problems"], [T("Offene Punkte"), "open_items"], [T("Abweichungen"), "differences"]];
    out.replaceChildren(
      el("div", { class: `note ${view.level}`, "data-tip": view.tooltip || null }, view.headline),
      view.lines.length ? el("ul", {}, view.lines.map((l) => el("li", {}, l))) : "",
      decisionPanel(view),
      ...tables.filter(([, key]) => view[key] && view[key].length).map(([title, key]) => panel(title, vmTable({ headers: options.headers[key], rows: view[key] }))),
      view.closing.length ? panel(T("Abgleich"), el("ul", {}, view.closing.map((l) => el("li", {}, l)))) : "");
  };

  const decisionPanel = (view) => {
    const rows = [];
    for (const [identifier, info] of Object.entries(view.alias_infos || {})) {
      const select = el("select", { onchange: (e) => { if (options.alias_values[e.target.value]) decisions.aliases[identifier] = info.security; else delete decisions.aliases[identifier]; invalidate(); } },
        options.aliases.map((a) => el("option", { value: a, selected: (decisions.aliases[identifier] ? a !== "Offen" : a === "Offen") }, T(a))));
      rows.push(el("tr", {}, el("td", {}, T("Identifier-Alias")), el("td", {}, `${identifier} → ${info.name || info.security}`),
        el("td", { class: "wrap" }, [info.wkn ? `WKN ${info.wkn}` : "", info.database_isin ? T("ISIN in der Datenbank {0}", info.database_isin) : "", info.same_wkn ? T("gleiche WKN") : ""].filter(Boolean).join(", ")),
        el("td", {}, select), el("td", {}, `${info.status}${info.reason ? ` – ${info.reason}` : ""}`)));
    }
    for (const [key, info] of Object.entries(view.strategy_infos || {})) {
      const select = el("select", { onchange: (e) => { const v = options.strategy_values[e.target.value]; if (v) decisions.strategies[key] = v; else delete decisions.strategies[key]; invalidate(); } },
        options.strategies.map((s) => el("option", { value: s, selected: options.strategy_values[s] === (decisions.strategies[key] || null) }, T(s))));
      rows.push(el("tr", {}, el("td", {}, T("Strategie")), el("td", {}, `${info.symbol || ""} ${info.name || ""}`), el("td", {}, T("{0} Stück, neu gehalten ohne Strategie", info.shares ?? "")), el("td", {}, select), el("td", {}, decisions.strategies[key] ? T("gewählt") : T("offen"))));
    }
    for (const [id, info] of Object.entries(view.removal_infos || {})) {
      const box = el("input", { type: "checkbox", checked: decisions.removals.has(id), disabled: info.linked,
        onchange: (e) => { if (e.target.checked) decisions.removals.add(id); else decisions.removals.delete(id); invalidate(); } });
      rows.push(el("tr", {}, el("td", {}, T("Nicht mehr im Export")), el("td", {}, `${info.symbol || ""} ${info.name || ""}`), el("td", { class: "wrap" }, T("{0} vom {1} (Transaktion {2})", info.text, info.date, id)),
        el("td", {}, el("label", {}, box, T(" entfernen"))), el("td", {}, info.linked ? T("mit Campaign-Ereignis verknüpft") : info.remove ? (view.written ? T("entfernt") : T("wird entfernt")) : T("bleibt"))));
    }
    if (!rows.length) return "";
    return panel(T("Zu entscheiden (jede Entscheidung braucht eine neue Prüfung)"), el("div", { class: "table-wrap" }, el("table", {},
      el("thead", {}, el("tr", {}, [T("Art"), T("Wertpapier"), T("Angaben"), T("Entscheidung"), T("Stand")].map((h) => el("th", {}, h)))), el("tbody", {}, rows))));
  };

  checkBtn.addEventListener("click", async () => {
    if (!file.files.length) { out.replaceChildren(el("div", { class: "note warning" }, T("Bitte zuerst eine Datei wählen."))); return; }
    if (!depot.value && activeDepots.length) { out.replaceChildren(el("div", { class: "note warning" }, T("Bitte das Zieldepot wählen."))); return; }
    if (universal() && !canonical) { out.replaceChildren(el("div", { class: "note warning" }, T("Bitte zuerst die Datei analysieren und die Zuordnung anwenden."))); return; }
    checkBtn.disabled = true;
    out.replaceChildren(el("div", { class: "loading" }, T("prüfe … (nichts wird geschrieben)")));
    try {
      await upload();
      const request = form();
      const view = await post("/api/import/check", request);
      show(view);
      checked = view.can_import ? { request: JSON.stringify(request), token: view.plan_token } : null;
      importBtn.disabled = !checked;
    } catch (error) {
      out.replaceChildren(el("div", { class: "note blocker" }, T("Fehler: {0}", error.message)));
    } finally {
      checkBtn.disabled = false;
    }
  });

  importBtn.addEventListener("click", async () => {
    const request = form();
    if (!checked || checked.request !== JSON.stringify(request)) { invalidate(); return; }
    if (!confirm(T("Jetzt importieren? Die Datenbank wird vorher gesichert und alles in einer Transaktion geschrieben."))) return;
    importBtn.disabled = true;
    const view = await post("/api/import/run", { ...request, plan_token: checked.token });
    checked = null;
    show(view);
  });

  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Import")), el("div", { class: "muted small" }, T("Parqet-Export, kanonisches CSV oder jedes CSV mit Feldzuordnung · Prüfen schreibt nichts"))),
      el("div", { class: "right" }, el("a", { href: "/api/import/template", download: "viper-vorlage.csv" }, T("VIPER-CSV-Vorlage herunterladen")))),
    panel(null, el("div", { class: "head" }, file, activeDepots.length ? el("label", {}, T("Depot "), depot) : "", format, el("label", {}, create, T(" neue Wertpapiere anlegen")), el("label", {}, historical, T(" historische Zeilen einbeziehen")), checkBtn, importBtn),
      el("p", { class: "muted small" }, T("Die Datei wird nur in den Einstellungsordner kopiert, damit die Prüfung sie lesen kann. Die Seite startet nie eine Campaign."))),
    mappingBox,
    out);
}
