// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Several transactions or opening holdings at once (v1.10.0): a plain table on the page Transaktionen. Rows can be added, edited, removed or pasted
// from the clipboard (e.g. copied from a spreadsheet); depot, broker and currency are set once for all rows. "Alle prüfen" books every row on a copy
// of the database through the path of a single entry and shows each row's result or error; "Alle buchen" books all rows or none, only for exactly
// the checked table. Data: /api/manual-transactions/batch (engine module manual_transactions).

import { DASH, el, get, num, panel, portfolioId, post, qty, T } from "./core.js";

const COLUMNS = [["transaction_type", T("Art"), 9], ["trade_date", T("Datum"), 9], ["isin", "ISIN", 12], ["name", T("Name (neues Wertpapier)"), 14], ["shares", T("Stück"), 6],
  ["price", T("Kurs"), 7], ["gross", T("Brutto"), 8], ["fees", T("Gebühren"), 6], ["taxes", T("Steuern"), 6], ["fx_rate", T("Devisenkurs"), 6], ["net", T("Netto"), 8],
  ["strategy", T("Strategie"), 8], ["original_purchase_date", T("Kaufdatum urspr."), 9], ["reference", T("Referenz"), 10]];
const KINDS = [T("Kauf"), T("Verkauf"), T("Dividende"), T("Anfangsbestand")];
const KIND_TEXT = { BUY: T("Kauf"), SELL: T("Verkauf"), DIVIDEND: T("Dividende"), OPENING: T("Anfangsbestand") };

/** The table form; ``done`` reloads the transaction list after a booking. */
export async function batchForm(done) {
  const choices = await get("/api/manual-transactions/choices");
  const box = el("section", { class: "panel booking" });
  const body = el("tbody");
  const result = el("div");
  let checked = null;

  const depot = el("select", {}, el("option", { value: "" }, T("– Depot wählen –")), choices.depots.map((d) => el("option", { value: String(d.id) }, d.name)));
  depot.value = choices.depots.some((d) => String(d.id) === portfolioId()) ? portfolioId() : choices.depots.length === 1 ? String(choices.depots[0].id) : "";
  const broker = el("input", { size: 12 });
  const currency = el("input", { value: "EUR", maxlength: 3, size: 4, style: "text-transform:uppercase" });
  const adjust = el("input", { type: "checkbox" });
  const lists = el("span", {}, el("datalist", { id: "batch-kinds" }, KINDS.map((k) => el("option", { value: k }))),
    el("datalist", { id: "batch-strategies" }, [T("Long-Term"), T("Swing")].map((k) => el("option", { value: k }))));

  const stale = () => { checked = null; book.disabled = true; };
  const addRow = (values = {}) => {
    const cells = COLUMNS.map(([key, , size]) => el("td", {}, el("input", { "data-key": key, value: values[key] ?? "", size,
      list: key === "transaction_type" ? "batch-kinds" : key === "strategy" ? "batch-strategies" : null, oninput: stale })));
    const tr = el("tr", {}, cells, el("td", { class: "muted small wrap", "data-msg": "" }), el("td", {}, el("button", { title: T("Zeile entfernen"), onclick: () => { tr.remove(); stale(); } }, "×")));
    body.append(tr);
  };
  const filled = () => [...body.querySelectorAll("tr")].filter((tr) => [...tr.querySelectorAll("input")].some((i) => i.value.trim()));  // empty rows are left out
  const rows = () => filled().map((tr) => Object.fromEntries([...tr.querySelectorAll("input")].map((i) => [i.dataset.key, i.value.trim()])));
  const common = () => ({ portfolio_id: depot.value ? Number(depot.value) : null, broker: broker.value.trim() || null, currency: currency.value.trim().toUpperCase() || "EUR",
    adjust_cash: adjust.checked });
  [depot, broker, currency, adjust].forEach((i) => i.addEventListener("change", stale));

  const paste = el("textarea", { rows: 3, placeholder: T("Zeilen aus einer Tabelle hier einfügen (Spalten wie oben, durch Tabulator oder Semikolon getrennt; eine Kopfzeile mit den Spaltennamen ist erlaubt)") });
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
    if (!request.common.portfolio_id) throw new Error(T("Bitte das Depot wählen: alle Zeilen werden in genau dieses Depot gebucht."));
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
    result.replaceChildren(el("div", { class: "loading" }, T("prüft alle Zeilen auf einer Kopie …")));
    try {
      const { request, r } = await send(false);
      checked = r.ok ? JSON.stringify(request) : null;
      book.disabled = !checked;
      result.replaceChildren(summary(r));
    } catch (error) {
      result.replaceChildren(el("div", { class: "note error" }, error.message));
    }
  } }, T("Alle prüfen"));
  const book = el("button", { disabled: true, onclick: async () => {
    if (checked !== JSON.stringify({ rows: rows(), common: common() })) { stale(); result.replaceChildren(el("div", { class: "note warning" }, T("Die Tabelle hat sich geändert: bitte erneut prüfen."))); return; }
    if (!confirm(T("{0} Zeilen jetzt buchen? Gebucht wird alles oder nichts.", rows().length))) return;
    book.disabled = true;
    try {
      const { r } = await send(true);
      if (!r.written) { result.replaceChildren(summary(r)); return; }
      box.replaceChildren(el("div", { class: "note ok" }, T("{0} Zeilen gebucht. Bestand, Einstand, Ergebnis und Performance sind neu berechnet.", r.count)));
      done(r);
    } catch (error) {
      result.replaceChildren(el("div", { class: "note error" }, T("Nichts gebucht: {0}", error.message)));
    }
  } }, T("Alle buchen"));

  for (let i = 0; i < 3; i += 1) addRow();
  box.append(el("h2", {}, T("Mehrere Transaktionen erfassen")),
    el("p", { class: "muted small" }, T("Je Zeile eine beim Broker ausgeführte Transaktion oder ein Anfangsbestand. Zahlen mit Dezimalkomma oder -punkt; ein mehrdeutiger Wert wie 1.085 wird nicht geraten. Depotüberträge einzeln erfassen.")),
    el("div", { class: "head" }, el("label", {}, T("Depot "), depot), el("label", {}, T("Broker "), broker), el("label", {}, T("Währung "), currency),
      el("label", { class: "check" }, adjust, T(" Cash des Depots je Buchung anpassen"))),
    lists,
    el("div", { class: "table-wrap" }, el("table", { class: "batch" }, el("thead", {}, el("tr", {}, COLUMNS.map(([, label]) => el("th", {}, label)), el("th", {}, T("Prüfung")), el("th", {}, ""))), body)),
    el("div", { class: "actions" }, el("button", { onclick: () => { addRow(); stale(); } }, T("Zeile hinzufügen")), check, book, el("button", { onclick: () => box.remove() }, T("Schließen"))),
    paste, result);
  return box;
}

