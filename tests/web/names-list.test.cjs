// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Names: a list on a phone where a tap opens one name, the table on a wide screen (UX-31). Runs the real names.js.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { node, load, drawn } = require("./drawn.cjs");
const later = () => new Promise((ok) => setTimeout(ok, 5));
const SAVED = () => [{ id: 1, en: "Whole milk", de: "Vollmilch", used: true, same: false, source: "model" }, { id: 2, en: "Butter", de: "Butter", used: true, same: true, source: "model" }, { id: 3, en: "Rice", de: "Reis", used: false, same: false, source: "person" }];

async function names({ wide = false, put = async () => ({}), home = {}, lang = "de" } = {}) {
  const sent = [], problems = [], query = { matches: wide, addEventListener(kind, run) { this.run = run; }, removeEventListener() {} };
  const ctx = load(["pages/names.js"], { lang, home, CATEGORIES: ["food"], TEXT: { en: { cat_food: "Food" }, de: { cat_food: "Lebensmittel" }, fr: { cat_food: "Alimentation" }, ar: { cat_food: "طعام" } }, loadNames: async () => SAVED(), loadCategories: async () => [], catWords: new Map(), nameSlot: (l) => (l === "en" ? "en" : "de"), oneLanguage: () => !!home.one_language, homeLanguages: () => (home.main_language ? [home.main_language] : ["en", "de"]),
    api: async () => ({ 1: { products: [], printed: ["VOLLM 3,5"] } }), putJson: async (p, b) => { sent.push([p, b]); return put(b); }, post: async () => ({ en: "Milk", de: "Milch", by: "ai" }), sure: async () => true, stay: (view) => view(), dotted: (x) => x.filter(Boolean).join(" · "),
    holdPlace: (row, change) => change(), filterBar: () => node("div", {}), infoTip: () => null, emptyState: () => node("div", {}), placeBack: () => null, placeTabs: () => null, placeTitle: () => "", loadFailed: (e) => { throw e; }, problem: (e) => problems.push(e.message), requestAnimationFrame() {}, getComputedStyle: () => ({}),
    matchMedia: () => query });
  ctx.document.documentElement = { style: { setProperty() {} } };
  await ctx.viewNames();
  const rows = () => drawn(ctx).all((n) => "data-name" in n.attrs), row = (id) => rows().find((n) => String(n.attrs["data-name"]) === String(id));
  const box = (id, label) => row(id).all("input").find((n) => n.attrs["aria-label"] === label);
  return { ctx, rows, row, box, sent, problems, query, open: (id) => row(id).one("name-head").press(), type: (id, label, value) => { const b = box(id, label); b.value = value; b.on.change({ target: b }); return b; } };
}

test("on a phone every name is one row without a box, in the reader's language first", async () => {
  const p = await names();
  assert.equal(p.rows().length, 4); assert.equal(p.rows().reduce((n, r) => n + r.all("input").length, 0), 0);
  assert.equal(p.row(1).one("bold").words, "Vollmilch"); assert.equal(p.row(1).one("tag").words, "Whole milk · VOLLM 3,5"); assert.equal(p.row(2).one("tag").words, "names_same_short");
  assert.equal(drawn(p.ctx).one("names-head"), undefined);
});

test("a tap opens one name with both boxes, the next tap opens another and closes the first", async () => {
  const p = await names(); p.open(1);
  assert.equal(p.row(1).all("input").length, 2); assert.equal(p.row(1).one("name-head").attrs["aria-expanded"], "true");
  p.open(3); assert.equal(p.row(1).all("input").length, 0); assert.equal(p.row(3).all("input").length, 2); p.open(3); assert.equal(p.row(3).all("input").length, 0);
});

test("Yusri's own words cannot be changed, so their row does not open", async () => {
  const p = await names(); const head = p.row("b:food").one("name-head"); assert.equal(head.tag, "div"); assert.equal(head.on.click, undefined);
});

test("on a wide screen the table stays, and turning the screen changes to the list and back", async () => {
  const p = await names({ wide: true });
  assert.ok(drawn(p.ctx).one("names-head")); assert.equal(p.row(1).all("input").length, 2); assert.equal(p.row(1).one("name-head"), undefined);
  p.query.matches = false; p.query.run(); assert.equal(p.row(1).all("input").length, 0); p.query.matches = true; p.query.run(); assert.equal(p.row(1).all("input").length, 2);
});

test("a name that could not be saved is still in its box after closing and opening the row", async () => {
  const p = await names({ put: async () => { throw new Error("away"); } }); p.open(1); p.type(1, "receipt_lang_de", "H-Milch"); await later(); assert.deepEqual(p.problems, ["away"]);
  p.open(1); assert.equal(p.row(1).one("bold").words, "Vollmilch", "the row says what is saved"); p.open(1); assert.equal(p.box(1, "receipt_lang_de").value, "H-Milch");
  p.type(1, "receipt_lang_en", "UHT milk"); assert.deepEqual({ ...p.sent.at(-1)[1] }, { en: "UHT milk", de: "H-Milch" });
});

