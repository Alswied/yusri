// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 10 Dec 2026: on a saved receipt the lines could not be tapped, so a misread name could not be fixed where it
// was seen. A tap on a line opens the correction at that line.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const purchases = fs.readFileSync(path.join(__dirname, "../../household/web/pages/purchases.js"), "utf8");
const stats = fs.readFileSync(path.join(__dirname, "../../household/web/pages/stats.js"), "utf8");

test("a receipt's line opens the correction at that line", () => {
  assert.match(purchases, /r\.lines\.map\(\(l\) => el\("div", \{ class: "item", role: "button", tabindex: 0, onclick: \(\) => correctReceipt\(r, l\.id\) \}/);
  assert.match(stats, /export async function correctReceipt\(r, lineId = null\)/);
  assert.match(stats, /findIndex\(\(l\) => l\.purchase_id === lineId\)/);
});
