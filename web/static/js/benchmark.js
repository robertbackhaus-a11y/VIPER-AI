// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
import { DASH, api, dataTable, day, disposeCharts, echart, el, eur, failure, get, loading, num, panel, pct, post, read, T } from "./core.js";

const kinds = { price: T("Kursindex / Kurs"), total: T("Total-Return-Index"), adjusted: T("ETF · bereinigt") };
function description(entry) {
  return entry.components.map(c => `${c.symbol} · ${pct(c.weight, 2)} · ${kinds[c.kind]}`).join(" + ");
}
const label = d => d.name + (d.substitute ? T(" (Ersatzreferenz)") : "");
const put = (path, body = {}) => api(path, { method: "PUT", body: JSON.stringify(body) });
const del = (path, body = {}) => api(path, { method: "DELETE", body: JSON.stringify(body) });

/** Weighted components: one security, its kind and its weight per row; "Entfernen" removes exactly its own row. */
function basketEditor(securities) {
  const rows = el("div");
  function add(component) {
    const security = el("select", { required: true, "aria-label": T("Referenz") },
      el("option", { value: "" }, T("Referenz wählen")),
      securities.map(s => el("option", { value: s.id, selected: s.id === component?.id }, `${s.symbol || ""} · ${s.name} (#${s.id})`)));
    const kind = el("select", { "aria-label": T("Kursart") },
      Object.entries(kinds).map(([key, text]) => el("option", { value: key, selected: key === component?.kind }, text)));
    const weight = el("input", { type: "number", min: 0, max: 100, step: "any", required: true,
      "aria-label": T("Gewicht in Prozent"), title: T("Gewicht in Prozent"), value: component?.weight ?? (rows.childElementCount ? 0 : 100) });
    const row = el("div", { class: "benchmark-row" }, security, kind, weight, "%",
      el("button", { type: "button", onclick: () => row.remove() }, T("Entfernen")));
    rows.append(row);
  }
  const set = components => {
    rows.replaceChildren();
    (components?.length ? components : [undefined]).forEach(add);
  };
  const components = () => Array.from(rows.children, row => {
    const [security, kind, weight] = row.children;
    return { id: Number(security.value), kind: kind.value, weight: weight.valueAsNumber };
  });
  return { node: el("div", {}, rows, el("button", { type: "button", onclick: () => add() }, T("+ Referenz"))), set, components };
}

