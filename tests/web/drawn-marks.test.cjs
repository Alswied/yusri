// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Signs are drawn, never typed: a typed star, heart or arrow looks different on every device (VD-26, VD-29).
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { plain } = require("./sources.cjs");
const { WEB, node } = require("./drawn.cjs");

const MARKS = /[←-⇿☀-➿⬀-⯿]/;
test("no page types a mark that should be drawn; only the pictures people choose for themselves may be emoji", () => {
  const files = [...fs.readdirSync(WEB).filter((f) => f.endsWith(".js")), ...fs.readdirSync(path.join(WEB, "pages")).map((f) => "pages/" + f)];
  const found = [];
  for (const f of files) {
    let src = fs.readFileSync(path.join(WEB, f), "utf8");
    if (f === "core.js") { const from = src.indexOf("const PERSON_ICON_GROUPS"); src = src.slice(0, from) + src.slice(src.indexOf("]];", from)); }  // their own picture
    if (f === "pages/extras.js") src = src.replace(/`  \*\*[^\n]*/g, "");  // the text for Home Assistant, shown outside Yusri
    src.split("\n").forEach((line, i) => { const code = line.replace(/\/\/ .*$|\/\*.*?\*\//g, ""); if (MARKS.test(code)) found.push(`${f}:${i + 1} ${code.trim().slice(0, 80)}`); });
  }
  assert.deepEqual(found, []);
});

test("stars are written as words or drawn, in every language", () => {
  for (const l of ["en", "de", "fr", "es", "ar"]) assert.doesNotMatch(fs.readFileSync(path.join(WEB, `i18n/${l}.js`), "utf8"), /[★⭐↪]|adds_up: ?"✓/, l);
});

function celebrate(effect, reduced) {
  const shown = [], timers = [], ctx = vm.createContext({ uiMotionQuery: { matches: reduced }, Math, setTimeout: (f, ms) => timers.push(ms), el: node,
    document: { createElementNS: (ns, tag) => node(tag, {}), documentElement: { dataset: {} }, body: { append: (n) => shown.push(n) }, querySelectorAll: () => [] } });
  vm.runInContext(plain(fs.readFileSync(path.join(WEB, "celebration.js"), "utf8")), ctx); ctx.celebrateRoutine(effect);
  return { box: shown[0], timers, ctx };
}
test("every celebration is drawn, as many pieces, as large and as long as before (VD-26)", () => {
  const before = { stars: [30, 25], fireworks: [64, 15], balloons: [14, 42], confetti: [90, 7], hearts: [28, 28], snow: [54, 12], bubbles: [26, 20], petals: [40, 20], sparkles: [36, 14] };
  for (const [effect, [count, least]] of Object.entries(before)) {
    const { box, timers } = celebrate(effect, false), pieces = box.all("routine-celebration-piece");
    assert.equal(pieces.length, count, effect); assert.deepEqual(timers, [4300]);
    assert.ok(pieces.every((p) => Number(/--size:([\d.]+)px/.exec(p.attrs.style)[1]) >= least), `${effect} is not smaller`);
    assert.ok(pieces.every((p) => p.words === ""), `${effect} types nothing`);
    if (!["balloons", "confetti", "bubbles"].includes(effect)) assert.ok(pieces.every((p) => p.one("path").attrs.d.length > 20), effect);
  }
  assert.match(fs.readFileSync(path.join(WEB, "style.css"), "utf8"), /animation:routine-celebration-float 3\.2s/);
});

test("with less motion nothing flies and nothing shows, as before", () => {
  for (const effect of ["stars", "balloons", "snow"]) assert.equal(celebrate(effect, true).box, undefined);
});
test("a blossom has round petals and an open middle, so it reads as a flower and not as an asterisk", () => {
  const js = fs.readFileSync(path.join(__dirname, "../../household/web/celebration.js"), "utf8");
  for (const petals of [5, 6, 8]) {
    const [outline, middle] = js.match(new RegExp(`blossom${petals}:"([^"]*)"`))[1].split("Z").filter(Boolean);
    assert.equal(outline.split("A").length - 1, petals, "one round arc a petal"); assert.ok(middle.startsWith("M12 "), "and the hole");
  }
});