test("somebody already typing in the other box keeps that box while the first one is saved", async () => {
  const p = await names(); p.open(1); const other = p.box(1, "receipt_lang_en"); p.type(1, "receipt_lang_de", "H-Milch"); p.ctx.document.activeElement = other; other.value = "UHT"; await later();
  assert.equal(p.box(1, "receipt_lang_en"), other); assert.equal(other.value, "UHT");
  p.ctx.document.activeElement = null; p.row(1).on.focusout({ relatedTarget: null }); assert.equal(p.row(1).one("bold").words, "H-Milch"); assert.notEqual(p.box(1, "receipt_lang_en"), other);
});

test("a tap on a button leaves the box first, so what was typed is saved on every phone", async () => {
  const p = await names(); p.open(1); const b = p.box(1, "receipt_lang_de"); b.value = "H-Milch"; b.blur = () => { p.ctx.document.activeElement = null; b.on.change({ target: b }); }; p.ctx.document.activeElement = b;
  p.open(3); await later(); assert.deepEqual({ ...p.sent[0][1] }, { en: "Whole milk", de: "H-Milch" }); assert.equal(p.row(1).one("bold").words, "H-Milch");
});

test("the translate button leaves the box first, saves what was typed and shows its suggestion", async () => {
  const p = await names(); p.open(1); const b = p.box(1, "receipt_lang_de"); b.value = "Milch 3,5"; b.blur = () => { p.ctx.document.activeElement = null; b.on.change({ target: b }); }; p.ctx.document.activeElement = b;
  p.row(1).all("button").find((n) => n.attrs["aria-label"] === "names_suggest").press(); await later();
  assert.equal(p.sent[0]?.[1].de, "Milch 3,5"); assert.match(p.row(1).words, /names_idea_ai Milk · Milch/);
});

test("the two boxes carry the names of the home's own languages, and Yusri's categories stand in them", async () => {
  for (const [local, food] of [["fr", "Alimentation"], ["ar", "طعام"]]) for (const wide of [false, true]) {
    const p = await names({ wide, lang: local, home: { slot_languages: { en: "en", de: local } } }); if (!wide) p.open(1);
    const said = p.row(1).all("input").map((n) => n.attrs["aria-label"]); assert.deepEqual(said, ["receipt_lang_en", "receipt_lang_" + local], local);
    const seen = wide ? drawn(p.ctx).one("names-head").words : p.row(1).all("names-label").map((n) => n.words).join(" "); assert.match(seen, new RegExp("receipt_lang_en.*receipt_lang_" + local)); assert.doesNotMatch(seen, /receipt_lang_de/);
    const own = p.row("b:food"); assert.ok(wide ? own.all("input").some((n) => n.value === food) : own.one("bold").words === food, `${local}: ${food}`);
  }
});
test("a row that opens in its place has a chevron, not the arrow that means a direction", async () => {
  const p = await names(), sign = (id) => p.row(id).one("name-head").one("ico").attrs.name; assert.equal(sign(1), "unfold"); p.open(1); assert.equal(sign(1), "fold");
});
test("a home with one language has one column, nothing said about a second one, and no translate button", async () => {
  for (const [main, food] of [["fr", "Alimentation"], ["en", "Food"]]) for (const wide of [false, true]) {
    const p = await names({ wide, lang: main, home: { one_language: true, main_language: main, slot_languages: main === "en" ? { en: "en", de: "de" } : { en: "en", de: main } } }); if (!wide) p.open(1);
    assert.deepEqual(p.row(1).all("input").map((n) => n.attrs["aria-label"]), ["receipt_lang_" + main]); assert.equal(p.row(1).all("button").filter((b) => b.attrs["aria-label"] === "names_suggest").length, 0);
    if (wide) assert.equal(drawn(p.ctx).one("names-head").children.length, 2); else { assert.equal(p.row("b:food").one("bold").words, food); assert.doesNotMatch(p.row(2).words, /names_same_short/); }
    p.type(1, "receipt_lang_" + main, "Neu"); assert.equal(p.sent[0][1][main === "en" ? "en" : "de"], "Neu"); assert.equal(p.sent[0][1][main === "en" ? "de" : "en"], main === "en" ? "Vollmilch" : "Whole milk", "what is stored beside it stays");
  }
});

test("opening Names again leaves one listener for the width, not one more each time (review 8)", async () => {
  const p = await names(); let here = 1; p.query.addEventListener = () => { here += 1; }; p.query.removeEventListener = () => { here -= 1; };
  for (let i = 0; i < 5; i += 1) await p.ctx.viewNames(); assert.equal(here, 1);
});
