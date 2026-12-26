// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Checking a receipt as a short list (UX-35). Runs the real scan.js; the boxes of an open line that core.js draws are stand-ins.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { node, load, drawn } = require("./drawn.cjs");
const LINE = (name, more = {}) => ({ raw_name: name.toUpperCase(), name, quantity: 1, unit: null, price_cents: 100, category: "food", in_stock: true, ...more });

function receipt(lines, extra = {}) {
  const sent = [], said = [], log = [], bar = node("div", {}); let changed = false, bodies = 0;
  const ctx = load(["pages/scan.js"], { review: null, setReview: (r) => { ctx.review = r; }, photoUrl: null, home: { main_language: null }, keepPrinted() {}, holdPlace: (row, change) => change(), loadCategories: async () => {}, catName: String, countText: (l) => `${l.quantity} x`, packSize: () => "", dotted: (x) => x.filter(Boolean).join(" · "),
    soldMode: (l) => (l.pack_unit ? "pack" : "piece"), packMissing: (l) => !!l.pack_unit && !(l.pack_amount > 0), plainUnit: (u) => (u === "Stk" ? "" : u || ""), money: (c) => `${c}c`, euros: String, oneLanguage: () => true, isChild: () => false, infoTip: () => null, nextTick: null,
    soldAs: () => node("div", {}), pricePair: () => ({ box: node("div", {}), sync() {} }), categoryPicker: () => { bodies += 1; return node("div", {}); }, markChanged: () => { log.push("changed"); changed = true; }, pageChanged: () => changed, startsHere: () => log.push("start"), sure: async () => true, go() {},
    toast: (x, a) => said.push([x, a]), setPhotoUrl() {}, setSavedCache() {}, $: (id) => (id === "sum" ? bar : id === "view" ? { querySelectorAll: () => [] } : null), post: async (p, b) => { sent.push(b); return {}; }, api: async () => [], ...extra });
  Object.assign(ctx.window, { scrollBy() {}, scrollTo() {} });
  ctx.document.querySelectorAll = () => [];
  vm.runInContext("dateField = (l, i) => el('label', {}, l, el('input', i)); barcodeField = () => el('div', {}); expiryRule = () => {}; storeFields = () => [];", ctx);
  ctx.review = { id: 5, store: "Markt", date: "2026-12-24", total_cents: lines.length * 100, lines };
  ctx.drawReview();
  const rows = () => drawn(ctx).all("receipt-line");
  return { ctx, rows, sent, said, log, bodies: () => bodies, changed: (v) => { changed = v; }, head: (i) => rows()[i].one("receipt-head"), type: (i, v) => { const box = rows()[i].one("receipt-body"), input = box.all("input").find((n) => n.attrs.maxlength === 200 && n.attrs["aria-label"] !== "on_receipt"); input.on.input({ target: Object.assign(input, { value: v }) }); box.on.input(); } };
}

test("sixty lines are sixty rows and not one box; only the open line has boxes", () => {
  const r = receipt(Array.from({ length: 60 }, (_, n) => LINE("Ware " + n)));
  assert.equal(r.rows().length, 60); assert.equal(r.bodies(), 0); assert.equal(r.rows().reduce((n, x) => n + x.all("input").length, 0), 0);
  r.head(7).press(); assert.equal(r.bodies(), 1); assert.ok(r.rows()[7].all("input").length > 0); assert.equal(r.head(7).attrs["aria-expanded"], "true"); assert.equal(r.head(7).all("ico").at(-1).attrs.name, "fold"); assert.equal(r.head(8).all("ico").at(-1).attrs.name, "unfold");
  r.head(9).press(); assert.equal(r.rows()[7].all("input").length, 0, "one line at a time"); assert.ok(r.rows()[9].names.has("open"));
});

test("doubtful lines and lines that miss something stand out; a doubt somebody looked at does not", () => {
  const r = receipt([LINE("Milch"), LINE("Fladen", { doubt: { line: true } }), LINE("Reis", { price_cents: null }), LINE("Saft", { pack_unit: "l" }), LINE("Hustensaft", { category: "medicine" })]);
  assert.deepEqual(r.rows().map((x) => (x.names.has("is-gap") ? "gap" : x.names.has("is-ask") ? "ask" : "")), ["", "ask", "gap", "gap", "gap"]);
  assert.match(r.head(1).words, /line_ask/); assert.match(r.head(2).words, /line_gap.*–/);
  r.head(1).press(); r.head(1).press(); assert.equal(r.rows()[1].names.has("is-ask"), false); r.head(2).press(); r.head(2).press(); assert.ok(r.rows()[2].names.has("is-gap"), "what is missing stays marked");
});

