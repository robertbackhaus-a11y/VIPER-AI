// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Router of the single page: #/<page>[/<argument>] loads js/<module>.js and calls its render(target, argument).

import { disposeCharts, el, failure, get, loading, portfolioId, post, setPortfolioId, T } from "./core.js";
import { translateTree } from "./i18n.js";

const ROUTES = {
  dashboard: "dashboard",
  portfolio: "portfolio",
  position: "portfolio",
  transactions: "portfolio",
  capital: "capital",
  planner: "planner",
  watchlist: "watchlist",
  sectors: "sectors",
  masterdata: "masterdata",
  tasks: "tasks",
  import: "import",
  chat: "chat",
  settings: "settings",
  intelligence: "intelligence",
  analysis: "intelligence",
  "decision-support": "decision_support",
  construction: "construction",
  monitoring: "monitoring",
  review: "review",
  benchmark: "benchmark",
  risk: "risk",
  strategy: "strategy",
  handbook: "handbook",
  jobs: "tasks", // the former page of the integrated scheduler (removed): old links open the tasks
};

// The chapter of the handbook that explains a page (the "?" in the header): route name -> chapter file of docs/handbook/<lang>/.
const HELP = {
  dashboard: "dashboard", portfolio: "portfolio", position: "portfolio", transactions: "transactions", capital: "capital", strategy: "depot-strategy", planner: "planner",
  watchlist: "watchlist", masterdata: "masterdata", sectors: "sectors", intelligence: "intelligence", analysis: "intelligence",
  "decision-support": "decision-support", construction: "construction", monitoring: "monitoring", review: "review", risk: "risk-scenarios", benchmark: "benchmark",
  tasks: "tasks", jobs: "tasks", import: "import", chat: "chat", settings: "settings",
};
const page = document.getElementById("page");
const help = document.getElementById("help");
const nav = document.getElementById("nav");
const gear = document.querySelector(".gear:not(.help)");
const NAV_KEY = "viper.nav.collapsed"; // collapsed navigation: a setting of this browser only (localStorage), nothing on the server
const narrow = window.matchMedia("(max-width: 820px)");
translateTree(document.querySelector(".topbar"));
translateTree(nav);

