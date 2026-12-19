// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 19 Dec 2026: a browser that remembered Arabic from an earlier home showed a new German and Spanish home in
// Arabic, and the first person was saved with Arabic, so the profile offered three languages. Country and language now
// come first on the sign-in page, a new home speaks its country's language, and the first person gets a language the
// home uses.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const chrome = fs.readFileSync(path.join(__dirname, "../../household/web/chrome.js"), "utf8");
const core = fs.readFileSync(path.join(__dirname, "../../household/web/core.js"), "utf8");
const body = chrome.slice(chrome.indexOf("export async function choosePerson()"));

test("on a new home the country and languages come before the name boxes", () => {
  const country = body.indexOf('countryCard("login-currency", choosePerson), add,');
  assert.ok(country > 0, "country card, then the add-person form");
});

test("choosing a country while the home is new switches the page to that country's language", () => {
  assert.match(chrome, /const country = el\("select", \{ "data-country-control": "country", onchange: \(e\) => save\(\{ code: e\.target\.value \}, true, "country"\) \}/);
  assert.match(chrome, /followCountry && !home\.language_fixed && home\.main_language\) \{ setLang\(home\.main_language\); store\.set\("lang", home\.main_language\); drawChrome\(\)/);
  assert.doesNotMatch(chrome, /second_language: e\.target\.value \}, true\)/, "changing the second language leaves the page language alone");
});

test("a language the browser remembered from another home does not survive into a new one", () => {
  assert.match(core, /if \(!homeLanguages\(\)\.includes\(lang\)\) lang = home\.language_fixed && homeLanguages\(\)\.includes\("en"\) \? "en" : homeLanguages\(\)\[0\];/);
});

test("the first person is saved with a language the home uses", () => {
  assert.match(body, /language: homeLanguages\(\)\.includes\(lang\) \? lang : home\.main_language \|\| lang/);
});

test("a country or language menu keeps the focus after the card is drawn again", () => {
  assert.match(chrome, /await redraw\(\);\s*if \(control\) document\.querySelector\(`\[data-country-control="\$\{control\}"\]`\)\?\.focus\(\{ preventScroll: true \}\)/);
  for (const c of ["country", "money", "second"]) assert.ok(chrome.includes(`"data-country-control": "${c}"`), c);
});
