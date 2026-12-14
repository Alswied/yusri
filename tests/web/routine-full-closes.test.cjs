// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 10 Dec 2026: with the routines card open full screen, its Routines link opened the page but the card stayed
// on top. Opening any page closes that dialog first.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const chrome = fs.readFileSync(path.join(__dirname, "../../household/web/chrome.js"), "utf8");

test("opening a page closes a full-screen routines card", () => {
  const start = chrome.indexOf("export function go(name) {");
  const body = chrome.slice(start, chrome.indexOf("\n}\n", start));
  assert.match(body, /dialog\.ui-routine-full-dialog\[open\]"\)\.forEach\(\(dialog\) => dialog\.close\(\)\)/);
});
