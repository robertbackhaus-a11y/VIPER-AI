// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Aufgaben: the seven VIPER tasks (/api/views/tasks). The definition is VIPER's (schedule, enabled); the scheduler of the operating system only runs
// what "Deployen" puts there. Per task: edit time/day, enable/disable, delete or restore, "Jetzt ausführen" (after a confirmation, through the scheduler,
// followed until it reports the end), the end of the log; below, the stand of the ETF datasets.

import { el, get, panel, post, T, vmTable } from "./core.js";

let timer = null;
const DAY_TEXT = { daily: T("täglich"), monday: T("Mo"), tuesday: T("Di"), wednesday: T("Mi"), thursday: T("Do"), friday: T("Fr"), saturday: T("Sa"), sunday: T("So") };

export async function render(target) {
  clearTimeout(timer);
  const status = el("div");
  const logBox = el("pre", { class: "small", style: "max-height:420px;overflow:auto;white-space:pre-wrap;background:#eeece7;padding:10px;border-radius:6px;border:1px solid #d5d2cb" }, T("Log: Task wählen"));
  const logTitle = el("h2", {}, T("Log"));
  const tableBox = el("div");
  const etfBox = el("div");
  const summary = el("div", { class: "muted small" });
  const info = el("div");

  const say = (result) => status.replaceChildren(el("div", { class: `note ${result.ok ? "info" : "blocker"}` }, result.message || (result.ok ? T("erledigt") : T("fehlgeschlagen"))));

  const showLog = async (name) => {
    const tail = await get(`/api/tasks/${encodeURIComponent(name)}/log`);
    logTitle.textContent = T("Log: {0}", name);
    logBox.textContent = tail.available ? (tail.truncated ? T("… (gekürzt)\n") : "") + tail.text : tail.note || T("Log nicht verfügbar");
    logBox.scrollTop = logBox.scrollHeight;
  };

  const change = async (path, body, question) => {
    if (question && !confirm(question)) return;
    say(await post(path, body));
    await load();
  };

  const editor = (r, days) => {
    const times = el("input", { value: r.times.join(", "), size: 12, title: T("Uhrzeit(en) HH:MM, mehrere mit Komma") });
    const day = el("select", {}, days.map((d) => el("option", { value: d, selected: d === r.day ? "" : null }, DAY_TEXT[d] || d)));
    return el("span", {}, times, " ", day, " ",
      el("button", { onclick: () => change(`/api/tasks/${encodeURIComponent(r.key)}/edit`, { times: times.value, day: day.value }) }, T("Speichern")));
  };

  const load = async () => {
    const vm = await get("/api/views/tasks");
    if (!document.body.contains(tableBox)) return;  // the page was left
    summary.textContent = T("{0} · Scheduler: {1} · Stand {2}", vm.summary, vm.backend, vm.refreshed);
    info.replaceChildren(...vm.problems.map((p) => el("div", { class: "note warning" }, p)),
      ...(vm.deleted.length ? [el("div", { class: "note info" }, T("Gelöscht: "), ...vm.deleted.map((k) => el("button", { onclick: () => change(`/api/tasks/${encodeURIComponent(k)}/restore`) }, T("{0} wiederherstellen", k))))] : []));
    if (vm.runs.length) status.replaceChildren(...vm.runs.map((r) => el("div", { class: `note ${r.level}` }, r.text)));
    for (const r of vm.runs) if (r.finished) showLog(r.key || r.name);
    tableBox.replaceChildren(el("div", { class: "table-wrap" }, el("table", {},
      el("thead", {}, el("tr", {}, [T("Task"), T("Zeitplan (VIPER)"), T("Aktiv"), T("Status"), T("Datenstand"), T("Letzter Erfolg"), T("Nächster Lauf"), T("Dauer"), T("Aktion"), ""].map((h) => el("th", {}, h)))),
      el("tbody", {}, vm.rows.map((r) => el("tr", { class: r.level },
        el("td", { "data-tip": r.details || null }, r.title || r.name),
        el("td", { "data-tip": r.drift ? T("Im Scheduler abweichend: {0} – „Deployen“ stellt die VIPER-Definition her", r.drift) : null }, editor(r, vm.days), r.drift ? " ⚠" : ""),
        el("td", {}, el("input", { type: "checkbox", checked: r.enabled ? "" : null, onchange: (e) => change(`/api/tasks/${encodeURIComponent(r.key)}/edit`, { enabled: e.target.checked }) })),
        el("td", { class: "wrap", "data-tip": r.last_error || null }, r.status_line || r.status),
        el("td", { style: r.data_level === "warning" ? "color:#91601c" : null, class: r.data_level === "blocker" ? "down" : "" }, r.data_stand),
        el("td", {}, r.last_success), el("td", {}, r.next_run), el("td", {}, r.duration),
        el("td", {}, el("button", { disabled: !r.can_run, "data-tip": r.run_hint || null, onclick: () => run(r) }, T("Jetzt ausführen")), " ",
          el("button", { onclick: () => showLog(r.key) }, T("Log"))),
        el("td", {}, el("button", { onclick: () => change(`/api/tasks/${encodeURIComponent(r.key)}/delete`, {}, T("{0} löschen?\n\nDie VIPER-Definition wird als gelöscht markiert und der Task aus dem Scheduler entfernt. „Wiederherstellen“ holt ihn zurück.", r.title || r.name)) }, T("Löschen")))))))));
    etfBox.replaceChildren(vmTable(vm.etf, { empty: T("Kein ETF-Datenstand") }));
    if (vm.runs.some((r) => !r.finished)) timer = setTimeout(load, vm.poll_s * 1000);
  };

  const run = async (r) => {
    const lines = [T("{0} jetzt starten?", r.title || r.name), "", T("Der Task läuft über den Scheduler wie zur geplanten Zeit (Netzwerk, Schreiben in die Datenbank, gleiches Log).")];
    if (r.run_warning) lines.push("", r.run_warning);
    if (r.dependency_lines && r.dependency_lines.length) lines.push("", ...r.dependency_lines);
    if (!confirm(lines.join("\n"))) return;
    const result = await post(`/api/tasks/${encodeURIComponent(r.key)}/run`);
    status.replaceChildren(el("div", { class: `note ${result.ok ? "info" : "blocker"}` }, result.message + (result.ok ? T(" – warte auf den Scheduler …") : "")));
    if (result.ok) timer = setTimeout(load, 2000);
  };

  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, T("Aufgaben")), summary),
      el("div", { class: "right" },
        el("button", { onclick: () => change("/api/tasks/deploy", {}, T("VIPER-Definitionen in den Scheduler des Betriebssystems übertragen?\n\nFehlende Tasks werden angelegt, abweichende angepasst, gelöschte entfernt.")) }, T("Deployen")), " ",
        el("button", { onclick: load }, T("Neu laden")))),
    info,
    status,
    panel(null, tableBox),
    el("div", { class: "grid cols-2", style: "margin-top:16px" }, panel(T("ETF-Datenstand"), etfBox), panel(null, logTitle, logBox)));
  await load();
}
