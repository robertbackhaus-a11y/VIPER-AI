// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Portfolio (#/portfolio), position detail with price chart and transactions (#/position/<security_id>) and the transaction history
// (#/transactions). Data: /api/portfolio, /api/securities/<id>/prices, /api/transactions.

import { DASH, dataTable, day, el, eur, get, kv, LOCALE, num, panel, pct, post, qty, signed, T, tone } from "./core.js";
import { bookingForm } from "./booking.js";
import { batchForm } from "./batch.js";

export async function render(target, arg, name) {
  if (name === "position") return position(target, Number(arg));
  if (name === "transactions") return transactions(target);
  return holdings(target);
}

const TYPE_TEXT = { BUY: T("Kauf"), SELL: T("Verkauf"), DIVIDEND: T("Dividende"), COST: T("Kosten"), TRANSFERIN: T("Einlieferung"), TRANSFEROUT: T("Auslieferung") };

async function holdings(target, note = null) {
  const p = await get("/api/portfolio");
  const t = p.totals;
  const message = el("div", { id: "pf-message" });
  if (note) message.replaceChildren(note);
  const show = (m) => message.replaceChildren(el("div", { class: `note ${m.level}`, "data-tip": m.tip || null, style: "white-space:pre-line" }, m.text));
  const change = async (r, wanted, select) => {
    // the strategy of ONE depot (the one chosen in the header); a held position changes together with its Swing campaign, or not at all
    const body = { strategy: wanted };
    let question = T("{0}: Strategie auf {1} ändern (gilt ab heute, nur für dieses Depot)?", r.symbol, strategyText(wanted));
    if (wanted === "swing") {
      body.start_campaign = true;
      question += T("\n\nEine gehaltene Swing-Position braucht eine offene Swing-Kampagne: sie wird ab heute gestartet (Basis = Bestand vor heute zum Einstandskurs, Käufe/Verkäufe ab heute werden abgeglichen). Lässt sie sich nicht eindeutig starten, wird nichts geändert.");
    } else if (r.swing_campaign_id) {
      body.close_campaign = true;
      question += T("\n\nDie offene Swing-Kampagne (#{0}) wird zum letzten Swing-Tag (gestern) abgeschlossen; es wird kein Verkauf gebucht. Geht das nicht, wird nichts geändert.", r.swing_campaign_id);
    }
    if (!confirm(question)) { select.value = r.strategy || ""; return; }
    const result = await post(`/api/watchlist/${r.security_id}/edit`, body);
    show(result.message);
    await holdings(target, message.firstChild);
  };
  const strategyCell = (v, r) => {
    if (!p.strategy_editable) {
      const tip = (r.strategy_by_portfolio || []).map((x) => `${x.portfolio}: ${strategyText(x.strategy)}`).join("\n");
      return el("span", { "data-tip": tip || T("In der Gesamtansicht nicht änderbar: bitte oben ein Depot wählen.") }, strategyText(v));
    }
    const select = el("select", { onclick: (e) => e.stopPropagation(), onchange: (e) => change(r, e.target.value, e.target) },
      ...(["swing", "long_term"].includes(v) ? [] : [el("option", { value: v || "", selected: true, disabled: true }, strategyText(v))]),
      ...[["long_term", T("Long-Term")], ["swing", T("Swing")]].map(([value, label]) => el("option", { value, selected: value === v }, label)));
    return select;
  };
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Portfolio")), el("div", { class: "muted small" }, T("{0} offene Positionen · Bewertung {1} · EUR", p.positions.length, day(p.as_of))
      + (p.strategy_editable ? T(" · Strategie änderbar für das gewählte Depot") : T(" · Strategie nur in einem Depot änderbar"))))),
    message,
    el("div", { class: "kpis" },
      box(T("Depotwert"), eur(t.market_value_eur)), box(T("Einstandswert"), eur(t.cost_basis_eur)),
      box(T("Unrealisiert"), el("span", { class: tone(t.unrealized_eur) }, `${signed(t.unrealized_eur, (v) => eur(v))} (${signed(t.unrealized_pct, (v) => pct(v))})`)),
      box(T("Swing / Long-Term"), `${pct(t.swing_weight_pct)} / ${pct(t.long_term_weight_pct)}`)),
    panel(null, dataTable(p.positions, [
      { key: "symbol", label: T("Symbol") },
      { key: "name", label: T("Name") },
      { key: "strategy", label: T("Strategie"), fmt: strategyCell },
      { key: "quantity", label: T("Stück"), num: true, fmt: qty },
      { key: "price_native", label: T("Kurs"), num: true, fmt: (v, r) => (v === null ? DASH : `${num(v)} ${r.price_currency || ""}`) },
      { key: "market_value_eur", label: T("Marktwert"), num: true, fmt: (v) => eur(v) },
      { key: "cost_basis_eur", label: T("Einstand"), num: true, fmt: (v) => eur(v) },
      { key: "unrealized_eur", label: "G/V", num: true, fmt: (v) => signed(v, (x) => eur(x)), cls: tone },
      { key: "unrealized_pct", label: "G/V %", num: true, fmt: (v) => signed(v, (x) => pct(x)), cls: tone },
      { key: "weight_pct", label: T("Anteil"), num: true, fmt: (v) => pct(v) },
      { key: "day_change_pct", label: T("Heute"), num: true, fmt: (v) => signed(v, (x) => pct(x, 2)), cls: tone },
      { key: "valuation_status", label: T("Bewertung"), fmt: (v, r) => el("span", { class: `badge ${v === "available" ? "ok" : "bad"}`, "data-tip": (r.valuation_details || []).join("\n") || null }, v === "available" ? "OK" : v) },
    ], { sortKey: "market_value_eur", onRow: (r) => { location.hash = `#/position/${r.security_id}`; } })),
  );
}

