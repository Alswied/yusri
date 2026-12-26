// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The family's own categories read in the person's language (Hadi, 4 Dec 2026). The shipped catName line is run here,
// not a copy of it, so the test fails if the fallback order changes.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const { plain } = require("./sources.cjs");
const core = plain(fs.readFileSync(path.join(__dirname, '../../household/web/core.js'), "utf8"));
const namesPage = plain(fs.readFileSync(path.join(__dirname, '../../household/web/pages/names.js'), "utf8"));
const texts = { en: plain(fs.readFileSync(path.join(__dirname, '../../household/web/i18n/en.js'), "utf8")),
  de: plain(fs.readFileSync(path.join(__dirname, '../../household/web/i18n/de.js'), "utf8")) };

function catNameIn(lang, rows) {
  const line = core.match(/^const catName = \(c\) => (.*);$/m);
  assert.ok(line, 'catName must stay one line in core.js');
  const ctx = vm.createContext({
    TEXT: { en: { cat_food: 'Food', cat_other: 'Other' }, de: { cat_food: 'Lebensmittel', cat_other: 'Sonstiges' } },
    lang,
    catWords: new Map(rows.map((r) => [r.name.toLowerCase(), r])),
  });
  return vm.runInContext(`(c) => ${line[1]}`, ctx);
}

const BLUMEN = { name: 'Blumen', en: 'flowers', de: 'Blumen' };
const SNACKS = { name: 'Snacks', en: 'Snacks', de: 'Snacks' };

test('a built-in category comes from the texts, in either language', () => {
  assert.equal(catNameIn('en', [])('food'), 'Food');
  assert.equal(catNameIn('de', [])('food'), 'Lebensmittel');
});

test("a family-made category reads in the person's own language", () => {
  assert.equal(catNameIn('en', [BLUMEN])('Blumen'), 'flowers');
  assert.equal(catNameIn('de', [BLUMEN])('Blumen'), 'Blumen');
  assert.equal(catNameIn('en', [BLUMEN])('blumen'), 'flowers', 'the stored word is matched whatever its case');
});

test('one with no translation yet, and an unknown word, read as they were typed', () => {
  assert.equal(catNameIn('en', [SNACKS])('Snacks'), 'Snacks');
  assert.equal(catNameIn('de', [SNACKS])('Snacks'), 'Snacks');
  assert.equal(catNameIn('de', [BLUMEN])('Brandneu'), 'Brandneu');
  assert.equal(catNameIn('de', [])(undefined), undefined);
});

test('a built-in category is never overridden by a family-made row of the same word', () => {
  assert.equal(catNameIn('de', [{ name: 'food', en: 'wrong', de: 'falsch' }])('food'), 'Lebensmittel');
});

test('loadCategories keeps the names list and builds the word map from one request', () => {
  assert.match(core, /ownCategories = rows\.map\(\(r\) => r\.name\)/);
  assert.match(core, /catWords = new Map\(rows\.map\(\(r\) => \[r\.name\.toLowerCase\(\), r\]\)\)/);
});

test('the names page saves and asks for a category on its own routes, keeping the stored word', () => {
  assert.match(namesPage, /putJson\("\/api\/categories", \{ name: r\.name, en, de \}\)/);
  assert.match(namesPage, /post\("\/api\/categories\/suggest", \{ \.\.\.body, name: r\.name \}\)/);
});

test('a category row has no bin, because products and receipt lines point at its word', () => {
  assert.match(namesPage, /r\.kind === "product" && el\("button",[^\n]*icon\("trash"\)\)/);
});

test("every category is listed, Yusri's own six included, read from its own texts", () => {
  assert.match(namesPage, /const builtInCategoryRows = \(\) => CATEGORIES\.map/);
  assert.match(namesPage, /TEXT\[slotLanguage\(slot\)\]\["cat_" \+ c\]/);
  assert.match(namesPage, /\.\.\.builtInCategoryRows\(\)\]\.sort/);
});

test("Yusri's own category is only to read: no typing, no translate button", () => {
  assert.match(namesPage, /const own = r\.kind !== "builtin";/);
  assert.match(namesPage, /el\("input", \{ "aria-label": label, value: r\[key\], readonly: true, "aria-readonly": "true" \}\)/);
  assert.match(namesPage, /own && !oneLanguage\(\) && el\("button",[^\n]*icon\("translate"\)\)/);
});

test('the Categories filter and its count take in both kinds of category', () => {
  assert.match(namesPage, /namesFilter === "categories" \? r\.kind !== "product"/);
  assert.match(namesPage, /categories: rows\.filter\(\(r\) => r\.kind !== "product"\)\.length/);
});

test('the filter offers all five choices and every one has a text in both languages', () => {
  // Not used joined the four on 10 Dec 2026 (Hanna): names nothing uses any more, so they can go.
  assert.match(namesPage, /const FILTERS = \["all", "products", "categories", "same", "unused"\]/);
  for (const key of ['names_f_all', 'names_f_products', 'names_f_categories', 'names_f_same', 'names_f_unused', 'names_is_category', 'names_is_builtin']) {
    for (const lang of ['en', 'de']) assert.match(texts[lang], new RegExp(`\\b${key}:"`), `${key} missing in ${lang}`);
  }
});

test('filling in the names also fills in the categories, and a failure there is survivable', () => {
  assert.match(core, /api\("\/api\/categories\/fill", \{ method: "POST" \}\)\.catch\(\(\) => \(\{ filled: 0 \}\)\)/);
});

test('correcting a category updates the word map at once, so every other list reads it', () => {
  assert.match(namesPage, /catWords\.set\(r\.name\.toLowerCase\(\), \{ \.\.\.r, en, de \}\)/);
});
