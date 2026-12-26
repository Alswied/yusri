// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Bins and Contracts begin with their list; adding stands behind one +, and an empty list keeps its large buttons (UX-43, UX-44). Runs the real pages.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { node, load, drawn } = require("./drawn.cjs");
const box = () => node("div", {});
const COMMON = { setTab() {}, drawChrome() {}, setPeople() {}, people: [], emptyState: (n, w) => node("div", { class: "empty-state" }, w), loadFailed: (e) => { throw e; }, fileButton: (cls, text) => node("label", { class: cls + " filebtn" }, text) };
const words = (menu) => Array.from(menu, (x) => x[1]);

async function bins(pickups, may = true) {
  const opened = [];
  const ctx = load(["pages/waste.js"], { ...COMMON, childMay: () => may, wastePast: false, viewMore() {}, binDot: box, binName: (b) => b?.key || "", weekdayDate: (d) => d, 
    byMonth: (rows, line) => (rows.length ? [node("h3", { class: "group" }, "Dezember"), node("div", { class: "card" }, ...rows.map(line)), node("h3", { class: "group" }, "Januar"), node("div", { class: "card" })] : []),
    api: async (p) => (p === "/api/people" ? [] : { settings: { bins: [{ key: "bio", on: true }], person_ids: [] }, pickups }) });
  await ctx.viewWaste(); ctx.wasteSettings = () => opened.push("settings"); ctx.pickupForm = () => opened.push("form");
  return { page: drawn(ctx), opened };
}
test("with dates in it the bin page begins with the next one; the tools stand beside its month", async () => {
  const { page, opened } = await bins([{ id: 1, day: "2026-12-26", bin: "bio" }]);
  const top = page.children.find((n) => n.names.has("list-top")); assert.equal(page.children.indexOf(top), 2, "after the way back and the title"); assert.match(top.words, /^Dezember/);
  assert.equal(page.all("filebtn").length, 0); assert.equal(page.all("quick").length, 0); assert.equal(page.all("group").length, 2);
  const plus = page.one((n) => n.menu && n.names.has("add-btn")); assert.deepEqual(words(plus.menu), ["waste_read", "waste_add"]);
  assert.equal(plus.menu[0][4], "application/pdf,image/*", "a file for the AI to read"); plus.menu[1][2](); page.all("add-btn")[0].press(); assert.deepEqual(opened, ["form", "settings"]);
});
test("an empty bin page keeps its large button, and who may only look gets neither", async () => {
  const empty = await bins([]); assert.equal(empty.page.all("filebtn").length, 1); assert.equal(empty.page.all("quick").length, 1); assert.equal(empty.page.all("add-btn").length, 0);
  for (const list of [[], [{ id: 1, day: "2026-12-26", bin: "bio" }]]) { const look = await bins(list, false); assert.equal(look.page.all("add-btn").length + look.page.all("filebtn").length + look.page.all("quick").length, 0); }
});

async function contracts(items, may = true) {
  const ctx = load(["pages/contracts.js"], { ...COMMON, childMay: () => may, backTo: null, backToMore: () => null, isoDay: () => "2026-12-25", plusDays: () => "2027-01-24", fromIso: (d) => new Date(d), locale: () => "de", nameOf: String, money: (c) => `${c}c`, dateControl: box, allFilled() {},
    filterBar: ({ search, after }) => node("div", { class: "filter-top" }, search, after), api: async (p) => (p === "/api/people" ? [] : { items, per_month_cents: 5, per_year_cents: 60 }) });
  await ctx.viewContracts(); return { page: drawn(ctx) };
}
const GYM = { id: 1, kind: "contract", name: "Gym", status: "running", category: "other", every_months: 1 };
test("Contracts: adding is beside the search, the year at the totals, and nothing stands under the list", async () => {
  const { page } = await contracts([GYM]);
  const plus = page.one("filter-top").one("add-btn"); assert.deepEqual(words(plus.menu), ["con_scan", "con_type"]); assert.equal(plus.menu[0][4], "image/*,application/pdf");
  const last = page.children.at(-1); assert.match(last.words, /Gym/, "the list is the last thing on the page"); assert.match(page.children.find((n) => /con_per_month/.test(n.words)).words, /con_year/);
  const search = page.all("input")[0]; assert.equal(search.attrs.placeholder, "search_short"); assert.equal(search.attrs["aria-label"], "con_search", "a screen reader hears what is searched");
});
test("Contracts with nothing saved keeps the two large buttons, without a +; who may only look gets neither", async () => {
  const { page } = await contracts([]); assert.equal(page.all("add-btn").length, 0); assert.match(page.one("quick").words, /con_scan.*con_type/); assert.doesNotMatch(page.words, /con_year/);
  for (const list of [[], [GYM]]) { const look = (await contracts(list, false)).page; assert.equal(look.all("add-btn").length + look.all("quick").length, 0); }
});
