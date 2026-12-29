// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Intelligence: active investment theses with their validity and data stand, analyses and running processes (/api/intelligence), the
// latest market events (get_market_intelligence), and the detail of one analysis (#/analysis/<id>): executive summary, thesis and
// counter-thesis with collapsible evidence, news, assumptions / uncertainty / data gaps, portfolio context, and the step protocol as the
// technical audit view. A proposal is never an order; real transactions are shown apart.
// Presentation only: evidence ids and engine field names are translated into labels, the ids stay available in the details. Polling
// updates the page in place (open details, scroll position and the start form survive); running times tick in the browser.

import { cell, DASH, day, el, eur, get, kv, LOCALE, num, panel, pct, post, read, T } from "./core.js";

let poll = null;
let tick = null;
const ACTION_TEXT = { HOLD: T("Halten"), ADD: T("Aufstocken"), TRIM: T("Reduzieren"), SELL: T("Verkaufen"), WATCH: T("Beobachten"), BUY: T("Kaufen"), NO_ACTION: T("Keine Aktion") };
const STATUS_TEXT = { RUNNING: T("läuft"), DONE: T("fertig"), INSUFFICIENT_DATA: T("Daten unzureichend"), FAILED: T("fehlgeschlagen") };
const CONF_TEXT = { low: T("niedrig"), medium: T("mittel"), high: T("hoch") };
const KIND_TEXT = { deterministic: T("deterministisch"), llm: T("Modell") };
const DQ_TEXT = { SUFFICIENT: T("ausreichend"), LIMITED: T("eingeschränkt"), INSUFFICIENT: T("unzureichend") };
const actionText = (a) => (a ? `${ACTION_TEXT[a] || a} (${a})` : DASH);

// Labels of the engine fields and evidence ids (the keys and values themselves are unchanged).
const METRIC = {
  current_price: T("Aktueller Kurs"), perf_1m_pct: T("Performance 1 Monat"), perf_3m_pct: T("Performance 3 Monate"), perf_6m_pct: T("Performance 6 Monate"),
  dist_sma50_pct: T("Abstand SMA 50"), dist_sma200_pct: T("Abstand SMA 200"), rsi14: T("RSI 14"), drawdown_52w_pct: T("Drawdown 52 Wochen"),
  volatility_60d_annualized_pct: T("Volatilität 60 Tage"), momentum_score: T("Momentum Score"), data_points: T("Datenpunkte"),
};
const FUNDAMENTAL = {
  period_end: T("Periodenende"), period_type: T("Periodenart"), currency: T("Berichtswährung"), revenue_yoy_growth_pct: T("Umsatzwachstum YoY"),
  net_income_yoy_growth_pct: T("Gewinnwachstum YoY"), operating_margin_pct: T("Operative Marge"), fcf_margin_pct: T("FCF-Marge"),
};
const AREA = { technical: T("Kursdaten"), fundamental: T("Fundamentaldaten"), valuation: T("Bewertungsdaten"), event_risk: T("Ereignisrisiko"), risk: T("Risikodaten"), position: "Positionsdaten" };

export async function render(target, arg, name) {
  clearTimeout(poll);
  if (name === "analysis") return detail(target, Number(arg));
  return overview(target);
}

// -- risk context (compact, read-only) -------------------------------------------------------------------------------------------------
// The risk cockpit itself lives on its own page (#/risk); the overview only carries its headline figures so a thesis discussion has the
// portfolio risk context at hand. Nothing is recomputed here: every value comes from /api/views/risk.
function riskPanel(risk) {
  if (!risk || !risk.available) return panel(T("Risiko & Szenarien"), el("p", { class: "muted" }, T("Risikokontext nicht verfügbar.")));
  const kpis = (risk.kpis || []).slice(0, 6);
  const contributions = risk.risk_contributions || { headers: [], rows: [] };
  const rows = contributions.rows || [];
  return panel(T("Risiko & Szenarien"), el("div", {},
    el("div", { class: "muted small" }, T("{0} · Stand {1} · Simulation, keine Prognose", risk.scope, risk.as_of)),
    kpis.length ? el("div", { class: "grid cols-3", style: "margin-top:8px" }, kpis.map((k) => el("div", { class: "note" },
      el("div", { class: "small muted" }, k.label), el("div", {}, k.value), k.sub ? el("div", { class: "small muted" }, k.sub) : ""))) : "",
    rows.length ? el("div", { class: "table-wrap", style: "margin-top:8px" }, el("table", {},
      el("thead", {}, el("tr", {}, (contributions.headers || []).slice(0, 4).map((h) => el("th", {}, h)))),
      el("tbody", {}, rows.slice(0, 5).map((r) => el("tr", {}, r.slice(0, 4).map((c) => el("td", {}, c))))))) : "",
    el("p", { class: "small" }, el("a", { href: "#/risk" }, T("Risiko & Szenarien öffnen")))));
}

