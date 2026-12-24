// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
//
// The page's files are ES modules (T-7). That removes the old silent rule - any file could use any name an earlier
// file happened to declare - but it brings rules of its own, and all three fail quietly in a browser rather than
// loudly: a name used but not imported is simply not there, a name imported but not exported stops the whole page
// from loading, and an imported name cannot be assigned to (it throws only at the moment of the assignment, which
// may be a tab nobody opened today). This is the ratchet for all three.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { map, order, bare, declared, outsideBrackets } = require("../../scripts/web_deps.cjs");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const read = (f) => fs.readFileSync(path.join(WEB, f), "utf8");
const files = order();

/** What a file brings in: name to the file it comes from. */
function imports(src, from) {
  const taken = {};
  for (const m of src.matchAll(/^import \{ ([^}]*) \} from "([^"]+)";$/gm)) {
    const home = path.normalize(path.join(path.dirname(from), m[2])).replace(/\\/g, "/");
    for (const n of m[1].split(",").map((x) => x.trim())) taken[n] = home;
  }
  return taken;
}

/** What a file lets other files have. */
function exported(src) {
  const names = new Set();
  for (const m of src.matchAll(/^export\s+(?:async\s+)?(?:function|class)\s+([A-Za-z_$][\w$]*)/gm)) names.add(m[1]);
  // several on one line: export let live = null, nextLive = null;
  for (const m of src.matchAll(/^export\s+(?:const|let|var)\s+(.*)$/gm))
    for (const part of outsideBrackets(m[1])) {
      const n = part.trim().match(/^([A-Za-z_$][\w$]*)\s*(=|$)/);
      if (n) names.add(n[1]);
    }
  return names;
}

test("index.html loads the one entry file and nothing else", () => {
  const html = fs.readFileSync(path.join(WEB, "index.html"), "utf8");
  const tags = [...html.matchAll(/<script\b[^>]*>/g)].map((m) => m[0]);
  assert.deepEqual(tags, ['<script type="module" src="main.js">'],
    "the page's files are modules: index.html loads main.js, which says itself what it brings in");
});

test("main.js brings in every file of the page", () => {
  const main = read("main.js");
  const brought = [...main.matchAll(/^import (?:\{[^}]*\} from )?"\.\/([^"]+)";$/gm)].map((m) => m[1]);
  const all = fs.readdirSync(WEB, { recursive: true }).filter((f) => String(f).endsWith(".js"))
    .map((f) => String(f).replace(/\\/g, "/")).filter((f) => f !== "main.js" && f !== "sw.js").sort();
  assert.deepEqual([...brought].sort(), all,
    "a file of the page is not brought in by main.js (or one it names is gone): the browser would never load it");
});

test("every name a file takes from another file is imported from that file", () => {
  const now = map(), missing = [];
  for (const f of files) {
    const taken = imports(read(f), f);
    for (const [home, names] of Object.entries(now.needs[f] || {}))
      for (const n of names) {
        if (!(n in taken)) missing.push(`${f} uses ${n} from ${home} without importing it`);
        else if (taken[n] !== home) missing.push(`${f} imports ${n} from ${taken[n]}, but it belongs to ${home}`);
      }
  }
  assert.deepEqual(missing, [], "a file uses a name it never imported: in the browser that name is simply not there");
});

test("every name a file imports is exported where it comes from", () => {
  const gives = {};
  for (const f of files) gives[f] = exported(read(f));
  const gaps = [];
  for (const f of files)
    for (const [n, home] of Object.entries(imports(read(f), f))) {
      if (!gives[home]) gaps.push(`${f} imports from ${home}, which is not a file of the page`);
      else if (!gives[home].has(n)) gaps.push(`${f} imports ${n} from ${home}, which does not export it`);
    }
  assert.deepEqual(gaps, [], "one missing export stops the whole page from loading, on every tab");
});

// Assignments looked at one by one: the name is also a local of the file, declared on another line inside the same
// function, so the assignment writes that local and not the imported name. Each is named here rather than the check
// being loosened, because every other such line really would throw in the browser.
const OWN_LOCAL = ["pages/kids.js:72 assigns to page, which it imports from chrome.js"];

test("no file assigns to a name it imported", () => {
  const wrong = [];
  for (const f of files) {
    const src = read(f), taken = imports(src, f), blank = bare(src).split("\n");
    blank.forEach((line, i) => {
      // A name the line itself declares is a new name of its own that only hides the imported one inside that
      // function (`const soon = …` on Home). Without this the check would call every such line a fault and so be
      // switched off by whoever next turned the noise down.
      const own = new Set();
      const decl = line.trim().match(/^(?:const|let|var)\s+(.*)$/);
      if (decl) for (const part of outsideBrackets(decl[1])) {
        const n = part.trim().match(/^([A-Za-z_$][\w$]*)/);
        if (n) own.add(n[1]);
      }
      for (const m of line.matchAll(/(^|[^.\w$?])([A-Za-z_$][\w$]*)\s*(=[^=>]|\+\+|--|\|\|=|\?\?=|\+=|-=)/g))
        if (m[2] in taken && !own.has(m[2])) wrong.push(`${f}:${i + 1} assigns to ${m[2]}, which it imports from ${taken[m[2]]}`);
    });
  }
  assert.deepEqual(wrong.filter((w) => !OWN_LOCAL.includes(w)), [],
    "an imported name is read-only: assigning to it throws when that line runs. Ask the file that owns it instead "
    + "(it has a setX for each such name)");
});

// `[i, people] = await …` assigns to an imported name too, and the check above looks for `name =` alone. It kept every
// contract from opening ("Something went wrong") until 23 Dec 2026. Only the names these lines declare themselves are free.
test("no file assigns to a name it imported inside [a, b] = or ({ a, b } =", () => {
  const wrong = [];
  for (const f of files) {
    const src = read(f), taken = imports(src, f), blank = bare(src);
    for (const m of blank.matchAll(/(?:^|[;{(\n])[ \t]*(\[[^\[\]=;]*\]|\(\{[^{}=;]*\}) = /g)) {
      const names = m[1].match(/[A-Za-z_$][\w$]*(?=\s*[,\]}])/g) || [];
      const before = blank.slice(blank.lastIndexOf("\n}", m.index) + 1, m.index);  // the function it stands in, so far
      for (const n of names) if (n in taken && !new RegExp(`\\b(?:let|var)\\s[^;]*\\b${n}\\b`).test(before)) wrong.push(`${f}: ${n}`);
    }
  }
  assert.deepEqual(wrong, [], "ask the file that owns it instead (setPeople)");
});

test("the file that owns a name is the only one that declares it", () => {
  const twice = {};
  for (const f of files) for (const n of declared(bare(read(f)))) (twice[n] ||= []).push(f);
  const clashes = Object.fromEntries(Object.entries(twice).filter(([, where]) => where.length > 1));
  assert.deepEqual(clashes, {}, "two files declare the same name, so the imports cannot say which is meant");
});
