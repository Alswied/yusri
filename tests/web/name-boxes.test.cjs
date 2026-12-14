// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 10 Dec 2026: on a wrong scan he emptied the English box to correct the German one, and English never filled
// again, because emptying it counted as his own wording. A box only counts as typed while it holds text.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const scan = fs.readFileSync(path.join(__dirname, "../../household/web/pages/scan.js"), "utf8");

test("an emptied name box is not a person's wording, so the other box fills it again", () => {
  assert.match(scan, /l\.typed\.other = !!v\.trim\(\)/);
  assert.match(scan, /l\.typed\.name = !!mainInput\.value\.trim\(\)/);
  assert.doesNotMatch(scan, /l\.typed\.(other|name) = true/);
});
