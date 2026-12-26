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

const fallen = (n) => n.children.flatMap((k) => k.children.length ? fallen(k) : k.values["--flake"] ? [k] : []);
function page(width = 1180, height = 820) {
  const on = {}, timers = [], node = () => {
    const n = { values: {}, children: [], heard: {}, still: null, gone: false, parent: null, clientWidth: width };
    const take = (k) => { k.parent = n; return k; };
    return Object.assign(n, { style: { setProperty: (k, v) => { n.values[k] = v; n.set = (n.set || 0) + 1; }, getPropertyValue: (k) => n.values[k] ?? "" }, setAttribute() {}, append: (...k) => n.children.push(...k.map(take)), addEventListener: (k, f) => { n.heard[k] = f; },
      remove: () => { n.gone = true; n.parent?.children.splice(n.parent.children.indexOf(n), 1); }, replaceWith: (k) => { n.parent.children.splice(n.parent.children.indexOf(n), 1, take(k)); }, classList: { toggle: (c, v) => { n.still = v; } }, getBoundingClientRect: () => ({ left: 0, top: 0, right: width, bottom: 300, width, height: 300 }) });
  };
  const body = { first: [], prepend: (n) => body.first.push(n), last: [], append: (n) => body.last.push(n) }, root = { dataset: {} };
  const ctx = vm.createContext({ Math, Object, innerWidth: width, innerHeight: height, document: { hidden: false, body, documentElement: root, createElement: node, addEventListener: (k, f) => { on[k] = f; } }, window: { addEventListener: (k, f) => { on[k] = f; } }, setTimeout: (f, ms) => { timers.push([f, ms]); return timers.length; }, clearTimeout: (n) => { if (n) timers[n - 1] = null; } });
  vm.runInContext(js + ";Object.assign(globalThis, { themeMotion, flakesFor, dress, dressFront, frontFlakesFor, frontFoot, shining: typeof shining === 'undefined' ? null : shining, GLOW });", ctx);
  return { ctx, body, root, on, timers, layer: () => body.first.at(-1), flakes: (of = body.first.at(-1)) => fallen(of) };
}

