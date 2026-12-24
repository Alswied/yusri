// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 10 Dec 2026: the left bar's arrow sat at the right edge in the standard look but in the middle in every theme,
// because a theme sets the decoration to none. It is see-through and at the right edge in every look.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const css = fs.readFileSync(path.join(__dirname, "../../household/web/appearance.css"), "utf8");

test("the rail's arrow is see-through and at the right edge in every theme", () => {
  const tail = css.slice(css.lastIndexOf("The rail's arrow button stands at the foot"));
  assert.match(tail, /background:transparent; border-color:transparent; box-shadow:none;/);
  assert.match(tail, /@media \(min-width:1000px\) \{\s*html\[data-ui-style\] nav \.ui-rail-toggle\.ui-rail-toggle\.ui-rail-toggle \{ align-self:flex-end; margin-inline-end:-5px; \}/);
});