async function route() {
  const [name = "dashboard", arg = ""] = location.hash.replace(/^#\/?/, "").split("?")[0].split("/");
  const module = ROUTES[name] ? ROUTES[name] : "dashboard";
  const current = { position: "portfolio", analysis: "intelligence", jobs: "tasks" }[name] || name;
  for (const link of nav.querySelectorAll("a")) link.classList.toggle("active", link.dataset.page === current);
  gear.classList.toggle("active", current === "settings");
  help.href = HELP[name] ? `#/handbook/${HELP[name]}` : "#/handbook";
  help.classList.toggle("active", current === "handbook");
  nav.classList.remove("open");
  disposeCharts();
  loading(page);
  try {
    const mod = await import(`./${module}.js`);
    await mod.render(page, decodeURIComponent(arg), name);
    if (["dashboard", "review", "monitoring", "intelligence", "chat"].includes(name)) {
      const slot = el("div");
      page.prepend(slot);
      import("./benchmark.js").then(m => m.context(slot));
    }
  } catch (error) {
    failure(page, error);
  }
}

// Header status: database and the language model (Ollama, Basalt, OpenAI or Anthropic) as compact chips; the detail of a failure is in the tooltip and on the settings page.
// A reachable Ollama without the configured model is a warning (choose the model on the settings page), not an outage.
const chip = (label, ok, tip, level = ok ? "" : "err", text = ok ? "OK" : T("Fehler")) =>
  el("span", { class: `chip ${level}`, title: tip || null }, el("span", { class: `dot ${level}` }), `${label} ${text}`);
const ollamaChip = (o, n = o.label || T("Ollama")) => (o.ok ? chip(n, true, `${o.model} · ${n} ${o.version || ""}`.trim())
  : o.reachable ? chip(n, false, T("{0} {1} läuft, aber das Modell {2} der Einstellungen ist nicht vorhanden – Modell unter Einstellungen wählen", n, o.version || "", o.model), "warn", T("Modell fehlt"))
  : chip(n, false, T("{0} – betrifft nur Chat und Analysen", o.error || T("nicht erreichbar"))));

async function status() {
  const box = document.getElementById("status");
  try {
    const s = await get("/api/status");
    const db = s.database || {}, ollama = s.ollama || {};
    const warn = s.warnings && s.warnings.length ? el("span", { style: "color:#91601c", "data-tip": s.warnings.join("\n\n") }, (s.warnings.length > 1 ? T("⚠ {0} Hinweise", s.warnings.length) : T("⚠ 1 Hinweis"))) : "";
    box.replaceChildren(warn, chip(T("Datenbank"), db.ok, db.ok ? s.db_path : db.message || db.error),
      ollamaChip(ollama),
      el("span", { class: "muted" }, `v${s.version}`));
  } catch (error) {
    box.replaceChildren(el("span", { class: "chip err" }, el("span", { class: "dot err" }), T("Server nicht erreichbar")));
  }
}

// Depot switcher: Gesamt (all active depots) or one active depot; the choice lasts for this browser session and every page reads in it.
async function depots() {
  const box = document.getElementById("depot-box"), select = document.getElementById("depot");
  try {
    const data = await get("/api/portfolios");
    const active = (data.portfolios || []).filter((p) => p.active);
    if (!data.available || !active.length) { box.hidden = true; setPortfolioId(""); return; }
    if (portfolioId() && !active.some((p) => String(p.id) === portfolioId())) setPortfolioId(""); // deleted or deactivated: back to the total
    select.replaceChildren(el("option", { value: "" }, data.total_label || T("Gesamt")), ...active.map((p) => el("option", { value: String(p.id) }, p.name)));
    select.value = portfolioId();
    box.hidden = false;
  } catch (error) {
    box.hidden = true;
  }
}
document.getElementById("depot").addEventListener("change", (event) => { setPortfolioId(event.target.value); route(); });
window.addEventListener("viper:depots", depots); // the depot management of the settings page changed the list

const storedCollapsed = () => { try { return localStorage.getItem(NAV_KEY) === "1"; } catch { return false; } };
document.body.classList.toggle("nav-collapsed", storedCollapsed());
document.getElementById("menu").addEventListener("click", () => {
  if (narrow.matches) { nav.classList.toggle("open"); return; } // small window: the navigation slides over the page as before
  const collapsed = document.body.classList.toggle("nav-collapsed");
  try { localStorage.setItem(NAV_KEY, collapsed ? "1" : "0"); } catch { /* storage blocked: the state lasts until the page is reloaded */ }
});
window.addEventListener("viper:status", status); // the settings page asks for a new check after saving
window.addEventListener("hashchange", route);
// Stop: the same shutdown as viper-ai stop (POST /api/shutdown). Only this web process ends; scheduled tasks and running data jobs are separate processes.
document.getElementById("app-stop").addEventListener("click", async (event) => {
  if (!confirm(T("VIPER-AI beenden? Geplante Aufgaben und laufende Datenjobs der Windows-Aufgabenplanung laufen weiter."))) return;
  const button = event.currentTarget;
  button.disabled = true; button.textContent = T("Stoppt …");
  try { await post("/api/shutdown"); } catch (error) { button.disabled = false; button.textContent = T("Stop"); alert(T("Beenden fehlgeschlagen: {0}", error.message || error)); return; }
  document.body.append(el("div", { class: "app-stopped", role: "status" },
    el("div", {}, el("strong", {}, T("VIPER-AI wurde beendet.")), el("p", {}, T("Dieses Fenster kann geschlossen werden. Neu starten über das Startmenü (VIPER-AI) oder viper-ai start.")))));
});
depots().finally(route);
status();
setInterval(status, 300000);
