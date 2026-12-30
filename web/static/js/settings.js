// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Einstellungen / Diagnose: paths, database and language model status, the tool classification (/api/diagnostics) and the settings the web uses
// (/api/settings; settings.json in the settings folder of the installation).

import { el, get, kv, loading, panel, post, T } from "./core.js";

/** Depotverwaltung: create, rename, (de)activate; delete only a depot without transactions (the server refuses otherwise). */
async function depotPanel() {
  const box = el("div");
  const message = el("div");
  const refresh = async () => {
    const data = await get("/api/portfolios");
    if (!data.available) {
      box.replaceChildren(el("p", { class: "muted small" }, T("Mehrere Depots sind noch nicht eingerichtet. Einmalig ausführen: viper-ai run Migrate-TradingPortfolios.py --write")));
      return;
    }
    const run = async (fn, ok) => {
      try {
        const r = await fn();
        if (r && r.ok === false) throw new Error(r.message || T("abgelehnt"));
        message.replaceChildren(el("div", { class: "note ok" }, ok));
        window.dispatchEvent(new Event("viper:depots"));
        await refresh();
      } catch (error) {
        message.replaceChildren(el("div", { class: "note error" }, error.message));
      }
    };
    const rows = data.portfolios.map((p) => {
      const name = el("input", { value: p.name, style: "width:100%" });
      return el("tr", {},
        el("td", {}, name),
        el("td", { class: "num" }, String(p.transactions)), el("td", { class: "num" }, String(p.positions)),
        el("td", {}, p.active ? T("aktiv") : T("deaktiviert"), p.default ? T(" · Standard") : ""),
        el("td", {},
          el("button", { onclick: () => run(() => post(`/api/portfolios/${p.id}`, { name: name.value }), T("Depot {0} gespeichert.", name.value)) }, T("Umbenennen")), " ",
          el("button", { onclick: () => run(() => post(`/api/portfolios/${p.id}`, { active: !p.active }), T("Depot {0} {1}.", p.name, p.active ? T("deaktiviert") : T("aktiviert"))) },
            p.active ? T("Deaktivieren") : T("Aktivieren")), " ",
          p.default || p.transactions ? "" : el("button", { class: "danger", onclick: () => confirm(T("Depot {0} löschen?", p.name)) && run(() => post(`/api/portfolios/${p.id}/delete`), T("Depot {0} gelöscht.", p.name)) }, T("Löschen"))));
    });
    const newName = el("input", { placeholder: T("Name des neuen Depots") });
    box.replaceChildren(
      el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, el("tr", {}, [T("Name"), T("Transaktionen"), T("Positionen"), T("Status"), ""].map((h) => el("th", {}, h)))),
        el("tbody", {}, rows))),
      el("div", { class: "head", style: "margin-top:10px" }, newName,
        el("button", { class: "primary", onclick: () => run(() => post("/api/portfolios", { name: newName.value }), T("Depot {0} angelegt.", newName.value)) }, T("Depot anlegen"))),
      el("p", { class: "muted small" }, T("Gesamt fasst alle aktiven Depots zusammen. Löschen geht nur ohne Transaktionen; das Standard-Depot bleibt immer erhalten.")));
  };
  await refresh();
  return panel(T("Depots"), box, message);
}

// The language model of chat and analyses: one provider is active.  API keys are kept outside settings.json (see
// viper_ai/shared/services/credentials.py); an environment variable (OPENAI_API_KEY, ANTHROPIC_API_KEY, BASALT_API_KEY) still wins.
const PROVIDERS = [["ollama", T("Ollama (lokal)")], ["basalt", T("Basalt (lokal)")], ["openai", T("OpenAI")], ["anthropic", T("Anthropic")]];
const LANGUAGES = [["de", "Deutsch"], ["en", "English"]];
const FIELDS = [["language", T("Sprache / Language")], ["llm_provider", T("KI-Anbieter")], ["ollama_base_url", T("Ollama-URL")], ["ollama_model", T("Ollama-Modell")],
  ["basalt_base_url", T("Basalt-URL")], ["basalt_model", T("Basalt-Modell")], ["openai_base_url", T("OpenAI-URL")], ["openai_model", T("OpenAI-Modell")],
  ["anthropic_model", T("Anthropic-Modell")], ["trading_db_path", T("Datenbank")],
  ["refresh_interval_s", T("Aktualisierung (Sekunden)")], ["think_enabled", T("Thinking im Chat")]];

