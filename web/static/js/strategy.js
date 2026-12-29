// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Depotstrategie (#/strategy): the investment strategy of the depot chosen in the header - goal, horizon, orientation and principles as text, and the
// existing rule values (bands, reserve, limits, Swing rules) per depot. Data: /api/depot-strategy (engine module depot_strategy); the page computes
// nothing: an empty field means the standard value, the total (Gesamt) is consolidated by the engine from the depots.

import { DASH, dataTable, el, eur, get, kv, panel, parseNumber, pct, post, T } from "./core.js";
import { editor } from "./benchmark.js";
import { finding } from "./construction.js";

const LABELS = {
  long_term_min_pct: [T("Long-Term mindestens"), T("Untergrenze des Long-Term-Korridors (Anteil am investierten Wert)")],
  long_term_max_pct: [T("Long-Term höchstens"), T("Obergrenze des Long-Term-Korridors")],
  swing_min_pct: [T("Swing mindestens"), T("Untergrenze des Swing-Korridors")],
  swing_max_pct: [T("Swing höchstens"), T("Obergrenze des Swing-Korridors; der Planner kauft Swing nur bis hierhin")],
  minimum_cash_reserve: [T("Cash-Reserve"), T("Mindestbestand an Cash in EUR, den der Planner nie für Käufe verwendet")],
  external_funding_available: [T("Externe Finanzierung"), T("Darf der Planner auf Wunsch mit zusätzlichem Geld von außen rechnen?")],
  max_security_weight: [T("Einzelwertgrenze"), T("Höchstanteil eines Unternehmens am investierten Wert (inkl. ETF-Anteil)")],
  max_initial_swing_weight: [T("Erstposition Swing"), T("Höchstanteil einer neuen Swing-Position beim ersten Kauf")],
  max_sector_weight: [T("Sektorgrenze"), T("Höchstanteil eines Sektors und eines Korrelationsclusters")],
  correlation_threshold: [T("Korrelationsschwelle"), T("Ab dieser Korrelation der Tagesrenditen gelten zwei Werte als ein Cluster")],
  max_add_pct_of_original: [T("Nachkauf höchstens"), T("Höchster Nachkauf einer Swing-Position, gemessen an der ursprünglichen Stückzahl")],
  max_add_count: [T("Anzahl Nachkäufe"), T("Wie oft eine Swing-Kampagne nachgekauft werden darf")],
  hard_stop_loss_pct: [T("Stop-Loss Swing"), T("Verlust gegenüber dem Referenzkurs der Kampagne, ab dem die Engine SELL meldet")],
  tp1_gain_pct: [T("Gewinnziel 1 (TP1)"), T("Gewinn gegenüber dem Referenzkurs für den ersten Teilverkauf")],
  tp2_gain_pct: [T("Gewinnziel 2 (TP2)"), T("Gewinn für den zweiten Teilverkauf")],
};
const GROUPS = [["allocation", T("Long-Term-/Swing-Korridore")], ["capital", T("Cash und Finanzierung")], ["limits", T("Einzelwert-, Sektor- und Korrelationsgrenzen")],
  ["swing", T("Swing-Regeln")]];
const TEXTS = [["investment_goal", T("Anlageziel"), T("Wofür ist das Depot da? Zum Beispiel Altersvorsorge, Vermögensaufbau, Ausbildung der Kinder.")],
  ["orientation", T("Investmentausrichtung"), T("Zum Beispiel breite ETFs, Dividendenwerte, Wachstum, Regionen oder Themen.")],
  ["principles", T("Strategiegrundsätze"), T("Eigene Regeln in Worten, zum Beispiel: keine Einzelwerte über 10 %, Gewinne laufen lassen, keine Rohstoffe.")]];
const ORIGIN = { depot: T("eigener Wert"), standard: T("Standard"), consolidated: T("aus den Depots") };

