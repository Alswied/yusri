// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 10 Dec 2026: on the iPhone the routine cards lost their right border while the list scrolled. The list keeps
// a little room inside its scrolling edge so no border sits on it.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const css = fs.readFileSync(path.join(__dirname, "../../household/web/appearance.css"), "utf8");

test("the routine list keeps room inside its scrolling edge for the cards' borders", () => {
  assert.match(css, /\.ui-home-routine-list\.ui-home-routine-list \{ padding:3px; margin:-3px; \}/);
});
