// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Manual transactions on the page Transaktionen: record a buy, sell, dividend or depot transfer that was executed at the broker, or correct a stored one;
// "Anfangsbestand (Übernahme)" takes over a holding of an existing depot at a takeover day without inventing its earlier purchases.
// Data: /api/manual-transactions (engine module manual_transactions). "Auswirkung prüfen" runs the booking on a copy of the database and shows what saving
// would change; "Speichern" is only possible for exactly the checked values. No order, no broker connection.

import { DASH, el, eur, get, kv, num, panel, portfolioId, post, qty } from "./core.js";

const KIND_TEXT = { BUY: "Kauf", SELL: "Verkauf", DIVIDEND: "Dividende", TRANSFER: "Depotübertrag", OPENING: "Anfangsbestand (Übernahme)" };
// labels that differ for a takeover: the trade day is the takeover day, the price the average purchase price, the gross amount the cost basis
const OPENING_LABELS = { trade_date: ["Handelstag", "Übernahmestichtag"], price: ["Kurs", "Ø Kaufkurs"], gross: ["Bruttobetrag", "Einstandswert"] };
const TAXES = [["kapest", "KapESt"], ["soli", "Soli"], ["kist", "KiSt"], ["withholding_tax", "Quellensteuer"]];
const OPEN_ITEMS = {
  STRATEGY_ASSIGNMENT_REQUIRED: "Die neue Position hat noch keine Strategie (Long-Term oder Swing): bitte unten wählen.",
  CAMPAIGN_INITIALIZATION_REQUIRED: "Die Swing-Kampagne kann nicht automatisch angelegt werden (Kampagnenverwaltung: viper-ai run Manage-TradingSwingCampaigns.py).",
  CAMPAIGN_RECONCILIATION_REQUIRED: "Die Swing-Kampagne passt nicht zur Position; bitte im Planner prüfen.",
  MARKET_DATA_MISSING: "Für das Wertpapier gibt es noch keine Kurse (Stammdaten → Kurse laden).",
};
const money = (v, currency = "EUR") => (v === null || v === undefined ? DASH : `${num(v, 2)} ${currency}`);

