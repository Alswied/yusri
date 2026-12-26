// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// A tick on Home drew its cards anew, and while they were measured the grid was nearly empty: the browser pulled a scrolled page up to the top
// (Hadi, 25 December 2026, seen on a Mac). The grid keeps its height until every card has its place.
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { plain } = require("./sources.cjs");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const source = plain(fs.readFileSync(path.join(WEB, "schedule-ui.js"), "utf8"));
const from = source.indexOf("function fitBoardLayout("), body = source.slice(from, source.indexOf("\n}\n", from) + 3);

test("the board keeps its height while its cards are measured, and lets go of it afterwards", () => {
  const held = [];
  const grid = { offsetHeight: 800, style: { minHeight: "" }, classList: { toggle() { held.push(grid.style.minHeight); } } };
  grid.children = [1, 2, 3].map(() => ({ style: {}, getBoundingClientRect: () => { held.push(grid.style.minHeight); return { height: 88 }; } }));
  const nothing = () => {};
  const ctx = vm.createContext({ $: () => ({}), ResizeObserver: class { observe() {} disconnect() {} }, getComputedStyle: () => ({ gridTemplateColumns: "1fr 1fr" }),
    requestAnimationFrame: nothing, cancelAnimationFrame: nothing, window: { addEventListener: nothing, removeEventListener: nothing }, setStopBoardLayout: nothing, Math });
  vm.runInContext(`${body}; this.fit = fitBoardLayout;`, ctx);
  ctx.fit({ querySelectorAll: () => [grid] });
  assert.deepEqual(held, ["800px", "800px", "800px", "800px"]);
  assert.equal(grid.style.minHeight, "");
  assert.equal(grid.children[0].style.gridRowEnd, "span 100");
});

test("a button with a border is tinted under the mouse and gets no filter, which cut its lower edge off", () => {
  const css = fs.readFileSync(path.join(WEB, "appearance.css"), "utf8");
  assert.match(css, /button:is\(\.secondary,\.danger,\.chip\):not\(:disabled\):hover \{ filter:none; box-shadow:inset/);
});
