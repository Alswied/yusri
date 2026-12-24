// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// T16: in an Arabic line the pieces of "Lidl 1.49 €" and "500 g" changed places. Every amount and every part of a line is kept
// in its own order there; the other languages get exactly the text they had. Runs the real helpers.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const core = plain(fs.readFileSync(path.join(WEB, "core.js"), "utf8")), market = plain(fs.readFileSync(path.join(WEB, "pages", "market.js"), "utf8"));
const cut = (src, from, to) => { const i = src.indexOf(from), j = src.indexOf(to, i); assert.ok(i >= 0 && j > i, from); return src.slice(i, j); };
function run(lang) {
  const ctx = vm.createContext({ lang, RTL_LANGS: ["ar"], home: { symbol: "€", before: false }, decimalMark: () => ".", euros: (c) => (c / 100).toFixed(2), t: (k) => (lang === "ar" ? { unit_piece_one: "قطعة", unit_piece: "قطع" } : { unit_piece_one: "pc", unit_piece: "pcs" })[k] });
  vm.runInContext((cut(core, "const rightToLeft", "// Typed money") + cut(market, "const marketSize", "async function viewMarket()") + cut(market, "const pcWhole", "const pcScale")).replace(/^const /gm, "var "), ctx);
  return ctx;
}
const L = "⁦", F = "⁨", P = "⁩", N = " ";

test("in Arabic an amount, a size and a price per kilo keep their order", () => {
  const c = run("ar");
  assert.equal(c.money(149), `${L}1.49 €${P}`);
  assert.equal(c.marketSize({ pack_amount: 500, pack_unit: "g" }), `${L}500 g${P}`);
  assert.equal(c.pcMoney(199, { unit: "kg" }), `${L}${L}1.99${N}€${P}/kg${P}`);
  assert.equal(c.pcMoney(59, { unit: "piece" }), `${L}${L}0.59${N}€${P}/قطعة${P}`, "the unit is no English word");
  assert.equal(c.marketSize({ pack_amount: 6, pack_unit: "piece" }), "6 قطع");
  assert.equal(c.dotted(["Lidl " + c.money(149), null, "Aldi " + c.money(79)]), `${F}Lidl ${L}1.49 €${P}${P} · ${F}Aldi ${L}0.79 €${P}${P}`);
  assert.equal(c.money(null), "");
});

test("a count and what a pack holds keep their order too", () => {
  for (const [lang, count, inside] of [["ar", `${L}1.5 kg${P}`, `${L}500 g${P} لكل واحدة`], ["de", "1.5 kg", "500 g je Packung"]]) {
    const ctx = vm.createContext({ lang, RTL_LANGS: ["ar"], amount: (n) => String(n), t: (k, v) => (k === "pack_inside" ? (lang === "ar" ? `${v.n} ${v.u} لكل واحدة` : `${v.n} ${v.u} je Packung`) : k) });
    vm.runInContext((cut(core, "const PIECE_WORDS", "const typedNumber") + cut(core, "const rightToLeft", "const money")).replace(/^const /gm, "var "), ctx);
    assert.equal(ctx.countText({ quantity: 1.5, unit: "kg" }), count);
    assert.equal(ctx.packText({ quantity: 2, unit: "", pack_amount: 500, pack_unit: "g" }), inside);
    assert.equal(ctx.countText({ quantity: 3, unit: "" }), "3 unit_piece");
  }
});

test("the other languages get no hidden marks", () => {
  const c = run("de");
  assert.equal(c.dotted(["Lidl " + c.money(149), "", c.marketSize({ pack_amount: 500, pack_unit: "g" })]), "Lidl 1.49 € · 500 g");
  assert.equal(c.pcMoney(199, { unit: "kg" }), `1.99${N}€/kg`); assert.equal(c.pcWhole(12), `12${N}€`);
});

test("Price check joins the parts of a line only through dotted()", () => {
  assert.doesNotMatch(market.replace(/dotted\([\s\S]*?\)/g, ""), /join\(" · "\)/);
});
