// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Kapital (#/capital): the cash of the depot chosen in the header (new balance, deposit, withdrawal) and stock splits.
// Data: /api/capital-state (Manage-TradingCapitalState.record_cash) and /api/corporate-actions (Manage-TradingCorporateActions.split_and_rebuild).
// "Prüfen" shows what saving would change and writes nothing; "Speichern" is only possible for exactly the checked values. Nothing is computed here.

import { DASH, dataTable, el, eur, get, kv, num, panel, portfolioId, post, qty, T } from "./core.js";

// a reconciliation status of the engine ("Abweichung: Stückzahl, Einstand") in the chosen language
const reconStatus = (status) => (String(status || "").startsWith("Abweichung: ") ? T("Abweichung: ") + status.slice(12).split(", ").map((x) => T(x)).join(", ") : T(String(status || "")));

const MODES = [["deposit", T("Einzahlung")], ["withdrawal", T("Auszahlung")], ["set", T("Neuer Cash-Stand (laut Broker)")]];
const today = () => new Date().toISOString().slice(0, 10);

export async function render(target) {
  const [cash, choices] = await Promise.all([get("/api/capital-state"), get("/api/manual-transactions/choices")]);
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Kapital")),
      el("div", { class: "muted small" }, T("{0} · Cash-Bestand und Kapitalmaßnahmen", cash.portfolio || T("Gesamt"))))),
    cashPanel(cash, () => render(target)),
    splitPanel(choices),
    portfolioId() ? await reconcilePanel() : panel(T("Abgleich mit dem Broker"), el("p", { class: "muted" }, T("Oben ein Depot wählen: der Abgleich gilt immer genau einem Depot."))));
}

/** The broker statement of the depot against VIPER-AI's positions and cash (read only; differences are solved by bookings, never automatically). */
async function reconcilePanel() {
  const start = await post("/api/reconciliation", { positions: [] });
  const body = el("tbody");
  const result = el("div");
  const addRow = (line = {}) => {
    const input = (key, value, size) => el("input", { "data-key": key, value: value ?? "", size, inputmode: key === "security" ? null : "decimal" });
    body.append(el("tr", {}, el("td", {}, line.name ? `${line.name} ` : "", line.name ? el("span", { class: "muted small" }, line.security) : input("security", "", 14),
      line.name ? el("input", { type: "hidden", "data-key": "security", value: line.security }) : ""),
      el("td", { class: "num" }, line.name ? `${qty(line.viper_shares)} · ${num(line.viper_cost, 2)} ${line.currency || "EUR"}` : DASH),
      el("td", {}, input("shares", "", 8)), el("td", {}, input("cost_basis", "", 10))));
  };
  start.positions.forEach(addRow);
  const cashInput = el("input", { inputmode: "decimal", size: 10 });
  const paste = el("textarea", { rows: 2, style: "width:100%", placeholder: T("Optional: Zeilen der Depotübersicht einfügen (ISIN; Stück; Einstand)") });
  paste.addEventListener("paste", () => setTimeout(() => {
    for (const line of paste.value.split(/\r?\n/).filter((l) => l.trim())) {
      const [security, shares, cost] = line.split(line.includes("\t") ? "\t" : ";").map((c) => c.trim());
      let row = [...body.querySelectorAll("tr")].find((tr) => tr.querySelector("[data-key=security]").value.toUpperCase() === (security || "").toUpperCase());
      if (!row) { addRow(); row = body.lastChild; row.querySelector("[data-key=security]").value = security || ""; }
      row.querySelector("[data-key=shares]").value = shares || "";
      row.querySelector("[data-key=cost_basis]").value = cost || "";
    }
    paste.value = "";
  }, 0));
  const run = el("button", { class: "primary", onclick: async () => {
    const positions = [...body.querySelectorAll("tr")].map((tr) => Object.fromEntries([...tr.querySelectorAll("input")].map((i) => [i.dataset.key, i.value.trim()])));
    try {
      result.replaceChildren(report(await post("/api/reconciliation", { positions, cash: cashInput.value.trim() || null })));
    } catch (error) {
      result.replaceChildren(el("div", { class: "note error" }, error.message));
    }
  } }, T("Abgleichen"));
  return panel(T("Abgleich mit dem Broker"),
    el("p", { class: "muted small" }, T("Stückzahl und Einstand laut Depotauszug eintragen (leer = nicht angegeben). Der Abgleich schreibt nichts: eine Abweichung lösen Sie mit der fehlenden Buchung, einer Korrektur oder einem Storno unter Transaktionen oder dem Cash-Stand oben.")),
    el("div", { class: "table-wrap" }, el("table", { class: "batch" }, el("thead", {}, el("tr", {}, [T("Wertpapier"), T("VIPER-AI: Stück · Einstand"), T("Broker: Stück"), T("Broker: Einstand")].map((h) => el("th", {}, h)))), body)),
    el("div", { class: "actions" }, el("button", { onclick: () => addRow() }, T("Position hinzufügen")), el("label", {}, T("Cash laut Broker "), cashInput), run),
    paste, result);
}

