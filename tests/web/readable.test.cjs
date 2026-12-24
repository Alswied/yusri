// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Readable in every look (VD-05 to 10, 16, 20, 31 to 33, 38) and the Next card's words clear of its picture. What needs a
// real browser (the picture, the typeface that draws a line) was measured there; these keep the rules from slipping back.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const read = (f) => fs.readFileSync(path.join(WEB, f), "utf8");
const bare = (css) => css.replace(/\/\*[\s\S]*?\*\//g, "");
const look = bare(read("appearance.css")), style = bare(read("style.css")), js = read("appearance.js");
const rules = (css) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => [m[1].trim(), m[2]]);
const lum = (hex) => { const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)); return .2126 * r + .7152 * g + .0722 * b; };
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };

test("small text reaches 4.5 on the card in every theme, and on the page wherever the page is light", () => {
  const themes = [...js.matchAll(/^ {2}(\w+):\{ folder:[\s\S]*?colors:\{bg:"(#\w+)",card:"(#\w+)",ink:"(#\w+)",soft:"(#\w+)"/gm)];
  assert.equal(themes.length, 7);
  for (const [, name, bg, card, , soft] of themes) {
    assert.ok(contrast(soft, card) >= 4.5, `${name} on the card: ${contrast(soft, card)}`);
    if (name !== "lanterns") assert.ok(contrast(soft, bg) >= 4.5, `${name} on the page: ${contrast(soft, bg)}`);  // Lanterns writes on its dark page in cream
  }
});

test("the open page in the menu stays readable in burgundy", () => {
  const dark = rules(look).find(([s, b]) => s === "html[data-ui-style][data-mode=dark]" && b.includes("--family-nav-active"))[1];
  const light = rules(look).find(([s, b]) => s === "html[data-ui-style]" && b.includes("--family-nav-active"))[1];
  const of = (body, name) => new RegExp(`${name}:([^;]+);`).exec(body)[1];
  for (const [mode, body] of [["light", light], ["dark", dark]]) {
    const tones = of(body, "--family-nav-active").match(/#[0-9a-f]{6}\b/gi);
    for (const hex of tones) {
      assert.ok(contrast(hex, of(body, "--family-nav-active-ink")) >= 4.5, `${mode} ${hex}`);
      const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
      assert.ok(r - Math.max(g, b) >= 25, `${mode} ${hex}: the highlight keeps the palette's burgundy, never grey (Hadi's rule)`);
    }
  }
  assert.equal(of(light, "--family-hero"), "var(--card)");  // the Next card is a plain card; calm-look.test.cjs measures the words on it
});

test("no size in either style sheet is under 11px", () => {
  for (const [name, css] of [["appearance.css", look], ["style.css", style]])
    for (const [selector, body] of rules(css)) for (const m of body.matchAll(/(?:^|;)\s*font(?:-size)?:([^;]+)/g)) {
      const sizes = [...m[1].matchAll(/(?<![\w.])(\d+(?:\.\d+)?)px/g)].map((x) => +x[1]).filter((n) => n > 4);  // calc(1vw + 3px) is no size of its own
      for (const n of sizes) assert.ok(n >= 11, `${name}: ${selector.slice(0, 80)} ${m[1].trim()}`);
    }
});

test("charts keep to the palette, and a bar's rule names each browser part once, or the browser drops it", () => {
  assert.doesNotMatch(style, /#7fd4ff|#ffd08a/i);
  assert.match(style, /\.bar-fill \{[^}]*background:var\(--series-1\);/);
  assert.doesNotMatch(look + style, /(::-(?:webkit|moz)-[\w-]+)\1/);
});

test("the arrow of a drop-down list takes the look's soft colour, and no rule wipes it out", () => {
  assert.match(js, /"--chev":dropArrow\(palette\.soft\)/);
  for (const [selector, body] of rules(look)) if (/(^|[\s,(])select\b/.test(selector) && !/:hover|data-ui-calendar/.test(selector))
    assert.ok(!/(^|;|\s)background:/.test(body) || body.includes("var(--chev)"), `${selector}: background: also removes the arrow; use background-color`);
});

test("a box you type in shows it with the brand colour", () => {
  assert.match(look, /:is\(input:not\(\[type=checkbox\]\):not\(\[type=radio\]\),select,textarea\):focus \{ border-color:var\(--brand\) !important; \}/);
});

test("Arabic: joined letters are not pulled apart, one typeface draws the whole line, and shapes are turned over", () => {
  assert.match(look, /html\[lang=ar\] \* \{ letter-spacing:0 !important; \}/);
  const [, body] = rules(look).find(([s]) => s === "html[lang=ar]");
  const stacks = [...body.matchAll(/--ui-(?:heading|body)-font:([^;]+) !important/g)].map((m) => m[1]);
  assert.equal(stacks.length, 2); assert.equal(stacks[0], stacks[1], "one font per page");
  assert.match(look, /html\[dir="rtl"\] \.ui-reward-marker \{ transform:translate\(50%,-50%\); \}/);
  assert.match(look, /html\[dir=rtl\] \{ --flow:250deg; --start:100%; --end:0%; \}/);
  for (const m of look.matchAll(/--family-(?:hero|surface):([^;]+);/g)) assert.doesNotMatch(m[1], /gradient\((?:ellipse at (?:0|100)%|11\d+deg)/, m[1]);
});

test("a device set to more contrast gets stronger lines and small text closer to the ink", () => {
  const more = look.slice(look.indexOf("@media (prefers-contrast:more)"));
  assert.match(more, /--line:color-mix\(in srgb,var\(--ink\) 55%,var\(--card\)\) !important/);
  assert.match(more, /--soft:color-mix\(in srgb,var\(--ink\) 70%,var\(--soft-plain\)\) !important/);
  assert.match(js, /"--soft-plain":palette\.soft/);
});

test("on the shopping list the market gives way, so a row never grows wider than the phone", () => {
  assert.match(style, /\.item\.shop \.shop-controls \{[^}]*min-width:0;/);
});

test("the Next card's words keep their room, and the picture is never seen cut off: it thins out behind them (Hadi, 24 Dec 2026)", () => {
  // Strong enough to stand over every later padding of the button: on a computer a plain one let a long title run into the picture.
  assert.match(look, /html \.card\.ui-family-hero > \.ui-family-hero-button \{ padding-inline-end:calc\(var\(--hero-art\) \+ 10px\); \}/);
  for (const [selector, body] of rules(look)) if (/\.ui-family-hero[\w.-]*::(?:before|after)/.test(selector) && !selector.includes("nav::after")) {
    for (const m of body.matchAll(/(?:^|;)\s*width:([^;]+)/g)) assert.equal(m[1].trim(), "var(--hero-reach)", selector);
    for (const m of body.matchAll(/mask-image:linear-gradient\(([^;]+)\);/g)) assert.match(m[1], /^to (?:right|left),var\(--hero-fade\)$/, selector);
  }
  assert.match(look, /--hero-reach:min\(100%,calc\(var\(--hero-art\) \* 1\.8\)\)/);
  // Behind the words, which end 1 / 1.8 of the way from the card's end, about a third of the picture's strength at most (measured: 6 and more in every look).
  const fades = [...look.matchAll(/--hero-fade:([^;]+);/g)].map((m) => m[1]); assert.equal(fades.length, 3);
  for (const fade of fades) {
    const stops = [...fade.matchAll(/(transparent|#000|rgb\(0 0 0 \/ (\.\d+)\)) (\d+)%/g)].map((m) => [+m[3], m[1] === "transparent" ? 0 : m[1] === "#000" ? 1 : +m[2]]), at = 100 * (1 - 1 / 1.8) - 2;
    const next = stops.findIndex(([x]) => x > at), [x0, a0] = stops[next - 1], [x1, a1] = stops[next], there = a0 + (a1 - a0) * (at - x0) / (x1 - x0);
    assert.equal(stops[0][1], 0, "it begins at nothing"); assert.ok(there <= .35, `${fade}: ${there}`);
  }
});

test("the Next card's picture has the card's full height in every theme, and a phone shows one whole figure of it (W2)", () => {
  const themes = [...js.matchAll(/^ {2}(\w+):\{ folder:/gm)].map((m) => m[1]);
  for (const name of themes) assert.match(look, new RegExp(`--hero-focus:\\.\\d+; --th-hero:url\\("themes/${name}/hero\\.webp"\\)`), name);
  let sizes = 0;
  for (const [selector, body] of rules(look)) if (/\.ui-family-hero[\w.-]*::(?:before|after)/.test(selector) && !selector.includes("nav::after")) {
    assert.doesNotMatch(body, /\/ ?(?:contain|cover)\b|background-size:(?:contain|cover)/, `${selector}: a picture fitted to its narrow place becomes a stamp`);
    for (const m of body.matchAll(/(?:\/ ?|background-size:)auto (\d+)%/g)) { sizes += 1; assert.ok(+m[1] >= 100, selector); }
  }
  assert.ok(sizes >= 3);
});