/** Provider connection for the provider chosen in the settings form (one selection only): the stored keys (hinterlegen, ändern,
 * entfernen), the provider's model list and an explicit connection test whose message names the step that failed. */
function providerPanel(provider, modelOf) {
  const message = el("div");
  const keys = el("div");
  const models = el("div");
  const fail = (error) => message.replaceChildren(el("div", { class: "note error" }, error.message));
  const loadKeys = async () => {
    const data = await get("/api/providers");
    keys.replaceChildren(...data.keys.map(keyRow));
  };
  const run = async (fn, done) => {
    try {
      await fn();
      message.replaceChildren(el("div", { class: "note ok" }, done));
      await loadKeys();
    } catch (error) {
      fail(error);
    }
  };
  const keyRow = (k) => {
    const input = el("input", { type: "password", placeholder: T("Neuer API-Schlüssel"), style: "width:100%" });
    return el("div", { class: "head", style: "margin:8px 0" },
      el("div", { style: "min-width:130px" }, el("strong", {}, k.provider),
        el("div", { class: "muted small" }, k.configured ? (k.environment ? T("aus der Umgebungsvariable") : T("hinterlegt")) : T("nicht hinterlegt"),
          k.masked ? el("div", { class: "muted small" }, k.masked) : "")),
      el("div", { style: "flex:1" }, input),
      el("button", { onclick: () => run(() => post("/api/providers/key", { provider: k.provider, key: input.value }), T("Schlüssel für {0} gespeichert.", k.provider)) }, T("Hinterlegen")), " ",
      el("button", { class: "danger", onclick: () => run(() => post("/api/providers/key", { provider: k.provider, key: "" }), T("Schlüssel für {0} entfernt.", k.provider)) }, T("Entfernen")));
  };
  /** The model list of ``name``, loaded on its own; resolves to the list (empty when the provider does not answer). */
  const loadModels = async (name) => {
    loading(models, T("Modellliste wird geladen …"));
    try {
      const data = await get(`/api/providers/models?provider=${encodeURIComponent(name)}`);
      if (provider.value !== name) return [];
      models.replaceChildren(
        el("p", { class: "muted small" }, data.reachable ? T("{0} Modelle verfügbar.", data.models.length) : T("Nicht erreichbar: {0}", data.error || T("keine Antwort"))),
        data.models.length ? el("div", { class: "table-wrap", style: "max-height:220px;overflow:auto" }, el("table", {},
          el("tbody", {}, data.models.map((m) => el("tr", {}, el("td", {}, m)))))) : "");
      return data.models;
    } catch (error) {
      models.replaceChildren(el("p", { class: "note error small" }, T("Modellliste nicht abrufbar: {0}", error.message)));
      return [];
    }
  };
  const test = async () => {
    message.replaceChildren(el("div", { class: "muted small" }, T("Verbindung wird getestet …")));
    try {
      const r = await post("/api/providers/test", { provider: provider.value, model: modelOf(provider.value) });
      message.replaceChildren(...r.steps.map((s) => el("div", { class: s.ok ? "note ok" : "note error" }, `${s.step}: ${s.message}`)));
    } catch (error) {
      fail(error);
    }
  };
  loadKeys().catch(fail);
  const node = panel(T("KI-Anbieter"),
    el("p", { class: "muted small" }, T("Gilt für den oben gewählten KI-Anbieter. Ein Schlüssel aus der Umgebungsvariable wird weiterhin bevorzugt verwendet.")),
    el("div", { class: "head" }, el("button", { onclick: test }, T("Verbindung testen"))),
    keys, models, message);
  return { node, loadModels };
}

