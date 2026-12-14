// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// V3: a box that opens over the page says what it is. Measured on a demo at 375px on 10 December 2026: 24 of the
// page's 35 boxes had no name at all, so a screen reader announced "dialog" and nothing more - the help box, the
// event box, every question. Twenty of the 24 already began with their own heading, so modal() takes the name from
// that heading when the caller gave none, and a question with no heading is named by its own words, without the
// words of its buttons (a reader says those straight after, as buttons). This runs the real modal() and the real
// el() out of core.js in a small stand-in for a browser.
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const core = plain(fs.readFileSync(path.join(WEB, "core.js"), "utf8"));

/** modal() and el(), cut out of the real core.js. */
function source() {
  const m = core.indexOf("let modalTitles = 0;");
  const mEnd = core.indexOf("\n}", core.indexOf("function modal(", m)) + 2;
  const e = core.indexOf("function el(tag, attrs = {}");
  const eEnd = core.indexOf("\n}", e) + 2;
  assert.ok(m > 0 && e > 0, "modal() or el() moved in core.js");
  return core.slice(e, eEnd) + "\n" + core.slice(m, mEnd);
}

/** A stand-in for a browser: only what modal() and el() touch. */
function browser() {
  const byId = new Map();
  const make = (tag) => {
    const n = {
      tagName: String(tag).toUpperCase(), kids: [], attrs: {}, className: "", parent: null, _text: "",
      _id: "",
      get id() { return n._id; },
      set id(v) { n._id = v; if (v) byId.set(v, n); },
      setAttribute(k, v) { n.attrs[k] = String(v); if (k === "id") n.id = String(v); },
      getAttribute: (k) => (k in n.attrs ? n.attrs[k] : null),
      addEventListener() {},
      append(...kids) { for (const k of kids.flat()) { if (k == null) continue; const node = typeof k === "string" ? text(k) : k; node.parent = n; n.kids.push(node); } },
      remove() { if (n.parent) { n.parent.kids.splice(n.parent.kids.indexOf(n), 1); n.parent = null; } },
      close() { n.closed = true; },
      showModal() { n.shown = true; },
      querySelector: (sel) => n.find(sel)[0] || null,
      querySelectorAll: (sel) => n.find(sel),
      cloneNode() {
        const c = make(n.tagName);
        c.attrs = { ...n.attrs }; c.className = n.className; c._text = n._text;
        for (const k of n.kids) c.append(k.cloneNode(true));
        return c;
      },
      find(sel) {
        const want = sel.split(",").map((s) => s.trim().toUpperCase());
        const hits = [];
        (function walk(x) { for (const k of x.kids) { if (want.includes(k.tagName)) hits.push(k); walk(k); } })(n);
        return hits;
      },
      get textContent() { return n._text + n.kids.map((k) => k.textContent).join(""); },
    };
    return n;
  };
  const text = (s) => { const t = make("#text"); t._text = s; return t; };
  const doc = { createElement: make, getElementById: (id) => byId.get(id) || null, body: make("body") };
  const ctx = vm.createContext({ document: doc, Promise, Object, String, Array, Boolean, console });
  vm.runInContext(source(), ctx);
  return { doc, ctx };
}

/** Open a box; `build` is given the sandbox's own el(), so the box is built the way the page builds it. */
function open(sandbox, build, labelId) {
  sandbox.ctx.__build = (finish) => build(finish, sandbox.ctx.el);
  vm.runInContext(labelId ? `modal(__build, ${JSON.stringify(labelId)})` : "modal(__build)", sandbox.ctx);
  return sandbox.doc.body.kids[sandbox.doc.body.kids.length - 1];
}

/** The name a screen reader would read out for this box. */
function nameOf(sandbox, box) {
  const by = box.getAttribute("aria-labelledby");
  if (by) { const t = sandbox.doc.getElementById(by); return t ? t.textContent : null; }
  return box.getAttribute("aria-label");
}

test("a box with its own heading is named by that heading", () => {
  const s = browser();
  const box = open(s, (finish, el) => [el("h3", {}, "Fußballtraining"), el("button", {}, "Close")]);
  assert.strictEqual(nameOf(s, box), "Fußballtraining");
});

test("a question with no heading is named by the question, not by its buttons", () => {
  const s = browser();
  const box = open(s, (finish, el) => [el("p", {}, "Remove this from the calendar?"), el("button", {}, "Cancel"), el("button", {}, "Yes")]);
  assert.strictEqual(nameOf(s, box), "Remove this from the calendar?");
});

test("naming a question leaves its buttons where they are", () => {
  const s = browser();
  const box = open(s, (finish, el) => [el("p", {}, "Remove this from the calendar?"), el("button", {}, "Cancel"), el("button", {}, "Yes")]);
  assert.deepStrictEqual(box.find("BUTTON").map((b) => b.textContent), ["Cancel", "Yes"]);
});

test("a name the caller gave is left alone", () => {
  const s = browser();
  const box = open(s, (finish, el) => [el("h3", { id: "its-own-title" }, "Its own title")], "its-own-title");
  assert.strictEqual(box.getAttribute("aria-labelledby"), "its-own-title");
});

test("two boxes open at once never share the id their name hangs on", () => {
  const s = browser();
  const first = open(s, (finish, el) => [el("h3", {}, "One")]);
  const second = open(s, (finish, el) => [el("h3", {}, "Two")]);
  const a = first.getAttribute("aria-labelledby"), b = second.getAttribute("aria-labelledby");
  assert.ok(a && b, "both boxes point at a heading");
  assert.notStrictEqual(a, b);
  assert.strictEqual(nameOf(s, first), "One");
  assert.strictEqual(nameOf(s, second), "Two");
});
