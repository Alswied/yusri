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

// Hadi, 19 Dec 2026: the market box was far wider than "Lidl" or "Bizim". It is sized to the market it shows.
test("the market box is as wide as the chosen market, not a fixed width", () => {
  assert.match(src, /function fitToChosen\(sel\)/);
  assert.match(src, /box\.append\(sel\); fitToChosen\(sel\);/);
  const css = fs.readFileSync(path.join(__dirname, "../../household/web/style.css"), "utf8");
  assert.doesNotMatch(css, /\.market-at \{ flex:0 1 8\.5em;/);
  assert.match(css, /\.market-at \{ flex:0 1 auto; max-width:11em;/);
  assert.match(css, /\.market-pick \{[^}]*width:auto; max-width:100%;/);
});

// Hadi, 19 Dec 2026, from a screenshot: "ROSSMANN" showed as "ROSSMANI", "JET" as "JE". The first version measured the
// text on a canvas, which knew neither the loaded font nor the letter spacing. It is measured with a real span, with
// the box's own padding, border and arrow added, and again when the fonts have arrived.
test("the market box is measured in the page, with room for its padding and arrow", () => {
  const at = src.indexOf("function fitToChosen(sel)");
  const body = src.slice(at, src.indexOf("async function pickMarket"));
  assert.doesNotMatch(body, /measureText|createElement\("canvas"\)/, "no canvas measuring");
  assert.match(body, /getBoundingClientRect\(\)\.width/);
  assert.match(body, /paddingLeft[\s\S]*paddingRight[\s\S]*borderLeftWidth[\s\S]*borderRightWidth/);
  assert.match(body, /letter-spacing[\s\S]*text-transform/);
  assert.match(body, /document\.fonts\?\.ready\.then\(fit\)/, "measured again once the fonts are in");
});