test("snow is one layer behind everything, with few enough flakes for a phone and an old tablet, and goes with the theme", () => {
  const p = page(); p.ctx.themeMotion("snow");
  assert.equal(p.body.first.length, 1); assert.equal(p.layer().children.length, 6, "six breaths of wind"); assert.equal(new Set(p.layer().children.map((w) => w.values["--sway"])).size, 6); const many = p.flakes().length; assert.ok(many >= 55 && many <= 72, String(many));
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
  p.ctx.themeMotion("snow"); const flake = p.flakes()[0], was = JSON.stringify(flake.values);
  p.layer().heard.animationiteration({ animationName: "snow-sway", target: flake }); assert.equal(p.flakes()[0], flake);
  p.layer().heard.animationiteration({ animationName: "snow-fall", target: flake });
  assert.notEqual(p.flakes()[0], flake, "another flake begins at the top"); assert.equal(JSON.stringify(flake.values), was, "the old one is never moved"); assert.equal(parseFloat(p.flakes()[0].values["--late"]), 0);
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
  const runs = [...css.matchAll(/animation:lantern-glow[\w-]* (\d+)s ease-in-out (\w+);/g)]; assert.equal(runs.length, 1); for (const [, s, n] of runs) assert.equal(s * n, 20);
  assert.match(css, /@media \(prefers-reduced-motion:no-preference\) \{\s*html\[data-ui-glow\][^{]*:not\(\[data-ui-motion=reduced\]\) body::after/);
  assert.match(css, /@keyframes lantern-glow \{ 45% \{ opacity:1; \} 60% \{ opacity:\.85; \} \}/, "a round begins and ends at the light they keep");
});

test("no window size starts the snow anew: a larger one gets more flakes from the top, a smaller one loses them as they land", () => {
  const p = page(820, 1180); p.ctx.themeMotion("snow"); const layer = p.layer(), resize = (w, h) => { p.ctx.innerWidth = w; p.ctx.innerHeight = h; p.on.resize(); p.timers.at(-1)[0](); };
  const first = p.flakes(), was = first.map((f) => JSON.stringify(f.values)), many = first.length;
  resize(820, 600); resize(1180, 1180); p.ctx.themeMotion("snow");
  assert.equal(p.layer(), layer); assert.equal(layer.gone, false); assert.ok(p.flakes().length > many);
  assert.deepEqual(first.map((f) => JSON.stringify(f.values)), was, "those in the air fall on as they are");
  for (const f of p.flakes().filter((f) => !first.includes(f))) assert.equal(parseFloat(f.values["--late"]), 0, "a new one comes from the top");
  resize(375, 812); const all = p.flakes().length; layer.heard.animationiteration({ animationName: "snow-fall", target: p.flakes()[0] }); assert.equal(p.flakes().length, all - 1);
  p.ctx.themeMotion(null); assert.equal(layer.gone, true); resize(900, 900); assert.equal(p.layer(), layer, "no snow without the theme");
});

test("nothing that happens on the page moves a flake in front: only the strip is cut elsewhere (Hadi, 26 Dec 2026)", () => {
  const p = page(375, 812); let foot = 262, draw = null, watched = null;
  Object.assign(p.ctx, { ResizeObserver: class { constructor(f) { watched = f; } observe() {} disconnect() {} }, MutationObserver: class { observe() {} disconnect() {} }, requestAnimationFrame: (f) => { draw = f; return 1; }, cancelAnimationFrame() {} }); p.ctx.window.scrollY = 0;
  const view = { querySelector: () => null, get firstElementChild() { return { getBoundingClientRect: () => ({ top: foot }) }; } };
  Object.assign(p.ctx.document, { getElementById: () => view, querySelector: () => null, querySelectorAll: () => [], createRange: () => ({}) }); p.root.dir = "ltr";
  p.ctx.themeMotion("snow", true); draw(); const strip = p.body.last[0], flakes = p.flakes(strip), was = flakes.map((f) => JSON.stringify(f.values)); assert.equal(flakes.length, p.ctx.frontFlakesFor(375)); assert.equal(strip.values["--deep"], "262");
  const sets = strip.set; watched(); draw(); assert.equal(strip.set, sets, "the same place again: the browser is told nothing");
  for (foot of [101, 340, 107]) { watched(); draw(); assert.equal(strip.values["--deep"], String(foot)); } p.ctx.themeMotion("snow", true); draw();
  assert.deepEqual(p.flakes(strip).map((f) => JSON.stringify(f.values)), was); assert.equal(p.body.last.length, 1); assert.equal(strip.values.mask, undefined);
  for (const rule of css.matchAll(/([^{}]+)\{([^{}]*--deep[^{}]*)\}/g)) assert.match(rule[1].trim(), /^\.snowfront$/, "--deep is the height of the strip and nothing else");
  assert.doesNotMatch(css, /@keyframes snow-front|\.is-low/); assert.doesNotMatch(css.match(/@keyframes snow-fall \{.*\}/)[0], /v[hw]/, "a way in parts of the window would change with it");
});

test("snow in front: a strip over the top bar and Home's Next card that ends at the card after it, takes no tap, and leaves every word on top", () => {
  const p = page(), box = (top, bottom) => ({ getBoundingClientRect: () => ({ top, bottom }) });
  const next = box(261.1, 330), hero = { nextElementSibling: next }, view = { querySelector: () => hero, firstElementChild: box(101, 900) };
  p.ctx.window.scrollY = 40;
  assert.equal(p.ctx.frontFoot({ getElementById: () => view, querySelector: () => box(0, 107) }), 301, "Home: down to the card after the Next card, wherever the page is scrolled");
  view.querySelector = () => null; assert.equal(p.ctx.frontFoot({ getElementById: () => view, querySelector: () => box(0, 107) }), 141, "another page: only its top bar");
  assert.equal(p.ctx.frontFlakesFor(375), 15); assert.equal(p.ctx.frontFlakesFor(3840), 34, "spread over a way twice as long as the strip on Home");
  const seen = []; for (let i = 0; i < 300; i += 1) { const v = {}; p.ctx.dressFront({ setProperty: (k, x) => { v[k] = x; } }); seen.push(v); }
  const shapes = new Set(seen.map((v) => v["--flake"])); assert.equal(shapes.size, 5);
  for (const s of shapes) { const svg = fs.readFileSync(web(/"(.+)"/.exec(s)[1]), "utf8"); assert.match(svg, /stroke="#FFFFFF" stroke-width="[\d.]+"\/><\/svg>/, `${s}: a snowflake is white`); assert.match(svg, /<path [^>]*stroke="#2C5F8E" stroke-opacity="\.42"/, `${s}: its shadow is faint, or it is lost on a white card`); }
  assert.match(css, /\.snowfall \{[^}]*pointer-events:none;/); assert.match(css, /\.snowfront \{ position:absolute;[^}]*inset-inline:var\(--content-side-offset,0px\) 0;[^}]*z-index:2; \}/);
  assert.match(css, /:is\(header\.ui-family-header:not\(\.ui-login-header\) > \*, \.ui-family-home \.greet, \.ui-family-hero :is\([^)]*\.ui-family-hero-copy[^)]*\)\) \{ position:relative; z-index:3; \}/);
  assert.match(css, /\[data-ui-theme=snow\] \.ui-family-hero \{ isolation:auto; \}/, "the card must not hold its words under the snow (seen in Chrome)");
  assert.doesNotMatch(css, /\.snowfront i \{/, "they rest and fall by the same rules as those behind");
});

