// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Every kind of answer of Ask Yusri is drawn as words. "[object HTMLParagraphElement]" stood there instead, the emergency advice included.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { WEB, node } = require("./drawn.cjs");
const { plain } = require("./sources.cjs");

const home = plain(fs.readFileSync(path.join(WEB, "pages/home.js"), "utf8")), cut = (a, b) => home.slice(home.indexOf(a), home.indexOf(b, home.indexOf(a)));
function drawn(r) {
  const box = node("div", {});
  const ctx = vm.createContext({ el: node, t: (k) => k, icon: () => node("i", {}), checkRow: () => null, field: (label, attrs) => node("label", {}, label, node("input", attrs)), person: { id: 4 }, personSelectOne: () => node("select", {}),
    productField: (label) => node("label", {}, label), categoryPicker: () => node("div", {}) });
  vm.runInContext(cut("function drawAnswer(", "async function askOnce(").split("\n// ")[0] + ";Object.assign(globalThis, { drawAnswer });", ctx);
  ctx.drawAnswer(box, { rows: [], proposals: [], ...r });
  return box;
}
const paragraphs = (box) => { const out = []; const walk = (n) => { for (const k of n.kids || []) { if (k.tag === "p") out.push(k.words); else walk(k); } }; walk(box); return out; };

test("one paragraph, two paragraphs, and none", () => {
  assert.deepEqual(paragraphs(drawn({ text: "This may be an emergency." })), ["This may be an emergency."]);
  assert.deepEqual(paragraphs(drawn({ text: "LINE\n\nThe AI's own words." })), ["LINE", "The AI's own words."]);
  for (const text of [null, undefined, ""]) assert.deepEqual(paragraphs(drawn({ text, rows: [{ text: "Milk", sub: "2" }] })), []);
});

test("rows, sources, a form, a follow-up and several parts", () => {
  const rows = drawn({ text: "In stock:", rows: [{ text: "Milk", sub: "2" }, { text: "Rice" }] }); assert.match(rows.words, /In stock:.*Milk.*2.*Rice/s);
  const guide = drawn({ text: "Short.", sources: ["guide"], rows: [{ text: "Guide" }, { text: "Long." }] }); assert.match(guide.words, /Short\..*Guide.*Long\./s);
  const form = drawn({ text: "LINE\n\nCheck this:", follows: "Before", proposals: [{ title: "Add", data: { name: "Milk" }, fields: ["name", "quantity"], action: "add_stock" }] });
  assert.match(form.words, /LINE.*Check this:.*Add/s);
  const parts = drawn({ text: "Two things", parts: [{ text: "First", rows: [], proposals: [] }, { text: "LINE\n\nSecond", rows: [], proposals: [] }] });
  assert.deepEqual(paragraphs(parts), ["Two things", "First", "LINE", "Second"]);
});