/** The form for a new entry (``existing`` = null) or for the correction of transaction ``existing.transaction_id``; ``done`` reloads the list. */
export async function bookingForm(existing, done) {
  const choices = await get("/api/manual-transactions/choices");
  const values = existing || { transaction_type: "BUY", portfolio_id: portfolioId() || (choices.depots[0] || {}).id, currency: "EUR", trade_date: new Date().toISOString().slice(0, 10) };
  const editing = Boolean(existing);
  const box = el("section", { class: "panel booking" });
  const result = el("div");
  const inputs = {};
  const labels = {};
  let checked = null; // the JSON of the values the last successful check used

  const field = (key, label, node, hint) => {
    inputs[key] = node;
    node.addEventListener("input", () => { stale(); sync(); });
    node.addEventListener("change", () => { stale(); sync(); });
    labels[key] = el("span", {}, label);
    return el("label", { class: "field", "data-field": key }, el("span", { class: "lbl" }, labels[key], hint ? el("span", { class: "muted small" }, ` ${hint}`) : null), node);
  };
  const input = (key, attrs = {}) => el("input", { value: values[key] ?? "", ...attrs });
  const select = (key, options) => {
    const node = el("select", {}, options.map(([v, t]) => el("option", { value: v, selected: String(values[key] ?? "") === String(v) }, t)));
    return node;
  };
  const depots = choices.depots.map((d) => [d.id, d.name]);
  const securities = [["", "– Wertpapier wählen –"], ["new", "Neues Wertpapier (ISIN eingeben)"],
    ...choices.securities.map((s) => [s.id, `${s.name}${s.symbol ? ` (${s.symbol})` : ""}${s.isin ? ` · ${s.isin}` : ""}${s.held > 0 ? " · im Bestand" : ""}`])];
  const decimal = { inputmode: "decimal", style: "width:100%" };

  const kind = field("transaction_type", "Art", select("transaction_type", Object.entries(KIND_TEXT)));
  const fields = [
    kind,
    field("portfolio_id", editing ? "Depot" : "Depot", select("portfolio_id", depots)),
    field("target_portfolio_id", "Zieldepot", select("target_portfolio_id", depots)),
    field("security_id", "Wertpapier", select("security_id", securities)),
    field("isin", "ISIN", input("isin", { placeholder: "z. B. DE0001234567", maxlength: 12 })),
    field("name", "Name", input("name", { placeholder: "Name des neuen Wertpapiers" })),
    field("trade_date", "Handelstag", input("trade_date", { type: "date" })),
    field("trade_time", "Uhrzeit", input("trade_time", { type: "time", step: 1 }), "(optional)"),
    field("shares", "Stückzahl", input("shares", decimal)),
    field("price", "Kurs", input("price", decimal), "(Handelswährung)"),
    field("currency", "Handelswährung", input("currency", { maxlength: 3, style: "width:100%;text-transform:uppercase" })),
    field("gross", "Bruttobetrag", input("gross", decimal), "(Handelswährung; leer = Stück × Kurs)"),
    field("fx_rate", "Devisenkurs", input("fx_rate", decimal), "(1 EUR = … Handelswährung; leer = Buchung in der Handelswährung)"),
    field("fees", "Gebühren", input("fees", decimal)),
    ...TAXES.map(([key, label]) => field(key, label, input(key, decimal))),
    field("net", "Nettobetrag (tatsächlich)", input("net", decimal), "(laut Abrechnung; leer = berechnet)"),
    field("broker", "Broker", input("broker")),
    field("reference", "Referenz", input("reference", { placeholder: "z. B. Abrechnungsnummer" })),
    field("note", "Notiz", el("textarea", { rows: 2 }, values.note || "")),
    field("original_purchase_date", "Ursprüngliches Kaufdatum", input("original_purchase_date", { type: "date" }), "(optional, soweit bekannt)"),
    field("strategy", "Strategie einer neuen Position", select("strategy", [["", "– wie bisher –"], ["long_term", "Long-Term"], ["swing", "Swing"]])),
    field("campaign_opened_at", "Swing-Kampagne ab", input("campaign_opened_at", { type: "date" }), "(ausdrücklicher Start, frühestens der Stichtag)"),
    field("opening_cash", "Cash des Depots zum Stichtag", input("opening_cash", decimal), "(EUR, optional; einmal je Depot)"),
  ];
  const adjust = el("input", { type: "checkbox" });
  const adjustBox = el("label", { class: "check" }, adjust, " Cash des Depots entsprechend anpassen (neuer Cash-Stand)");
  if (editing) for (const key of ["transaction_type", "portfolio_id", "security_id"]) inputs[key].disabled = true;
  if (!values.security_id && values.isin) inputs.security_id.value = "new";

  function current() {
    const out = {};
    for (const [key, node] of Object.entries(inputs)) {
      if (node.closest("[data-field]").hidden) continue;
      out[key] = node.value === "" ? null : node.value;
    }
    if (out.security_id === "new") out.security_id = null;
    if (editing) delete out.transaction_type;
    if (out.currency) out.currency = out.currency.toUpperCase();
    out.adjust_cash = adjust.checked;
    return out;
  }
  function show(key, visible) { inputs[key].closest("[data-field]").hidden = !visible; }
  function sync() {
    const k = inputs.transaction_type.value, isNew = inputs.security_id.value === "new" && !editing;
    const trade = k === "BUY" || k === "SELL", transfer = k === "TRANSFER", opening = k === "OPENING";
    show("target_portfolio_id", transfer); show("isin", isNew); show("name", isNew);
    show("shares", k !== "DIVIDEND" || Boolean(inputs.shares.value)); show("price", trade || opening); show("gross", !transfer);
    show("currency", !transfer); show("fx_rate", !transfer && (inputs.currency.value || "EUR").toUpperCase() !== "EUR");
    for (const key of ["fees", "net", "kapest", "soli", "kist", "withholding_tax"]) show(key, !transfer && !opening);
    show("trade_time", !opening);
    show("strategy", !editing && (k === "BUY" || transfer || opening));
    labels.strategy.textContent = opening ? "Strategie" : "Strategie einer neuen Position";
    for (const [key, [usual, takeover]] of Object.entries(OPENING_LABELS)) labels[key].textContent = opening ? takeover : usual;
    show("original_purchase_date", opening); show("opening_cash", opening && !editing);
    show("campaign_opened_at", opening && !editing && inputs.strategy.value === "swing");
    adjustBox.hidden = transfer || opening;
  }
  function signature(body) { const { adjust_cash: _, ...rest } = body; return JSON.stringify(rest); } // the cash choice does not change the check
  function stale() {
    checked = null;
    save.disabled = true;
  }

  const check = el("button", { class: "primary", onclick: async () => {
    const body = current();
    result.replaceChildren(el("div", { class: "loading" }, "prüft …"));
    try {
      const r = editing ? await post(`/api/manual-transactions/${existing.transaction_id}`, body) : await post("/api/manual-transactions/preview", body);
      checked = signature(body);
      save.disabled = false;
      result.replaceChildren(effect(r, body));
      if (r.cash && r.cash.possible && r.cash.suggested && !adjust.dataset.touched) adjust.checked = true;
    } catch (error) {
      result.replaceChildren(el("div", { class: "note error" }, error.message));
    }
  } }, "Auswirkung prüfen");
  const save = el("button", { disabled: true, onclick: async () => {
    const body = current();
    if (signature(body) !== checked) { stale(); result.replaceChildren(el("div", { class: "note warning" }, "Die Angaben haben sich geändert: bitte erneut prüfen.")); return; }
    save.disabled = true;
    try {
      const r = editing ? await post(`/api/manual-transactions/${existing.transaction_id}`, { ...body, save: true }) : await post("/api/manual-transactions", body);
      box.replaceChildren(el("div", { class: "note ok" }, editing ? `Transaktion ${existing.transaction_id} korrigiert.` : body.transaction_type === "OPENING" ? "Anfangsbestand übernommen." : "Transaktion gespeichert.",
        r.cash ? ` Neuer Cash-Stand ${eur(r.cash.cash_available, 2)}.` : "", " Bestand, Einstand, Ergebnis und Performance sind neu berechnet."));
      done(r);
    } catch (error) {
      result.replaceChildren(el("div", { class: "note error" }, `Nicht gespeichert: ${error.message}`));
    }
  } }, "Speichern");
  adjust.addEventListener("change", () => { adjust.dataset.touched = "1"; });
  const cancel = editing && existing.manual ? el("button", { class: "danger", onclick: () => storno(existing, result, done) }, "Stornieren") : null;
  const close = el("button", { onclick: () => box.remove() }, "Schließen");

  box.append(...[el("h2", {}, editing ? `Transaktion ${existing.transaction_id} korrigieren` : "Transaktion erfassen"),
    el("p", { class: "muted small" }, "Erfasst werden nur Transaktionen, die beim Broker tatsächlich ausgeführt wurden. VIPER-AI erteilt keine Order."),
    editing && existing.imported_from ? el("div", { class: "note warning" }, `Diese Transaktion stammt aus einem Import (${existing.imported_from}). Eine Korrektur gilt nur in VIPER-AI; ein erneuter Import derselben Datei meldet sie danach als Konflikt.`) : null,
    editing && existing.campaign_events ? el("div", { class: "note" }, "Mit einer Swing-Kampagne verknüpft: Stückzahl und Datum bleiben unverändert.") : null,
    editing && existing.opening_takeover ? el("div", { class: "note" }, "Übernommener Anfangsbestand: zum Ändern stornieren und neu erfassen.") : null,
    el("div", { class: "form-grid" }, fields), adjustBox,
    el("div", { class: "actions" }, check, save, cancel, close), result].filter(Boolean));
  sync();
  return box;
}

