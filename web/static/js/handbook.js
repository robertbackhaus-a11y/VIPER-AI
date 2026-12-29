// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// Handbuch (#/handbook[/<chapter>[/<anchor>]]): the user handbook of docs/handbook/<de|en>/*.md, the same Markdown files the repository shows.
// Served locally under /handbook (part of the installation); README.md of a language is the table of contents. A small Markdown renderer for the
// subset the handbook uses (headings, paragraphs, lists, tables, quotes, code, images, links) - no framework, no network.

import { el, LANG, T } from "./core.js";

const LANG_KEY = "viper.handbook.lang";
const TEXT = {
  de: { title: "Handbuch", toc: "Inhalt", home: "Übersicht", missing: "Dieses Kapitel gibt es nicht.", back: "Zur Übersicht", search: "Im Handbuch suchen", hits: "Treffer" },
  en: { title: "User Guide", toc: "Contents", home: "Overview", missing: "This chapter does not exist.", back: "Back to the overview", search: "Search the guide", hits: "results" },
};
const cache = new Map();

function language() {
  try { const chosen = localStorage.getItem(LANG_KEY); return chosen === "en" || chosen === "de" ? chosen : LANG; } catch { return LANG; } // default: the language of the settings
}

async function source(lang, chapter) {
  const key = `${lang}/${chapter}`;
  if (!cache.has(key)) {
    cache.set(key, fetch(`/handbook/${lang}/${chapter}.md`).then((r) => (r.ok ? r.text() : null)));
  }
  return cache.get(key);
}

export const slug = (text) => text.toLowerCase().replace(/<[^>]+>/g, "").replace(/[^\p{L}\p{N}\s-]/gu, "").trim().replace(/\s/g, "-");
const escape = (text) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