function report(r) {
  const money = (v, c = "EUR") => (v === null || v === undefined ? DASH : `${num(v, 2)} ${c}`);
  const rows = r.positions.filter((p) => p.status !== "offen");
  return panel(r.differences ? `${r.differences} ${r.differences === 1 ? T("Abweichung") : T("Abweichungen")}` : T("Keine Abweichung"),
    el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, [T("Wertpapier"), T("Stück VIPER-AI"), T("Stück Broker"), T("Differenz"), T("Einstand VIPER-AI"), T("Einstand Broker"), T("Differenz"), T("Stand")].map((h) => el("th", {}, h)))),
      el("tbody", {}, rows.map((p) => el("tr", { class: p.status === "stimmt" ? "" : "warning" }, el("td", {}, p.name || p.security), el("td", { class: "num" }, qty(p.viper_shares)),
        el("td", { class: "num" }, qty(p.broker_shares)), el("td", { class: "num" }, qty(p.shares_diff)), el("td", { class: "num" }, money(p.viper_cost, p.currency || "EUR")),
        el("td", { class: "num" }, money(p.broker_cost, p.currency || "EUR")), el("td", { class: "num" }, money(p.cost_diff, p.currency || "EUR")), el("td", { class: "wrap" }, p.message ? T(p.message) : reconStatus(p.status))))))),
    kv([[T("Cash"), T("VIPER-AI {0}{1} · Broker {2} · {3}{4}", money(r.cash.viper), r.cash.as_of ? T(" (Stand {0})", String(r.cash.as_of).slice(0, 10)) : "", money(r.cash.broker), r.cash.diff !== null ? T("Differenz {0} · ", money(r.cash.diff)) : "", reconStatus(r.cash.status))]]),
    r.duplicates.length ? el("div", { class: "note warning" }, T("Möglicherweise doppelt erfasst (gleiches Wertpapier, Art, Tag, Stück und Betrag): "),
      r.duplicates.map((d) => T("{0} {1} am {2}: Transaktionen {3}", d.name, d.transaction_type, d.day, d.transaction_ids.join(", "))).join("; "), T(". Unter Transaktionen prüfen und eine davon stornieren, falls es keine zwei Teilausführungen sind.")) : "");
}