test("what was typed stays when the line closes, and the row says it at once", () => {
  const r = receipt([LINE("Milch"), LINE("Brot")]); r.head(0).press(); r.type(0, "Vollmilch");
  assert.match(r.head(0).words, /Vollmilch/); r.head(0).press(); assert.equal(r.ctx.review.lines[0].name, "Vollmilch"); r.head(0).press();
  assert.ok(r.rows()[0].all("input").some((n) => n.value === "Vollmilch"));
});

test("opening a line is no change, and a change stays one when lines open and close", () => {
  const r = receipt([LINE("Milch"), LINE("Brot")]); r.head(0).press(); assert.deepEqual(r.log, ["start"]);
  r.changed(true); r.head(1).press(); assert.equal(r.log.at(-1), "changed");
});

test("Save opens the first line that misses something, and sends every line, opened or not", async () => {
  const r = receipt([LINE("Milch", { unit: "Stk" }), LINE("Brot", { price_cents: null })]);
  await r.ctx.save(); assert.equal(r.sent.length, 0); assert.ok(r.rows()[1].names.has("open"));
  r.ctx.review.lines[1].price_cents = 90; await r.ctx.save(); assert.equal(r.sent.length, 1);
  assert.deepEqual(Array.from(r.sent[0].lines, (l) => [l.name, l.unit, l.price_cents]), [["Milch", "", 100], ["Brot", null || "", 90]]);
});

test("a name translated while its line was never opened is kept, and a failure shows in the row", async () => {
  let fail = false;
  const r = receipt([LINE("Milch"), LINE("Brot")], { home: { main_language: "de" }, oneLanguage: () => false, otherOf: () => "en", nameSlot: (l) => l, post: async () => { if (fail) throw new Error("ai"); fail = true; return { name: "Milk" }; } });
  r.ctx.fillOtherNames(); await new Promise((ok) => setTimeout(ok, 10));
  assert.equal(r.ctx.review.lines[0].other_name, "Milk"); assert.match(r.head(1).words, /line_no_translation/); assert.doesNotMatch(r.head(0).words, /line_no_translation/);
});

test("a line added by hand is open; a removed one comes back closed with its data", () => {
  const r = receipt([LINE("Milch")]); drawn(r.ctx).all("button").find((b) => b.words === "add_line").press();
  assert.equal(r.rows().length, 2); assert.ok(r.rows()[1].names.has("open"));
  r.rows()[1].all("button").find((b) => b.words === "remove").press(); assert.equal(r.rows().length, 1); r.said.at(-1)[1].run(); assert.equal(r.rows().length, 2); assert.equal(r.rows()[1].names.has("open"), false);
});

test("Save with a number that is none says so and puts the person into that box (review 5)", async () => {
  // the real boxes of core.js, so what is typed goes the way it goes on the page
  const core = fs.readFileSync(path.join(__dirname, "../../household/web/core.js"), "utf8").replace(/^export /gm, ""), cut = (from, to) => core.slice(core.indexOf(from), core.indexOf(to, core.indexOf(from)));
  const boxes = cut("function soldAs(", "\n// A pack needs") + cut("function pricePair(", "\nconst amount =");
  for (const [part, bad] of [["quantity", "0"], ["quantity", "abc"], ["price", "abc"], ["pack", "0"]]) {
    const r = receipt([LINE("Brot"), LINE("Milch", { pack_unit: "l", pack_amount: 1 })], { printedEach: () => null, shownNumber: (n) => (n == null ? "" : String(n)), typedNumber: (v) => (/^[\d.]+$/.test(v) ? Number(v) : null), toCents: (v) => (/^[\d.]+$/.test(v) ? Math.round(v * 100) : null), shortUnit: String, keepPlace: (x, run) => run(), oneSeparator() {} });
    vm.runInContext(boxes, r.ctx); r.ctx.document.querySelectorAll = (sel) => (sel === "#view [data-required]" ? drawn(r.ctx).all((n) => "data-required" in n.attrs) : []);
    r.ctx.document.querySelector = (sel) => { const m = /\[data-part="(\w+)"\]/.exec(sel); return m ? drawn(r.ctx).one((n) => n.attrs["data-part"] === m[1]) || null : null; };
    r.head(1).press(); const box = r.rows()[1].one((n) => n.attrs["data-part"] === part); assert.ok(box, part); let there = 0; box.focus = () => { there += 1; }; box.scrollIntoView = () => {}; box.closest = () => null;
    box.value = bad; box.on.input({ target: box }); r.said.length = 0; await r.ctx.save();
    assert.equal(r.sent.length, 0, part); assert.deepEqual(r.said.map((x) => x[0]), ["fill_required"], `${part} ${bad}: it is said, once`); assert.equal(there, 1, `${part}: into that box`); assert.ok(box.names.has("missing"), "and the box is red");
    box.value = "2"; box.on.input({ target: box }); assert.equal(box.names.has("missing"), false); await r.ctx.save(); assert.equal(r.sent.length, 1, "with a number it is saved");
  }
});