/** The named benchmarks (create, edit, rename, delete), the standard benchmark of this view and its dated assignments. */
export async function editor() {
  const config = await get("/api/benchmarks");
  const message = el("div", { class: "note error", hidden: true });
  const note = text => {
    message.hidden = !text;
    message.textContent = text || "";
    if (text) message.scrollIntoView({ block: "nearest" });
  };
  const act = async call => {
    note("");
    try {
      await call();
      location.reload();
    } catch (error) { note(error.message); }
  };
  const actions = (...buttons) => el("div", { class: "row-actions" }, buttons);

  // -- the named benchmarks -------------------------------------------------
  let editing = null;
  const title = el("h3", {});
  const name = el("input", { required: true, maxlength: 120, "aria-label": T("Name der Benchmark"), placeholder: T("Name der Benchmark") });
  const substitute = el("input", { type: "checkbox", "aria-label": T("Ausdrücklich als Ersatzreferenz kennzeichnen") });
  const basket = basketEditor(config.securities);
  const saveDefinition = el("button", { class: "primary" });
  const cancel = el("button", { type: "button", onclick: () => edit(null) }, T("Abbrechen"));
  const definitionForm = el("form", { class: "benchmark-definition", onsubmit: event => {
    event.preventDefault();
    const body = { name: name.value, components: basket.components(), substitute: substitute.checked };
    act(() => editing ? put(`/api/benchmark-definitions/${editing.id}`, body) : post("/api/benchmark-definitions", body));
  } }, title, el("label", {}, T("Name"), " ", name), " ",
    el("label", {}, substitute, " ", T("Ersatzreferenz (ETF statt Index)")), basket.node, saveDefinition, " ", cancel);
  function edit(definition, focusName = false) {
    editing = definition;
    name.value = definition?.name ?? "";
    substitute.checked = Boolean(definition?.substitute);
    basket.set(definition?.components);
    title.textContent = definition ? T("Benchmark bearbeiten: {0}", definition.name) : T("Neue Benchmark");
    saveDefinition.textContent = definition ? T("Änderungen speichern") : T("Benchmark anlegen");
    cancel.hidden = !definition;
    if (definition) definitionForm.scrollIntoView({ block: "nearest" });
    if (focusName) name.select();
  }
  edit(null);

  const list = panel(T("Verfügbare Benchmarks"),
    el("p", { class: "muted" }, T("Eine Benchmark ist eine benannte Referenz (einzelner Index, ein ETF oder gewichtete Kombination). Sie ist unabhängig von jeder Depotzuordnung.")),
    dataTable(config.definitions.map(d => ({ id: d.id, name: label(d), components: description(d), definition: d })),
      [{ key: "name", label: T("Name") }, { key: "components", label: T("Referenz") },
        { key: "id", label: T("Aktionen"), fmt: (_, row) => actions(
          el("button", { type: "button", onclick: () => edit(row.definition) }, T("Bearbeiten")),
          el("button", { type: "button", onclick: () => edit(row.definition, true) }, T("Umbenennen")),
          el("button", { type: "button", class: "danger", onclick: () => act(() => del(`/api/benchmark-definitions/${row.id}`)) }, T("Löschen"))) }],
      { empty: T("Noch keine Benchmark angelegt.") }),
    definitionForm,
    el("p", { class: "muted small" }, T("Beim Löschen einer Benchmark bleiben die gespeicherten Depotzuordnungen und ihre Historie erhalten.")));

  // -- the standard benchmark of this view -----------------------------------
  const standard = el("select", { "aria-label": T("Standardbenchmark") },
    el("option", { value: "" }, T("Keine Standardbenchmark")),
    config.definitions.map(d => el("option", { value: d.id, selected: config.default?.id === d.id }, label(d))));
  const standardPanel = panel(T("Standardbenchmark dieser Sicht"),
    el("p", { class: "muted" }, T("Die Standardbenchmark gilt nur für die gewählte Sicht (ein Depot oder Gesamt), wird auf der Seite Benchmarking vorausgewählt und überschreibt keine vorhandene individuelle Zuordnung.")),
    standard, " ", el("button", { type: "button", onclick: () => act(() =>
      post("/api/benchmark-default", { benchmark_id: standard.value ? Number(standard.value) : null })) }, T("Standardbenchmark festlegen")));

  // -- the dated assignments of this view ------------------------------------
  const since = el("input", { type: "date", required: true, "aria-label": T("Gültig ab") });
  const assignment = basketEditor(config.securities);
  assignment.set(config.history.at(-1)?.components);
  const submit = el("button", { class: "primary" }, T("Zuordnung speichern"));
  const form = el("form", { onsubmit: event => {
    event.preventDefault();
    act(() => post("/api/benchmarks", { since: since.value, components: assignment.components() }));
  } }, el("label", {}, T("Gültig ab"), " ", since), assignment.node, " ", submit);
  const history = panel(T("Zuordnung dieser Sicht"),
    el("p", { class: "muted" }, T("Eigene Zuordnung für die gewählte Sicht. Gewichte zusammen 100 %. Wechsel zum Schlusskurs. Frühere Einträge bleiben erhalten.")),
    dataTable(config.history.slice().reverse().map(h => ({ since: h.since, components: description(h) })),
      [{ key: "since", label: T("Gültig ab"), fmt: v => day(v) }, { key: "components", label: T("Referenz") },
        { key: "id", label: T("Aktionen"), fmt: (_, row) => actions(el("button", { type: "button", class: "danger",
          onclick: () => act(() => del("/api/benchmark-assignments", { since: row.since })) }, T("Löschen"))) }],
      { empty: T("Keine Zuordnung gespeichert.") }),
    form);
  return panel(T("Benchmark"), message, list, standardPanel, history,
    el("a", { href: "#/benchmark" }, T("Zum Benchmarking")));
}

const depot = T("Depot");
const benchmark = T("Benchmark");
const pp = value => value == null ? DASH : T("{0} Prozentpunkte", num(value, 2));
const percent = value => pct(value, 2);
const metric = (name, value, sub) => el("div", { class: "kpi" }, el("div", { class: "label" }, name),
  el("div", { class: "value" }, value), el("div", { class: "sub" }, sub));