export async function render(target) {
  const [current, depots] = await Promise.all([get("/api/settings"), depotPanel()]);
  const inputs = {};
  const modelFields = {};
  const message = el("div");
  const formRows = FIELDS.map(([key, label]) => {
    const value = current.settings[key];
    const input = typeof value === "boolean" ? el("input", { type: "checkbox", checked: value })
      : key === "language" ? choice(LANGUAGES, value)
      : key === "llm_provider" ? choice(PROVIDERS, value)
      : el("input", { value: value ?? "", style: "width:100%" });
    inputs[key] = input;
    if (key.endsWith("_model")) modelFields[key] = input;
    return [label, input];
  });
  // the model list belongs to the provider and arrives on its own: the page never waits for an unreachable provider
  const provider = providerPanel(inputs.llm_provider, (name) => inputs[`${name}_model`]?.value || "");
  const offerModels = async () => {
    const name = inputs.llm_provider.value;
    const field = `${name}_model`;
    const list = await provider.loadModels(name);
    if (!list.length || !modelFields[field] || inputs.llm_provider.value !== name) return;
    const fresh = modelSelect(inputs[field].value || current.settings[field], list);
    inputs[field].replaceWith(fresh);
    inputs[field] = fresh;
  };
  inputs.llm_provider.onchange = offerModels;
  const save = async () => {
    const body = {};
    for (const [key] of FIELDS) {
      const i = inputs[key];
      body[key] = i.type === "checkbox" ? i.checked : key === "refresh_interval_s" ? Number(i.value) : i.value;
    }
    try {
      const r = await post("/api/settings", body);
      message.replaceChildren(el("div", { class: "note ok" }, T("Gespeichert in {0}.{1}", current.path, r.restart_needed ? T(" Die neue Datenbank gilt nach einem Neustart von viper-ai-web.") : "")));
      window.dispatchEvent(new Event("viper:status"));
      if (body.language !== current.settings.language) {  // the pages read the language once per load; the handbook follows the new language
        try { localStorage.removeItem("viper.handbook.lang"); } catch { /* storage blocked */ }
        location.reload();
      }
    } catch (error) {
      message.replaceChildren(el("div", { class: "note error" }, T("Nicht gespeichert: {0}", error.message)));
    }
  };
  const diagnosis = el("div");
  const tools = el("div");
  loading(diagnosis);
  loading(tools);
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Einstellungen und Diagnose")))),
    el("div", { class: "grid cols-2" },
      panel(T("Diagnose"), diagnosis),
      panel(T("Einstellungen"), kv(formRows),
        el("div", { class: "head", style: "margin-top:10px" }, el("button", { class: "primary", onclick: save }, T("Speichern"))), message),
      el("div", { class: "span-2" }, provider.node),
      el("div", { class: "span-2" }, depots),
      el("div", { class: "span-2" }, panel(T("Tool-Klassifikation (tool_policy.py)"), tools))));
  offerModels();
  // the diagnosis asks the provider too (with a short timeout): it fills its panels when it arrives
  get("/api/diagnostics").then((diag) => {
    diagnosis.replaceChildren(...diag.warnings.map((w) => el("div", { class: "note warning" }, w)), kv(diag.rows));
    tools.replaceChildren(el("div", { class: "table-wrap" }, el("table", {},
      el("thead", {}, el("tr", {}, [T("Tool"), T("Klasse"), T("Web")].map((h) => el("th", {}, h)))),
      el("tbody", {}, diag.tools.map(([name, cls, allowed]) => el("tr", {}, el("td", {}, name), el("td", {}, cls), el("td", { class: allowed === "erlaubt" ? "up" : "down" }, T(allowed))))))));
  }).catch((error) => diagnosis.replaceChildren(el("div", { class: "note error" }, error.message)));
}

function choice(options, value) {
  const select = el("select", { style: "width:100%" }, options.map(([v, label]) => el("option", { value: v }, label)));
  select.value = value;
  return select;
}

/** Every model the active provider offers; a configured model Ollama does not have stays selectable, marked as not installed. */
function modelSelect(value, models) {
  const names = [...models].sort((a, b) => a.localeCompare(b));
  const missing = value && !names.includes(value) && !names.includes(`${value}:latest`);
  const select = el("select", { style: "width:100%" },
    missing ? el("option", { value }, T("{0} (nicht installiert)", value)) : null,
    names.map((m) => el("option", { value: m }, m)));
  select.value = missing ? value : names.includes(value) ? value : `${value}:latest`;
  return select;
}
