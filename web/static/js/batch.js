// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Several transactions or opening holdings at once (v1.10.0): a plain table on the page Transaktionen. Rows can be added, edited, removed or pasted
// from the clipboard (e.g. copied from a spreadsheet); depot, broker and currency are set once for all rows. "Alle prüfen" books every row on a copy
// of the database through the path of a single entry and shows each row's result or error; "Alle buchen" books all rows or none, only for exactly
// the checked table. Data: /api/manual-transactions/batch (engine module manual_transactions).

import { DASH, el, get, num, panel, portfolioId, post, qty } from "./core.js";

const COLUMNS = [["transaction_type", "Art", 9], ["trade_date", "Datum", 9], ["isin", "ISIN", 12], ["name", "Name (neues Wertpapier)", 14], ["shares", "Stück", 6],
  ["price", "Kurs", 7], ["gross", "Brutto", 8], ["fees", "Gebühren", 6], ["taxes", "Steuern", 6], ["fx_rate", "Devisenkurs", 6], ["net", "Netto", 8],
  ["strategy", "Strategie", 8], ["original_purchase_date", "Kaufdatum urspr.", 9], ["reference", "Referenz", 10]];
const KINDS = ["Kauf", "Verkauf", "Dividende", "Anfangsbestand"];
const KIND_TEXT = { BUY: "Kauf", SELL: "Verkauf", DIVIDEND: "Dividende", OPENING: "Anfangsbestand" };

/** The table form; ``done`` reloads the transaction list after a booking. */
export async function batchForm(done) {
  const choices = await get("/api/manual-transactions/choices");
  const box = el("section", { class: "panel booking" });
  const body = el("tbody");
  const result = el("div");
  let checked = null;

  const depot = el("select", {}, el("option", { value: "" }, "– Depot wählen –"), choices.depots.map((d) => el("option", { value: String(d.id) }, d.name)));
  depot.value = choices.depots.some((d) => String(d.id) === portfolioId()) ? portfolioId() : choices.depots.length === 1 ? String(choices.depots[0].id) : "";
  const broker = el("input", { size: 12 });
  const currency = el("input", { value: "EUR", maxlength: 3, size: 4, style: "text-transform:uppercase" });
  const adjust = el("input", { type: "checkbox" });
  const lists = el("span", {}, el("datalist", { id: "batch-kinds" }, KINDS.map((k) => el("option", { value: k }))),
    el("datalist", { id: "batch-strategies" }, ["Long-Term", "Swing"].map((k) => el("option", { value: k }))));

  const stale = () => { checked = null; book.disabled = true; };
  const addRow = (values = {}) => {
    const cells = COLUMNS.map(([key, , size]) => el("td", {}, el("input", { "data-key": key, value: values[key] ?? "", size,
      list: key === "transaction_type" ? "batch-kinds" : key === "strategy" ? "batch-strategies" : null, oninput: stale })));
    const tr = el("tr", {}, cells, el("td", { class: "muted small wrap", "data-msg": "" }), el("td", {}, el("button", { title: "Zeile entfernen", onclick: () => { tr.remove(); stale(); } }, "×")));
    body.append(tr);
  };
  const filled = () => [...body.querySelectorAll("tr")].filter((tr) => [...tr.querySelectorAll("input")].some((i) => i.value.trim()));  // empty rows are left out
  const rows = () => filled().map((tr) => Object.fromEntries([...tr.querySelectorAll("input")].map((i) => [i.dataset.key, i.value.trim()])));
  const common = () => ({ portfolio_id: depot.value ? Number(depot.value) : null, broker: broker.value.trim() || null, currency: currency.value.trim().toUpperCase() || "EUR",
    adjust_cash: adjust.checked });
  [depot, broker, currency, adjust].forEach((i) => i.addEventListener("change", stale));

  const paste = el("textarea", { rows: 3, placeholder: "Zeilen aus einer Tabelle hier einfügen (Spalten wie oben, durch Tabulator oder Semikolon getrennt; eine Kopfzeile mit den Spaltennamen ist erlaubt)" });
  paste.addEventListener("paste", () => setTimeout(() => {
    const lines = paste.value.split(/\r?\n/).filter((l) => l.trim());
    if (!lines.length) return;
    const split = (l) => l.split(l.includes("\t") ? "\t" : ";").map((c) => c.trim());
    let order = COLUMNS.map(([key]) => key);
    const first = split(lines[0]);
    const byLabel = Object.fromEntries(COLUMNS.map(([key, label]) => [label.toLowerCase(), key]));
    if (first.some((c) => byLabel[c.toLowerCase()])) { order = first.map((c) => byLabel[c.toLowerCase()] || null); lines.shift(); }
    const keep = filled();
    [...body.querySelectorAll("tr")].filter((tr) => !keep.includes(tr)).forEach((tr) => tr.remove());
    for (const line of lines) addRow(Object.fromEntries(split(line).map((v, i) => [order[i], v]).filter(([k]) => k)));
    paste.value = "";
    stale();
  }, 0));

  const send = async (save) => {
    const request = { rows: rows(), common: common() };
    if (!request.common.portfolio_id) throw new Error("Bitte das Depot wählen: alle Zeilen werden in genau dieses Depot gebucht.");
    const r = await post("/api/manual-transactions/batch", { ...request, save });
    const messages = filled().map((tr) => tr.querySelector("[data-msg]"));
    r.rows.forEach((line, i) => {
      if (!messages[i]) return;
      messages[i].textContent = line.ok ? "ok" : line.message;
      messages[i].closest("tr").className = line.ok ? "" : "blocker";
    });
    return { request, r };
  };
  const check = el("button", { class: "primary", onclick: async () => {
    result.replaceChildren(el("div", { class: "loading" }, "prüft alle Zeilen auf einer Kopie …"));
    try {
      const { request, r } = await send(false);
      checked = r.ok ? JSON.stringify(request) : null;
      book.disabled = !checked;
      result.replaceChildren(summary(r));
    } catch (error) {
      result.replaceChildren(el("div", { class: "note error" }, error.message));
    }
  } }, "Alle prüfen");
  const book = el("button", { disabled: true, onclick: async () => {
    if (checked !== JSON.stringify({ rows: rows(), common: common() })) { stale(); result.replaceChildren(el("div", { class: "note warning" }, "Die Tabelle hat sich geändert: bitte erneut prüfen.")); return; }
    if (!confirm(`${rows().length} Zeilen jetzt buchen? Gebucht wird alles oder nichts.`)) return;
    book.disabled = true;
    try {
      const { r } = await send(true);
      if (!r.written) { result.replaceChildren(summary(r)); return; }
      box.replaceChildren(el("div", { class: "note ok" }, `${r.count} Zeilen gebucht. Bestand, Einstand, Ergebnis und Performance sind neu berechnet.`));
      done(r);
    } catch (error) {
      result.replaceChildren(el("div", { class: "note error" }, `Nichts gebucht: ${error.message}`));
    }
  } }, "Alle buchen");

  for (let i = 0; i < 3; i += 1) addRow();
  box.append(el("h2", {}, "Mehrere Transaktionen erfassen"),
    el("p", { class: "muted small" }, "Je Zeile eine beim Broker ausgeführte Transaktion oder ein Anfangsbestand. Zahlen mit Dezimalkomma oder -punkt; ein mehrdeutiger Wert wie 1.085 wird nicht geraten. Depotüberträge einzeln erfassen."),
    el("div", { class: "head" }, el("label", {}, "Depot ", depot), el("label", {}, "Broker ", broker), el("label", {}, "Währung ", currency),
      el("label", { class: "check" }, adjust, " Cash des Depots je Buchung anpassen")),
    lists,
    el("div", { class: "table-wrap" }, el("table", { class: "batch" }, el("thead", {}, el("tr", {}, COLUMNS.map(([, label]) => el("th", {}, label)), el("th", {}, "Prüfung"), el("th", {}, ""))), body)),
    el("div", { class: "actions" }, el("button", { onclick: () => { addRow(); stale(); } }, "Zeile hinzufügen"), check, book, el("button", { onclick: () => box.remove() }, "Schließen")),
    paste, result);
  return box;
}