/** Target of a link of the Markdown source: another chapter (chapter.md#anchor), an anchor of this chapter, an image or an external page. */
function href(target, lang, chapter) {
  if (/^https?:\/\//.test(target)) return { url: target, external: true };
  const [file, anchor = ""] = target.split("#");
  if (!file) return { url: `#/handbook/${chapter}/${anchor}` };
  const name = file.replace(/^\.\//, "").replace(/\.md$/, "");
  if (name === "README") return { url: `#/handbook${anchor ? `/README/${anchor}` : ""}` };
  if (/^\.\.\/\.\.?\//.test(file) || file.includes("/")) return { url: target, external: true };
  return { url: `#/handbook/${name}${anchor ? `/${anchor}` : ""}` };
}

function inline(text, lang, chapter) {
  const codes = [];
  let out = escape(text).replace(/`([^`]+)`/g, (_, code) => `\u0000${codes.push(code) - 1}\u0000`);
  out = out.replace(/!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;([^&]*)&quot;)?\)/g, (_, alt, src, title) =>
    `<img src="/handbook/${src.replace(/^(\.\.\/)+/, "")}" alt="${alt}" title="${title || alt}" loading="lazy">`);
  out = out.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, target) => {
    const link = href(target.replace(/&amp;/g, "&"), lang, chapter);
    return `<a href="${link.url}"${link.external ? ' target="_blank" rel="noopener"' : ""}>${label}</a>`;
  });
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>").replace(/(^|[^*\w])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
  return out.replace(/\u0000(\d+)\u0000/g, (_, i) => `<code>${escape(codes[Number(i)]).replace(/&amp;(lt|gt|amp|quot);/g, "&$1;")}</code>`);
}

/** Markdown -> HTML for the handbook's subset. */
export function markdown(source, lang, chapter) {
  const lines = source.replace(/\r\n/g, "\n").split("\n");
  const html = [];
  let i = 0;
  const isBlockStart = (line) => /^(#{1,6}\s|```|>|\|)/.test(line) || /^\s*([-*]|\d+\.)\s/.test(line) || /^\s*(-{3,}|\*{3,})\s*$/.test(line);
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    let m;
    if ((m = line.match(/^(#{1,6})\s+(.*)$/))) {
      const level = m[1].length, body = m[2].trim();
      html.push(`<h${level} id="${slug(body)}">${inline(body, lang, chapter)}</h${level}>`);
      i++;
    } else if (line.startsWith("```")) {
      const code = [];
      i++;
      while (i < lines.length && !lines[i].startsWith("```")) code.push(lines[i++]);
      i++;
      html.push(`<pre><code>${escape(code.join("\n"))}</code></pre>`);
    } else if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) {
      html.push("<hr>");
      i++;
    } else if (line.startsWith(">")) {
      const quote = [];
      while (i < lines.length && lines[i].startsWith(">")) quote.push(lines[i++].replace(/^>\s?/, ""));
      const kind = /^\*\*(Achtung|Warnung|Caution|Warning)/i.test(quote[0] || "") ? "warning" : /^\*\*(Tipp|Tip|Beispiel|Example)/i.test(quote[0] || "") ? "ok" : "";
      html.push(`<div class="note ${kind}">${markdown(quote.join("\n"), lang, chapter)}</div>`);
    } else if (line.startsWith("|")) {
      const rows = [];
      while (i < lines.length && lines[i].startsWith("|")) rows.push(lines[i++]);
      const cells = (row) => row.replace(/^\||\|\s*$/g, "").split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));
      const head = cells(rows[0]);
      const align = rows[1] && /^[|\s:-]+$/.test(rows[1]) ? cells(rows[1]).map((c) => (c.endsWith(":") ? (c.startsWith(":") ? "center" : "right") : "")) : [];
      const body = rows.slice(align.length ? 2 : 1);
      const td = (c, k, tag) => `<${tag}${align[k] ? ` style="text-align:${align[k]}"` : ""}>${inline(c, lang, chapter)}</${tag}>`;
      html.push(`<div class="table-wrap"><table><thead><tr>${head.map((c, k) => td(c, k, "th")).join("")}</tr></thead><tbody>${body.map((r) => `<tr>${cells(r).map((c, k) => td(c, k, "td")).join("")}</tr>`).join("")}</tbody></table></div>`);
    } else if (/^\s*([-*]|\d+\.)\s/.test(line)) {
      const items = [];
      while (i < lines.length && (lines[i].trim() === "" ? /^\s+([-*]|\d+\.)\s|^\s{2,}\S/.test(lines[i + 1] || "") : /^\s*([-*]|\d+\.)\s|^\s{2,}\S/.test(lines[i]))) items.push(lines[i++]);
      html.push(list(items, lang, chapter));
    } else {
      const para = [];
      while (i < lines.length && lines[i].trim() && !isBlockStart(lines[i])) para.push(lines[i++].trim());
      if (!para.length) para.push(lines[i++].trim());
      html.push(`<p>${inline(para.join(" "), lang, chapter)}</p>`);
    }
  }
  return html.join("\n");
}

function list(lines, lang, chapter) {
  const ordered = /^\s*\d+\./.test(lines[0]);
  const base = lines[0].match(/^\s*/)[0].length;
  const items = [];
  for (const raw of lines) {
    if (!raw.trim()) continue;
    const indent = raw.match(/^\s*/)[0].length;
    const m = raw.match(/^\s*([-*]|\d+\.)\s+(.*)$/);
    if (m && indent <= base + 1) items.push({ text: m[2], children: [] });
    else if (items.length) items[items.length - 1].children.push(raw.slice(Math.min(indent, base + 2)));
  }
  const tag = ordered ? "ol" : "ul";
  return `<${tag}>${items.map((it) => {
    const nested = it.children.length ? markdown(it.children.join("\n"), lang, chapter) : "";
    return `<li>${inline(it.text, lang, chapter)}${nested}</li>`;
  }).join("")}</${tag}>`;
}

