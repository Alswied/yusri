// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Purchases and Statistics, as in the iPhone app (package 5: UX-45, 46). These run the real files.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const { node, load, drawn } = require("./drawn.cjs");
const box = () => node("div", {});

test("with 301 purchases the last one can be reached, in both views (UX-45)", async () => {
  const rows = Array.from({ length: 650 }, (_, i) => ({ id: i, receipt_id: i, kind: "receipt", name: `Thing ${i}`, date: "2026-12-01", store: "Markt", category: "food", quantity: 1, price_cents: 100 }));
  for (const view of ["items", "receipts"]) {
    const ctx = load(["pages/purchases.js"], { buys: { search: "", month: "", range: null, store: "", category: "", person: "", source: "", view }, api: async () => rows, catName: String, money: (c) => `${c / 100} €`, filterBar: box, soon: (f) => f, emptyState: box, backTo: null, placeBack: () => null, placeTitle: () => "", placeTabs: () => null, loadFailed(e) { throw e; } });
    await ctx.viewPurchases();
    const page = drawn(ctx), more = page.all("button").find((b) => b.names.has("wide")), count = () => page.all("item").length;
    assert.match(page.all("p")[0].words, new RegExp(`650 ${view === "items" ? "lines" : "receipts"} · 650 €`));
    assert.equal(count(), 300); assert.equal(more.textContent, 'show_more_n{"n":300}');
    more.press(); assert.equal(count(), 600); assert.equal(more.textContent, 'show_more_n{"n":50}');
    more.press(); assert.equal(count(), 650); assert.equal(more.hidden, true);
  }
});

test("own dates update the figures once both are there and in order, with no Apply (UX-46)", () => {
  const stats = { first: "2026-11-01", last: "2026-11-30" };
  // The dates' own rule, cut out of viewStats: what happens on each change.
  const src = require("node:fs").readFileSync(require("node:path").join(__dirname, "../../household/web/pages/stats.js"), "utf8");
  const rule = src.slice(src.indexOf("const dates = { first, last }"), src.indexOf("const bar = el(")); assert.ok(rule.length > 50);
  let drawnTimes = 0; const c = vm.createContext({ el: node, t: (k) => k, stats, viewStats: () => { drawnTimes += 1; } });
  vm.runInContext(`{ const first = stats.first, last = stats.last; ${rule} globalThis.setDate = setDate; globalThis.wrong = wrong; }`, c);
  assert.equal(c.wrong.hidden, true);
  c.setDate("first", "2026-12-24"); assert.equal(drawnTimes, 0, "the start lies after the end: wait for the other date"); assert.equal(c.wrong.hidden, false, "and it says why"); assert.equal(c.wrong.words, "dates_order"); assert.equal(stats.first, "2026-11-01");
  c.setDate("last", "2026-12-25"); assert.equal(drawnTimes, 1); assert.deepEqual([stats.first, stats.last], ["2026-12-24", "2026-12-25"]); assert.equal(c.wrong.hidden, true);
  c.setDate("first", ""); assert.equal(drawnTimes, 1);
  assert.doesNotMatch(src, /stat_apply/);
});