async function position(target, id) {
  const [p, prices, txs] = await Promise.all([get("/api/portfolio"), get(`/api/securities/${id}/prices`), get(`/api/transactions?security_id=${id}`)]);
  const sec = prices.security;
  const held = p.positions.find((x) => x.security_id === id);
  const chartBox = el("div", { class: "chart" });
  const info = held ? kv([
    [T("Stück"), qty(held.quantity)], [T("Kurs"), held.price_native === null ? DASH : `${num(held.price_native)} ${held.price_currency}`], [T("Kurs in EUR"), eur(held.price_eur, 2)],
    [T("Marktwert"), eur(held.market_value_eur)], [T("Einstandswert"), eur(held.cost_basis_eur)],
    [T("Unrealisiert"), el("span", { class: tone(held.unrealized_eur) }, `${signed(held.unrealized_eur, (v) => eur(v))} (${signed(held.unrealized_pct, (v) => pct(v))})`)],
    [T("Anteil am Depot"), pct(held.weight_pct)], [T("Tagesänderung"), el("span", { class: tone(held.day_change_pct) }, `${signed(held.day_change_pct, (v) => pct(v, 2))} (${day(held.day_change_date)})`)],
    [T("Strategie"), strategyText(held.strategy)], [T("Erste Transaktion"), day(held.first_transaction_at)],
  ]) : el("p", { class: "muted" }, T("Keine offene Position."));
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, `${sec.symbol || DASH} · ${sec.name}`),
      el("div", { class: "muted small" }, [sec.isin, sec.asset_type, prices.currency ? T("Handelswährung {0}", prices.currency) : null].filter(Boolean).join(" · "))),
      el("div", { class: "right" }, el("a", { href: `#/masterdata/${id}` }, T("Stammdaten")), " ", el("a", { href: "#/portfolio" }, T("← Portfolio")))),
    el("div", { class: "grid cols-3" },
      el("div", { class: "span-2" }, panel(T("Kursverlauf (Tagesschluss, {0})", prices.currency || DASH), chartBox,
        el("p", { class: "muted small" }, prices.bars.length ? T("{0} Tagesbalken, {1} bis {2}", prices.bars.length, day(prices.bars[0].trade_date), day(prices.bars[prices.bars.length - 1].trade_date)) : T("Keine Kursdaten")))),
      panel(T("Position"), info),
      el("div", { class: "span-2" }, panel(T("Transaktionen"), txTable(txs, false)))),
  );
  if (prices.bars.length) priceChart(chartBox, prices.bars, txs);
}

async function transactions(target) {
  const txs = await get("/api/transactions");
  const filter = el("input", { type: "search", placeholder: T("Symbol oder Name filtern") });
  const type = el("select", {}, el("option", { value: "" }, T("alle Arten")), Object.entries(TYPE_TEXT).map(([k, v]) => el("option", { value: k }, v)));
  const holder = el("div");
  const draw = () => {
    const q = filter.value.trim().toLowerCase();
    holder.replaceChildren(txTable(txs.filter((x) => (!type.value || x.transaction_type === type.value) && (!q || `${x.symbol} ${x.name}`.toLowerCase().includes(q))), true));
  };
  filter.addEventListener("input", draw);
  type.addEventListener("change", draw);
  const formHolder = el("div", { style: "margin-bottom:16px" });
  const open = async (existing) => {
    try {
      formHolder.replaceChildren(await bookingForm(existing, () => setTimeout(() => transactions(target), 1800)));
      window.scrollTo({ top: formHolder.getBoundingClientRect().top + window.scrollY - 80, behavior: "smooth" });
    } catch (error) {
      formHolder.replaceChildren(el("div", { class: "note error" }, error.message));
    }
  };
  const openBatch = async () => {
    try {
      formHolder.replaceChildren(await batchForm(() => setTimeout(() => transactions(target), 1800)));
    } catch (error) {
      formHolder.replaceChildren(el("div", { class: "note error" }, error.message));
    }
  };
  edit = async (row) => open(await get(`/api/manual-transactions/${row.id}`));
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Transaktionen")), el("div", { class: "muted small" }, T("{0} gespeicherte Transaktionen (neueste zuerst) · Zeile anklicken zum Korrigieren", txs.length))),
      el("div", { class: "right" }, filter, type, el("button", { onclick: () => openBatch() }, T("Mehrere erfassen")), el("button", { class: "primary", onclick: () => open(null) }, T("Transaktion erfassen")))),
    formHolder,
    panel(null, holder));
  draw();
}

