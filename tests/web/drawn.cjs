// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Runs a real page file in a plain context with a stand-in for the browser, so a test can look at what is drawn and press
// it. `load(files, extra)` gives the context; `drawn(ctx)` everything the last show() or modal() drew.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { plain } = require("./sources.cjs");
const WEB = path.join(__dirname, "../../household/web");

class Node {
  constructor(tag, attrs, kids) {
    this.tag = tag; this.attrs = {}; this.kids = []; this.on = {}; this.hidden = false; this.disabled = false; this.checked = false; this.value = ""; this.isConnected = true; this.textContent = "";
    this.style = { setProperty() {}, removeProperty() {} }; this.dataset = {}; this.parentNode = null;
    const names = this.names = new Set();
    this.classList = { add: (...c) => c.forEach((x) => names.add(x)), remove: (...c) => c.forEach((x) => names.delete(x)), contains: (c) => names.has(c),
      toggle: (c, want = !names.has(c)) => { if (want) names.add(c); else names.delete(c); return want; } };
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k.startsWith("on")) this.on[k.slice(2)] = v;
      else if (k === "class") String(v || "").split(/\s+/).filter(Boolean).forEach((c) => names.add(c));
      else if (["hidden", "disabled", "checked", "value"].includes(k)) this[k] = v ?? "";
      else if (v !== false && v != null) this.attrs[k] = v;
    }
    this.append(...kids.flat().filter((x) => x != null && x !== false));  // as el() in core.js: one level of lists, and nothing deeper
  }
  // As a browser does it: a list, null or false that gets here is written on the page as a word ("[object HTMLSpanElement]", "null").
  append(...kids) { for (const kid of kids) { if (kid == null || typeof kid === "object" && !(kid instanceof Node)) throw new Error(`a browser would write "${kid === null || kid === undefined ? kid : "[object ...]"}" on the page`); this.kids.push(kid instanceof Node ? kid : String(kid)); if (kid instanceof Node) kid.parentNode = this; } }
  prepend(...kids) { for (const kid of kids) { this.kids.unshift(kid); kid.parentNode = this; } }
  replaceChildren(...kids) { this.kids = []; this.append(...kids); }
  get className() { return [...this.names].join(" "); } set className(v) { this.names.clear(); String(v).split(/\s+/).filter(Boolean).forEach((c) => this.names.add(c)); }
  get children() { return this.kids.filter((x) => x instanceof Node); }
  get firstChild() { return this.kids[0]; }
  contains(n) { return n === this || this.children.some((k) => k.contains(n)); }
  matches(sel) { return sel.split(",").some((x) => x.trim() === this.tag); }
  replaceWith(n) { const kids = this.parentNode.kids; kids[kids.indexOf(this)] = n; n.parentNode = this.parentNode; this.isConnected = false; }
  remove() { if (this.parentNode) this.parentNode.kids = this.parentNode.kids.filter((x) => x !== this); }
  setAttribute(k, v) { this.attrs[k] = v; } removeAttribute(k) { delete this.attrs[k]; } hasAttribute(k) { return k in this.attrs; }
  toggleAttribute(k, on) { if (on) this.attrs[k] = ""; else delete this.attrs[k]; }
  dispatchEvent(e) { this.on[e.type]?.({ target: this, ...e }); return true; }
  addEventListener(kind, run) { const first = this.on[kind]; this.on[kind] = first ? (...a) => { first(...a); return run(...a); } : run; } removeEventListener() {} focus() {} showModal() { this.open = true; } close() { this.open = false; }
  getBoundingClientRect() { return { top: 0, bottom: 0, left: 0, right: 0, width: 0, height: 0 }; }
  get words() { return this.kids.map((k) => (k instanceof Node ? k.words : String(k))).join(""); }
  all(want) { const fits = typeof want === "function" ? want : (n) => n.names.has(want) || n.tag === want; return [...(fits(this) ? [this] : []), ...this.children.flatMap((k) => k.all(want))]; }
  one(want) { return this.all(want)[0]; }
  querySelector(sel) { return this.children.flatMap((k) => k.all((n) => n.tag === sel || (sel[0] === "." && n.names.has(sel.slice(1))) || (sel.startsWith("[data-name=") && String(n.attrs["data-name"]) === sel.slice(12, -2))))[0] || null; }
  querySelectorAll(sel) { return sel === "input" ? this.all("input") : []; }
  press(event = {}) { return this.on.click({ currentTarget: this, target: this, stopPropagation() {}, preventDefault() {}, ...event }); }
}
const node = (tag, attrs, ...kids) => new Node(tag, attrs, kids);