test("in dark Snow every flake is at 18 %, and shines only over the picture of the Next card, beside its words, without a mask (VD-04)", () => {
  assert.match(css, /\[data-mode=dark\][^{]*\[data-ui-theme=snow\] \.snowfall i \{ opacity:\.18; \}/); assert.match(css, /\[data-mode=dark\][^{]*\[data-ui-theme=snow\] \.snow-shine i \{ opacity:var\(--clear\); \}/);
  assert.match(css, /\.snow-shine \{ position:absolute; inset:0; \}/, "the frame stands still; only the winds in it sway"); assert.doesNotMatch(js, /["'`]mask/);
  const strip = { left: 0, top: 0, right: 1000, bottom: 300 }, hero = { left: 20, top: 120, right: 980, bottom: 290 }, words = [{ left: 100, right: 400 }, { left: 100, right: 500 }], none = "inset(0 0 100% 0)";
  assert.equal(p_(strip, hero, words, false), "inset(120px 20px 10px 514px)"); assert.equal(p_(strip, hero, [{ left: 500, right: 900 }], true), "inset(120px 514px 10px 20px)", "Arabic: the picture is on the left");
  assert.equal(p_(strip, null, [], false), none, "no Next card, no shine"); assert.equal(p_(strip, hero, [{ left: 100, right: 960 }], false), none, "no room beside the words");
});
const p_ = (...a) => page().ctx.shining(...a);

test("a dark theme changes nothing by day, and dims every picture it shows by night", () => {
  const dark = css.match(/html\[data-ui-style\]\[data-ui-theme\]\[data-ui-theme\][^{]*\{/g); assert.ok(dark.length > 10);
  for (const rule of dark) for (const one of rule.split(/,(?=\s*html)/)) assert.match(one, /\[data-mode=dark\]/, one);
  assert.doesNotMatch(css, /:is\([^)]*::(before|after)/, "a browser drops the whole rule: no ::before or ::after inside :is()");
  assert.match(css, /body::after, [^{]*\.ui-family-hero::before, [^{]*nav::after \{ filter:brightness/);
});
