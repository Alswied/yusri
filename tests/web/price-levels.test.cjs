// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Price check: scan to confirm (P4), a shop's own brand is only similar (P5), and the pack size offered after "same".
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const { node, load } = require("./drawn.cjs");

const ENTRY = { key: "b1", barcode: "1", name: "Clarky's", brand: "Clarky", pack_amount: 175, pack_unit: "g", similar: false, takes_pack: true, size: null, prices: [] };
async function page(entry, scan = { result: "asked", entry }) {
  const sent = [], said = []; let onscan = null, open = true, asked = null, main;
  const ctx = load(["pages/market.js"], { barcodeButton: (cls, text, done) => { onscan = done; return node("button", { class: cls }, text); }, leftToRight: (x) => x, dotted: (l, b = " · ") => l.filter(Boolean).join(b),
    decimalMark: () => ".", money: (c) => String(c), placeBack: () => null, placeTitle: () => "", placeTabs: () => null, setQuietShow() {}, filterBar: () => node("div", {}), marketBack: () => null, toast: (x) => said.push(x),
    sure: async (x) => { asked = x; return true; }, el: node, $: () => null, tab: "pricecheck", home: { symbol: "€" }, colour: () => "",
    show: (...n) => { main = node("main", {}, ...n); }, window: { scrollY: 0, scrollTo() {}, addEventListener() {} },
    post: async (p, b) => { sent.push(["POST", p, b]); if (p.endsWith("matches")) open = false; }, putJson: async (p, b) => { sent.push(["PUT", p, b]); },
    api: async (p, o) => { if (p.startsWith("/api/market/scan")) return scan; if (o?.method === "DELETE") { sent.push(["DELETE", p]); open = true; return {}; }
      return { groups: { cheaper: [], cheap: [], unclear: [] }, without: 1, sources: [], possible_year: 0, why_empty: null, maybe: open ? [{ product_id: 7, name: "Clarkys", times: 1, size: null, paid: { store: "Lidl", item: 149 }, entries: [entry] }] : [] }; } });
  await ctx.viewMarketPick();
  const settled = () => new Promise((r) => setTimeout(r, 2)), button = (w) => main.all("button").find((b) => b.words.includes(w));
  return { sent, said, button, tap: async (w) => { await button(w).press(); await settled(); }, scan: async (c) => { await onscan(c); await settled(); }, words: () => main.words, asked: () => asked };
}

test("after same, one tap takes over the pack size; Undo takes both back", async () => {
  const p = await page(ENTRY); await p.tap("mk_same");
  assert.deepEqual(JSON.parse(JSON.stringify(p.sent.at(-1)[2])), { product_id: 7, key: "b1", same: true, person_id: 1 }); assert.equal(p.sent.length, 1, "nothing is taken over by itself");
  await p.tap("pc_pack_take"); assert.deepEqual([p.sent.at(-1)[1], p.sent.at(-1)[2].pack_amount, p.sent.at(-1)[2].pack_unit], ["/api/market/pack/7", 175, "g"]);
  assert.equal(p.button("pc_pack_take"), undefined); await p.tap("mk_undo"); assert.match(p.sent.at(-1)[1], /product_id=7&key=b1$/); assert.equal(p.sent.find((x) => x[0] === "PUT")[2].key, "b1", "the home hears where the size came from and takes it back itself");
});

test("a shop's own brand is never called the same, and its pack size is not offered", async () => {
  const p = await page({ ...ENTRY, similar: true, takes_pack: false }); assert.equal(p.button("mk_same"), undefined); assert.match(p.words(), /pc_own_brand/);
  await p.tap("pc_similar"); assert.match(p.words(), /pc_similar/); assert.equal(p.button("pc_pack_take"), undefined);
});

test("scan to confirm: the entry's own barcode is identical; another entry is asked about; the rest confirms nothing", async () => {
  let p = await page(ENTRY); await p.scan("1"); assert.equal(p.sent[0][2].barcode, "1"); assert.match(p.words(), /pc_l_identical/);
  p = await page(ENTRY, { result: "other", entry: { ...ENTRY, key: "b2", name: "Chips" } }); await p.scan("2"); assert.match(p.asked(), /pc_scan_other.*Chips/); assert.equal(p.sent[0][2].key, "b2");
  for (const result of ["not_in_list", "weighed", "unreadable"]) { p = await page(ENTRY, { result, entry: null }); await p.scan("3"); assert.deepEqual([p.sent.length, p.said], [0, ["pc_scan_" + result]]); }
  p = await page(ENTRY); await p.scan(null); assert.equal(p.sent.length, 0); p = await page({ ...ENTRY, barcode: null }); assert.equal(p.button("pc_scan"), undefined, "an entry without a barcode cannot be confirmed by one");
});

test("on a product's page Not the same is one answer: the home takes the pack size back that came with Same (review 8)", async () => {
  const sent = []; let matched = [], not_same = [], toastAct = null, main; const M = { ...ENTRY, level: "same", data_date: "2026-12-01" };
  const ctx = load(["pages/market.js"], { barcodeButton: () => null, leftToRight: (x) => x, dotted: (l) => l.filter(Boolean).join(" · "), decimalMark: () => ".", money: String, placeBack: () => null, placeTitle: () => "", $: () => null, home: { symbol: "€" }, sure: async () => true, window: { scrollY: 0, scrollTo() {}, addEventListener() {} },
    isAdmin: () => false, loadFailed: (e) => { throw e; }, toast: (x, act) => { toastAct = act || toastAct; }, show: (...n) => { main = node("main", {}, ...n.flat().filter(Boolean)); },
    post: async (p, b) => { sent.push(["POST", p, b.same]); matched = b.same ? [M] : []; not_same = b.same ? [] : [M]; }, putJson: async (p) => { sent.push(["PUT", p]); },
    api: async (p, o) => { if (o?.method === "DELETE") { sent.push(["DELETE", p]); matched = []; not_same = []; return {}; } return { check: null, product: {}, matched, not_same, suggestions: matched.length || not_same.length ? [] : [M] }; } });
  await ctx.viewMarketCompare({ id: 7, name: "Clarkys" }); const settled = () => new Promise((r) => setTimeout(r, 3)), tap = async (find) => { await main.all("button").find(find).press(); await settled(); };
  const same = (b) => b.names.has("primary"), not = (b) => b.words === "mk_not_same" || b.attrs["aria-label"] === "mk_not_same";
  await tap(same); await tap(not); assert.deepEqual(sent.map((x) => x[0]), ["POST", "POST"], "no size was taken: nothing to take back"); await tap((b) => b.words === "mk_undo"); sent.length = 0;
  await tap(same); await toastAct.run(); await settled(); await tap(not);
  assert.deepEqual(sent.map((x) => x[0]), ["POST", "PUT", "POST"]); assert.equal(sent[2][2], false);
  await tap((b) => b.words === "mk_undo"); assert.equal(sent.at(-1)[0], "DELETE");
});