function load(files, extra = {}) {
  const shown = [];
  const ctx = vm.createContext({
    Event: class { constructor(type) { this.type = type; } },
    el: node, t: (key, v) => (v ? `${key}${JSON.stringify(v)}` : key), icon: (name) => node("svg", { class: "ico", name }), lang: "en", console, setTimeout, clearTimeout, Intl, URLSearchParams,
    shown: (name) => name, counted: (word, n) => `${n} ${word}`, localeTag: () => "en-GB", niceDate: (d) => d, amount: (n) => String(n), person: { id: 1, name: "Lena" },
    childMay: () => true, isChild: () => false, isAdmin: () => true, pageAllowed: () => true, problem: (e) => { throw e; }, toast() {}, page() {}, lives() {}, rememberSpot() {},
    matchMedia: () => ({ matches: false, addEventListener() {} }), document: { activeElement: null, querySelector: () => null, querySelectorAll: () => [], addEventListener() {} },
    window: { scrollY: 0, addEventListener() {} }, navSeq: 1, home: {}, tab: "calendar", store: { kept: {}, get(k) { return this.kept[k] ?? null; }, set(k, v) { this.kept[k] = v; } },
    titleRow: (tag, title, ...after) => node("div", { class: "title-row" }, node(tag, {}, title), ...after),
    field: (label, { required, first, ...attrs }, onvalue) => node("label", { class: "field-box" }, node("span", {}, label), node("input", { ...attrs, name: label, oninput: (e) => onvalue(e.target.value) })),
    // A row's words and its ⋯ as core.js draws them; `menu` on the ⋯ is what it holds.
    rowOpen: (cls, open, ...words) => node(open ? "button" : "div", { class: `row-open ${cls}`, ...(open && { onclick: open }) }, ...words),
    rowMenu: (name, items) => { const list = items.filter(Boolean); if (!list.length) return null; const n = node("button", { class: "mini row-menu", "aria-label": name }); n.menu = list; return n; },
    plusMenu: (name, items) => { const list = items.filter(Boolean); if (!list.length) return false; const n = node("button", { class: "primary add-btn", "aria-label": name }); n.menu = list; return n; },
    orderMoves: (at, count, move) => [at > 0 && ["top", "order_top", () => move(0)], at > 0 && ["up", "order_up", () => move(at - 1)], at < count - 1 && ["down", "order_down", () => move(at + 1)], at < count - 1 && ["bottom", "order_bottom", () => move(count - 1)]],
    dragHandle: (label, dropped) => { const n = node("span", { class: "drag-handle" }); n.dropped = dropped; return n; },
    show: (...n) => { shown.push(node("main", {}, ...n)); },
    modal: (build) => new Promise((done) => { const box = node("dialog", {}); box.append(...build((v) => done(v)).filter(Boolean)); shown.push(box); }),
    ...extra,
  });
  for (const file of files) vm.runInContext(plain(fs.readFileSync(path.join(WEB, file), "utf8")), ctx);
  return ctx.__shown = shown, ctx;
}
const drawn = (ctx) => ctx.__shown.at(-1);
const type = (box, label, value) => { const n = box.one((x) => x.tag === "input" && x.attrs.name === label); n.value = value; n.on.input({ target: n }); return n; };
module.exports = { WEB, node, load, drawn, type };
