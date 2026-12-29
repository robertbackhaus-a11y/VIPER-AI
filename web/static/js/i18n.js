// Copyright (C) 2026 Robert Backhaus
// SPDX-License-Identifier: Apache-2.0
// The language of the user interface (settings: language de | en). German is the source text and the key of the English table
// (viper_ai/shared/en.json, served by /api/i18n); a text without an English entry stays German, so a missing translation is never empty.
// {0}, {1} ... in a text are replaced by the arguments. The table is read once per page load: changing the language reloads the page.

const boot = await fetch("/api/i18n").then((r) => (r.ok ? r.json() : {})).catch(() => ({}));
export const LANG = boot.language === "en" ? "en" : "de";
export const LOCALE = LANG === "en" ? "en-US" : "de-DE"; // numbers: 1,234.56 or 1.234,56
const TEXTS = LANG === "en" && boot.texts ? boot.texts : {};
document.documentElement.lang = LANG;

export function T(text, ...args) {
  const out = Object.hasOwn(TEXTS, text) ? TEXTS[text] : text;
  return args.length ? out.replace(/\{(\d+)\}/g, (m, i) => (i < args.length ? String(args[i]) : m)) : out;
}

/** The static shell of index.html: text nodes and the attributes title, aria-label and placeholder. */
export function translateTree(root) {
  if (LANG === "de") return;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const text = node.nodeValue.trim();
    if (text) node.nodeValue = node.nodeValue.replace(text, T(text));
  }
  for (const node of root.querySelectorAll("[title], [aria-label], [placeholder]")) {
    for (const name of ["title", "aria-label", "placeholder"]) if (node.hasAttribute(name)) node.setAttribute(name, T(node.getAttribute(name)));
  }
}