function position(p, currency) {
  if (!p) return "keine Position";
  return `${qty(p.shares)} Stück · Einstand ${money(p.remaining_cost_basis, p.currency || currency)} · Ø ${p.avg_cost ? num(p.avg_cost, 2) : DASH} · realisiert ${money(p.realized_gain, p.currency || currency)}`;
}

/** The check result: what the booking is and what changes. */
function effect(r, body) {
  const b = r.booking || {};
  const cur = b.currency || "EUR";
  const rows = [];
  if (r.kind === "TRANSFER") {
    rows.push(["Übertrag", `${qty(b.shares)} Stück zum Einstand ${money(r.cost_basis, r.currency)} (Durchschnittskosten des Quelldepots)`]);
    rows.push(["Quelldepot vorher → nachher", `${position(r.source.before.position, cur)} → ${position(r.source.after && r.source.after.position, cur)}`]);
    rows.push(["Zieldepot vorher → nachher", `${position(r.target.before.position, cur)} → ${position(r.target.after && r.target.after.position, cur)}`]);
  } else if (r.kind === "OPENING") {
    const d = b.details || {};
    rows.push(["Übernahme", `${qty(b.shares)} Stück ${b.name || ""} zum Stichtag ${b.day} (Anfangsbestand, kein Kauf)`]);
    if (d.fx_rate) rows.push(["Umrechnung", `${money(d.gross_trade, d.trade_currency)} ÷ ${num(d.fx_rate, 4)} = ${money(b.amount, cur)}`]);
    rows.push(["Einstandswert", `${money(b.amount, cur)} (Ø ${num(b.price, 4)} ${cur})`]);
    rows.push(["Ursprünglicher Kauf", d.original_purchase_date || "unbekannt"]);
    rows.push(["Historie", "beginnt am Stichtag: Rendite und Review zählen erst ab hier, der Gewinn davor ist keine Rendite"]);
    rows.push(["Strategie", { long_term: "Long-Term", swing: "Swing" }[body.strategy] || DASH]);
    if ((r.campaigns_created || []).length) rows.push(["Swing-Kampagne", `wird ab ${body.campaign_opened_at} angelegt`]);
    rows.push(["Position vorher", position(r.before && r.before.position, cur)], ["Position nachher", position(r.after && r.after.position, cur)]);
    rows.push(["Cash", r.cash ? r.cash.reason : DASH]);
  } else {
    const d = b.details || {};
    rows.push(["Buchung", `${KIND_TEXT[b.kind] || b.kind} ${b.shares ? `${qty(b.shares)} Stück ` : ""}${b.name || ""} am ${b.day}`]);
    if (d.fx_rate) rows.push(["Umrechnung", `${money(d.gross_trade, d.trade_currency)} ÷ ${num(d.fx_rate, 4)} = ${money(b.amount, cur)}`]);
    rows.push(["Brutto", money(b.amount, cur)], ["Gebühren", money(b.fees, cur)], ["Steuern", `${money(b.taxes, cur)}${Object.keys(d.taxes || {}).length ? ` (${TAXES.filter(([k]) => d.taxes[k]).map(([k, l]) => `${l} ${num(d.taxes[k], 2)}`).join(", ")})` : ""}`]);
    rows.push([b.kind === "BUY" ? "Belastung (netto)" : "Gutschrift (netto)", money(b.net, cur)]);
    rows.push(["Position vorher", position(r.before && r.before.position, cur)], ["Position nachher", position(r.after && r.after.position, cur)]);
    if (b.kind === "SELL") rows.push(["Realisiertes Ergebnis dieses Verkaufs", `${money(r.realized_gain, cur)} (Erlös − Gebühren − anteiliger Einstand, vor Steuern)`]);
    if (r.realized_change !== undefined && r.realized_change !== null) rows.push(["Änderung realisiertes Ergebnis", money(r.realized_change, cur)]);
    if (b.kind === "DIVIDEND") rows.push(["Dividenden der Position (netto)", `${money(r.before && r.before.dividends_net, cur)} → ${money(r.after && r.after.dividends_net, cur)}`]);
    if (r.cash) rows.push(["Cash", r.cash.possible ? `${eur(r.cash.before_eur, 2)} → ${eur(r.cash.after_eur, 2)} (Stand ${String(r.cash.state_as_of).slice(0, 10)}), nur wenn „Cash anpassen“ gewählt ist` : r.cash.reason]);
  }
  const items = [...(r.open_items || []), ...((r.source && r.source.open_items) || []), ...((r.target && r.target.open_items) || [])];
  return panel("Auswirkung (noch nicht gespeichert)", kv(rows),
    r.warning ? el("div", { class: "note warning" }, r.warning) : null,
    r.cash && r.cash.possible && !r.cash.suggested ? el("div", { class: "note warning" }, r.cash.reason) : null,
    (r.created_securities || []).length ? el("div", { class: "note" }, `Neues Wertpapier wird angelegt: ${r.created_securities.map((s) => s.name).join(", ")}. Kurse danach in den Stammdaten laden.`) : null,
    items.map((i) => el("div", { class: "note warning" }, OPEN_ITEMS[i.code] || `${i.code}: ${i.detail || ""}`)));
}

async function storno(existing, result, done) {
  try {
    const r = await post(`/api/manual-transactions/${existing.transaction_id}/cancel`, {});
    const pair = r.transaction_ids.length > 1 ? ` zusammen mit der Gegenbuchung ${r.transaction_ids[1]} im anderen Depot` : "";
    const cash = r.cash && r.cash.possible ? `\nCash ${eur(r.cash.before_eur, 2)} → ${eur(r.cash.after_eur, 2)}, wenn angepasst.` : "";
    if (!confirm(`Transaktion ${existing.transaction_id}${pair} endgültig stornieren? Bestand, Einstand und Ergebnis werden neu berechnet.${cash}`)) return;
    const adjust = r.cash && r.cash.possible ? confirm("Cash des Depots um die Buchung zurücksetzen?") : false;
    await post(`/api/manual-transactions/${existing.transaction_id}/cancel`, { save: true, adjust_cash: adjust });
    done({ cancelled: r.transaction_ids });
  } catch (error) {
    result.replaceChildren(el("div", { class: "note error" }, `Nicht storniert: ${error.message}`));
  }
}
