// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Dashboard: portfolio figures (/api/portfolio), history (/api/portfolio/history), allocation, top/flop, and the planner block of the
// desktop dashboard (/api/views/dashboard). Every figure comes from the engine; this file only selects and formats.

import { DASH, dataTable, day, echart, el, eur, get, kv, LOCALE, notes, panel, pct, read, signed, T, tone, vmTable } from "./core.js";


export async function render(target) {
  const refresh = new URLSearchParams(location.hash.split("?")[1] || "").get("refresh") === "1";
  const [portfolio, history, vm, sectors] = await Promise.all([
    get("/api/portfolio"), get("/api/portfolio/history"), get(`/api/views/dashboard${refresh ? "?refresh=true" : ""}`), read("get_sector_overview").catch(() => null),
  ]);
  const t = portfolio.totals;
  const marketDay = portfolio.positions.map((p) => p.day_change_date).filter(Boolean).sort().pop();

  const head = el("div", { class: "head" },
    el("div", {}, el("h1", {}, T("Dashboard")),
      el("div", { class: "muted small" }, T("Bewertung {0} · Marktdaten bis {1} · alle Werte in {2} · ", day(portfolio.as_of), day(marketDay), portfolio.base_currency),
        el("span", { "data-tip": T("Depotwert: Stück × letzter Kurs-Snapshot × EZB-Kurs (build_portfolio_context). Einstandswert: Durchschnittskosten aus den Transaktionen. Tagesänderung: letzter gegen vorletzten Tagesschluss, ohne Währungseffekt.") }, T("Berechnungsbasis")))),
    el("div", { class: "right" }, el("button", { onclick: () => { location.hash = "#/dashboard?refresh=1"; } }, T("Neu berechnen"))));

  const valuationNote = portfolio.valuation_status !== "available"
    ? el("div", { class: "note warning" }, T("Bewertung unvollständig: "), portfolio.valuation_details.join("; ")) : null;

  const kpis = el("div", { class: "kpis" },
    kpi(T("Depotwert"), eur(t.market_value_eur), [el("span", { class: tone(t.day_change_eur) }, `${signed(t.day_change_eur, (v) => eur(v))} · ${signed(t.day_change_pct, (v) => pct(v, 2))}`), T(" heute"),
      t.day_coverage_pct !== null && t.day_coverage_pct < 100 ? T(" (Abdeckung {0})", pct(t.day_coverage_pct, 0)) : ""], true),
    kpi(T("Investiert (Einstand)"), eur(t.cost_basis_eur), T("Kostenbasis der offenen Positionen")),
    kpi(T("Unrealisiert"), el("span", { class: tone(t.unrealized_eur) }, signed(t.unrealized_eur, (v) => eur(v))), el("span", { class: tone(t.unrealized_pct) }, signed(t.unrealized_pct, (v) => pct(v)))),
    kpi(T("Realisiert (gespeichert)"), eur(t.realized_eur), el("span", { "data-tip": T("Summe realized_gain der Tabelle positions; ältere Werte stammen teils aus Parqet.") }, T("Herkunft"))),
    kpi(T("Dividenden netto"), eur(t.dividends_net_eur), T("nach Steuern und Gebühren")),
    kpi(T("Cash"), eur(t.cash_eur), t.cash_as_of ? T("Stand {0}", day(t.cash_as_of)) : T("kein Kapitalstand")),
  );

  const chartBox = el("div", { class: "chart" });
  const seg = el("div", { class: "seg" });
  const perfBox = el("div");
  const missing = Object.entries(history.unvalued_days || {}).slice(0, 6).map(([s, n]) => T("{0} ({1} Tage)", s, n)).join(", ");
  const fxFrom = Object.entries(history.fx_from || {}).map(([c, d]) => `${c} ab ${day(d)}`).join(", ");
  const historyPanel = panel(null,
    el("div", { class: "head" }, el("h2", {}, T("Depot- und Kapitalentwicklung")), el("div", { class: "right" }, seg)),
    chartBox, perfBox,
    el("p", { class: "muted small" }, history.first_valued_date
      ? T("Depotwert ab {0} (erster Tag, an dem jede gehaltene Position einen Schlusskurs und einen EZB-Kurs hat; Schlusskurse × EZB-Kurs des Tages). ", day(history.first_valued_date))
        + T("Davor zeigt der Chart nur das investierte Kapital und eine Lücke beim Depotwert – nichts wird geschätzt. Fehlende Kurse: {0}. EZB-Kurse: {1}.", missing || "—", fxFrom || "—")
      : T("Kein Tag vollständig bewertbar; es wird nur das investierte Kapital gezeigt.")));
  let range = "MAX";
  const drawHistory = () => {
    seg.replaceChildren(...history.periods.map((p) => el("button", { class: p.period === range ? "on" : "", onclick: () => { range = p.period; drawHistory(); } }, p.period)));
    const period = history.periods.find((p) => p.period === range);
    historyChart(chartBox, history.points.filter((p) => p.date >= (range === "MAX" ? history.points[0].date : period.start)));
    perfBox.replaceChildren(perfLine(period));
  };

  const allocation = el("div", { class: "chart small" });
  const strategy = el("div", { class: "chart small" });
  const sector = el("div", { class: "chart small" });

  const valued = portfolio.positions.filter((p) => p.day_change_pct !== null && p.day_change_pct !== undefined);
  const byDay = [...valued].sort((a, b) => b.day_change_pct - a.day_change_pct);
  const byResult = portfolio.positions.filter((p) => p.unrealized_pct !== null).sort((a, b) => b.unrealized_pct - a.unrealized_pct);
  const mover = (p, key, fmt) => el("tr", { class: "click", onclick: () => { location.hash = `#/position/${p.security_id}`; } },
    el("td", {}, p.symbol), el("td", { class: "muted" }, short(p.name)), el("td", { class: `num ${tone(p[key])}` }, signed(p[key], fmt)));
  const movers = (title, rows, key, fmt) => panel(title, rows.length ? el("table", {}, el("tbody", {}, rows.map((p) => mover(p, key, (v) => fmt(v))))) : el("p", { class: "muted" }, DASH));

  const positions = dataTable(portfolio.positions, [
    { key: "symbol", label: T("Symbol") },
    { key: "name", label: T("Name"), fmt: (v) => short(v) },
    { key: "market_value_eur", label: T("Marktwert"), num: true, fmt: (v) => eur(v) },
    { key: "weight_pct", label: T("Anteil"), num: true, fmt: (v) => pct(v) },
    { key: "day_change_pct", label: T("Heute"), num: true, fmt: (v) => signed(v, (x) => pct(x, 2)), cls: tone },
    { key: "unrealized_eur", label: "G/V", num: true, fmt: (v) => signed(v, (x) => eur(x)), cls: tone },
    { key: "unrealized_pct", label: "G/V %", num: true, fmt: (v) => signed(v, (x) => pct(x)), cls: tone },
  ], { sortKey: "market_value_eur", onRow: (r) => { location.hash = `#/position/${r.security_id}`; } });

  const engine = vm.available ? [
    el("div", { class: "span-2" }, panel(T("Planner (Simulation, keine Orders)"), kv(vm.planner), el("h3", {}, T("Geplante Entries")), vmTable(vm.planned, { numeric: [2, 3, 4, 5, 6, 7] }),
      el("h3", {}, T("Zurückgestellte Entries")), vmTable(vm.deferred))),
    panel(T("Portfolio laut Engine"), kv(vm.portfolio), vm.issues.length ? [el("h3", {}, T("Hinweise")), ...notes(vm.issues)] : null),
  ] : [panel(T("Planner"), el("div", { class: "note error" }, vm.error || T("Keine Daten")))];

  target.replaceChildren(head, valuationNote || "", kpis,
    el("div", { class: "grid cols-3" },
      el("div", { class: "span-2" }, historyPanel),
      panel(T("Allokation nach Position"), allocation),
      panel(T("Strategie"), strategy, strategyNotes(t)),
      panel(T("Sektoren"), sector),
      el("div", { class: "grid" }, movers(T("Top heute"), byDay.slice(0, 3), "day_change_pct", (v) => pct(v, 2)),
        movers(T("Flop heute"), byDay.slice(-3).reverse(), "day_change_pct", (v) => pct(v, 2))),
      el("div", { class: "grid" }, movers(T("Beste Positionen (G/V %)"), byResult.slice(0, 3), "unrealized_pct", (v) => pct(v)),
        movers(T("Schwächste Positionen (G/V %)"), byResult.slice(-3).reverse(), "unrealized_pct", (v) => pct(v))),
      el("div", { class: "span-2" }, panel(T("Positionen"), positions)),
      ...engine));

  drawHistory();
  donut(allocation, portfolio.positions.filter((p) => p.market_value_eur).map((p) => ({ name: p.symbol, value: round(p.market_value_eur) })));
  // Strategy allocation: display-only shares of the valued depot value; "Nicht zugeordnet" is never guessed.
  const strategyParts = [
    [T("Swing"), t.display_swing_weight_pct],
    [T("Long-Term"), t.display_long_term_weight_pct],
    [T("Taktisch"), t.display_tactical_weight_pct],
    [T("Nicht zugeordnet"), t.display_unassigned_weight_pct],
  ].filter(([, v]) => v !== null && v !== undefined && v > 0)
    .map(([name, w]) => ({ name, value: round(w) }));
  donut(strategy, strategyParts, (p) => T("{0}<br>{1} des bewerteten Depotwerts", p.name, pct(p.value)));
  if (sectors && sectors.ok !== false && Array.isArray(sectors.sectors)) {
    donut(sector, sectors.sectors.map((s) => ({ name: s.kind === "unassigned" ? T("Nicht zugeordnet") : s.kind === "etf_category" ? T("{0} (ETF)", s.label) : s.label, value: round(s.market_value_eur) })));
  } else {
    sector.replaceChildren(el("p", { class: "muted" }, T("Sektorübersicht nicht verfügbar")));
  }
}

