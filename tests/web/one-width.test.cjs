// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 11 Dec 2026: on a wide screen Prices opened much wider than Purchases. Every page now has the same maximum
// width as Home, set in one place: no page, theme or look may set its own --content-max or wide-screen gutter.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const web = path.join(__dirname, "../../household/web");
const read = (name) => fs.readFileSync(path.join(web, name), "utf8");
const cssFiles = fs.readdirSync(web).filter((f) => f.endsWith(".css"));
const jsFiles = [...fs.readdirSync(web).filter((f) => f.endsWith(".js")),
  ...fs.readdirSync(path.join(web, "pages")).map((f) => "pages/" + f)];

test("--content-max is set once, for every page, as wide as Home", () => {
  const sets = cssFiles.flatMap((f) => [...read(f).matchAll(/--content-max\s*:\s*([^;]+);/g)].map((m) => [f, m[1].trim()]));
  assert.deepEqual(sets, [["style.css", "1420px"]]);
  assert.match(read("style.css"), /\nbody \{\n  --content-max:1420px;/);
  assert.match(read("style.css"), /main \{ max-width:var\(--content-max\); margin:0 auto;/);
});

test("on a wide screen every page has the same gutter, so the edges line up", () => {
  assert.match(read("style.css"), /@media \(min-width: 1000px\) \{ body \{ --content-gutter:20px; \} \}/);
  for (const f of cssFiles) {
    for (const m of read(f).matchAll(/([^{}\n]*)\{[^{}]*--content-gutter\s*:\s*([^;]+);/g)) {
      const [, selector, value] = m;
      // the page-wide default and the one wide-screen value; Home and Calendar keep their own narrower phone gutter
      const ok = (selector.trim() === "body" && ["16px", "20px"].includes(value.trim()))
        || (f === "appearance.css" && value.trim() === "12px");
      assert.ok(ok, `${f}: ${selector.trim()} sets --content-gutter:${value}`);
    }
  }
});

test("no page script sets its own width on main", () => {
  for (const f of jsFiles) assert.doesNotMatch(read(f), /content-max|main\.style\.(max)?[wW]idth/, f);
});
