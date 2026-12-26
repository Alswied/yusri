// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// HH-UI-34, the calmer look (VD-01, 11 to 15 and 21): the colours are the iPhone's own sums, and nothing glows, shades or shouts.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");

const read = (f) => plain(fs.readFileSync(path.join(__dirname, "../../household/web", f), "utf8"));
const js = read("appearance.js"), look = read("appearance.css").replace(/\/\*[\s\S]*?\*\//g, ""), style = read("style.css").replace(/\/\*[\s\S]*?\*\//g, "");
const ctx = vm.createContext({});
vm.runInContext(js.slice(js.indexOf("const UI_COLOR_SCHEMES"), js.indexOf("const UI_THEMES")) + js.slice(js.indexOf("const mixed ="), js.indexOf("function applyAppearance()")).replace(/export\s*$/, "") + ";globalThis.schemes=UI_COLOR_SCHEMES;globalThis.calm=calmColours;", ctx);
const lum = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4).reduce((s, c, i) => s + c * [.2126, .7152, .0722][i], 0);
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
const mix = (a, share, b) => "#" + [1, 3, 5].map((i) => Math.round(parseInt(a.slice(i, i + 2), 16) * share + parseInt(b.slice(i, i + 2), 16) * (1 - share)).toString(16).padStart(2, "0")).join("");
const rules = (css) => [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => [m[1].trim(), m[2]]);
const body = (selector) => { const hit = rules(look).filter(([s]) => s === selector); assert.ok(hit.length, selector); return hit.map(([, b]) => b).join(";"); };

test("page and card are the colours the iPhone works out, in all seven palettes", () => {
  const iphone = { burgundy: ["#EFE9EC", "#0C0809", "#2A2629"], terracotta: ["#EFEBEB", "#0C0908", "#2B2727"], olive: ["#ECECEB", "#090A08", "#272927"], forest: ["#EBEDEC", "#080B09", "#262928"],
    honey: ["#EEECE9", "#0C0A06", "#2B2824"], rose: ["#EFEAEC", "#0C0909", "#2A2629"], graphite: ["#ECEBEC", "#0B0B0A", "#29292A"] };  // 5% of #D6D5D0 is 10.7, 10.65, 10.4
  for (const [name, [page, darkPage, darkCard]] of Object.entries(iphone)) {
    const light = ctx.calm(ctx.schemes[name].light, false), dark = ctx.calm(ctx.schemes[name].dark, true);
    assert.deepEqual([light.bg, light.card, dark.bg, dark.card], [page, "#FFFFFF", darkPage, darkCard], name);
  }
  const white = ctx.calm(ctx.schemes.burgundy.light, false, true);
  assert.deepEqual([white.bg, white.card], ["#FFFFFF", "#F2EFF0"]);
});

test("words, the palette's colour and the edges of fields stay readable on the new page and card", () => {
  for (const [name, modes] of Object.entries(ctx.schemes)) for (const mode of ["light", "dark"]) for (const white of mode === "light" ? [false, true] : [false]) {
    const c = ctx.calm(modes[mode], mode === "dark", white), where = `${name} ${mode}${white ? " white" : ""}`;
    for (const under of [c.bg, c.card]) for (const word of ["ink", "soft", "brand"]) assert.ok(contrast(c[word], under) >= 4.5, `${where}: ${word} on ${under} ${contrast(c[word], under)}`);
    assert.ok(contrast(c.line, c.card) >= 3, `${where}: the edge of a field ${contrast(c.line, c.card)}`);
    if (name !== "burgundy") {
      const tab = mode === "dark" ? modes.light.brand : mix(c.brand, .2, c.card);
      const [r, g, b] = [1, 3, 5].map((i) => parseInt(tab.slice(i, i + 2), 16));
      if (mode === "dark" && name !== "graphite") assert.ok(Math.max(r, g, b) - Math.min(r, g, b) >= 35, `${where}: ${tab} is grey, not the palette's colour (Hadi's rule)`);
 assert.ok(contrast(c.ink, tab) >= 4.5, `${where}: the open page ${contrast(c.ink, tab)}`);
    }
  }
});