export async function render(target, arg) {
  if (arg === "edit") {
    target.replaceChildren(await editor());
    return;
  }
  const config = await get("/api/benchmarks");
  // the standard benchmark of this view is preselected, and the first comparison uses exactly the shown choice
  let chosen = config.default ? String(config.default.id) : "";  // "" = the historically assigned depot benchmark
  const choice = el("select", { "aria-label": T("Benchmark"), onchange: () => { chosen = choice.value; load(); } },
    el("option", { value: "" }, T("Historisch zugeordnete Depotbenchmark")),
    config.definitions.map(d => el("option", { value: d.id, selected: config.default?.id === d.id }, label(d))));
  const period = el("select", { "aria-label": T("Zeitraum"), onchange: () => {
    custom.hidden = period.value !== "custom";
    if (custom.hidden) load();
  } }, ["1M", "3M", "6M", "1J", "3J", "5J", "MAX", "custom"].map(value =>
    el("option", { value, selected: value === "1J" }, value === "custom" ? T("Eigener Zeitraum") : value.replace("J", T("J")))));
  const start = el("input", { type: "date", "aria-label": T("Von") });
  const end = el("input", { type: "date", "aria-label": T("Bis") });
  const custom = el("span", { hidden: true }, start, " – ", end, el("button", { onclick: load }, T("Anzeigen")));
  const body = el("div");
  let request = 0;
  async function load() {
    const id = ++request;
    disposeCharts();
    loading(body);
    try {
      const d = await get(`/api/benchmark?period=${period.value}&start=${start.value}&end=${end.value}&benchmark=${chosen}`);
      if (id !== request || !target.contains(body)) return;
      const active = panel(T("Aktive Benchmark"),
        d.temporary ? el("p", {}, label(d.temporary), " · ", T("Temporärer Vergleich · keine gespeicherte Änderung"))
          : d.active ? description(d.active) + " · " : "",
        el("a", { href: "#/strategy" }, T("Depotstrategie")), " · ", el("a", { href: "#/benchmark/edit" }, T("Benchmarks verwalten")));
      const range = d.start && d.end ? el("p", { class: "muted" }, day(d.start), " – ", day(d.end), " · EUR") : null;
      if (!d.available) {
        body.replaceChildren(active, range || "", el("div", { class: "note warning" }, d.reason));
        return;
      }
      const chart = el("div", { class: "chart" });
      body.replaceChildren(active, range,
        el("div", { class: "kpis" }, metric(depot, percent(d.portfolio_pct), T("Zeitgewichtet")),
          metric(benchmark, percent(d.benchmark_pct), T("Kumuliert")),
          metric(T("Differenz"), pp(d.spread_pp), T("Depot minus Benchmark")),
          metric(T("Relativ"), percent(d.relative_pct), T("Verhältnis der Endstände"))),
        panel(T("Wertentwicklung · Start 100"), chart,
          d.temporary ? null : d.history.map(h => el("p", { class: "muted small" }, day(h.since), " · ", description(h)))),
        riskPanel(d), contributionPanel(d),
        panel(T("Datenbasis"), T("Tägliche Zielgewichte · EUR nach historischen Wechselkursen · Depot nach Zahlungsströmen und Nettodividenden."),
          el("p", {}, T("Vollständig bewertete Stichtage {0} · Ergebnis {1}", num(d.observed_sessions, 0), eur(d.result_eur, 2))),
          d.skipped_sessions ? el("p", { class: "note warning" }, T("{0} Depot-Handelstage ohne Benchmarkkurs: Beide Seiten werden bis zum nächsten gemeinsamen Schlusskurs verglichen.", num(d.skipped_sessions, 0))) : null,
          el("p", {}, T("Nettoflüsse {0} · Dividenden {1}", eur(d.net_flows_eur, 2), eur(d.dividends_eur, 2))),
          el("a", { href: "#/handbook/benchmark" }, T("Berechnung und Grenzen"))));
      echart(chart, { tooltip: { trigger: "axis", valueFormatter: v => num(v, 2) }, legend: {},
        grid: { left: 12, right: 24, bottom: 14, containLabel: true },
        xAxis: { type: "category", data: d.series.map(p => day(p.date)), boundaryGap: false },
        yAxis: { type: "value", scale: true, axisLabel: { formatter: v => num(v, 1) } },
        series: ["portfolio", "benchmark"].map((key, i) => ({ name: i ? benchmark : depot, type: "line",
          showSymbol: false, lineStyle: { type: i ? "dashed" : "solid" }, data: d.series.map(p => p[key]) })) });
    } catch (error) {
      if (id === request) failure(body, error);
    }
  }
  target.replaceChildren(el("div", { class: "head" }, el("h1", {}, T("Benchmarking")),
    el("div", {}, choice, " ", period, " ", custom)), body);
  await load();
}

