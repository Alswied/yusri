// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 19 Dec 2026: choosing Other for a market in the shop opened the browser's own prompt() box, with the address in
// its title and an option to stop more boxes, in a style that is not the app's. It asks in the app's own modal now.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const src = fs.readFileSync(path.join(__dirname, "../../household/web/pages/shop.js"), "utf8");

test("a new market is asked for in the app's own box, not the browser's prompt()", () => {
  assert.doesNotMatch(src, /(^|[^\w.])prompt\(/m);
  const at = src.indexOf("m === NO_MARKET");
  assert.ok(at > 0, "the Other choice is still there");
  assert.match(src.slice(at, at + 900), /await modal\(/);
  assert.match(src.slice(at, at + 1400), /market_name_q/);
});