test("a card has one colour, no shadow, and an edge only in a theme or for more contrast (VD-01)", () => {
  const base = body("html[data-ui-style]");
  for (const part of ["panel", "rail", "hero", "surface"]) assert.match(base, new RegExp(`--family-${part}:var\\(--card\\);`));
  assert.match(base, /--card-edge:transparent;/); assert.match(base, /--family-shadow:none;/);
  assert.match(body("html[data-ui-style] .card"), /border:1px solid var\(--card-edge\)[\s\S]*background:var\(--family-surface\)/);
  assert.match(look, /html\[data-ui-theme\] \{ --card-edge:color-mix/);
  assert.match(look, /@media \(prefers-contrast:more\) \{[\s\S]*?--card-edge:var\(--line\);/);
  assert.doesNotMatch(look, /\[data-mode=(?:light|dark)\] body::before \{ background:radial/);
  assert.doesNotMatch(look, /--family-shadow:0/);
});

test("whose entry it is: a thin bar in a list, a flat pale fill in the grid (VD-11)", () => {
  assert.match(body(".ui-family-event"), /background:none/);
  assert.match(body(".ui-family-event::before"), /width:4px;[\s\S]*background:var\(--who\)/);
  assert.match(body("html[data-ui-style] :is(.ui-week-event,.ui-month-entry,.item.plan.ui-calendar-task)"), /background:color-mix\(in srgb,var\(--who\) 18%,var\(--card\)\)[\s\S]*border-inline-start:4px solid var\(--who\)/);
  for (const [selector, b] of rules(look)) if (/\.ui-(?:family|week)-event|\.ui-month-entry|\.ui-family-avatar|\.ui-reward|\.today-card/.test(selector)) assert.doesNotMatch(b, /gradient|drop-shadow/, selector);
});

test("a person is a flat circle, and no letter is squeezed into one under 24px (VD-12)", () => {
  assert.match(body(".ui-family-avatar"), /background:var\(--who\)[\s\S]*font:600 max\(11px,calc\(var\(--avatar,28px\) \* \.46/);
  for (const [selector, b] of rules(look)) if (selector.includes(".ui-family-avatar")) for (const m of b.matchAll(/--avatar:(\d+)px/g))
    assert.ok(+m[1] >= 24 || /color:transparent/.test(b), `${selector}: ${m[1]}px with a letter`);
});

test("chips and title icons are alike in every theme: bare, in the palette's colour (VD-13, VD-14)", () => {
  assert.doesNotMatch(look, /\.today-card\[data-area/);
  const bare = rules(look).find(([s, b]) => s.includes(".ui-family-hero-icon") && s.includes(".ui-receipt-title-icon") && b.includes("--icon:22px"))[1];
  assert.match(bare, /border:0;[\s\S]*background:none/);
  for (const [selector, b] of rules(look)) if (/\.ui-section-title > |\.ui-family-hero-icon|\.ui-receipt-title-icon/.test(selector) && !/::before/.test(selector)) assert.doesNotMatch(b, /border:1px|gd-chip/, selector);
});

test("Little wins: gold bars, the child's colour on the letter, with the number beside it (VD-15)", () => {
  assert.match(body(".ui-reward-track progress::-webkit-progress-value"), /background:var\(--gold\)/, "always gold (Hadi, 26 Dec 2026; highlights.test.cjs)");
  const wins = read("schedule-ui.js").slice(read("schedule-ui.js").indexOf("function familyLittleWins"));
  assert.match(wins, /el\("li", \{style:`--who:\$\{familyTone\(member\.id\)\}`\}/); assert.match(wins, /familyStarCount\(balance\.stars\)/);
});

test("nothing is set in capitals (VD-21)", () => {
  for (const css of [look, style]) assert.doesNotMatch(css, /uppercase/);
  assert.match(body(".ui-next-label"), /font-weight:600; color:var\(--soft\)/);
});

test("the side menu has no leaves in the Family look; the seasonal themes keep their picture there", () => {
  for (const [selector, b] of rules(look)) if (/nav[^,]*::after/.test(selector)) { assert.doesNotMatch(selector, /botanical/); assert.doesNotMatch(b, /botanical/); }
  assert.match(look, /\[data-ui-theme\]\[data-ui-scheme\]\[data-mode\] nav::after \{[^}]*var\(--th-sidebar\)/);
});

test("the dot in a week card stays a dot, and the chosen day is marked in the palette's colour", () => {
  assert.match(look, /html\[data-ui-style\] :is\(\.ui-week-event-owner,\.ui-week-owner-icons\) \.ui-family-avatar \{ --avatar:12px;/);  // a weaker rule lost to the 25px circles
  assert.match(look.match(/:is\([^{]*\.ui-week-date\[aria-pressed=true\][^{]*\{([^}]*)\}/)[1], /background:var\(--here-face\); color:var\(--here-ink\)/);
});

test("Everyone's circle is as large as the people's beside it", () => {
  assert.match(body(".ui-everyone-avatar"), /width:var\(--avatar,28px\); height:var\(--avatar,28px\)/);
  for (const place of ["\\.ui-family-roster > :is\\(span,button\\) > ", "\\.ui-calendar-account-filters "]) assert.match(look, new RegExp(place + ":is\\(\\.ui-family-avatar,\\.ui-everyone-avatar\\) \\{ --avatar:var\\(--home-circle\\); \\}"));
});

test("a picture with digits is never mirrored in Arabic", () => {
  assert.match(look, /html\[dir="rtl"\]\[data-ui-style\][^{]*\[data-ui-theme=playground\] \.ui-family-hero::before \{ transform:none; background-position:left bottom; mask-image:linear-gradient\(to left,var\(--hero-fade\)\);/);
});

test("what Hadi saw in 1.3.0 (24 Dec 2026): the knob, the sign-in page, the circles", () => {
  // The tick of an ordinary box (style.css) turned, pushed and edged the knob of a switch that was on.
  assert.match(look, /input\[type=checkbox\]\[role=switch\]::before \{ content:""; box-sizing:border-box; margin:0; border:0; transform:none; position:absolute;/);
  // One name under the logo, in the band's own colour and size; the rules for words on a theme's board stay out of the band.
  const chrome = read("chrome.js"), band = chrome.slice(chrome.indexOf('class: "login-band"'), chrome.indexOf('class: "card login-card"'));
  assert.equal(band.match(/el\("p"/g).length, 1); assert.match(band, /class: "login-name" \}, "Yusri"\)/);
  assert.match(look, /#view \.login-band \.login-name \{ font-size:calc\(\(28px\)/);
  const board = rules(look).filter(([s]) => /main p,|main :is\(p/.test(s)); assert.equal(board.length, 1);
  for (const [s] of board) assert.match(s, /\.login-band/);
  // map() hands over the place in the list as well, and the second person's circle said "1".
  assert.doesNotMatch(read("schedule-ui.js"), /\.map\(familyAvatar\)/);
});

test("the first look is gone from the style sheet: its colour sets and the shine nobody saw any more (VD-37)", () => {
  const css = read("style.css");
  assert.doesNotMatch(css, /\[data-theme=/, "the colours come from appearance.js");
  assert.doesNotMatch(css, /@keyframes (shine|pop|grow)\b|--wash-a:color-mix/);
});

test("buttons are round and the name in every list row has one size; the Calendar's narrow columns keep theirs (VD-36, VD-19)", () => {
  assert.match(look, /--pill:28px; --row-text:17px;/); assert.match(look, /@media \(min-width:1000px\) \{ html\[data-ui-style\] \{ --row-text:16px; \} \}/);
  const button = look.match(/html\[data-ui-style\] :is\(\.primary,\.secondary,\.danger,label\.primary,label\.secondary\) \{[^}]*\}/)[0]; assert.match(button, /border-radius:var\(--pill\)/);
  assert.match(look, /button:is\(\.date-open,\.time-control-open\) \{ border-radius:12px; \}/, "a date or time box looks like the boxes beside it");
  const receipts = look.match(/\.ui-receipt-action-group > \.filebtn-wrap \{[^}]*\}/)[0]; assert.match(receipts, /border-radius:var\(--pill\)/);
  const row = look.match(/[^\n]*font-size:calc\(var\(--row-text\)[^\n]*/)[0];
  for (const list of [".item", ".line", ".kid-row", ".stock-row", ".receipt-line", ".name-item", ".ui-family-event-copy", ".ui-task-details"]) assert.ok(row.includes(list), list);
  assert.match(row, /:not\([^)]*\.ui-calendar-columns \*\)/);
  assert.match(look, /:is\(h1,h2,h3,h4,\.day-heading\) \{ font-family:var\(--ui-heading-font\); font-weight:500; \}/, "titles stay thin");
});

test("every highlighted button takes its face and its words from one pair, as Home and the calendar do (1.4.1 E)", () => {
  const rule = (part) => look.split("\n").filter((l) => l.includes(part) && l.includes("{"));
  const face = look.match(/html\[data-ui-style\] \.primary \{([^}]*)\}/)[1]; assert.match(face, /background:var\(--family-action\) border-box; color:var\(--family-contrast\);/);
  const others = look.match(/html\[data-ui-style\] :is\((\.chip\.on:not[^{]*)\) \{([^}]*)\}/); assert.ok(others); assert.match(others[2], /background:var\(--family-action\) border-box;[^}]*color:var\(--family-contrast\);/);
  for (const one of [".chip.on", ".idea-btn.take", ".routine-day.did", ".time-dial-selected"]) assert.ok(others[1].includes(one), one);
  assert.ok(others[1].includes(".chip.on:not(.is-place)"), "a chip that says where you are has the soft tint instead");
  for (const b of [".ui-home-add .ui-home-action-icon {", ":is(.ui-ask-launcher,.ui-calendar-find-launcher) {"]) assert.ok(rule(b).length, b);
  // no other rule gives a primary button a face of its own (the Capture button on Home lays its shine over the same one)
  const own = [...(look + style).replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{}]*\.primary[^{}]*)\{([^{}]*)\}/g)].filter((m) => /(^|[;\s])background(-color)?:/.test(m[2]) && !/family-action|gd-capture/.test(m[2])).map((m) => m[1].trim());
  assert.deepEqual(own.filter((s) => !/^\.primary$|:not\(\.primary\)/.test(s)), [], "style.css may only keep the bare .primary the look replaces");
});