const show = (kind, v) => {
  if (v === null || v === undefined) return DASH;
  if (kind === "share" || kind === "gain") return pct(v * 100, 1);
  if (kind === "eur") return eur(v);
  if (kind === "flag") return v ? T("ja") : T("nein");
  return String(v);
};
const toInput = (kind, v) => (v === null || v === undefined ? "" : kind === "share" || kind === "gain" ? String(Math.round(v * 10000) / 100) : kind === "flag" ? (v ? "1" : "0") : String(v));
const fromInput = (kind, text) => {
  const t = String(text ?? "").trim();
  if (!t) return null;
  if (kind === "flag") return t === "1";
  const n = parseNumber(t);
  if (!Number.isFinite(n)) throw new Error(T("keine Zahl: {0}", text));
  return kind === "share" || kind === "gain" ? n / 100 : n;
};
const unit = (kind) => ({ share: "%", gain: "%", eur: "€", count: "×" }[kind] || "");

export async function render(target) {
  const data = await get("/api/depot-strategy");
  const s = data.strategy;
  const benchmark = await editor();
  if (!s.available) {
    target.replaceChildren(head(s), el("div", { class: "note warning" },
      T("Die Datenbank hat noch keine Depotstrategien. Einmalig ausführen: viper-ai run Migrate-TradingDepotStrategy.py --write (die Datenbank wird nur ergänzt).")));
    target.append(benchmark);
    return;
  }
  if (s.portfolio_id == null) total(target, s, data.conformity);
  else depot(target, s, data.conformity);
  target.firstElementChild.after(benchmark);
}

function head(s) {
  return el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Depotstrategie · {0}", s.portfolio)),
    el("div", { class: "muted small" }, s.portfolio_id == null
      ? T("Gesamt: aus den Strategien der aktiven Depots zusammengesetzt")
      : s.configured ? T("Eigene Strategie, zuletzt gespeichert {0}", String(s.updated_at || "").slice(0, 16).replace("T", " ")) : T("Keine eigene Strategie: es gelten die Standardwerte"))));
}

function conformityPanel(c, title = T("Stand gegenüber der Strategie")) {
  if (!c) return null;
  const band = (range) => (range ? `${pct(range[0], 0)}–${pct(range[1], 0)}` : DASH);
  return panel(title,
    kv([[T("Long-Term-Anteil"), T("{0} (Korridor {1})", pct(c.long_term_weight_pct), band(c.targets_pct.long_term))],
      [T("Swing-Anteil"), T("{0} (Korridor {1})", pct(c.swing_weight_pct), band(c.targets_pct.swing))],
      [T("Cash"), T("{0} (Reserve {1})", eur(c.cash_eur), eur(c.minimum_cash_reserve_eur))],
      [T("Grenzen"), T("Einzelwert {0} · Sektor {1} · Cluster {2}", pct(c.single_name_limit_pct), pct(c.sector_limit_pct), pct(c.correlation_limit_pct))],
      [T("Stand"), c.as_of || DASH]]),
    c.findings.length ? el("ul", { class: "evidence" }, c.findings.map((f) => el("li", {}, finding(f))))
      : el("div", { class: "note ok" }, T("Das Depot liegt innerhalb seiner Strategie.")));
}