/** The notes under the strategy ring: its basis, and missing valuations and missing assignments, each named separately. */
function strategyNotes(t) {
  const lines = [];
  if (t.display_base_value_eur) lines.push(el("p", { class: "muted small" }, T("Bezug: bewerteter Depotwert {0}", eur(t.display_base_value_eur))));
  if (t.display_unvalued_positions) lines.push(el("p", { class: "note warning small" },
    T("{0} Position(en) ohne EUR-Bewertung: nicht im Diagramm enthalten.", t.display_unvalued_positions)));
  if (t.display_unassigned_positions) lines.push(el("p", { class: "note warning small" },
    T("{0} Position(en) ohne gültige Strategiezuordnung: als „Nicht zugeordnet“ gezeigt.", t.display_unassigned_positions)));
  return lines;
}

function kpi(label, value, sub, main = false) {
  return el("div", { class: `kpi ${main ? "main" : ""}` }, el("div", { class: "label" }, label), el("div", { class: "value" }, value), el("div", { class: "sub" }, sub));
}

const short = (name) => (name && name.length > 34 ? `${name.slice(0, 32)}…` : name || DASH);
const round = (v) => Math.round(v * 100) / 100;

function perfLine(p) {
  if (!p) return "";
  if (!p.available) return el("div", { class: "note warning" }, T("{0}: Performance nicht berechenbar – {1}.", p.period, p.reason));
  return el("div", { class: "kpis", style: "margin:10px 0 0" },
    mini(T("Zeitraum"), `${day(p.start)} – ${day(p.end)}`),
    mini(T("Depotwert-Änderung"), el("span", { class: tone(p.value_change_eur) }, signed(p.value_change_eur, (v) => eur(v)))),
    mini(T("Nettozuflüsse (Käufe − Verkäufe)"), signed(p.net_flows_eur, (v) => eur(v))),
    mini(T("Dividenden"), eur(p.dividends_eur)),
    mini(T("Ergebnis ohne Zuflüsse"), el("span", { class: tone(p.result_eur) }, signed(p.result_eur, (v) => eur(v)))),
    mini(T("Rendite (zeitgewichtet)"), el("span", { class: tone(p.twr_pct) }, signed(p.twr_pct, (v) => pct(v, 2)))));
}