function summary(r) {
  const position = (p) => (p ? `${qty(p.shares)} Stück · Einstand ${num(p.remaining_cost_basis, 2)} ${p.currency || "EUR"}` : "keine Position");
  return panel(r.written ? "Gebucht" : "Prüfung (noch nicht gebucht)",
    el("div", { class: `note ${r.ok ? "ok" : "warning"}` }, r.ok ? `Alle ${r.count} Zeilen sind buchbar.` : `${r.errors} von ${r.count} Zeilen sind nicht buchbar (siehe Spalte Prüfung). Gebucht wird erst, wenn alle Zeilen buchbar sind.`),
    el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, ["Zeile", "Art", "Wertpapier", "Tag", "Stück", "Betrag"].map((h) => el("th", {}, h)))),
      el("tbody", {}, r.rows.filter((x) => x.ok).map((x) => el("tr", {}, el("td", { class: "num" }, x.row), el("td", {}, KIND_TEXT[x.kind] || x.kind), el("td", {}, x.name || DASH),
        el("td", {}, x.day), el("td", { class: "num" }, qty(x.shares)), el("td", { class: "num" }, `${num(x.amount, 2)} ${x.currency}`)))))),
    r.positions.length ? el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, ["Wertpapier", "vorher", "nachher"].map((h) => el("th", {}, h)))),
      el("tbody", {}, r.positions.map((p) => el("tr", {}, el("td", {}, p.name), el("td", {}, position(p.before)), el("td", {}, position(p.after))))))) : "");
}
