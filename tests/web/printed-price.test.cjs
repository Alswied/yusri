// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// D10: the check screen shows the price per kilo, litre or piece as the receipt prints it. Worked out from the total, 1,68 for
// 0,842 kg gives 2,00, and the receipt says 1,99. Runs the real pricePair() out of core.js.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const core = plain(fs.readFileSync(path.join(WEB, "core.js"), "utf8"));
const cut = (from, to) => { const i = core.indexOf(from), j = core.indexOf(to, i); assert.ok(i >= 0 && j > i, from); return core.slice(i, j); };
const ctx = vm.createContext({ t: (k) => k, home: { exponent: 2 }, decimalMark: () => ",", el: (tag, attrs, ...kids) => kids,
  field: (label, attrs, onvalue) => { const input = { value: attrs.value, classList: { remove() {} }, type(v) { input.value = v; onvalue(v); } };
    return { input, querySelector: (q) => (q === "input" ? input : { textContent: "" }) }; } });
vm.runInContext((cut("const PIECE_WORDS", "const shortUnit") + cut("const keepPrinted", "const amount = ") + cut("const exponent", "const money = ") + cut("const toCents", "const niceWhen")).replace(/^const /gm, "var "), ctx);  // var: reachable from here
const read = (more) => { const o = { quantity: 0.842, unit: "kg", price_cents: 168, each_cents: 199, pack_unit: null, ...more }; ctx.keepPrinted(o); return o; };
const boxes = (o) => { const p = ctx.pricePair(o); const [one, all] = p.box[0] ? p.box : [p.box]; return { p, one: one.input, all: all.input }; };

test("the printed price stands there until something it belongs to is changed", () => {
  const o = read(), { p, one, all } = boxes(o);
  assert.equal(one.value, "1,99"); assert.equal(all.value, "1,68");
  all.type("1,70"); assert.equal(one.value, "2,02", "another price: worked out");
  all.type("1,68"); assert.equal(one.value, "1,99", "put back: printed again");
  o.quantity = 0.5; p.sync(); assert.equal(one.value, "3,36", "another weight");
  assert.equal(boxes(read({ each_cents: undefined })).one.value, "2,00", "nothing printed: as before");
});

test("a printed price that does not fit the total within a cent is not shown, and a coupon is such a case", () => {
  assert.equal(boxes(read({ price_cents: 150 })).one.value, "1,78");
});

test("drawn again after a change, the line still knows what was read, and nothing of it is saved", () => {
  const o = read(); o.price_cents = 170; ctx.keepPrinted(o);
  assert.equal(boxes(o).one.value, "2,02");
  const scan = fs.readFileSync(path.join(WEB, "pages", "scan.js"), "utf8");
  assert.match(scan, /review\.lines\.forEach\(keepPrinted\);/);
  assert.doesNotMatch(scan.slice(scan.indexOf("export async function save()")), /each_cents|printed/);
});
