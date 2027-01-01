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

// ---- a discount written by hand (Hadi, 26 Dec 2026: the scan does not find his). Nothing about it is automatic.
const typed = (win, name, value) => { const box = win.all("input").find((n) => n.attrs.name === name); box.value = value; box.on.input({ target: box }); };
const chip = (win, words) => win.all("button").find((b) => b.words.replace("% ", "").trim().startsWith(words));
function withDiscount(lines, extra = {}) {
  const wins = [], r = receipt(lines, { toCents: (s) => { const n = parseFloat(String(s).replace(",", ".")); return Number.isFinite(n) ? Math.round(n * 100) : null; }, oneSeparator() {}, counted: (k, n) => `${k} ${n}`, home: { main_language: null, symbol: "€" }, leftToRight: (x) => x,
    modal: (build) => new Promise((done) => { const win = node("dialog", {}); win.append(...build((v) => { win.closed = true; done(v); }).flat().filter(Boolean)); wins.push(win); }), ...extra });
  const open = async () => { chip(drawn(r.ctx), "disc_title").press(); await new Promise((ok) => setTimeout(ok, 0)); return wins.at(-1); };
  const send = async (win) => { win.one("form").on.submit({ preventDefault() {} }); await new Promise((ok) => setTimeout(ok, 0)); };
  const prices = () => Array.from(r.ctx.review.lines, (l) => [l.price_cents, l.discount_cents || 0, l.price_terms || "normal"]);
  return { ...r, wins, open, send, prices };
}
test("shares add up to the cent, never below nothing and never above a price", () => {
  const { ctx } = withDiscount([LINE("Milch")]); const share = (prices, cents) => Array.from(ctx.shareOut(prices, cents));
  assert.deepEqual(share([400, 600], 100), [40, 60]); assert.deepEqual(share([333, 333, 333], 100).reduce((a, b) => a + b), 100); assert.deepEqual(share([100, 250], 350), [100, 250]); assert.deepEqual(share([1, 1, 1, 1], 2).reduce((a, b) => a + b), 2);
  for (let i = 0; i < 400; i += 1) { const p = Array.from({ length: 1 + i % 9 }, (_, n) => 1 + (i * 37 + n * 101) % 900), all = p.reduce((a, b) => a + b), cents = (i * 53) % (all + 1), s = share(p, cents);
    assert.equal(s.reduce((a, b) => a + b), cents); s.forEach((x, n) => assert.ok(x >= 0 && x <= p[n], `${p} ${cents}`)); }
});
test("an amount on chosen items: a new price each, one row that says so, and what is saved", async () => {
  const r = withDiscount([LINE("Milch", { price_cents: 258 }), LINE("Shampoo", { price_cents: 400 }), LINE("Kaffee", { price_cents: 600 }), LINE("Pfand", { price_cents: 25, category: "deposit" }), LINE("Leergut", { price_cents: -50, category: "deposit" })]); r.ctx.review.total_cents = 1133;
  const win = await r.open(); assert.equal(win.all("input").find((n) => n.attrs.name === "much").value, "", "the box starts empty"); assert.doesNotMatch(win.words, /Pfand|Leergut/, "deposit and money back are never discounted");
  chip(win, "disc_some").press(); typed(win, "much", "1,00"); const tick = (i) => { const b = win.all("input").filter((n) => n.attrs.type === "checkbox")[i]; b.checked = true; b.on.change({ target: b }); }; tick(1); tick(2);
  assert.match(win.words, /400c360c/); assert.match(win.words, /600c540c/); assert.match(win.words, /disc_adds/); assert.equal(r.prices()[1][0], 400, "nothing changes before Add");
  await r.send(win); assert.deepEqual(r.prices(), [[258, 0, "normal"], [360, 40, "discount"], [540, 60, "discount"], [25, 0, "normal"], [-50, 0, "normal"]]);
  const row = drawn(r.ctx).one("discount-row"); assert.match(row.words, /disc_row 2/); assert.match(row.words, /−100c/); assert.match(r.head(1).words, /disc_was/); assert.doesNotMatch(r.head(0).words, /disc_was/);
  await r.ctx.save(); assert.deepEqual(Array.from(r.sent[0].lines, (l) => [l.price_cents, l.discount_cents, l.price_terms]).slice(1, 3), [[360, 40, "discount"], [540, 60, "discount"]]);
});
test("per cent on everything; 100 per cent; too much and nonsense are refused with words", async () => {
  const r = withDiscount([LINE("A", { price_cents: 333 }), LINE("B", { price_cents: 333 }), LINE("C", { price_cents: 334 })]); let win = await r.open();
  chip(win, "disc_percent").press(); typed(win, "much", "10"); await r.send(win); assert.equal(r.prices().reduce((a, [p]) => a + p, 0), 900); assert.equal(r.prices().reduce((a, [, d]) => a + d, 0), 100);
  drawn(r.ctx).one("discount-row").press(); await 0; win = r.wins.at(-1); assert.equal(win.all("input").find((n) => n.attrs.name === "much").value, "10", "as it was written");
  typed(win, "much", "100"); await r.send(win); assert.deepEqual(r.prices().map(([p]) => p), [0, 0, 0]);
  drawn(r.ctx).one("discount-row").press(); await 0; win = r.wins.at(-1); for (const bad of ["101", "0", "", "abc", "-5"]) { typed(win, "much", bad); await r.send(win); assert.equal(win.closed, undefined, bad); }
  chip(win, "disc_amount").press(); typed(win, "much", "10,01"); await r.send(win); assert.equal(win.closed, undefined); assert.match(win.words, /disc_too_much/);
  win.all("button").find((b) => b.words === "remove").press(); await new Promise((ok) => setTimeout(ok, 0)); assert.deepEqual(r.prices(), [[333, 0, "normal"], [333, 0, "normal"], [334, 0, "normal"]]); assert.equal(drawn(r.ctx).one("discount-row"), undefined);
});
test("an item nothing came off is not part of the discount, and Remove leaves nothing behind", async () => {
  const r = withDiscount([LINE("Tüte", { price_cents: 1 }), LINE("Käse", { price_cents: 999 }), LINE("Brot", { price_cents: 500 })]); let win = await r.open();
  typed(win, "much", "0,03"); await r.send(win); assert.deepEqual(r.prices(), [[1, 0, "normal"], [997, 2, "discount"], [499, 1, "discount"]]);
  assert.match(drawn(r.ctx).one("discount-row").words, /disc_row 2/);
  await r.ctx.save(); const sent = r.sent[0].lines; assert.deepEqual(Array.from(sent, (l) => l.price_terms), ["normal", "discount", "discount"]);
  const saved = withDiscount(Array.from(sent, (l) => LINE(l.name, { price_cents: l.price_cents, discount_cents: l.discount_cents || 0, price_terms: l.price_terms })));
  drawn(saved.ctx).one("discount-row").press(); await 0; win = saved.wins.at(-1); win.all("button").find((b) => b.words === "remove").press(); await new Promise((ok) => setTimeout(ok, 0));
  assert.deepEqual(saved.prices(), [[1, 0, "normal"], [999, 0, "normal"], [500, 0, "normal"]]);
});
test("a saved receipt shows its discount again and it can be changed; a coupon stays a coupon", async () => {
  const r = withDiscount([LINE("Shampoo", { price_cents: 360, discount_cents: 40, price_terms: "discount" }), LINE("Tee", { price_cents: 90, discount_cents: 10, price_terms: "coupon" }), LINE("Kaffee", { price_cents: 540, discount_cents: 60, price_terms: "discount" }), LINE("Reis", { price_terms: "discount" })]);
  const rows = drawn(r.ctx).all("discount-row"); assert.equal(rows.length, 1); assert.match(rows[0].words, /disc_row 2/); assert.match(rows[0].words, /−100c/);
  rows[0].press(); await 0; const win = r.wins.at(-1); typed(win, "much", "2"); await r.send(win); assert.deepEqual(r.prices(), [[320, 80, "discount"], [90, 10, "coupon"], [480, 120, "discount"], [100, 0, "discount"]]);
});
test("an item with a coupon keeps it and gets no second discount, and the window says so; taking a discount off gives back exactly what it took (review, finding 2)", async () => {
  const r = withDiscount([LINE("Shampoo", { price_cents: 450, discount_cents: 50, price_terms: "coupon" }), LINE("Kaffee", { price_cents: 600 })]); let win = await r.open();
  assert.doesNotMatch(win.words, /Shampoo/); assert.match(win.words, /disc_coupon/); typed(win, "much", "1"); await r.send(win); assert.deepEqual(r.prices(), [[450, 50, "coupon"], [500, 100, "discount"]]);
  const saved = withDiscount(r.ctx.review.lines.map((l) => LINE(l.name, { price_cents: l.price_cents, discount_cents: l.discount_cents || 0, price_terms: l.price_terms })));  // saved, and opened again to correct it
  drawn(saved.ctx).one("discount-row").press(); await 0; win = saved.wins.at(-1); win.all("button").find((b) => b.words === "remove").press(); await new Promise((ok) => setTimeout(ok, 0));
  assert.deepEqual(saved.prices(), [[450, 50, "coupon"], [600, 0, "normal"]]);
  assert.doesNotMatch((await withDiscount([LINE("A")]).open()).words, /disc_coupon/, "said only where there is one");
});
test("nothing about a discount is automatic: no guess, no filled box, no loud button, and a typed minus price stays what it is", async () => {
  const r = withDiscount([LINE("A", { price_cents: 500 }), LINE("Rabatt", { price_cents: -100 })]); r.ctx.review.total_cents = 300; r.ctx.drawReview();
  const button = chip(drawn(r.ctx), "disc_title"); assert.ok(button.names.has("secondary") && !button.names.has("primary")); assert.doesNotMatch(drawn(r.ctx).words, /disc_(?!title)/); assert.deepEqual(r.prices().map(([p]) => p), [500, -100]);
  const win = await r.open(); assert.equal(win.all("input").find((n) => n.attrs.name === "much").value, ""); assert.doesNotMatch(win.words, /disc_adds/);
});
