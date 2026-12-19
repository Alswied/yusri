// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 19 Dec 2026: choosing a font, device mode or decoration made the menu vanish, show "saved" and come back,
// because the whole appearance card was drawn again. A menu now applies its choice in place.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const src = fs.readFileSync(path.join(__dirname, "../../household/web/appearance.js"), "utf8");

test("a menu in the appearance card applies its choice without drawing the card again", () => {
  assert.match(src, /const change = \(patch, reset = false, inPlace = false\) => \{\s*if \(inPlace\) \{ const saved = setAppearance\(patch\); toast\([^;]*\); return; \}/);
  assert.match(src, /onchange:\(e\) => change\(\{ \[key\]:e\.target\.value \}, false, true\)/);
});

test("buttons that change what other controls show still draw the card again", () => {
  assert.match(src, /onclick:\(\) => change\(\{ scheme:name \}\)/);
  assert.match(src, /onclick:\(\) => change\(\{ theme:name \|\| undefined \}\)/);
  assert.match(src, /change\(\{\},true\)/);
});