/** A form with "Prüfen" (preview) and "Speichern" (only for the values of the last successful check). */
function checkedForm(fields, send, describe, done) {
  const result = el("div");
  let checked = null;
  const values = () => Object.fromEntries(Object.entries(fields).map(([k, node]) => [k, node.value === "" ? null : node.value]));
  const stale = () => { checked = null; save.disabled = true; };
  for (const node of Object.values(fields)) { node.addEventListener("input", stale); node.addEventListener("change", stale); }
  const check = el("button", { class: "primary", onclick: async () => {
    result.replaceChildren(el("div", { class: "loading" }, T("prüft …")));
    try {
      const body = values();
      const r = await send({ ...body, save: false });
      checked = JSON.stringify(body);
      save.disabled = false;
      result.replaceChildren(panel(T("Auswirkung (noch nicht gespeichert)"), describe(r)));
    } catch (error) {
      result.replaceChildren(el("div", { class: "note error" }, error.message));
    }
  } }, T("Prüfen"));
  const save = el("button", { disabled: true, onclick: async () => {
    const body = values();
    if (JSON.stringify(body) !== checked) { stale(); return; }
    save.disabled = true;
    try {
      const r = await send({ ...body, save: true });
      result.replaceChildren(el("div", { class: "note ok" }, T("Gespeichert.")), describe(r));
      checked = null;
      if (done) setTimeout(done, 1500);
    } catch (error) {
      result.replaceChildren(el("div", { class: "note error" }, T("Nicht gespeichert: {0}", error.message)));
    }
  } }, T("Speichern"));
  return { actions: el("div", { class: "actions" }, check, save), result };
}

const field = (label, node, hint) => el("label", { class: "field" }, el("span", { class: "lbl" }, label, hint ? el("span", { class: "muted small" }, ` ${hint}`) : null), node);
const decimal = () => el("input", { inputmode: "decimal", style: "width:100%" });

function cashPanel(cash, done) {
  const current = kv([
    [T("Cash verfügbar"), eur(cash.cash_available, 2)],
    [T("Kauflimit"), eur(cash.buying_power, 2)],
    [T("Stand"), cash.as_of || DASH],
    [T("Quelle"), cash.source || DASH],
  ]);
  if (!portfolioId()) {
    return panel(T("Cash-Bestand"), current, el("div", { class: "note" }, T("Gesamtsicht aller Depots. Zum Erfassen oben genau ein Depot wählen.")));
  }
  const inputs = {
    mode: el("select", {}, MODES.map(([v, t]) => el("option", { value: v }, t))),
    as_of: el("input", { type: "date", value: today() }),
    amount: decimal(),
    cash_available: decimal(),
    buying_power: decimal(),
    notes: el("input", { placeholder: T("z. B. Überweisung vom Girokonto") }),
  };
  const rows = {
    amount: field(T("Betrag"), inputs.amount, T("(EUR)")),
    cash_available: field(T("Cash laut Broker"), inputs.cash_available, T("(EUR)")),
    buying_power: field(T("Kauflimit"), inputs.buying_power, T("(optional)")),
  };
  const sync = () => {
    const set = inputs.mode.value === "set";
    rows.amount.hidden = set; rows.cash_available.hidden = !set; rows.buying_power.hidden = !set;
  };
  inputs.mode.addEventListener("change", sync);
  const describe = (r) => kv([
    [T("Depot"), cash.portfolio || DASH],
    [T("Cash vorher"), `${eur(r.before && r.before.cash_available, 2)}${r.before && r.before.as_of ? T(" (Stand {0})", r.before.as_of) : ""}`],
    [T("Cash nachher"), T("{0} (Stand {1})", eur(r.after.cash_available, 2), r.after.as_of)],
    [T("Kauflimit nachher"), eur(r.after.buying_power, 2)],
  ]);
  const form = checkedForm(inputs, (body) => post("/api/capital-state", body), describe, done);
  sync();
  return panel(T("Cash-Bestand"), current,
    el("p", { class: "muted small" }, T("Der Cash ist ein Bestand zum Stichtag, keine Buchung. Eine Einzahlung oder Auszahlung erhöht oder senkt den letzten Stand; ")
      + T("Käufe, Verkäufe und Dividenden passen den Cash auf der Seite Transaktionen an („Cash anpassen“).")),
    el("div", { class: "form-grid" }, field(T("Art"), inputs.mode), field(T("Stichtag"), inputs.as_of), rows.amount, rows.cash_available, rows.buying_power,
      field(T("Notiz"), inputs.notes)),
    form.actions, form.result);
}

