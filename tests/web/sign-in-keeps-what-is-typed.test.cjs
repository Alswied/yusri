// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 19 Dec 2026: on the first sign-in page, changing the country or the second language redraws the page and the
// full name and nickname typed so far were gone, every time. The words are kept in a draft and put back.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const src = fs.readFileSync(path.join(__dirname, "../../household/web/chrome.js"), "utf8");
const body = src.slice(src.indexOf("export async function choosePerson()"));

test("the name and nickname survive the redraw that a country or language change causes", () => {
  assert.match(src, /const loginDraft = \{ name: "", nickname: "" \};/);
  assert.match(body, /name\.value = loginDraft\.name; nickname\.value = loginDraft\.nickname;/);
  assert.match(body, /name\.oninput = \(\) => \{ loginDraft\.name = name\.value;/);
  assert.match(body, /nickname\.oninput = \(\) => \{ loginDraft\.nickname = nickname\.value;/);
  assert.match(body, /countryCard\("login-currency", choosePerson\)/, "the redraw that used to lose them is still how the card refreshes");
});

test("a person who was added starts the next form empty", () => {
  assert.match(body, /loginDraft\.name = loginDraft\.nickname = "";/);
});