/** The chapters of the table of contents (links of README.md, in order). */
function chapters(readme) {
  const out = [];
  for (const m of readme.matchAll(/^\s*(?:\d+\.|[-*])\s+\[([^\]]+)\]\(([a-z0-9-]+)\.md\)/gim)) if (!out.some((c) => c.slug === m[2])) out.push({ title: m[1], slug: m[2] });
  return out;
}

export async function render(target) {
  return show(target);
}

async function show(target) {
  const [, chapterArg = "", anchor = ""] = location.hash.replace(/^#\/?/, "").split("?")[0].split("/");
  const chapter = decodeURIComponent(chapterArg) || "README";
  const lang = language();
  const t = TEXT[lang];
  const [readme, text] = await Promise.all([source(lang, "README"), chapter === "README" ? null : source(lang, chapter)]);
  if (readme === null) {
    target.replaceChildren(el("div", { class: "note error" }, T("Das Handbuch fehlt in dieser Installation (docs/handbook).")));
    return;
  }
  const list = chapters(readme);
  const body = el("article", { class: "handbook-body prose" });
  body.innerHTML = chapter === "README" ? markdown(readme, lang, chapter) : text === null ? `<div class="note error">${t.missing}</div>` : markdown(text, lang, chapter);
  const switcher = el("div", { class: "seg", role: "group", "aria-label": "Sprache / language" },
    ["de", "en"].map((code) => el("button", { class: code === lang ? "on" : "", onclick: () => { try { localStorage.setItem(LANG_KEY, code); } catch { /* ignore */ } show(target); } }, code.toUpperCase())));
  const query = el("input", { type: "search", placeholder: t.search, style: "width:100%" });
  const hits = el("div", { class: "small" });
  query.addEventListener("input", () => search(query.value, lang, list, hits, t));
  const toc = el("nav", { class: "handbook-toc panel", "aria-label": t.toc },
    el("h2", {}, t.toc), query, hits,
    el("ol", {}, el("li", {}, el("a", { href: "#/handbook", class: chapter === "README" ? "active" : "" }, t.home)),
      list.map((c) => el("li", {}, el("a", { href: `#/handbook/${c.slug}`, class: c.slug === chapter ? "active" : "" }, c.title)))));
  target.replaceChildren(
    el("div", { class: "head" }, el("div", {}, el("h1", {}, t.title), el("div", { class: "muted small" }, "VIPER-AI")), el("div", { class: "right" }, switcher)),
    el("div", { class: "handbook" }, toc, el("div", { class: "panel" }, body)));
  for (const a of body.querySelectorAll('a[href^="#/handbook/"]')) {  // an anchor of the current chapter: scroll instead of reloading
    const [, , , c, id] = a.getAttribute("href").split("/");
    if (c === chapter && id) a.addEventListener("click", (e) => { e.preventDefault(); document.getElementById(id)?.scrollIntoView({ behavior: "smooth" }); history.replaceState(null, "", a.getAttribute("href")); });
  }
  if (anchor) requestAnimationFrame(() => document.getElementById(decodeURIComponent(anchor))?.scrollIntoView());
  else window.scrollTo(0, 0);
}

async function search(text, lang, list, holder, t) {
  const q = text.trim().toLowerCase();
  if (q.length < 3) { holder.replaceChildren(); return; }
  const found = [];
  for (const c of list) {
    const md = (await source(lang, c.slug)) || "";
    let heading = "";
    for (const line of md.split("\n")) {
      const h = line.match(/^#{2,3}\s+(.*)$/);
      if (h) heading = h[1];
      if (line.toLowerCase().includes(q)) { found.push({ c, heading }); break; }
    }
  }
  holder.replaceChildren(el("p", { class: "muted" }, `${found.length} ${t.hits}`),
    el("ul", { class: "evidence" }, found.map(({ c, heading }) => el("li", {}, el("a", { href: `#/handbook/${c.slug}${heading ? `/${slug(heading)}` : ""}` }, c.title, heading ? ` – ${heading}` : "")))));
}