function splitPanel(choices) {
  const securities = [["", T("– Wertpapier wählen –")],
    ...choices.securities.map((s) => [s.id, `${s.name}${s.symbol ? ` (${s.symbol})` : ""}${s.isin ? ` · ${s.isin}` : ""}${s.held > 0 ? T(" · im Bestand") : ""}`])];
  const inputs = {
    security_id: el("select", {}, securities.map(([v, t]) => el("option", { value: v }, t))),
    effective_date: el("input", { type: "date" }),
    ratio_numerator: el("input", { inputmode: "decimal", placeholder: "z. B. 4", style: "width:100%" }),
    ratio_denominator: el("input", { inputmode: "decimal", placeholder: "z. B. 1", style: "width:100%" }),
    source_reference: el("input", { placeholder: T("z. B. Depotmitteilung") }),
    notes: el("input", {}),
  };
  const existing = el("div");
  const positions = (rows) => dataTable(rows || [], [
    { key: "portfolio", label: T("Depot") },
    { key: "shares", label: T("Stück"), num: true, fmt: qty },
    { key: "avg_cost", label: T("Ø Einstand"), num: true, fmt: (v, r) => (v === null || v === undefined ? DASH : `${num(v, 4)} ${r.currency || ""}`) },
    { key: "remaining_cost_basis", label: T("Einstandswert"), num: true, fmt: (v, r) => (v === null || v === undefined ? DASH : `${num(v, 2)} ${r.currency || ""}`) },
  ], { empty: T("Keine Position") });
  inputs.security_id.addEventListener("change", async () => {
    if (!inputs.security_id.value) { existing.replaceChildren(); return; }
    const data = await get(`/api/corporate-actions/${inputs.security_id.value}`);
    existing.replaceChildren(
      data.actions.length ? dataTable(data.actions, [
        { key: "effective_date", label: T("Wirksam ab") },
        { key: "ratio", label: T("Verhältnis"), fmt: (v, r) => `${num(r.ratio_numerator, 4)} : ${num(r.ratio_denominator, 4)}` },
        { key: "source", label: T("Quelle") }, { key: "notes", label: T("Notiz") },
      ]) : el("p", { class: "muted small" }, data.schema_available === false ? data.message : T("Noch keine Kapitalmaßnahme erfasst.")),
      positions(data.positions));
  });
  const describe = (r) => el("div", {}, el("p", { class: "small" }, T("Positionen vorher")), positions(r.before), el("p", { class: "small" }, T("Positionen nachher")), positions(r.after),
    el("p", { class: "muted small" }, T("Stückzahl und Durchschnittskurs werden über die Split-Faktoren neu aufgebaut; der Einstandswert bleibt, es wird keine Buchung erfunden.")));
  const form = checkedForm(inputs, (body) => post("/api/corporate-actions/split", body), describe,
    () => inputs.security_id.dispatchEvent(new Event("change"))); // after saving: the stored splits and the rebuilt positions
  return panel(T("Stock-Split"),
    el("p", { class: "muted small" }, T("Verhältnis neu : alt, z. B. 4 : 1 – aus 1 Aktie werden 4. Ein Reverse-Split 1 : 10 macht aus 10 Aktien eine.")),
    el("div", { class: "form-grid" }, field(T("Wertpapier"), inputs.security_id), field(T("Wirksam ab"), inputs.effective_date),
      field(T("Stück neu"), inputs.ratio_numerator), field(T("Stück alt"), inputs.ratio_denominator), field(T("Referenz"), inputs.source_reference), field(T("Notiz"), inputs.notes)),
    existing, form.actions, form.result);
}
