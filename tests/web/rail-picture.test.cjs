// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The side bar's picture never lies behind a menu word or the ‹ arrow (Hadi, 23 Dec 2026). Runs the real placeRailArt().
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");

const web = (...p) => path.join(__dirname, "../../household/web", ...p);
const js = plain(fs.readFileSync(web("chrome.js"), "utf8")), css = plain(fs.readFileSync(web("appearance.css"), "utf8"));
const code = js.slice(js.indexOf("function placeRailArt()"), js.indexOf("function fitRail()"));
function place({ height, entries, ratio, most = "", width = 150, wide = true }) {
  const set = {}, foot = 11 + height - 18 - 34, listTop = 11 + 15 + 66;
  const rail = { top: 11, bottom: 11 + height, width };
  const nav = { getBoundingClientRect: () => rail, style: { setProperty: (k, v) => { set[k] = parseFloat(v); } }, querySelector: (q) => (q === ".ui-rail-pages" ? { scrollHeight: entries * 53 - 4, getBoundingClientRect: () => ({ top: listTop }) } : { getBoundingClientRect: () => ({ top: foot }) }) };
  const ctx = vm.createContext({ $: () => nav, SIDE_MENU: "", matchMedia: () => ({ matches: wide }), parseFloat, Math, getComputedStyle: () => ({ getPropertyValue: (k) => (k === "--th-sidebar-h" ? most : String(ratio)) }) });
  vm.runInContext(code.replace(/export\s*$/, "") + ";placeRailArt();", ctx);
  return { art: set["--rail-art"], top: rail.bottom - set["--rail-art-foot"] - set["--rail-art"], foot: rail.bottom - set["--rail-art-foot"], last: listTop + entries * 53 - 4, arrow: foot, set };
}

test("whatever the window and the menu, the picture stands between the last entry and the arrow, or is not there", () => {
  let shown = 0, left = 0;
  for (const ratio of [1.189, 1.503, .904, .42, .343, .961, .543]) for (let height = 640; height <= 1400; height += 20) for (let entries = 4; entries <= 13; entries += 1) {
    const r = place({ height, entries, ratio, most: "260px" }), proper = Math.min(260, 150 * ratio);
    assert.ok(r.foot <= r.arrow, "never behind the arrow");
    if (r.art) { shown += 1; assert.ok(r.top >= r.last + 12, `${height} ${entries}: ${r.top} over ${r.last}`); assert.ok(r.art >= Math.floor(proper * .6) && r.art <= proper, "neither a stamp nor larger than it should be"); } else left += 1;
  }
  assert.ok(shown > 300 && left > 300, `${shown} ${left}`);
});

test("a look without a picture, and a phone, have none", () => {
  assert.equal(place({ height: 900, entries: 5, ratio: "" }).art, 0); assert.deepEqual(place({ height: 900, entries: 5, ratio: 1, wide: false }).set, {});
});

test("every theme tells the true shape of its picture", () => {
  const shapes = [...css.matchAll(/--th-sidebar:url\("(themes\/\w+\/sidebar\.webp)"\); --th-sidebar-ratio:([\d.]+);/g)]; assert.equal(shapes.length, 5);
  assert.match(css, /themes\/lanterns\/hero\.webp"\); --th-sidebar:none;/, "nor has Lanterns (Hadi, 26 Dec 2026)");
  assert.match(css, /themes\/snow\/hero\.webp"\); --th-sidebar:none;/, "Snow has none: the page behind it is full of trees (Hadi, 24 Dec 2026)");
  for (const [, file, ratio] of shapes) { const b = fs.readFileSync(web(file)), kind = b.toString("latin1", 12, 16); assert.ok(["VP8X", "VP8 ", "VP8L"].includes(kind), kind);
    const [w, h] = kind === "VP8X" ? [1 + b.readUIntLE(24, 3), 1 + b.readUIntLE(27, 3)] : kind === "VP8 " ? [b.readUInt16LE(26) & 16383, b.readUInt16LE(28) & 16383] : [1 + (b.readUInt32LE(21) & 16383), 1 + ((b.readUInt32LE(21) >> 14) & 16383)];
    assert.ok(Math.abs(h / w - ratio) < .01, `${file}: ${h / w}`); }
});