function riskPanel(d) {
  const r = d.risk;
  const rows = [
    [T("Rendite p. a."), "annual_pct", percent], [T("Volatilität p. a."), "volatility_pct", percent],
    [T("Maximaler Drawdown"), "drawdown_pct", percent], [T("Erholung ab Tief (Tage)"), "recovery_days", v => num(v, 0)],
    [T("Sortino Ratio"), "sortino", v => num(v)]
  ].map(([label, key, fmt]) => ({ label, a: fmt(r.portfolio[key]), b: fmt(r.benchmark[key]) }));
  return panel(T("Risiko und Rendite"), dataTable(rows, [{ key: "label", label: T("Kennzahl") },
    { key: "a", label: depot, num: true }, { key: "b", label: benchmark, num: true }]),
    el("p", {}, T("Beta {0} · Tracking Error {1} · Information Ratio {2}", num(r.beta), percent(r.tracking_pct), num(r.information))),
    el("p", { class: "muted small" }, T("{0} gemeinsame Intervalle · Schlusskurse in EUR · 252 Tage p. a. · Sortino-Ziel 0 %. Sharpe fehlt ohne risikofreie Reihe. Details im Handbuch.", num(r.observations, 0))));
}

function contributionPanel(d) {
  const labels = { symbol: T("Position"), sector: T("Sektor"), strategy_bucket: T("Strategie"), quote_currency: T("Kurswährung") };
  const names = { long_term: T("Long-Term"), swing: T("Swing"), "nicht zugeordnet": T("Nicht zugeordnet"), nicht_zugeordnet: T("Nicht zugeordnet"), ohne_angabe: DASH };
  const table = el("div");
  function show(key) {
    table.replaceChildren(dataTable(d.contributions[key], [
      { key: "group", label: labels[key], fmt: v => Object.hasOwn(names, v) ? names[v] : T(v) },
      { key: "result_eur", label: T("Ergebnis"), num: true, fmt: (v, row) => row.unknown ? DASH : eur(v, 2) },
      { key: "dividends_eur", label: T("Dividenden"), num: true, fmt: (v, row) => row.unknown ? DASH : eur(v, 2) },
    ]));
    if (d.contributions[key].some(row => row.unknown)) table.append(el("p", { class: "note warning" },
      T("Unvollständige Gruppen sind mit einem Strich gekennzeichnet.")));
  }
  show("symbol");
  return panel(T("Absolute Ergebnisbeiträge"), el("select", { "aria-label": T("Gruppierung"), onchange: e => show(e.target.value) },
    Object.entries(labels).map(([value, name]) => el("option", { value }, name))), table,
    el("p", { class: "muted" }, T("Investment Review · Ohne Cashbestand und historische Indexbestandteile fehlen Cashbeitrag und relative Aufteilung. Die Differenz gilt für das gesamte Depot.")));
}

export async function context(slot) {
  const link = el("a", { href: "#/benchmark" }, T("Benchmarking"));
  slot.className = "muted small benchmark-context";
  slot.append(link);
  try {
    const { result } = await read("get_benchmark", { period: "MAX" });
    if (result?.active) slot.append(" · ", description(result.active), " · ", result.available
      ? T("{0} bis {1} · Depot {2} · Benchmark {3} · {4}", day(result.start), day(result.end), percent(result.portfolio_pct),
        percent(result.benchmark_pct), pp(result.spread_pp)) : result.reason);
  } catch {
    slot.append(" · ", T("Vergleich nicht verfügbar"));
  }
}