// -- time ------------------------------------------------------------------------------------------------------------------------------
const ms = (iso) => (iso ? Date.parse(iso) : NaN);
export function duration(millis) {
  if (!Number.isFinite(millis)) return DASH;
  const s = Math.max(0, Math.floor(millis / 1000));
  if (s < 1) return "<1 s";
  if (s < 60) return `${s} s`;
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")} min`;
}
const clock = (iso) => (iso ? new Date(iso).toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }) : DASH);
const hm = (iso) => (iso ? new Date(iso).toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" }) : DASH);
const localDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const stamp = (iso) => (iso ? `${day(localDay(new Date(iso)))} ${hm(iso)}` : DASH);
// A live duration: the text is refreshed every second by the browser (no request).
const since = (iso) => el("span", { "data-since": iso }, duration(Date.now() - ms(iso)));
function startTick() {
  if (tick) return;
  tick = setInterval(() => {
    const live = document.querySelectorAll("#page [data-since]");
    if (!live.length && !/^#\/(analysis|intelligence)/.test(location.hash)) { clearInterval(tick); tick = null; return; }
    for (const node of live) node.textContent = duration(Date.now() - ms(node.dataset.since));
  }, 1000);
}
const errorText = (e) => String(e || "").replace(/^OllamaError:\s*/, "");
const cancelled = (c) => c.status === "FAILED" && /Analyse abgebrochen/.test(c.error || "");

function statusBadge(c) {
  if (c.interrupted) return el("span", { class: "badge warn" }, T("unterbrochen"));
  if (c.status === "RUNNING") return el("span", { class: "badge warn" }, el("span", { class: "pulse" }), T("läuft"));
  if (cancelled(c)) return el("span", { class: "badge warn" }, T("abgebrochen"));
  const cls = { DONE: "ok", FAILED: "bad", INSUFFICIENT_DATA: "warn" }[c.status] || "";
  return el("span", { class: `badge ${cls}`, "data-tip": c.error ? errorText(c.error) : null }, STATUS_TEXT[c.status] || c.status);
}
const caseDuration = (c) => (c.status === "RUNNING" ? (c.interrupted ? DASH : since(c.created_at)) : duration(ms(c.finished_at) - ms(c.created_at)));

// -- overview --------------------------------------------------------------------------------------------------------------------------
async function overview(target) {
  const [data, securities, events, risk] = await Promise.all([get("/api/intelligence"), get("/api/intelligence/securities"), read("get_market_intelligence", { limit: 12 }).catch(() => null), get("/api/views/risk").catch(() => null)]);
  const head = el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Intelligence")),
    el("div", { class: "muted small" }, T("Investmentthesen der VIPER-Analyse (LangGraph): Zahlen aus der Engine, Abwägung durch das lokale Modell. Ein Vorschlag ist keine Order.")),
    data.portfolio ? el("div", { class: "muted small" }, T("Depot-Kontext: {0} – Position und Risiko einer neuen Analyse beziehen sich darauf; die Thesen unten sind die dieses Kontexts.", data.portfolio.name)) : ""));
  if (!data.available) {
    target.replaceChildren(head, el("div", { class: "note warning" }, data.message));
    return;
  }
  const select = el("select", {}, securities.map((s) => el("option", { value: s.id }, `${s.symbol || s.id} – ${s.name}${s.held ? T(" (gehalten)") : ""}`)));
  const question = el("input", { placeholder: T("Frage (optional), z. B. Ist die These nach den Quartalszahlen noch intakt?"), style: "min-width:380px;flex:1" });
  const message = el("div");
  const thesesBox = el("div"), processesBox = el("div");
  const start = async (body) => {
    try {
      const r = await post("/api/intelligence/analyze", body);
      location.hash = `#/analysis/${r.case_id}`;
    } catch (error) {
      message.replaceChildren(el("div", { class: "note error" }, error.message));
    }
  };

  // Only the two tables are refreshed while an analysis runs; the start form keeps its selection and text.
  const fill = (d) => {
    thesesBox.replaceChildren(d.theses.length ? el("div", { class: "table-wrap" }, el("table", {},
      el("thead", {}, el("tr", {}, [T("Wertpapier"), T("Vorschlag"), T("Engine"), T("Entscheidungskonfidenz"), T("Datenstand"), T("Gültig bis"), T("Stand"), ""].map((h) => el("th", {}, h)))),
      el("tbody", {}, d.theses.map((c) => el("tr", { class: c.stale.length ? "warning" : "" },
        el("td", {}, el("a", { href: `#/analysis/${c.id}` }, c.symbol || c.security_id), el("span", { class: "muted" }, ` ${c.name || ""}`)),
        el("td", {}, c.status === "DONE" ? actionText(c.action) : statusBadge(c)),
        el("td", { class: c.action && c.engine_action && c.action !== c.engine_action ? "down" : "" }, actionText(c.engine_action)),
        el("td", {}, CONF_TEXT[c.confidence] || DASH),
        el("td", {}, day(c.data_as_of)), el("td", {}, day(c.valid_until)),
        el("td", { class: "wrap" }, c.stale.length ? T("Neubewertung: {0}", c.stale.join(", ")) : T("aktuell")),
        el("td", {}, el("button", { onclick: () => start({ security_id: c.security_id, question: c.question, supersedes_id: c.id, trigger: "reevaluation" }) }, T("Neu bewerten")))))))) :
      el("p", { class: "muted" }, T("Noch keine Analyse. Wertpapier wählen und „Analyse starten“.")));
    processesBox.replaceChildren(d.cases.length ? el("div", { class: "table-wrap" }, el("table", {},
      el("thead", {}, el("tr", {}, [T("Nr."), T("Wertpapier"), T("Depot"), T("Status"), T("Auslöser"), T("Gestartet"), T("Beendet"), T("Dauer"), T("Vorschlag"), ""].map((h) => el("th", {}, h)))),
      el("tbody", {}, d.cases.map((c) => el("tr", { class: "click", onclick: () => { location.hash = `#/analysis/${c.id}`; } },
        el("td", {}, `#${c.id}`), el("td", {}, c.symbol || c.security_id), el("td", {}, c.portfolio_name || T("Gesamt")), el("td", {}, statusBadge(c)), el("td", {}, c.trigger === "reevaluation" ? T("Neubewertung") : T("manuell")),
        el("td", {}, stamp(c.created_at)), el("td", {}, c.finished_at ? stamp(c.finished_at) : DASH), el("td", {}, caseDuration(c)),
        el("td", {}, actionText(c.action)),
        el("td", {}, c.interrupted || c.status === "FAILED" ? el("button", { onclick: async (e) => { e.stopPropagation(); await post(`/api/intelligence/cases/${c.id}/resume`); refresh(); } }, T("Fortsetzen")) : "")))))) :
      el("p", { class: "muted" }, T("Keine Analysen.")));
  };
  const refresh = async () => {
    clearTimeout(poll);
    if (!location.hash.startsWith("#/intelligence")) return;
    let d = data;
    try { d = await get("/api/intelligence"); } catch { /* keep the last state; the next poll tries again */ }
    if (!thesesBox.isConnected) return;
    fill(d);
    if (d.running.length) poll = setTimeout(refresh, 3000);
  };

  const eventList = events && Array.isArray(events.events) ? el("div", {}, events.events.map((e) => el("div", { class: "note", style: `border-color:${e.importance === "HIGH" ? "#a63d40" : e.importance === "MEDIUM" ? "#91601c" : "#d5d2cb"}` },
    el("div", { class: "small muted" }, `${(e.published_at || "").replace("T", " ")} · ${e.category} · ${e.importance}${(e.affected_symbols || []).length ? " · " + e.affected_symbols.join(", ") : ""}`), e.headline))) :
    el("p", { class: "muted" }, T("Market-Intelligence-Report nicht verfügbar"));

  fill(data);
  target.replaceChildren(head, message,
    riskPanel(risk),
    panel(T("Analyse starten"), el("div", { class: "head" }, select, question, el("button", { class: "primary", onclick: () => start({ security_id: Number(select.value), question: question.value }) }, T("Analyse starten"))),
      el("p", { class: "muted small" }, T("Die Analyse läuft im Hintergrund (Beobachten → Analyse → These/Gegenthese → Belegprüfung → Risiko → Vorschlag → Prüfung) und wird gespeichert."))),
    el("div", { class: "grid cols-3", style: "margin-top:16px" },
      el("div", { class: "span-2" }, panel(T("Aktive Investmentthesen"), thesesBox)),
      panel(T("Letzte Ereignisse{0}", events && events.freshness ? T(" (Stand {0})", day(events.freshness.evaluation_as_of)) : ""), eventList),
      el("div", { class: "span-2" }, panel(T("Analysen und Prozesse"), processesBox))));
  startTick();
  if (data.running.length) poll = setTimeout(refresh, 3000);
}

