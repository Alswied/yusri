// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// W1: Edit stood under More on a contract and directly on the page for a paper or a warranty. Runs the real contractPage().
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");

const src = plain(fs.readFileSync(path.join(__dirname, "../../household/web/pages/contracts.js"), "utf8"));
const page = src.slice(src.indexOf("async function contractPage(id)"), src.indexOf("const contractsBack"));
async function open(kind, { status = "running", may = true } = {}) {
  let drawn, menu; const opened = [];
  const flat = (x) => (Array.isArray(x) ? x.flatMap(flat) : x ? [x] : []);
  const el = (tag, attrs, ...kids) => ({ tag, attrs: attrs || {}, kids: flat(kids) });
  const ctx = vm.createContext({ page() {}, lives() {}, api: async () => ({ id: 7, kind, name: "X", status, prices: [], missing: [], expires_on: "2027-01-01" }), setPeople() {}, isoDay: () => "2026-12-23", el, t: (k) => k,
    icon: (n) => ({ tag: "svg", kids: [], n }), conCat: () => "", conPrice: () => "", conNotice: () => "", conSoon: () => false, dayName: (d) => d, niceDate: (d) => d, contractsBack: () => null, viewContracts() {},
    childMay: () => may, contractForm: () => opened.push("form"), show: (...n) => { drawn = n; }, modal: (build) => { menu = flat(build(() => {})); } });
  vm.runInContext(page, ctx); await ctx.contractPage(7);
  const box = flat(drawn).find((n) => n.attrs?.class === "con-buttons");
  const words = (n) => n.kids.filter((k) => typeof k === "string").join("");
  return { labels: box?.kids.map(words), tap: (w) => box.kids.find((b) => words(b) === w).attrs.onclick(), menu: () => menu.filter((n) => n.tag === "button").map(words), opened };
}

test("Edit and More are the last row on all three kinds; a contract has Price and Cancelled above", async () => {
  assert.deepEqual((await open("contract")).labels, ["con_price", "con_cancelled", "edit", "con_more"]);
  for (const kind of ["paper", "warranty"]) assert.deepEqual((await open(kind)).labels, ["edit", "con_more"]);
  assert.deepEqual((await open("contract", { status: "ended" })).labels.slice(-2), ["edit", "con_more"]);
});

test("Edit opens the form at once and stands in no menu", async () => {
  for (const kind of ["contract", "paper", "warranty"]) {
    const p = await open(kind); p.tap("edit"); assert.deepEqual(p.opened, ["form"]);
    p.tap("con_more"); assert.deepEqual([...p.menu()], ["con_end", "remove", "close"]);
  }
});

test("someone who may only look sees no buttons", async () => { assert.equal((await open("contract", { may: false })).labels, undefined); });
