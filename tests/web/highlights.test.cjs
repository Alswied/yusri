// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// One highlight colour in two strengths (Hadi chose it from a picture, 26 Dec 2026): soft where you are, full for what you can do.
// And gold, which is no highlight: always the same, never by theme.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs"), vm = require("node:vm"), path = require("node:path");
const { plain } = require("./sources.cjs");
const web = (...p) => path.join(__dirname, "../../household/web", ...p), read = (...p) => fs.readFileSync(web(...p), "utf8"), bare = (s) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const look = bare(read("appearance.css")), style = bare(read("style.css")), chrome = plain(read("chrome.js"));
const rules = (css) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => [m[1].trim(), m[2]]);
const lum = (h) => { const [r, g, b] = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((v) => (v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)); return .2126 * r + .7152 * g + .0722 * b; };
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };

/** The page's own applyAppearance() for every palette (day, white, night) and every theme (day, night): what it sets on the page. */
function looks() {
  const set = {}, kept = {}, root = { dataset: {}, style: { setProperty: (k, v) => { set[k] = v; }, removeProperty: (k) => { delete set[k]; } } };
  const ctx = vm.createContext({ JSON, Object, Math, Array, String, parseInt, encodeURIComponent, person: null, window: { addEventListener() {} }, matchMedia: () => ({ matches: false, addEventListener() {} }), document: { documentElement: root, querySelector: () => null, querySelectorAll: () => [] },
    store: { get: (k) => kept[k] ?? null, set: (k, v) => { kept[k] = v; } }, themeMotion() {}, stopRoutineCelebration() {}, logoSvg: () => "", applyLook() {} });
  vm.runInContext(plain(read("appearance.js")) + ";globalThis.go = (p) => { uiSessionPreference = normalizeAppearance({ ...UI_DEFAULTS, ...p, version: 1 }); applyAppearance(); }; globalThis.names = [Object.keys(UI_COLOR_SCHEMES), Object.keys(UI_THEMES)];", ctx);
  const out = [], one = (name, p) => { ctx.go(p); assert.equal(root.dataset.mode, p.appearance, name); out.push([name, { ...set }]); };
  for (const scheme of ctx.names[0]) { one(`${scheme} day`, { scheme, appearance: "light" }); one(`${scheme} white`, { scheme, appearance: "light", canvas: "white" }); one(`${scheme} night`, { scheme, appearance: "dark" }); }
  for (const theme of ctx.names[1]) { one(`${theme} day`, { theme, appearance: "light" }); one(`${theme} night`, { theme, appearance: "dark" }); }
  return out;
}
test("where you are: words 4.5 on the soft tint, and its edge 3 to 1 against it and the card, in every palette and theme, by day and by night", () => {
  const all = looks(); assert.equal(all.length, 35); assert.equal(new Set(all.map(([, s]) => s["--here-face"] + s["--here-ink"])).size > 20, true, "each has its own colour");
  for (const [name, s] of all) {
    const [face, ink, edge, card, bg] = ["--here-face", "--here-ink", "--here-edge", "--card", "--bg"].map((k) => { assert.match(s[k] || "", /^#[0-9a-f]{6}$/i, `${name} ${k}`); return s[k]; });
    assert.ok(ratio(ink, face) >= 4.5, `${name}: words ${ratio(ink, face)}`); for (const [w, g] of [["tint", face], ["card", card]]) assert.ok(ratio(edge, g) >= 3, `${name}: edge on the ${w} ${ratio(edge, g)}`);
    assert.ok(Math.max(ratio(edge, bg), ratio(face, bg)) >= 3, `${name}: on the page`); assert.notEqual(face, card, name);
  }
});
test("one rule marks every place, one face every button and every chosen value; no theme has a mark of its own", () => {
  const soft = rules(look).filter(([, b]) => /background:var\(--here-face\)/.test(b)); assert.equal(soft.length, 1);
  for (const place of ["nav button.on", ".setting-row.on", ".chip.on.is-place", ".filter-btn.on", ".ui-calendar-toolbar button[aria-pressed=true]", ".ui-week-date[aria-pressed=true]"]) assert.ok(soft[0][0].includes(place), place);
  assert.doesNotMatch(look, /--family-nav-active|--gd-active/); for (const [s] of rules(look)) assert.doesNotMatch(s, /data-ui-theme=\w+\][^,]*(nav button\.on|\.chip\.on|\.setting-row\.on)/, s);
  for (const [s, b] of [...rules(style), ...rules(look)]) if (!/:checked::/.test(s) && /:checked|\.tick-done\.on:not|\.badge\.on|\.chip\.on:not/.test(s) && /background:/.test(b) && !/background:none/.test(b)) assert.match(b, /background:(var\(--family-action\)|var\(--card\))/, s);
  for (const [f, what] of [["pages/models.js", /role: "tab", class: "chip is-place"/], ["core.js", /class: "chip is-place"/], ["pages/calendar.js", /class:"chip is-place" \+ \(mode === calMode/], ["pages/calendar.js", /class:"chip is-place" \+ \(kind === now/], ["pages/routines.js", /class:"chip is-place ui-routine-select-toggle"/]]) assert.match(read(f), what, f);
  assert.match(look, /html\[dir="?rtl"?\] \{ --start-side:-1; \}/); assert.match(look, /inset calc\(4px \* var\(--start-side,1\)\) 0 0 var\(--here-edge\)/);
});
test("the bar marks the page one is on, whichever way it was opened", () => {
  const from = chrome.indexOf("let barMark"), code = chrome.slice(from, chrome.indexOf("\n}\n", chrome.indexOf("function markPage", from)) + 3);
  for (const [bar, want] of [[["calendar", "stock", "purchases", "statistics"], { home: "scan", stock: "stock", calendar: "calendar", imports: "calendar", purchases: "purchases", pricecheck: "purchases", stats: "statistics", market: "statistics", products: "more", names: "more", deposit: "more", settings: "more", more: "more", contracts: "more" }],
    [["names", "shop"], { products: "names", names: "names", stock: "more", shop: "shop" }]]) {
    const buttons = ["scan", ...bar, "more"].map((k) => ({ dataset: { tab: k }, on: false, attrs: {}, classList: { toggle: (c, v) => { buttons.find((b) => b.dataset.tab === k).on = v; } }, setAttribute(a, v) { this.attrs[a] = v; }, removeAttribute(a) { delete this.attrs[a]; } }));
    const ctx = vm.createContext({ barTabs: () => bar, PLACES: { have: ["products", "names"], paid: ["purchases", "pricecheck"] }, placeOf: (k) => ({ products: "have", names: "have", purchases: "paid", pricecheck: "paid" })[k], $: () => ({ querySelectorAll: () => buttons }), HEADER_TAB_KEYS: { stats: "statistics" }, TAB_CHOICES: ["stock", "shop", "calendar", "names", "products", "purchases", "statistics", "contracts"] });
    vm.runInContext(code + ";globalThis.mark = markPage;", ctx);
    for (const [key, tab] of Object.entries(want)) { ctx.mark(key); assert.deepEqual(buttons.filter((b) => b.on).map((b) => b.dataset.tab), [tab], key); assert.deepEqual(buttons.filter((b) => b.attrs["aria-current"] === "page").length, 1); }
    ctx.mark(null); assert.equal(buttons.filter((b) => b.on).length, 1, "a form keeps the mark of the page it was opened from");
  }
  assert.match(chrome, /if \(key\) markPage\(key\);/); assert.match(chrome, /if \(name !== barMark \|\|/, "a tap on Home from another page goes Home, also when Home had opened it");
});
test("the children's stars and their bars are always the same gold, never by theme; the star in the corner of Little wins shines (Hadi, 26 Dec 2026)", () => {
  const gold = rules(look).filter(([, b]) => /--gold:|--gold-star:|--gold-shiny:|--gold-edge:/.test(b)); assert.equal(gold.length, 1, "one gold"); assert.equal(gold[0][0], "html");
  const [, body] = gold[0]; const stops = /--gold:linear-gradient\(([^;]+)\);/.exec(body)[1].match(/#[0-9a-f]{6}/gi); assert.ok(stops.length >= 3);
  for (const hex of stops) { const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)); assert.ok(r > 200 && g > 140 && b < g && r > g, `${hex} is gold, not brown`); }
  assert.ok(ratio(/--gold-edge:(#\w{6})/.exec(body)[1], "#FFFFFF") >= 3, "the thin edge shows it on a white card");
  const uses = (s, want) => { const r = [...rules(look), ...rules(style)].filter(([sel, b]) => sel.split(",").some((x) => x.trim().endsWith(s)) && /background/.test(b)); assert.ok(r.length >= 1, s); for (const [sel, b] of r) assert.match(b, want, sel); };
  uses(".ui-reward-track progress::-webkit-progress-value", /background:var\(--gold\)/); uses(".ui-reward-track progress::-moz-progress-bar", /background:var\(--gold\)/); uses(".star-fill", /background:var\(--gold\)/); uses(".ui-reward-marker.is-reached", /background:var\(--gold\)/);
  uses(".star-mark", /background:var\(--gold-star\)/); uses(".ui-wins-star", /background:var\(--gold-shiny\)/);
  for (const [s] of rules(look)) assert.doesNotMatch(s, /data-ui-theme[^,]*(ui-wins|little-wins progress|star-)|data-mode[^,]*ui-wins/, `${s}: no theme or mode changes the gold`);
  assert.doesNotMatch(look + style, /986008|--wins-gold/i); assert.doesNotMatch(rules(look).filter(([s]) => /ui-wins-star/.test(s)).map(([, b]) => b).join(), /animation/, "a still shine");
  assert.match(plain(read("schedule-ui.js")), /class:"ui-wins-gold star-mark"/); assert.match(plain(read("pages/routines.js")), /bar-fill star-fill/);
});
test("what a child earns is gold: the done stickers, the medal beside Little wins and the bars of a child's routines, in every palette and theme, by day and by night (Hadi, 1 Jan 2027)", () => {
  const all = [...rules(style), ...rules(look)], last = (sel, what) => all.filter(([s, b]) => s.split(",").some((x) => x.trim() === sel) && new RegExp(`(^|;)\\s*${what}:`).test(b)).map(([, b]) => new RegExp(`(?:^|;)\\s*${what}:([^;]+)`).exec(b)[1].trim()).at(-1);
  assert.equal(last(".sticker.done", "background"), "var(--gold)"); assert.match(last(".sticker.done", "box-shadow"), /var\(--gold-edge\)/);
  const gold = rules(look).find(([s, b]) => s === "html" && b.includes("--gold:"))[1], stops = /--gold:linear-gradient\(([^;]+)\);/.exec(gold)[1].match(/#[0-9a-f]{6}/gi), tick = last(".sticker.done", "color");
  for (const hex of stops) assert.ok(ratio(tick, hex) >= 4.5, `the tick ${tick} on ${hex}: ${ratio(tick, hex)}`);
  assert.doesNotMatch(last(".sticker", "border"), /--c-|--brand|--family/, "not done is a quiet ring, in no colour of the theme");
  assert.equal(last(".medal-mark", "background"), "var(--gold-medal) center / contain no-repeat"); assert.match(gold, /--gold-medal:url\("data:image[^"]*%23A06A0C/);
  assert.match(plain(read("schedule-ui.js")), /medalMark\(\), t\("ui_little_wins"\)/); assert.match(plain(read("core.js")), /class: "medal-mark"/);
  // No palette, theme or mode says it again, neither the rule nor the gold itself: what the page sets for each of them is asked too.
  for (const [s, b] of all) if (/sticker(?!s)|medal|star-fill|star-mark/.test(s)) assert.doesNotMatch(s + b, /data-ui-|data-mode|--c-|--brand|--series|--who/, s);
  for (const [name, set] of looks()) for (const k of Object.keys(set)) assert.doesNotMatch(k, /gold|sticker|medal/, `${name} ${k}`);
  // A child's routine has a gold bar, a grown-up's the ordinary one, on Routines and in Statistics.
  const code = plain(read("pages/routines.js")), line = /const progressBar = .*/.exec(code)[0], made = vm.runInNewContext(line + ";progressBar", { el: (tag, a, ...kids) => ({ a, kids }), Math });
  assert.equal(made({ percent: 40 }, true).kids[0].a.class, "bar-fill star-fill"); assert.equal(made({ percent: 40 }).kids[0].a.class, "bar-fill");
  assert.match(code, /progressBar\(r\.progress, isChildId\(r\.person_id\)\)/); assert.match(plain(read("pages/stats.js")), /progressBar\(h\.progress, isChildId\(h\.person_id\)\)/);
});
test("every theme says by night what its button, its words and its titles are, never the ones of the day (seen in dark Snow, 26 Dec 2026)", () => {
  const night = rules(look).find(([s, b]) => s === "html[data-ui-style][data-ui-theme][data-ui-theme][data-ui-scheme][data-mode=dark][data-mode]" && b.includes("--th-board"))[1];
  for (const [k, v] of [["action", "brand"], ["contrast", "brand-ink"], ["label", "ink"], ["hero", "card"], ["rail", "card"], ["panel", "card"]]) assert.ok(night.includes(`--family-${k}:var(--${v});`), k);
  const day = rules(look).filter(([s, b]) => /\[data-ui-theme=\w+\]$/.test(s) && !/mode=dark/.test(s) && b.includes("--family-action")); assert.equal(new Set(day.map(([s]) => /data-ui-theme=(\w+)/.exec(s)[1])).size, 7);
  for (const [s, b] of day) for (const k of ["action", "contrast", "label", "hero", "edge"]) assert.match(b, new RegExp(`--family-${k}:`), `${s} ${k}`);
});