function summary(r) {
  const position = (p) => (p ? T("{0} Stück · Einstand {1} {2}", qty(p.shares), num(p.remaining_cost_basis, 2), p.currency || "EUR") : T("keine Position"));
  return panel(r.written ? T("Gebucht") : T("Prüfung (noch nicht gebucht)"),
    el("div", { class: `note ${r.ok ? "ok" : "warning"}` }, r.ok ? T("Alle {0} Zeilen sind buchbar.", r.count) : T("{0} von {1} Zeilen sind nicht buchbar (siehe Spalte Prüfung). Gebucht wird erst, wenn alle Zeilen buchbar sind.", r.errors, r.count)),
    el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, [T("Zeile"), T("Art"), T("Wertpapier"), T("Tag"), T("Stück"), T("Betrag")].map((h) => el("th", {}, h)))),
      el("tbody", {}, r.rows.filter((x) => x.ok).map((x) => el("tr", {}, el("td", { class: "num" }, x.row), el("td", {}, KIND_TEXT[x.kind] || x.kind), el("td", {}, x.name || DASH),
        el("td", {}, x.day), el("td", { class: "num" }, qty(x.shares)), el("td", { class: "num" }, `${num(x.amount, 2)} ${x.currency}`)))))),
    r.positions.length ? el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, [T("Wertpapier"), T("vorher"), T("nachher")].map((h) => el("th", {}, h)))),
      el("tbody", {}, r.positions.map((p) => el("tr", {}, el("td", {}, p.name), el("td", {}, position(p.before)), el("td", {}, position(p.after))))))) : "");
}
