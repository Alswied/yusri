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

// Older purchases than the newest 2,000 (Hadi's list ended there without a word).
async function many({ buys = {}, fail = false } = {}) {
  const line = (i, date) => ({ id: i, receipt_id: Math.floor(i / 2), kind: "receipt", name: i === 2050 ? "Old lamp" : `Thing ${i}`, date, store: "Markt", category: "food", quantity: 1, price_cents: 100 });
  const newest = Array.from({ length: 2000 }, (_, i) => line(i + 1, i < 1500 ? "2026-12-01" : "2025-06-01")), older = Array.from({ length: 101 }, (_, i) => line(i + 2001, "2024-03-01"));  // the receipt 1000 lies on both sides
  const asked = [], state = { search: "", month: "", range: null, store: "", category: "", person: "", source: "", view: "items", ...buys }; let bar = null, broken = fail;
  const ctx = load(["pages/purchases.js"], { buys: state, api: async (p) => { asked.push(p); if (p.endsWith("totals")) return { lines: 2101, cents: 210100, receipts: 1051, receipt_cents: 210100, months: ["2026-12", "2025-06", "2024-03"], stores: ["Alter Markt", "Markt"], categories: ["food"], people: [] };
      if (p.includes("offset")) { if (broken) { broken = false; throw new Error("network"); } return older; } return newest.slice(); },
    catName: String, money: (c) => `${c / 100} €`, filterBar: (o) => { bar = o; return node("div", {}); }, soon: (f) => f, emptyState: box, backTo: null, placeBack: () => null, placeTitle: () => "", placeTabs: () => null, loadFailed(e) { throw e; } });
  ctx.window.scrollTo = () => {};
  await ctx.viewPurchases(); const settle = () => new Promise((r) => setTimeout(r, 5));
  return { asked, state, page: () => drawn(ctx), bar: () => bar, settle, head: () => drawn(ctx).all("p")[0].words, count: () => drawn(ctx).all("item").length, more: () => drawn(ctx).all("button").find((b) => b.names.has("wide") && !b.hidden),
    search: async (q) => { const input = bar.search; input.value = q; input.on.input({ target: input }); await settle(); } };
}
test("over 2,000 purchases: the first page asks for no more than before, and the total still counts them all", async () => {
  const p = await many(); assert.deepEqual(p.asked, ["/api/purchases", "/api/purchases/totals"]); assert.doesNotMatch(p.head(), /2000 lines · /, "never a part as if it were all"); await p.settle();
  assert.match(p.head(), /2101 lines · 2101 €/); assert.equal(p.count(), 300);
  assert.deepEqual(Array.from(p.bar().groups.find((g) => g.key === "month").options, (o) => o[0]), ["", "2026-12", "2025-06", "2024-03"], "every month can be chosen"); assert.equal(p.bar().groups.find((g) => g.key === "store").options.length, 3);
  for (let i = 0; i < 6; i += 1) p.more().press(); assert.equal(p.count(), 2000); assert.equal(p.asked.length, 2); assert.equal(p.more().textContent, 'show_more_n{"n":101}');
  p.more().press(); assert.match(p.page().words, /buy_older_loading/, "it says that it is looking"); await p.settle(); assert.doesNotMatch(p.page().words, /buy_older_loading/); assert.equal(p.asked[2], "/api/purchases?offset=2000"); assert.equal(p.count(), 2101); assert.equal(p.more(), undefined); assert.match(p.head(), /2101 lines · 2101 €/);
});
test("a search or an older period looks through all of them; a period the page already has asks for nothing", async () => {
  let p = await many(); await p.settle(); await p.search("old lamp"); assert.equal(p.asked.length, 3); assert.match(p.head(), /1 lines · 1 €/); assert.equal(p.count(), 1); await p.search("thing 9"); assert.equal(p.asked.length, 3, "fetched once");
  p = await many({ buys: { month: "2024-03" } }); await p.settle(); assert.equal(p.state.month, "2024-03", "a month only the older ones have stays chosen"); assert.match(p.head(), /101 lines · 101 €/);
  p = await many({ buys: { month: "2026-12" } }); await p.settle(); assert.equal(p.asked.some((x) => x.includes("offset")), false); assert.match(p.head(), /1500 lines · 1500 €/);
  p = await many({ buys: { range: { from: "2025-05-01", to: "2025-06-30" } } }); await p.settle(); assert.match(p.head(), /500 lines · 500 €/, "reaches past the oldest line it has: looked up");
});
test("per receipt, the one that is cut in two at the 2,000th line is never shown with half its sum", async () => {
  const p = await many({ buys: { view: "receipts" } }); await p.settle(); assert.match(p.head(), /1051 receipts · 2101 €/);
  while (p.more()) { p.more().press(); await p.settle(); const cut = p.page().all("item").filter((x) => / 1 €/.test(" " + x.words.slice(-4))); assert.ok(cut.length <= 1, "only receipts that really have one line"); } assert.equal(p.count(), 1051);
});
test("when the older ones cannot be had, the page says so with Try again and shows no total as if it were all", async () => {
  const p = await many({ fail: true }); await p.settle(); await p.search("old lamp"); assert.match(p.page().words, /buy_older_failed/); assert.doesNotMatch(p.head(), /€/);
  p.page().all("button").find((b) => b.words === "try_again").press(); await p.settle(); assert.match(p.head(), /1 lines · 1 €/); assert.doesNotMatch(p.page().words, /buy_older_failed/);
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

test("a tile's arrow has its own room beside the label, and a long German word breaks at a syllable", () => {
  const css = require("node:fs").readFileSync(require("node:path").join(__dirname, "../../household/web/style.css"), "utf8"), rule = /\.tiles \.tile-link > \.small \{([^}]*)\}/.exec(css)?.[1] || "";
  assert.match(rule, /padding-inline-end:\s*1[6-9]px|padding-inline-end:\s*2\dpx/); assert.match(rule, /hyphens:\s*auto/);
});