// -- evidence: labels, reference chips, readable text ----------------------------------------------------------------------------------
const ID = "(?:metric|fundamental|engine|portfolio|news|event):[A-Za-z0-9_-]+(?:\\.[A-Za-z0-9_-]+)*";
const IDS = `${ID}(?:\\s*[,;/]\\s*${ID})*`;
const GROUP = new RegExp(`\\s*\\((${IDS})\\)|\\s*\\[(${IDS})\\]|(${IDS})`, "g");
const ONE = new RegExp(ID, "g");

function split(id) {
  const at = id.indexOf(":");
  return [id.slice(0, at), id.slice(at + 1)];
}
function evidenceLabel(id, catalogue) {
  const [kind, key] = split(id);
  if (kind === "metric") return METRIC[key] || key;
  if (kind === "fundamental") return FUNDAMENTAL[key] || key;
  if (kind === "engine") return T("Engine-Aktion");
  if (kind === "portfolio") return { position: "Depotposition", sector: T("Sektor"), cluster: T("Korrelationscluster"), company: T("Firmenanteil") }[key] || T("Portfolio");
  const date = /^\d{4}-\d{2}-\d{2}/.exec(catalogue[id] || "");
  const when = date ? ` ${date[0].slice(8, 10)}.${date[0].slice(5, 7)}.` : "";
  return (kind === "news" ? T("Meldung") : kind === "event" ? T("Ereignis") : id) + when;
}
const SOURCE = { metric: T("Engine (Kennzahl)"), fundamental: T("Engine (Fundamentaldaten)"), engine: T("Engine"), portfolio: T("Portfolio (Engine)"), news: T("Meldung"), event: T("Unternehmensereignis") };
function evidenceValue(id, catalogue) {
  const text = catalogue[id];
  if (text === undefined) return T("unbekannter Beleg");
  const [kind] = split(id);
  if (kind === "metric" || kind === "fundamental") {
    const value = text.slice(text.indexOf(" = ") + 3);
    return value !== "" && Number.isFinite(Number(value)) ? num(Number(value), 2) : value;
  }
  return text;
}
// One reference chip for a group of evidence ids; opened it shows ID, value and source of every id (nothing is lost).
function refChip(ids, catalogue) {
  const unique = [...new Set(ids)];
  const labels = [...new Set(unique.map((id) => evidenceLabel(id, catalogue)))];
  const news = unique.filter((id) => split(id)[0] === "news").length;
  const unknown = unique.some((id) => catalogue[id] === undefined);
  const title = news > 1 && news === unique.length ? T("{0} Meldungen", news) : labels.length <= 2 ? labels.join(" · ") : `${labels[0]} · ${labels[1]} +${labels.length - 2}`;
  return el("details", { class: `ref${unknown ? " unknown" : ""}` }, el("summary", {}, title),
    el("div", { class: "ref-box" }, unique.map((id) => el("div", { class: "ref-item" }, el("div", { class: "ref-label" }, evidenceLabel(id, catalogue)),
      kv([["ID", id], [T("Wert"), evidenceValue(id, catalogue)], [T("Quelle"), SOURCE[split(id)[0]] || DASH]])))));
}
// Text of the model with its evidence ids replaced by reference chips.
function richText(text, catalogue) {
  const out = [];
  let last = 0;
  for (const m of String(text || "").matchAll(GROUP)) {
    if (m.index > last) out.push(text.slice(last, m.index));
    out.push(" ", refChip((m[1] || m[2] || m[3]).match(ONE), catalogue));
    last = m.index + m[0].length;
  }
  if (last < String(text || "").length) out.push(String(text).slice(last));
  return out;
}
// Prose: the first sentences (or paragraphs) visible, the rest under "weiterlesen" - shortened for reading, never rewritten.
function prose(text, catalogue, limit = 4) {
  const paragraphs = String(text || "").split(/\n\s*\n|\n/).map((p) => p.trim()).filter(Boolean);
  if (!paragraphs.length) return el("p", { class: "muted" }, DASH);
  let shown = paragraphs.slice(0, 2), rest = paragraphs.slice(2);
  if (paragraphs.length === 1) {
    const sentences = paragraphs[0].split(/(?<=[.!?])\s+(?=[A-ZÄÖÜ„"(])/);
    shown = [sentences.slice(0, limit).join(" ")];
    rest = sentences.length > limit ? [sentences.slice(limit).join(" ")] : [];
  }
  const ps = (list) => list.map((p) => el("p", {}, richText(p, catalogue)));
  return el("div", { class: "prose" }, ps(shown), rest.length ? el("details", { class: "more" }, el("summary", {}, T("weiterlesen")), ps(rest)) : null);
}
function evidenceToggle(title, items, catalogue) {
  if (!items || !items.length) return el("p", { class: "muted small" }, T("{0}: keine", title));
  return el("details", { class: "more" }, el("summary", {}, T("{0} ({1}) · Belege anzeigen", title, items.length)),
    el("ul", { class: "evidence" }, items.map((i) => el("li", {}, richText(i.note || DASH, catalogue), " ", i.evidence.length ? refChip(i.evidence, catalogue) : null))));
}
// The data gaps of the engine ("fundamental: latest period missing free_cash_flow, ...") as readable sentences; one gap can give several.
const FIELD = { revenue: T("Umsatz"), net_income: T("Nettogewinn"), operating_cash_flow: T("Operating Cash Flow"), free_cash_flow: T("Free Cash Flow"), cash: T("Liquidität") };
const SOURCE_ROWS = { estimates: T("Schätzungen"), ratings: T("Ratings"), price_targets: T("Kursziele"), events: T("Ereignisse"), news: T("Meldungen") };
const MULTIPLE = { pe_ttm: "KGV", ps_ttm: "KUV", pb: "KBV", ev_revenue: T("EV/Umsatz"), ev_ebitda: T("EV/EBITDA"), p_fcf: T("P/FCF"), fcf_yield_pct: T("FCF-Rendite"),
  market_cap: T("Marktkapitalisierung"), currency: T("Multiples (Kurs- und Bilanzwährung verschieden)"),
  fx: T("Multiples (kein passender FX-Kurs zum Stichtag)") };
const listing = (items) => (items.length > 1 ? T("{0} und {1}", items.slice(0, -1).join(", "), items[items.length - 1]) : items[0]);
// The automatic fundamentals completion (fundamentals_completion.py): "completion shares_outstanding=research [sec=not_mapped, ir=checked_missing, research=job_open #3]".
const COMPLETION_GAP = { shares_outstanding: T("Shares Outstanding"), revenue: T("Umsatz"), net_income: T("Nettogewinn"), total_equity: T("Eigenkapital"), cash: T("Liquidität"),
  total_debt: T("Finanzschulden"), ebitda: "EBITDA", operating_cash_flow: T("Operating Cash Flow"), free_cash_flow: T("CapEx/Free Cash Flow"),
  period: T("Benötigte Berichtsperiode"), fx: T("Wechselkurs"), adr_ratio: T("ADR-Verhältnis"), implausible: T("Plausibler Wert (gespeicherter Wert unplausibel)") };
const COMPLETION_STEP = { sec: "SEC", ir: "IR", research: T("Research"), valuation: T("Valuation") };
const COMPLETION_RESULT = { not_mapped: T("keine Zuordnung"), no_parser: T("kein Parser"), checked_missing: T("geprüft, nicht vorhanden"), no_data: T("keine verwertbaren Daten"), found: T("gefunden"),
  failed: T("fehlgeschlagen"), not_run: T("nicht gelaufen"), job_open: T("angefordert"), answer_applied: T("Ergebnis übernommen"), not_available: T("nicht verfügbar"),
  answer_invalid: T("Antwort fehlerhaft"), not_applicable: T("nicht zuständig"), not_needed: T("nicht nötig"), refreshed: T("aktualisiert") };
const COMPLETION_STATUS = { research: T("Nachzug läuft"), unavailable: T("bleibt echte Lücke") };
function completionText(gap, status, steps) {
  const trail = steps.split(", ").filter(Boolean).map((s) => {
    const [step, result] = s.split("=");
    const [code, job] = String(result || "").split(" ");
    return `${COMPLETION_STEP[step] || step} ${COMPLETION_RESULT[code] || code}${job ? ` (${job.replace("#", "Auftrag #")})` : ""}`;
  });
  return T("{0} fehlt → {1} → {2}", COMPLETION_GAP[gap] || gap, trail.join(" → "), COMPLETION_STATUS[status] || status);
}
function gapTexts(gap) {
  const [area, ...restParts] = String(gap).split(": ");
  const rest = restParts.join(": ");
  const name = AREA[area] || area;
  const out = [];
  const fields = [...rest.matchAll(/latest period missing (\w+)/g)].map((m) => FIELD[m[1]] || m[1]);
  if (fields.length) out.push(T("{0} unvollständig: {1} der letzten Periode {2}", name, listing(fields), fields.length > 1 ? T("fehlen") : T("fehlt")));
  if (/FUNDAMENTALS_PUBLICATION_DATE_UNVERIFIED/.test(rest)) out.push(T("Publikationsdatum der Fundamentaldaten konnte nicht verifiziert werden (Filing Date fehlt)"));
  const multiples = [...rest.matchAll(/(?:^|, )(pe_ttm|ps_ttm|pb|ev_revenue|ev_ebitda|p_fcf|fcf_yield_pct|market_cap|currency|fx): /g)].map((m) => MULTIPLE[m[1]]);
  if (multiples.length) out.push(T("{0} unvollständig: {1} nicht berechenbar (Eingaben fehlen)", name, listing(multiples)));
  const rows = [...rest.matchAll(/no (\w+) rows/g)].map((m) => m[1]).filter((t) => t !== "source" && t !== "fundamentals");
  if (rows.length) out.push(T("{0} unvollständig: keine {1}", name, listing(rows.map((t) => SOURCE_ROWS[t] || t))));
  for (const m of rest.matchAll(/completion (\w+)=(\w+) \[([^\]]*)\]/g)) out.push(completionText(m[1], m[2], m[3]));
  if (out.length) return out;
  // Older analyses: the engine named a converted foreign quote a gap; the conversion worked, so no reason is shown (the code stays listed).
  if (rest === "position and market price currencies differ") return [];
  if (/no fundamentals rows/.test(rest)) return [T("Fundamentaldaten fehlen")];
  if (/no source rows/.test(rest)) return [area === "valuation" ? T("Keine Valuation-Datensätze verfügbar") : T("Keine Datensätze für {0} verfügbar", name)];
  if (/no FX rate|FX rate is \d+ days old|invalid or missing currency|EUR-based FX pair/.test(rest)) return [T("Kurs nicht in die Positionswährung umrechenbar (Wechselkurs fehlt, ist veraltet oder Währung unbekannt)")];
  if (/missing|unavailable/i.test(rest)) return [T("{0} fehlen", name)];
  if (/stale/i.test(rest)) return [T("{0} veraltet", name)];
  if (/partial/i.test(rest)) return [T("{0} unvollständig", name)];
  return [`${name}: ${rest || T("eingeschränkt")}`];
}
const technicalCodes = (codes) => (codes.length ? el("details", { class: "more small" }, el("summary", {}, T("Technische Codes")), el("ul", { class: "small muted" }, codes.map((g) => el("li", {}, g)))) : null);

// -- step protocol (updated in place) --------------------------------------------------------------------------------------------------
function stepState(s, c) {
  if (s.error) return "FAILED";
  if (s.finished_at) return "DONE";
  return c.status === "RUNNING" && !c.interrupted ? "RUNNING" : "OPEN";
}
function stepCells(s, state) {
  const status = state === "RUNNING" ? el("span", { class: "badge warn" }, el("span", { class: "pulse" }), s.kind === "llm" ? T("Modell läuft") : T("läuft"))
    : state === "DONE" ? el("span", { class: "badge ok" }, T("fertig")) : state === "FAILED" ? el("span", { class: "badge bad" }, T("Fehler")) : el("span", { class: "badge warn" }, T("nicht beendet"));
  const result = state === "FAILED" ? el("span", { class: "down" }, errorText(s.error))
    : state === "DONE" ? el("details", {}, el("summary", {}, T("anzeigen")), el("pre", { class: "small", style: "white-space:pre-wrap" }, JSON.stringify(s.output, null, 2)))
    : el("span", { class: "muted" }, state === "RUNNING" ? T("noch kein Ergebnis") : T("Analyse läuft nicht mehr"));
  return [el("td", {}, s.node), el("td", {}, KIND_TEXT[s.kind] || s.kind), el("td", {}, clock(s.started_at)), el("td", {}, s.finished_at ? clock(s.finished_at) : DASH),
    el("td", { class: "num" }, state === "RUNNING" ? since(s.started_at) : s.finished_at ? duration(ms(s.finished_at) - ms(s.started_at)) : DASH),
    el("td", {}, status), el("td", { class: "wrap" }, result)];
}
// A row is rebuilt only when its state changes, so an opened result stays open over every poll and new steps are appended below.
function stepsTable() {
  const body = el("tbody");
  const rows = new Map();
  const empty = el("p", { class: "muted" }, T("Noch kein Schritt."));
  const node = el("div", { class: "table-wrap" }, el("table", {},
    el("thead", {}, el("tr", {}, [T("Schritt"), T("Art"), T("Beginn"), T("Ende"), T("Dauer"), T("Status"), T("Ergebnis / Fehler")].map((h, i) => el("th", { class: i === 4 ? "num" : "" }, h)))), body), empty);
  const update = (c) => {
    for (const s of c.steps || []) {
      const state = stepState(s, c);
      let row = rows.get(s.id);
      if (!row) {
        row = { tr: el("tr"), key: null };
        rows.set(s.id, row);
        body.append(row.tr);
      }
      if (row.key === state) continue;
      row.key = state;
      row.tr.className = state === "FAILED" ? "blocker" : state === "RUNNING" ? "running" : "";
      row.tr.replaceChildren(...stepCells(s, state));
    }
    empty.hidden = rows.size > 0;
  };
  return { node, update };
}

// -- detail ----------------------------------------------------------------------------------------------------------------------------
async function detail(target, id) {
  let c = await get(`/api/intelligence/cases/${id}`);
  const title = el("h1"), meta = el("div", { class: "muted small" }), actions = el("div", { class: "right" });
  const notesBox = el("div"), result = el("div"), steps = stepsTable();
  const stepsPanel = panel(T("Schrittprotokoll"), el("p", { class: "muted small" }, T("Technische Auditansicht: jeder Schritt des Workflows mit Art, Beginn, Ende, Dauer und Ergebnis oder Fehler.")), steps.node);
  target.replaceChildren(el("div", { class: "head" }, el("div", {}, title, meta), actions), notesBox, result, stepsPanel);
  let shown = null;

  const refresh = async () => {
    clearTimeout(poll);
    if (location.hash !== `#/analysis/${id}`) return;
    try { c = await get(`/api/intelligence/cases/${id}`); } catch { /* keep the last state; the next poll tries again */ }
    if (!title.isConnected) return;
    apply();
  };
  const resume = async () => { await post(`/api/intelligence/cases/${c.id}/resume`); shown = null; refresh(); };
  const cancel = async (button) => {
    button.disabled = true;
    try { await post(`/api/intelligence/cases/${c.id}/cancel`); } catch (error) { notesBox.append(el("div", { class: "note error" }, error.message)); }
    refresh();
  };

  function apply() {
    const live = c.status === "RUNNING" && !c.interrupted;
    title.textContent = T("Analyse #{0} · {1}{2}", c.id, c.symbol || c.security_id, c.name ? ` · ${c.name}` : "");
    const runtime = live ? [T("läuft seit "), since(c.created_at)] : c.interrupted ? T("unterbrochen")
      : T("{0} nach {1}", cancelled(c) ? T("abgebrochen") : c.status === "FAILED" ? T("fehlgeschlagen") : T("abgeschlossen"), duration(ms(c.finished_at) - ms(c.created_at)));
    meta.replaceChildren(el("span", {}, T("Depot {0} · Modell {1} · gestartet {2} · ", c.portfolio_name || T("Gesamt"), c.model || DASH, hm(c.created_at)), runtime,
      c.supersedes_id ? [T(" · Neubewertung von "), el("a", { href: `#/analysis/${c.supersedes_id}` }, `#${c.supersedes_id}`)] : ""),
      el("div", {}, c.question));
    const signature = `${c.status}|${c.interrupted}|${c.cancel_requested}`;
    if (signature !== shown) {
      shown = signature;
      const cancelButton = live ? el("button", { class: "danger", disabled: c.cancel_requested || null, onclick: (e) => cancel(e.currentTarget) }, c.cancel_requested ? T("Abbruch angefordert …") : T("Analyse abbrechen")) : "";
      actions.replaceChildren(statusBadge(c), cancelButton,
        c.interrupted || c.status === "FAILED" ? el("button", { onclick: resume }, T("Fortsetzen")) : "",
        c.status === "DONE" || c.status === "INSUFFICIENT_DATA" ? el("button", { onclick: async () => { const x = await post("/api/intelligence/analyze", { security_id: c.security_id, question: c.question, supersedes_id: c.id, trigger: "reevaluation" }); location.hash = `#/analysis/${x.case_id}`; } }, T("Neu bewerten")) : "",
        el("a", { href: "#/intelligence" }, T("← Intelligence")));
      const failedStep = (c.steps || []).filter((s) => s.error).pop();
      const blocks = [];
      if (cancelled(c)) blocks.push(el("div", { class: "note warning" }, el("strong", {}, T("Analyse abgebrochen")), failedStep ? T(" im Schritt {0}. ", failedStep.node) : ". ",
        T("„Fortsetzen“ setzt beim letzten abgeschlossenen Schritt fort.")));
      else if (c.status === "FAILED") blocks.push(el("div", { class: "note error" }, el("strong", {}, T("Analyse fehlgeschlagen")), failedStep ? T(" im Schritt {0}", failedStep.node) : "", `: ${errorText(c.error)}. `,
        T("„Fortsetzen“ setzt beim letzten abgeschlossenen Schritt fort.")));
      if (c.interrupted) blocks.push(el("div", { class: "note warning" }, T("Die Analyse wurde unterbrochen (zum Beispiel durch einen Neustart von VIPER). „Fortsetzen“ setzt beim letzten abgeschlossenen Schritt fort.")));
      if (live) blocks.push(el("div", { class: "note small" }, c.cancel_requested ? T("Abbruch angefordert: der laufende Modellaufruf wird beendet, ein deterministischer Schritt läuft noch zu Ende.")
        : T("Modellschritte können einige Minuten dauern (Zeitlimit {0} s je Warten auf das Modell). „Analyse abbrechen“ beendet den laufenden Modellaufruf; danach kann die Analyse fortgesetzt werden.", Math.round(c.llm_timeout_s || 300))));
      if (live && c.live_steps === false) blocks.push(el("div", { class: "note warning" }, T("Der laufende Schritt erscheint erst nach seinem Ende im Protokoll, bis einmalig „viper-ai run Migrate-TradingAnalysisCases.py --write“ ausgeführt wurde.")));
      if ((c.stale || []).length) blocks.push(el("div", { class: "note warning" }, T("Neubewertung empfohlen: {0}", c.stale.join(", "))));
      notesBox.replaceChildren(...blocks);
      if (c.status !== "RUNNING" && c.result) {
        const before = stepsPanel.getBoundingClientRect().top;
        result.replaceChildren(...resultBlocks(c));
        if (window.scrollY > 0) window.scrollBy(0, stepsPanel.getBoundingClientRect().top - before); // the part the reader was looking at stays in place
        transactions(c);
      }
    }
    steps.update(c);
    if (live) poll = setTimeout(refresh, 2000);
  }

  apply();
  startTick();
}

const box = (label, value, sub) => el("div", { class: "kpi" }, el("div", { class: "label" }, label), el("div", { class: "value compact" }, value), sub ? el("div", { class: "sub" }, sub) : null);

function resultBlocks(c) {
  const r = c.result || {};
  const o = r.observation || {};
  const h = r.hypothesis || {}, review = r.review || {}, proposal = r.proposal || {}, q = r.qualitative || {}, dq = r.data_quality || {}, risk = r.risk || {};
  const catalogue = r.evidence || {};
  const blocks = [];
  const engineGaps = dq.gaps || [];
  if (c.status === "DONE") {
    blocks.push(el("div", { class: "kpis" },
      box(T("Vorschlag"), actionText(c.action), T("keine Order")),
      box(T("Engine"), actionText(c.engine_action)),
      box(T("Entscheidungskonfidenz"), CONF_TEXT[c.confidence] || DASH),
      box(T("Datenlage"), DQ_TEXT[dq.status] || dq.status || DASH, T("Datenstand {0}", day(c.data_as_of))),
      box(T("Gültig bis"), day(c.valid_until), T("Neu bewerten bei wesentlichen Kurs-, Nachrichten- oder Fundamentaldatenänderungen"))));
    blocks.push(c.engine_action ? el("div", { class: `agree ${review.agrees_with_engine ? "ok" : "warn"}` }, review.agrees_with_engine ? T("✓ Engine und Analyse stimmen überein") : T("⚠ Analyse weicht von der Engine ab"))
      : el("div", { class: "agree muted" }, T("Keine Engine-Aktion für dieses Wertpapier")));
  }
  if (dq.status && dq.status !== "SUFFICIENT") {
    const reasons = engineGaps.flatMap(gapTexts);
    if (!dq.news) reasons.push(T("Keine Meldungen im Betrachtungszeitraum"));
    if (dq.status === "INSUFFICIENT") reasons.push(T("Ohne Kurs ist keine Bewertung möglich"));
    blocks.push(el("div", { class: "note warning" }, el("strong", {}, dq.status === "INSUFFICIENT" ? T("⚠ Datenlage unzureichend") : T("⚠ Datenlage eingeschränkt")),
      reasons.length ? el("ul", { class: "evidence" }, reasons.map((t) => el("li", {}, `${t}.`))) : null,
      technicalCodes([T("Datenlage {0}", dq.status), ...engineGaps])));
  }
  if (h.thesis || h.counter_thesis) {
    blocks.push(el("div", { class: "grid cols-2" },
      panel(T("These"), prose(h.thesis, catalogue), evidenceToggle(T("Belege dafür"), h.evidence_for, catalogue)),
      panel(T("Gegenthese"), prose(h.counter_thesis, catalogue), evidenceToggle(T("Belege dagegen"), h.evidence_against, catalogue))));
  }
  if (proposal.rationale || o.security) {
    const signals = q.signals || [];
    const items = new Map([...(o.news || []).map((n) => [`news:${n.id}`, n]), ...(o.events || []).map((e) => [`event:${e.id}`, { ...e, title: `${e.type}: ${e.title || ""}` }])]);
    const relevant = signals.length ? signals : (o.news || []).map((n) => ({ evidence: [`news:${n.id}`], note: "" }));
    const count = new Set(relevant.flatMap((s) => s.evidence)).size;
    blocks.push(el("div", { class: "grid cols-2", style: "margin-top:16px" },
      panel(T("Begründung des Vorschlags"), prose(proposal.rationale, catalogue, 3),
        (review.problems || []).map((p) => el("div", { class: "note warning" }, p)),
        (proposal.review_triggers || []).length ? el("details", { class: "more" }, el("summary", {}, T("Neubewertung auslösen bei ({0})", proposal.review_triggers.length)),
          el("ul", { class: "evidence" }, proposal.review_triggers.map((t) => el("li", {}, richText(t, catalogue))))) : null,
        el("p", { class: "muted small" }, review.note || "")),
      panel(T("Meldungslage"), prose(q.summary, catalogue, 4),
        relevant.length ? el("details", { class: "more" }, el("summary", {}, T("Relevante Meldungen ({0}) · anzeigen", count)),
          el("ul", { class: "evidence" }, relevant.map((s) => el("li", {},
            s.evidence.map((eid) => items.get(eid) ? el("div", {}, el("span", { class: "muted" }, `${day(items.get(eid).date)} `), items.get(eid).title) : null),
            s.note ? el("div", { class: "small" }, T("Einordnung: "), richText(s.note, catalogue)) : null,
            refChip(s.evidence, catalogue))))) : null)));
  }
  if (h.thesis) {
    const ec = r.evidence_check;
    // The model often repeats the engine codes ("fundamental: latest period missing ..."): those are shown as text once, under the codes.
    const isCode = (g) => /^(\w+): /.test(g) && AREA[g.split(": ")[0]] !== undefined;
    const modelCodes = (h.data_gaps || []).filter(isCode);
    const gapList = [];
    const seen = new Set();
    const byArea = new Map();
    for (const g of [...engineGaps, ...modelCodes]) {
      const [area, ...rest] = g.split(": ");
      byArea.set(area, new Set([...(byArea.get(area) || []), ...rest.join(": ").split(/, (?=latest period|no \w+ rows|FUNDAMENTALS_)/)]));
    }
    for (const t of [...byArea].flatMap(([area, details]) => gapTexts(`${area}: ${[...details].join(", ")}`))) if (!seen.has(t)) { seen.add(t); gapList.push({ text: t, code: true }); }
    for (const g of h.data_gaps || []) if (!isCode(g)) gapList.push({ text: g, code: false });
    blocks.push(el("div", { class: "grid cols-3", style: "margin-top:16px" },
      panel(T("Annahmen"), (h.assumptions || []).length ? el("ul", { class: "evidence" }, h.assumptions.map((a) => el("li", {}, richText(a, catalogue)))) : el("p", { class: "muted" }, DASH)),
      panel(T("Daten-/Analyseunsicherheit"), el("div", { class: "big-value" }, h.uncertainty || DASH),
        el("p", { class: "small muted" }, T("Entscheidungskonfidenz des Vorschlags {0}, Datenlage {1}.", CONF_TEXT[c.confidence] || DASH, DQ_TEXT[dq.status] || DASH)),
        el("p", { class: "small muted" }, ec ? (ec.ok ? T("Belegprüfung bestanden (Versuch {0}).", ec.attempt) : T("Belegprüfung: {0}", ec.problems.join("; "))) : "")),
      panel(T("Datenlücken"), gapList.length ? el("ul", { class: "evidence" }, gapList.map((g) => el("li", {}, g.code ? g.text : richText(g.text, catalogue))))
        : el("p", { class: "muted" }, T("keine")), technicalCodes([...new Set([...engineGaps, ...modelCodes])]))));
  }
  if (o.security) {
    const pos = risk.position || o.position;
    const quant = r.quantitative || {};
    const fmt = (key, v) => (v === null || v === undefined ? DASH : key === "data_points" ? num(v, 0) : typeof v !== "number" ? String(v) : key.endsWith("_pct") ? pct(v, 2) : num(v, 2));
    const labelled = (map, values) => Object.entries(values || {}).map(([k, v]) => [map[k] || k, fmt(k, v)]);
    const raw = (values) => Object.entries(values || {}).map(([k, v]) => [k, v ?? DASH]);
    const d = c.display || {};
    const support = o.decision_support || quant.decision_support || {};
    if (support.company_quality || support.valuation || support.portfolio_fit) {
      const company = support.company_quality || {}, valuation = support.valuation || {}, fit = support.portfolio_fit || {};
      blocks.push(el("div", { class: "grid cols-3", style: "margin-top:16px" },
        panel(T("Unternehmensqualität"), kv([[T("Datenstatus"), (company.quality || {}).status || DASH], [T("Periode"), company.period_end || DASH], [T("Quelle"), company.source || DASH], [T("Veröffentlichung"), company.publication_date || DASH], ...labelled(FUNDAMENTAL, company.metrics)]),
          (company.trend_findings || []).length ? el("details", { class: "more" }, el("summary", {}, T("Historische Trendbefunde")), el("ul", { class: "evidence" }, company.trend_findings.map((x) => el("li", {}, x)))) : null),
        panel(T("Bewertung"), kv([[T("Datenstatus"), (valuation.quality || {}).status || DASH], [T("Kurs-Stichtag"), valuation.metrics_as_of || DASH], [T("TTM bis"), valuation.ttm_period_end || DASH], ...raw(valuation.metrics)]),
          el("p", { class: "small muted" }, T("{0} historische Multiple-Stichtage verfügbar.", (valuation.historical_multiples || []).length))),
        panel(T("Portfolio-Eignung"), kv([[T("Gehalten"), fit.held ? T("ja") : T("nein")], [T("Strategie"), fit.strategy || DASH], [T("Marktwert"), eur(fit.market_value_eur)], [T("Depotanteil"), pct(fit.weight_pct)], [T("Allokationsstatus"), (fit.allocation_quality || {}).status || DASH], [T("Guardrails"), (fit.allocation_guardrails || []).join(", ") || DASH], [T("Sektor/Korrelation"), (fit.sector_correlation_projection || {}).status || DASH]]),
          el("p", { class: "small muted" }, (fit.sector_correlation_projection || {}).reason || ""))));
    }
    blocks.push(el("div", { class: "grid cols-2", style: "margin-top:16px" },
      panel(T("Risiko und Portfoliokontext"), kv([
        [T("Gehalten"), o.held ? T("ja") : T("nein")], [T("Marktwert"), pos ? eur(pos.market_value_eur) : DASH], [T("Anteil am Depot"), pos ? pct(pos.weight_pct) : DASH],
        [T("Ergebnis"), pos ? pct(pos.unrealized_pct) : DASH], [T("Sektor"), risk.sector && risk.sector.sector ? T("{0} ({1}, Guard {2})", risk.sector.sector, pct(risk.sector.weight_pct), risk.sector.guard_status) : DASH],
        [T("Firmenanteil inkl. ETFs"), risk.construction && risk.construction.company_effective_weight_pct != null ? T("{0} (Grenze {1})", pct(risk.construction.company_effective_weight_pct), pct(risk.construction.single_name_limit_pct)) : DASH],
        [T("Korrelationscluster"), risk.construction && risk.construction.cluster ? T("{0} ({1}, Grenze {2})", risk.construction.cluster.members.join(", "), pct(risk.construction.cluster.weight_pct), pct(risk.construction.cluster_limit_pct)) : T("keiner")],
        [T("Zusammensetzungsbefunde"), risk.construction && (risk.construction.findings || []).length ? risk.construction.findings.map((f) => f.code).join(", ") : T("keine")],
        [T("Volatilität 60 Tage"), pct(risk.volatility_60d_pct)], [T("Drawdown 52 Wochen"), pct(risk.drawdown_52w_pct)],
        [T("Engine-Grund"), d.engine_reasons ? cell(d.engine_reasons) : (risk.engine_reasons || []).join(", ") || DASH],
        [T("Plan-Block"), d.plan_block_reason ? cell(d.plan_block_reason) : risk.plan_block_reason || T("keiner")]])),
      panel(T("Kennzahlen (Engine)"), kv(labelled(METRIC, quant.technical)),
        Object.keys(quant.fundamental || {}).length ? [el("h3", {}, T("Fundamentaldaten")), kv(labelled(FUNDAMENTAL, quant.fundamental))] : null,
        el("details", { class: "more" }, el("summary", {}, T("Technische Felder anzeigen")), kv([...raw(quant.technical), ...raw(quant.fundamental)])))));
    const entries = Object.entries(catalogue);
    blocks.push(el("div", { class: "grid cols-2", style: "margin-top:16px" },
      panel(T("Belegkatalog"), el("details", { class: "more" }, el("summary", {}, T("{0} Belege anzeigen", entries.length)),
        el("div", { class: "table-wrap", style: "max-height:420px;overflow:auto" }, el("table", {},
          el("thead", {}, el("tr", {}, [T("Beleg"), T("Wert"), "ID"].map((x) => el("th", {}, x)))),
          el("tbody", {}, entries.map(([k]) => el("tr", {}, el("td", {}, evidenceLabel(k, catalogue)), el("td", { class: "wrap" }, evidenceValue(k, catalogue)), el("td", { class: "muted small" }, k)))))))),
      panel(T("Tatsächliche Transaktionen"), el("p", { class: "muted small" }, T("Empfehlungen, bestätigte Aktionen und Buchungen sind getrennt: hier stehen nur die gespeicherten Transaktionen seit Beginn der Analyse.")),
        el("div", { id: "tx" }, T("lädt …")))));
  }
  blocks.push(el("div", { style: "height:16px" }));
  return blocks;
}

async function transactions(c) {
  if (!(c.result && c.result.observation && c.result.observation.security)) return;
  const txs = await get(`/api/transactions?security_id=${c.security_id}`).catch(() => null);
  const node = document.getElementById("tx");
  if (!node) return;
  if (!txs) { node.replaceChildren(el("p", { class: "muted" }, T("Transaktionen nicht verfügbar."))); return; }
  const since_ = txs.filter((t) => t.transaction_date.slice(0, 10) >= (c.created_at || "").slice(0, 10));
  node.replaceChildren(since_.length ? el("ul", {}, since_.map((t) => el("li", {}, `${day(t.transaction_date)} ${t.transaction_type} ${t.shares} × ${t.price}`))) : el("p", { class: "muted" }, T("Keine Transaktion seit der Analyse.")));
}