const mini = (label, value) => el("div", { class: "kpi", style: "padding:8px 12px" }, el("div", { class: "label" }, label), el("div", { class: "value", style: "font-size:1rem" }, value));

function historyChart(node, points) {
  const chart = node._chart || (node._chart = echart(node, {}));
  chart.setOption({
    grid: { left: 70, right: 20, top: 30, bottom: 30 },
    legend: { top: 0, textStyle: { color: "#595d56" } },
    tooltip: {
      trigger: "axis", backgroundColor: "#faf9f6", borderColor: "#a7aaa0", textStyle: { color: "#30332f" },
      valueFormatter: (v) => (v === null || v === undefined ? T("nicht bewertbar") : eur(v)),
    },
    xAxis: { type: "category", data: points.map((p) => day(p.date)), axisLine: { lineStyle: { color: "#d5d2cb" } }, axisLabel: { color: "#595d56" } },
    yAxis: { type: "value", scale: true, splitLine: { lineStyle: { color: "#e8e5df" } }, axisLabel: { color: "#595d56", formatter: (v) => `${(v / 1000).toLocaleString(LOCALE)} k` } },
    series: [
      { name: T("Depotwert"), type: "line", showSymbol: false, connectNulls: false, data: points.map((p) => p.market_value_eur), lineStyle: { width: 2, color: "#356843" },
        itemStyle: { color: "#356843" }, areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: "rgba(53,104,67,.22)" }, { offset: 1, color: "rgba(53,104,67,0)" }]) } },
      { name: T("Investiertes Kapital"), type: "line", step: "end", showSymbol: false, data: points.map((p) => p.invested_eur), lineStyle: { width: 1.5, type: "dashed", color: "#426582" }, itemStyle: { color: "#426582" } },
    ],
  }, true);
}

function donut(node, data, formatter = (p) => T("{0}<br>{1} ({2})", p.name, eur(p.value), pct(p.percent))) {
  echart(node, {
    tooltip: { trigger: "item", backgroundColor: "#faf9f6", borderColor: "#a7aaa0", textStyle: { color: "#30332f" }, formatter },
    legend: { type: "scroll", bottom: 0, left: "center", textStyle: { color: "#595d56" }, pageTextStyle: { color: "#595d56" } },
    series: [{ type: "pie", radius: ["45%", "70%"], center: ["50%", "44%"], avoidLabelOverlap: true, label: { show: false }, itemStyle: { borderColor: "#faf9f6", borderWidth: 2 }, data }],
  });
}