function depot(target, s, conformity) {
  const message = el("div");
  const inputs = {};
  const textArea = ([key, label, hint]) => {
    const node = key === "investment_goal" ? el("input", { value: (s.text || {})[key] || "", placeholder: hint, style: "width:100%" })
      : el("textarea", { rows: 3, placeholder: hint, style: "width:100%" }, (s.text || {})[key] || "");
    inputs[key] = { node, kind: "text" };
    return [label, node];
  };
  const horizon = el("input", { type: "number", min: 1, max: 99, value: (s.text || {}).horizon_years ?? "", placeholder: T("Jahre"), style: "width:120px" });
  inputs.horizon_years = { node: horizon, kind: "count" };
  const parameterTable = (group) => {
    const rows = s.parameters.filter((p) => p.group === group);
    return el("div", { class: "table-wrap" }, el("table", {},
      el("thead", {}, el("tr", {}, [T("Parameter"), T("Wert für dieses Depot"), T("Standard"), T("Herkunft")].map((h) => el("th", {}, h)))),
      el("tbody", {}, rows.map((p) => {
        const own = p.origin === "depot" ? p.value : null;
        const node = p.kind === "flag"
          ? el("select", {}, el("option", { value: "" }, T("Standard ({0})", show("flag", p.standard))), el("option", { value: "1", selected: own === true }, T("ja")),
            el("option", { value: "0", selected: own === false }, T("nein")))
          : el("input", { value: toInput(p.kind, own), placeholder: toInput(p.kind, p.standard), style: "width:110px", inputmode: "decimal" });
        inputs[p.name] = { node, kind: p.kind };
        const [label, tip] = LABELS[p.name] || [p.name, ""];
        return el("tr", {}, el("td", {}, el("span", { "data-tip": tip }, label)), el("td", {}, node, " ", unit(p.kind)), el("td", { class: "num" }, show(p.kind, p.standard)),
          el("td", {}, el("span", { class: `badge ${p.origin === "depot" ? "ok" : ""}` }, ORIGIN[p.origin])));
      }))));
  };
  const collect = () => {
    const values = {};
    for (const [key, { node, kind }] of Object.entries(inputs)) {
      if (kind === "text") values[key] = node.value;
      else if (key === "horizon_years") values[key] = node.value === "" ? null : Number(node.value);
      else values[key] = fromInput(kind, node.value);
    }
    return values;
  };
  const save = async (reset = false) => {
    if (reset && !confirm(T("Strategie von {0} auf die Standardwerte zurücksetzen? Texte und eigene Werte werden entfernt.", s.portfolio))) return;
    try {
      const body = reset ? { reset: true } : { values: collect() };
      const r = await post(`/api/depot-strategy/${s.portfolio_id}`, body);
      if (r.ok === false) throw new Error(r.message);
      await render(target);
      document.getElementById("strategy-message")?.replaceChildren(el("div", { class: "note ok" }, reset ? T("Standardwerte wiederhergestellt.") : T("Strategie gespeichert. Planner, Konstruktion, Monitoring, Review und neue Analysen verwenden sie ab sofort.")));
    } catch (error) {
      message.replaceChildren(el("div", { class: "note error" }, T("Nicht gespeichert: {0}", error.message)));
    }
  };
  message.id = "strategy-message";
  target.replaceChildren(head(s), message,
    el("div", { class: "grid cols-2" },
      panel(T("Anlageziel und Grundsätze"), ...[textArea(TEXTS[0]), [T("Anlagehorizont (Jahre)"), horizon], textArea(TEXTS[1]), textArea(TEXTS[2])]
        .map(([label, node]) => el("label", { class: "field", style: "margin-bottom:12px" }, el("span", { class: "lbl" }, label), node)),
        el("p", { class: "muted small" }, T("Die Texte rechnen nicht: Sie sind der Maßstab für Analysen (Intelligence) und Chat und erscheinen in Monitoring und Review."))),
      conformityPanel(conformity)),
    ...GROUPS.map(([group, title]) => el("div", { style: "margin-top:16px" }, panel(title, parameterTable(group)))),
    el("div", { class: "head", style: "margin-top:16px;border:0" },
      el("button", { class: "primary", onclick: () => save(false) }, T("Speichern")), el("button", { onclick: () => save(true) }, T("Auf Standard zurücksetzen")),
      el("span", { class: "muted small" }, T("Leeres Feld = Standardwert. Anteile in Prozent. Gilt nur für dieses Depot; die Strategiezuordnung einzelner Wertpapiere (Long-Term/Swing) bleibt im Portfolio."))));
}

