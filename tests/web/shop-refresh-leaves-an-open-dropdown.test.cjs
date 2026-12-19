// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 19 Dec 2026: choosing a market in the shop, the list of markets vanished. The shop refreshes itself every 8
// seconds and redrew the whole list even when nothing had changed; a redraw closes an open dropdown.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const src = fs.readFileSync(path.join(__dirname, "../../household/web/pages/shop.js"), "utf8");
const refresh = src.slice(src.indexOf("async function refresh(fromTimer)"));

test("the timer redraws only what changed, and never while a select in the list has the focus", () => {
  assert.match(refresh, /const seen = JSON\.stringify\(\[v, waiting, offlineSince, shopMarket, shopSearch\]\)/);
  assert.match(refresh, /fromTimer === true && \(seen === drawn \|\| \(list\.contains\(document\.activeElement\) && document\.activeElement\.matches\("select"\)\)\)\) return/);
  assert.match(refresh, /drawn = seen;/, "what was drawn is remembered, or nothing is ever 'unchanged'");
  assert.ok(refresh.indexOf("drawn = seen") < refresh.indexOf("list.replaceChildren"), "decided before the list is touched");
});

test("a person's own action always redraws", () => {
  // only the timer passes `true`; every other caller passes nothing
  const callers = [...src.matchAll(/refresh\(([^)]*)\)/g)].map((m) => m[1]).filter((a) => a && a !== "fromTimer");
  assert.deepEqual([...new Set(callers)], ["true"], "only the 8-second timer asks for the careful refresh");
});
