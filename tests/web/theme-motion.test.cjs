// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Falling snow and the glow of the lanterns (Hadi, 23 Dec 2026). Runs the real theme-motion.js on a small made-up page.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");

const web = (...p) => path.join(__dirname, "../../household/web", ...p);
const js = plain(fs.readFileSync(web("theme-motion.js"), "utf8")), css = plain(fs.readFileSync(web("appearance.css"), "utf8")).replace(/\/\*[\s\S]*?\*\//g, "");

function page(width = 1180, height = 820) {
  const on = {}, timers = [], node = () => { const n = { values: {}, kids: [], heard: {}, still: null, gone: false }; return Object.assign(n, { style: { setProperty: (k, v) => { n.values[k] = v; } }, setAttribute() {}, append: (k) => n.kids.push(k), addEventListener: (k, f) => { n.heard[k] = f; }, remove: () => { n.gone = true; }, classList: { toggle: (c, v) => { n.still = v; } } }); };
  const body = { first: [], prepend: (n) => body.first.push(n) }, root = { dataset: {} };
  const ctx = vm.createContext({ Math, Object, innerWidth: width, innerHeight: height, document: { hidden: false, body, documentElement: root, createElement: node, addEventListener: (k, f) => { on[k] = f; } }, window: { addEventListener: (k, f) => { on[k] = f; } }, setTimeout: (f, ms) => { timers.push([f, ms]); return timers.length; }, clearTimeout: (n) => { if (n) timers[n - 1] = null; } });
  vm.runInContext(js + ";Object.assign(globalThis, { themeMotion, flakesFor, dress, dressFront, frontFlakesFor, frontFoot, GLOW });", ctx);
  return { ctx, body, root, on, timers, layer: () => body.first.at(-1), flakes: () => body.first.at(-1).kids.flatMap((wind) => wind.kids) };
}

test("snow is one layer behind everything, with few enough flakes for a phone and an old tablet, and goes with the theme", () => {
  const p = page(); p.ctx.themeMotion("snow");
  assert.equal(p.body.first.length, 1); assert.equal(p.layer().kids.length, 6, "six breaths of wind"); assert.equal(new Set(p.layer().kids.map((w) => w.values["--sway"])).size, 6); const many = p.flakes().length; assert.ok(many >= 55 && many <= 72, String(many));
  p.ctx.themeMotion("snow"); assert.equal(p.body.first.length, 1, "applying the look again does not start it anew");
  p.ctx.themeMotion("lanterns"); assert.equal(p.layer().gone, true);
  assert.equal(p.ctx.flakesFor(375, 812), 36); assert.equal(p.ctx.flakesFor(3840, 2160), 72, "a big screen does not cost more than that");
});

test("the flakes differ: five shapes, many sizes and speeds, near ones faster, and none falls twice in the same place", () => {
  const p = page(), seen = []; for (let i = 0; i < 400; i += 1) { const v = {}; p.ctx.dress({ setProperty: (k, x) => { v[k] = x; } }); seen.push(v); }
  const shapes = new Set(seen.map((v) => v["--flake"])); assert.equal(shapes.size, 5, "the five Hadi chose"); assert.deepEqual(fs.readdirSync(web("themes/snow")).filter((f) => f.startsWith("flake-")).length, 5, "no other flake is left");
  for (const s of shapes) assert.ok(fs.existsSync(web(/"(.+)"/.exec(s)[1])), s);
  for (const k of ["--size", "--fall", "--at", "--drift", "--turn"]) assert.ok(new Set(seen.map((v) => v[k])).size > 60, k);
  const by = [...seen].sort((a, b) => parseFloat(a["--size"]) - parseFloat(b["--size"])), mean = (l) => l.reduce((s, v) => s + parseFloat(v["--fall"]), 0) / l.length;
  assert.ok(mean(by.slice(-80)) < mean(by.slice(0, 80)) - 6, "a near flake falls faster than a far one");
  assert.ok(parseFloat(by[0]["--size"]) >= 11 && parseFloat(by.at(-1)["--size"]) <= 28);
  p.ctx.themeMotion("snow"); const flake = p.flakes()[0], was = flake.values["--at"];
  p.layer().heard.animationiteration({ animationName: "snow-sway", target: flake }); assert.equal(flake.values["--at"], was);
  p.layer().heard.animationiteration({ animationName: "snow-fall", target: flake }); assert.notEqual(flake.values["--at"], was);
});

test("it falls on and on behind the cards, moves nothing the browser must paint, and rests when nobody looks", () => {
  assert.match(css, /\.snowfall \{ position:fixed; inset:0; z-index:-1; overflow:hidden; pointer-events:none; contain:strict; \}/);
  assert.match(css, /will-change:translate,rotate; animation:snow-fall var\(--fall\) linear var\(--late\) infinite;/);
  for (const m of css.matchAll(/@keyframes snow-[\w-]+ \{((?:[^{}]*\{[^{}]*\})+)/g)) for (const d of m[1].matchAll(/([a-z-]+):/g)) assert.ok(["translate", "transform", "rotate"].includes(d[1]), d[1]);
  assert.doesNotMatch(css, /flake-big|snow-falling|\[data-ui-theme=snow\] header::after/, "the old snow in front of every card is gone");
  assert.match(css, /\[data-ui-theme=snow\] :is\(header,nav\) \{ backdrop-filter:none;/);
  const p = page(); p.ctx.themeMotion("snow"); p.ctx.document.hidden = true; p.on.visibilitychange(); assert.equal(p.layer().still, true); p.ctx.document.hidden = false; p.on.visibilitychange(); assert.equal(p.layer().still, false);
  assert.match(css, /\.snowfall\.is-still :is\(b,i\) \{ animation-play-state:paused; \}/);
});

test("Reduce Motion: the flakes stand still in the air; the sign-in page has none", () => {
  assert.match(css, /html\[data-ui-motion=reduced\] \.snowfall i \{ translate:0 var\(--rest\);/);
  assert.match(css, /@media \(prefers-reduced-motion:reduce\) \{ \.snowfall i \{ translate:0 var\(--rest\);/);
  assert.match(css, /body:has\(header\.ui-login-header\) \.snowfall \{ display:none; \}/);
});

test("the lanterns glow about 20 seconds when Yusri opens, then stay softly lit, and nothing starts it again", () => {
  const p = page(); p.ctx.themeMotion("lanterns"); assert.equal(p.root.dataset.uiGlow, "on"); assert.equal(p.body.first.length, 0, "no snow");
  const [end, ms] = p.timers.at(-1); assert.ok(ms >= 20000 && ms <= 22000, String(ms));
  const before = p.timers.length; p.ctx.themeMotion("lanterns"); assert.equal(p.timers.length, before, "another change of the look does not start it anew");
  end(); assert.ok(!("uiGlow" in p.root.dataset)); p.ctx.themeMotion("lanterns"); assert.ok(!("uiGlow" in p.root.dataset));
  p.ctx.themeMotion(null); p.ctx.themeMotion("lanterns"); assert.equal(p.root.dataset.uiGlow, "on", "chosen again, it glows again");
  p.ctx.themeMotion(null); assert.ok(!("uiGlow" in p.root.dataset));
  const runs = [...css.matchAll(/animation:lantern-glow[\w-]* (\d+)s ease-in-out (\w+);/g)]; assert.equal(runs.length, 2); for (const [, s, n] of runs) assert.equal(s * n, 20);
  assert.match(css, /@media \(prefers-reduced-motion:no-preference\) \{\s*html\[data-ui-glow\][^{]*:not\(\[data-ui-motion=reduced\]\) body::after/);
  assert.match(css, /@keyframes lantern-glow \{ 45% \{ opacity:1; \} 60% \{ opacity:\.85; \} \}/, "a round begins and ends at the light they keep");
});

test("a keyboard or a browser bar that takes height leaves the falling snow alone; another width starts it anew", () => {
  const p = page(1180, 820); p.ctx.themeMotion("snow"); const layer = p.layer(), resize = () => { p.on.resize(); p.timers.at(-1)[0](); };
  p.ctx.innerHeight = 420; resize(); assert.equal(p.layer(), layer); assert.equal(layer.gone, false); p.ctx.themeMotion("snow"); assert.equal(p.layer(), layer, "nor does applying the look");
  p.ctx.innerWidth = 820; p.ctx.innerHeight = 1180; resize(); assert.equal(layer.gone, true); assert.notEqual(p.layer(), layer); assert.equal(p.flakes().length, p.ctx.flakesFor(820, 1180));
  p.ctx.themeMotion(null); const last = p.layer(); assert.equal(last.gone, true); resize(); assert.equal(p.layer(), last, "no snow without the theme");
});

test("snow in front: a strip over the top bar and Home's Next card that ends at the card after it, takes no tap, and leaves every word on top", () => {
  const p = page(), box = (top, bottom) => ({ getBoundingClientRect: () => ({ top, bottom }) });
  const next = box(261.1, 330), hero = { nextElementSibling: next }, view = { querySelector: () => hero, firstElementChild: box(101, 900) };
  p.ctx.window.scrollY = 40;
  assert.equal(p.ctx.frontFoot({ getElementById: () => view, querySelector: () => box(0, 107) }), 301, "Home: down to the card after the Next card, wherever the page is scrolled");
  view.querySelector = () => null; assert.equal(p.ctx.frontFoot({ getElementById: () => view, querySelector: () => box(0, 107) }), 141, "another page: only its top bar");
  assert.equal(p.ctx.frontFlakesFor(375), 9); assert.equal(p.ctx.frontFlakesFor(3840), 22);
  const seen = []; for (let i = 0; i < 300; i += 1) { const v = {}; p.ctx.dressFront({ setProperty: (k, x) => { v[k] = x; } }); seen.push(v); }
  const shapes = new Set(seen.map((v) => v["--flake"])); assert.equal(shapes.size, 5);
  for (const s of shapes) { const svg = fs.readFileSync(web(/"(.+)"/.exec(s)[1]), "utf8"); assert.match(svg, /stroke="#FFFFFF" stroke-width="[\d.]+"\/><\/svg>/, `${s}: a snowflake is white`); assert.match(svg, /<path [^>]*stroke="#2C5F8E" stroke-opacity="\.42"/, `${s}: its shadow is faint, or it is lost on a white card`); }
  assert.match(css, /\.snowfall \{[^}]*pointer-events:none;/); assert.match(css, /\.snowfront \{ position:absolute;[^}]*inset-inline:var\(--content-side-offset,0px\) 0;[^}]*z-index:2; \}/);
  assert.match(css, /:is\(header\.ui-family-header:not\(\.ui-login-header\) > \*, \.ui-family-home \.greet, \.ui-family-hero :is\([^)]*\.ui-family-hero-copy[^)]*\)\) \{ position:relative; z-index:3; \}/);
  assert.match(css, /\[data-ui-theme=snow\] \.ui-family-hero \{ isolation:auto; \}/, "the card must not hold its words under the snow (seen in Chrome)");
  assert.match(css, /html\[data-ui-motion=reduced\] \.snowfront i \{ translate:0 calc/); assert.match(css, /prefers-reduced-motion:reduce\) \{ \.snowfront i \{ translate:0 calc/);
});

test("in dark Snow the flakes behind are at 18 %, and the ones in front fade to that where a word stands (VD-04)", () => {
  assert.match(css, /\[data-mode=dark\][^{]*\[data-ui-theme=snow\] \.snowfall:not\(\.snowfront\) i \{ opacity:\.18; \}/);
  const p = page(), set = {}, word = (left, top, width, height) => ({ offsetParent: {}, textContent: "Mia", box: { left, top, width, height } });
  vm.runInContext("globalThis.cut = (dark, strip) => { night = dark; front = strip; cutWords(); }; globalThis.WORDS_ = WORDS;", p.ctx);
  Object.assign(p.ctx.document, { querySelectorAll: () => [word(20, 40, 100, 30), { offsetParent: null, textContent: "away" }, word(0, 0, 0, 0)], createRange: () => { let at; return { selectNodeContents: (n) => { at = n; }, getBoundingClientRect: () => at.box }; } });
  const strip = { getBoundingClientRect: () => ({ left: 10, top: 0 }), style: { setProperty: (k, v) => { set[k] = v; }, removeProperty: (k) => { delete set[k]; } } };
  p.ctx.cut(true, strip);
  assert.equal(set.mask, "linear-gradient(#000 0 0) 0 0 / 100% 100% no-repeat,linear-gradient(rgb(0 0 0 / 0.82) 0 0) 2.00px 35.00px / 116.00px 40.00px no-repeat"); assert.equal(set["mask-composite"], "subtract,add");
  p.ctx.cut(false, strip); assert.deepEqual(set, {}, "by day nothing is cut: the light snow stays as it is");
  for (const s of [".greet-hi", ".greet-date", "#title", ".ui-family-hero-title", ".ui-family-roster-label"]) assert.ok(p.ctx.WORDS_.includes(s), s);
});

test("a dark theme changes nothing by day, and dims every picture it shows by night", () => {
  const dark = css.match(/html\[data-ui-style\]\[data-ui-theme\]\[data-ui-theme\][^{]*\{/g); assert.ok(dark.length > 10);
  for (const rule of dark) for (const one of rule.split(/,(?=\s*html)/)) assert.match(one, /\[data-mode=dark\]/, one);
  assert.doesNotMatch(css, /:is\([^)]*::(before|after)/, "a browser drops the whole rule: no ::before or ::after inside :is()");
  assert.match(css, /body::after, [^{]*\.ui-family-hero::before, [^{]*nav::after \{ filter:brightness/);
});