function total(target, s, conformity) {
  const switchTo = (id) => { const select = document.getElementById("depot"); select.value = String(id); select.dispatchEvent(new Event("change")); };
  const depots = dataTable(s.depots, [
    { key: "portfolio", label: T("Depot"), fmt: (v, r) => el("a", { href: "#/strategy", onclick: (e) => { e.preventDefault(); switchTo(r.portfolio_id); } }, v) },
    { key: "configured", label: T("Strategie"), fmt: (v, r) => (v ? T("eigene Werte ({0})", r.own.length) : T("Standard")) },
    { key: "weight_pct", label: T("Gewicht"), num: true, fmt: (v) => (v == null ? DASH : pct(v)) },
    { key: "text", label: T("Anlageziel"), fmt: (v) => (v && v.investment_goal) || DASH },
    { key: "text", label: T("Horizont"), fmt: (v) => (v && v.horizon_years ? `${v.horizon_years} J.` : DASH), sort: (r) => (r.text || {}).horizon_years },
  ], { empty: T("Keine aktiven Depots") });
  const values = el("div", { class: "table-wrap" }, el("table", {},
    el("thead", {}, el("tr", {}, [T("Parameter"), ...s.depots.map((d) => d.portfolio), T("Gesamt"), T("Standard")].map((h) => el("th", {}, h)))),
    el("tbody", {}, s.parameters.map((p) => el("tr", {}, el("td", {}, (LABELS[p.name] || [p.name])[0]),
      ...s.depots.map((d) => el("td", { class: `num ${d.own.includes(p.name) ? "up" : ""}`, style: d.own.includes(p.name) ? "font-weight:600" : null }, show(p.kind, d.values[p.name]))),
      el("td", { class: "num" }, show(p.kind, p.value)), el("td", { class: "num muted" }, show(p.kind, p.standard)))))));
  target.replaceChildren(head(s),
    el("div", { class: "note" }, s.configured
      ? T("Gesamt überschreibt die Depots nicht: Reserve = Summe der Depots, Anteile und Schwellen = nach Depotwert gewichtet, Nachkäufe = kleinster Wert, externe Finanzierung nur, wenn jedes Depot sie erlaubt. Bearbeiten: oben ein Depot wählen.")
      : T("Kein Depot hat eigene Werte: Gesamt verwendet die Standardwerte wie bisher. Bearbeiten: oben ein Depot wählen.")),
    panel(T("Depots"), depots),
    el("div", { style: "margin-top:16px" }, panel(T("Werte je Depot und Gesamt (grün und fett = eigener Wert des Depots)"), values)),
    el("div", { class: "grid cols-2", style: "margin-top:16px" },
      conformityPanel(conformity, T("Gesamt gegenüber der zusammengesetzten Strategie")),
      ...((conformity && conformity.depots) || []).map((c) => conformityPanel(c, T("{0} gegenüber der eigenen Strategie", c.portfolio)))));
}

/** The block "strategy" of the monitoring and review cockpits: the depot strategy as the standard, and the depot(s) against it today. */
export function strategyPanel(block, title = T("Maßstab: Depotstrategie")) {
  if (!block) return null;
  if (block.error) return panel(title, el("div", { class: "note warning" }, T("Depotstrategie nicht verfügbar: {0}", block.error)));
  const s = block.strategy || {}, c = block.conformity || {};
  const text = s.text || {};
  const goal = s.portfolio_id == null
    ? (s.depots || []).map((d) => `${d.portfolio}: ${(d.text && d.text.investment_goal) || T("ohne Anlageziel")}${d.configured ? "" : T(" (Standardwerte)")}`).join(" · ")
    : [text.investment_goal, text.horizon_years ? T("Horizont {0} Jahre", text.horizon_years) : null, text.orientation].filter(Boolean).join(" · ") || (s.configured ? T("eigene Werte ohne Text") : T("Standardwerte"));
  const rows = [c, ...(c.depots || [])].filter((x) => x && x.portfolio);
  return panel(title, el("p", {}, goal, " ", el("a", { href: "#/strategy" }, T("Strategie ansehen"))),
    rows.length ? dataTable(rows, [
      { key: "portfolio", label: T("Bereich") },
      { key: "long_term_weight_pct", label: T("Long-Term"), num: true, fmt: (v, r) => `${pct(v)} (${pct(r.targets_pct.long_term[0], 0)}–${pct(r.targets_pct.long_term[1], 0)})` },
      { key: "swing_weight_pct", label: T("Swing"), num: true, fmt: (v, r) => `${pct(v)} (${pct(r.targets_pct.swing[0], 0)}–${pct(r.targets_pct.swing[1], 0)})` },
      { key: "cash_eur", label: T("Cash / Reserve"), num: true, fmt: (v, r) => `${eur(v)} / ${eur(r.minimum_cash_reserve_eur)}` },
      { key: "findings", label: T("Abweichungen"), fmt: (v) => (v && v.length ? el("span", { "data-tip": v.map(finding).join("\n") }, (v.length > 1 ? T("{0} Befunde", v.length) : T("1 Befund"))) : T("keine")) },
    ], { rowClass: (r) => (r.findings && r.findings.length ? "warning" : "") }) : null);
}
