// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 18 Dec 2026: with no routines due, Home's Routines card showed "Yusri's routines" as a second link under the
// text. The card's title already opens Routines, so the empty card has only the text.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const src = fs.readFileSync(path.join(__dirname, "../../household/web/pages/routines.js"), "utf8");

test("the empty Home routines card has no link of its own beside the title link", () => {
  const empty = src.split("\n").find((line) => line.includes("ui-home-routine-empty"));
  assert.ok(empty, "the empty card is still there");
  assert.doesNotMatch(src.slice(src.indexOf(empty), src.indexOf(empty) + 600), /routine_presets/);
  assert.match(src, /class:"ui-home-routine-title",onclick/);  // the title still opens Routines
});
