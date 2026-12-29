// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Universal CSV import (v1.10.0): the mapping step in front of the import check. The file's format, sample rows, the column mapping, the number and
// date formats and the transaction labels are shown and can be changed; open decisions (an ambiguous number like 1.085, an unknown label) block
// until decided, nothing is guessed. "Zuordnung anwenden" turns the valid rows into the canonical file that the usual check and import then use;
// faulty rows are listed and left out. Data: /api/import/universal/* (engine module universal_import).

import { DASH, el, panel, post, T } from "./core.js";

const STATUS = { ok: T("wird geprüft"), skipped: T("nicht importiert"), error: T("Fehler"), open: T("offen") };

/** The mapping panel. ``upload()`` answers the uploaded file's id, ``depotId()`` the chosen depot; ``ready(fileId)`` gets the canonical file
 * (or null when the mapping changed). */
export function universalPanel({ upload, depotId, ready }) {
  const box = el("div");
  let info = null, mapping = null;

  const analyse = async (extra = {}) => {
    box.replaceChildren(el("div", { class: "loading" }, T("analysiere … (nichts wird geschrieben)")));
    try {
      info = await post("/api/import/universal/analyse", { file_id: await upload(), ...extra });
      mapping = info.mapping;
      draw();
    } catch (error) {
      box.replaceChildren(el("div", { class: "note blocker" }, T("Fehler: {0}", error.message)));
    }
  };
  const change = (update) => { update(mapping); ready(null); analyse({ mapping }); };
  const select = (value, options, onchange, empty) => el("select", { onchange: (e) => onchange(e.target.value) },
    empty !== undefined ? el("option", { value: "" }, empty) : null,
    Object.entries(options).map(([v, t]) => el("option", { value: v, selected: v === value }, t)));

  function draw() {
    const format = el("div", { class: "head" },
      el("label", {}, T("Zeichenkodierung "), select(mapping.encoding, info.encodings, (v) => change((m) => { m.encoding = v; }))),
      el("label", {}, T("Trennzeichen "), select(mapping.delimiter, info.delimiters, (v) => change((m) => { m.delimiter = v; }))),
      el("label", {}, T("Datumsformat "), select(mapping.date_format, Object.fromEntries(Object.entries(info.date_formats).filter(([f]) => !info.date.candidates.length || info.date.candidates.includes(f))),
        (v) => change((m) => { m.date_format = v; }), T("– wählen –"))),
      el("label", {}, T("Währung für alle Zeilen "), el("input", { value: mapping.currency || "", maxlength: 3, size: 4, placeholder: T("z. B. EUR"), onchange: (e) => change((m) => { m.currency = e.target.value.toUpperCase(); }) })),
      el("label", {}, T("Broker "), el("input", { value: mapping.broker || "", size: 12, onchange: (e) => change((m) => { m.broker = e.target.value; }) })),
      el("label", {}, T("Devisenkurs "), select(mapping.fx_direction, info.fx_directions, (v) => change((m) => { m.fx_direction = v; }))));
    const sample = el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, info.header.map((h) => el("th", {}, h)))),
      el("tbody", {}, info.sample.map((r) => el("tr", {}, r.map((v) => el("td", {}, v || DASH)))))));
    const columns = Object.fromEntries(info.header.map((h) => [h, h]));
    const roleRows = Object.entries(info.roles).map(([role, label]) => {
      const number = info.numbers[role];
      return el("tr", {}, el("td", {}, label),
        el("td", {}, select(mapping.columns[role] || "", columns, (v) => change((m) => { if (v) m.columns[role] = v; else delete m.columns[role]; }), T("– keine –"))),
        el("td", {}, number ? [select(number.chosen, info.number_styles, (v) => change((m) => { if (v) m.number_styles[role] = v; else delete m.number_styles[role]; }),
          number.style === "none" ? T("ganze Zahlen") : T("– wählen –")), number.style === "ambiguous" || number.style === "conflict" ? el("span", { class: "muted small" }, T(" nicht eindeutig: {0}", number.examples.join(", "))) : ""] : ""));
    });
    const labelRows = info.labels.map((l) => el("tr", {}, el("td", {}, l.label || T("(leer)")), el("td", { class: "num" }, l.count),
      el("td", {}, l.fixed ? T("nicht importieren") : select(l.chosen || "", info.types, (v) => change((m) => { if (v) m.type_map[l.label] = v; else delete m.type_map[l.label]; }), T("– zuordnen –"))),
      el("td", { class: "muted small wrap" }, l.reason || (l.chosen ? "" : T("unbekannt: bitte zuordnen")))));
    const profileName = el("input", { placeholder: T("Profilname"), size: 16 });
    const profiles = el("div", { class: "head" },
      info.profiles.length ? el("label", {}, T("Profil laden "), select("", Object.fromEntries(info.profiles.map((p) => [p, p])), (v) => { if (v) { ready(null); analyse({ profile: v }); } }, "–")) : "",
      profileName, el("button", { onclick: async () => {
        try { await post("/api/import/profiles", { name: profileName.value, mapping }); analyse({ mapping }); } catch (error) { alert(error.message); }
      } }, T("Als Profil speichern")));
    const apply = el("button", { class: "primary", disabled: info.problems.length > 0, onclick: () => normalize(result) }, T("Zuordnung anwenden"));
    const result = el("div");
    box.replaceChildren(
      panel(T("Datei: {0} Zeilen", info.row_count), format, sample),
      el("div", { class: "grid cols-2" },
        panel(T("Spaltenzuordnung"), el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, [T("Feld"), T("Spalte der Datei"), T("Zahlenformat")].map((h) => el("th", {}, h)))), el("tbody", {}, roleRows)))),
        panel(T("Transaktionsarten"), labelRows.length ? el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, [T("In der Datei"), T("Zeilen"), T("Zuordnung"), ""].map((h) => el("th", {}, h)))), el("tbody", {}, labelRows)))
          : el("p", { class: "muted" }, T("Erst die Spalte Transaktionsart zuordnen.")))),
      panel(null, profiles,
        info.problems.length ? el("div", { class: "note warning" }, T("Noch zu entscheiden:"), el("ul", {}, info.problems.map((p) => el("li", {}, p)))) : el("div", { class: "note ok" }, T("Alle Formate und Arten sind zugeordnet.")),
        el("div", { class: "head" }, apply)),
      result);
  }

  async function normalize(target) {
    target.replaceChildren(el("div", { class: "loading" }, T("wende Zuordnung an …")));
    try {
      const r = await post("/api/import/universal/normalize", { file_id: await upload(), mapping, portfolio_id: depotId() });
      const rows = r.rows.filter((x) => x.status !== "ok");
      target.replaceChildren(panel(T("Ergebnis der Zuordnung"),
        el("div", { class: `note ${r.counts.error ? "warning" : "ok"}` }, T("{0} Zeilen gehen in die Prüfung, {1} werden nicht importiert, {2} sind fehlerhaft und werden ausgelassen.", r.counts.ok, r.counts.skipped, r.counts.error)),
        rows.length ? el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, [T("Zeile"), T("Stand"), T("Grund"), T("Inhalt")].map((h) => el("th", {}, h)))),
          el("tbody", {}, rows.map((x) => el("tr", { class: x.status === "error" ? "blocker" : "" }, el("td", { class: "num" }, x.row), el("td", {}, STATUS[x.status]),
            el("td", { class: "wrap" }, x.message), el("td", { class: "muted small wrap" }, Object.values(x.source).filter(Boolean).join(" · "))))))) : "",
        r.canonical_file_id ? el("p", { class: "muted small" }, T("Jetzt „Prüfen“: Duplikate, neue Wertpapiere und Strategien zeigt die übliche Importprüfung.")) : ""));
      ready(r.canonical_file_id || null);
    } catch (error) {
      target.replaceChildren(el("div", { class: "note blocker" }, T("Fehler: {0}", error.message)));
      ready(null);
    }
  }

  box.append(el("button", { onclick: () => analyse() }, T("Datei analysieren")));
  return { node: box, reset: () => { info = null; mapping = null; ready(null); box.replaceChildren(el("button", { onclick: () => analyse() }, T("Datei analysieren"))); } };
}