// an opening holding (takeover) is stored as TRANSFERIN but is no delivery from another depot
const typeText = (r) => (r.opening_takeover ? T("Anfangsbestand") : TYPE_TEXT[r.transaction_type] || r.transaction_type);
let edit = null; // the correction form of the transaction page (set while it is shown)
const ORIGIN = (v) => (!v ? "–" : v.startsWith("manual:") ? T("manuell") : v.startsWith("parqet") ? T("Parqet") : v.startsWith("canonical:") ? T("CSV-Import") : T("Import"));

function txTable(rows, withSecurity) {
  const columns = [
    { key: "transaction_date", label: T("Datum"), fmt: day },
    ...(withSecurity ? [{ key: "symbol", label: T("Symbol"), fmt: (v, r) => el("a", { href: `#/position/${r.security_id}` }, v || String(r.security_id)) }, { key: "name", label: T("Name") }] : []),
    { key: "transaction_type", label: T("Art"), fmt: (v, r) => typeText(r) },
    { key: "shares", label: T("Stück"), num: true, fmt: qty },
    { key: "price", label: T("Preis"), num: true, fmt: (v) => num(v) },
    { key: "amount", label: T("Betrag"), num: true, fmt: (v) => num(v) },
    { key: "fees", label: T("Gebühren"), num: true, fmt: (v) => num(v) },
    { key: "taxes", label: T("Steuern"), num: true, fmt: (v) => num(v) },
    { key: "currency", label: T("Währung") },
    { key: "broker", label: T("Broker") },
    ...(rows.some((r) => r.portfolio_name) && new Set(rows.map((r) => r.portfolio_id)).size > 1 ? [{ key: "portfolio_name", label: T("Depot") }] : []),
    ...(withSecurity ? [{ key: "external_id", label: T("Herkunft"), fmt: ORIGIN }] : []),
  ];
  return dataTable(rows, columns, { sortKey: "transaction_date", empty: T("Keine Transaktionen"), onRow: withSecurity && edit ? (r) => edit(r) : null });
}

function priceChart(node, bars, txs) {
  const chart = LightweightCharts.createChart(node, {
    autoSize: true,
    layout: { background: { color: "transparent" }, textColor: "#595d56", fontFamily: "Segoe UI, system-ui, sans-serif" },
    grid: { vertLines: { color: "#e8e5df" }, horzLines: { color: "#e8e5df" } },
    rightPriceScale: { borderColor: "#d5d2cb" }, timeScale: { borderColor: "#d5d2cb" },
    localization: { locale: LOCALE, priceFormatter: (v) => num(v) },
  });
  const ohlc = bars.every((b) => b.open !== null && b.high !== null && b.low !== null);
  const series = ohlc
    ? chart.addCandlestickSeries({ upColor: "#356843", downColor: "#a63d40", wickUpColor: "#356843", wickDownColor: "#a63d40", borderVisible: false })
    : chart.addAreaSeries({ lineColor: "#356843", topColor: "rgba(53,104,67,.25)", bottomColor: "rgba(53,104,67,0)", lineWidth: 2 });
  series.setData(bars.map((b) => (ohlc ? { time: b.trade_date, open: b.open, high: b.high, low: b.low, close: b.close } : { time: b.trade_date, value: b.close })));
  const first = bars[0].trade_date;
  const markers = txs.filter((x) => ["BUY", "SELL", "TRANSFERIN", "TRANSFEROUT"].includes(x.transaction_type) && x.transaction_date.slice(0, 10) >= first)
    .map((x) => {
      const buy = x.transaction_type === "BUY" || x.transaction_type === "TRANSFERIN";
      return { time: x.transaction_date.slice(0, 10), position: buy ? "belowBar" : "aboveBar", color: buy ? "#426582" : "#91601c", shape: buy ? "arrowUp" : "arrowDown", text: `${typeText(x)} ${qty(x.shares)}` };
    })
    .sort((a, b) => (a.time < b.time ? -1 : 1));
  if (markers.length) series.setMarkers(markers);
  chart.timeScale().fitContent();
}

const strategyText = (v) => ({ swing: T("Swing"), long_term: T("Long-Term"), unknown: T("unbekannt"), mixed: T("Mixed") }[v] || v || DASH);
const box = (label, value) => el("div", { class: "kpi" }, el("div", { class: "label" }, label), el("div", { class: "value" }, value));
