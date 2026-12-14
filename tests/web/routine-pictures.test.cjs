// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Every preset routine gets the same picture whatever language its name is in (14 Dec 2026): in French, Spanish and
// Arabic the cards on Home were plain text, because only English and German names were recognised.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const read = (f) => fs.readFileSync(path.join(WEB, f), "utf8");
const LANGS = ["en", "de", "fr", "es", "ar"];

const TEXT = Object.fromEntries(LANGS.map((lang) => [lang, Object.fromEntries(
  [...read(`i18n/${lang}.js`).matchAll(/\b(routine_preset_[a-z_]+):"((?:[^"\\]|\\.)*)"/g)].map((m) => [m[1], JSON.parse(`"${m[2]}"`)]))]));

const source = read("pages/routines.js");
const piece = (from, to) => source.slice(source.indexOf(from), source.indexOf(to, source.indexOf(from)));
const { routinePresetForName, routineActivity } = new Function("TEXT", [
  piece("const ROUTINE_PRESETS", "// Every preset owns"),
  piece("const LABEL_LANGS", "function routineLabel"),
  piece("function routineIconKey", "function routineArt"),
  piece("function routineActivity", "function routineTileIcon"),
  "return { routinePresetForName, routineActivity };"].join("\n"))(TEXT);

const keys = Object.keys(TEXT.en);

test("every language names every preset", () => {
  for (const lang of LANGS) assert.deepEqual(Object.keys(TEXT[lang]).sort(), [...keys].sort(), lang);
});

test("every preset name gets the English name's picture, in every language", () => {
  for (const key of keys) {
    const picture = routineActivity(TEXT.en[key]);
    assert.ok(picture, `${key}: no picture for the English name`);
    for (const lang of LANGS) assert.equal(routineActivity(TEXT[lang][key]), picture, `${key} ${lang}: ${TEXT[lang][key]}`);
  }
});

test("Arabic names match with or without vowel marks, tatweel and hamza", () => {
  for (const key of keys) {
    const name = TEXT.ar[`${key}`], picture = routineActivity(name);
    const bare = name.replace(/[أإآ]/g, "ا");
    const marked = bare.replace(/(\p{Script=Arabic})/gu, "$1َ").replace(/ا/, "أ");
    const stretched = bare.replace(/([ء-ي])(?=[ء-ي])/, "$1ـ");
    for (const form of [bare, marked, stretched, `  ${name} `]) assert.equal(routineActivity(form), picture, `${key}: ${form}`);
  }
});

test("a curly apostrophe is the same name", () => {
  assert.equal(routineActivity("S’habiller"), routineActivity("S'habiller"));
  assert.equal(routineActivity("Aller à l’école"), "go_to_school");
});

test("English and German are as before, and other names stay without a picture", () => {
  assert.equal(routineActivity("Zähne putzen"), "brush_teeth");
  assert.equal(routineActivity("Brush teeth before bed"), "brush_teeth");
  assert.equal(routineActivity("Water the plants"), null);
  assert.equal(routineActivity("سقي النباتات"), null);
  assert.equal(routineActivity("Arroser les plantes"), null);
  assert.equal(routinePresetForName("routine_preset_read").key, "read");
});
