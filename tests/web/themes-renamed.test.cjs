// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { plain } = require("./sources.cjs");
const vm = require("node:vm");

const web = (...p) => path.join(__dirname, "../../household/web", ...p);
const read = (...p) => plain(fs.readFileSync(web(...p), "utf8"));

// appearance.js needs a document to read the chosen theme from; nothing here changes it.
const context = vm.createContext({ document:{ documentElement:{ dataset:{} } }, window:{}, matchMedia:() => ({matches:false, addEventListener(){}}) });
try { vm.runInContext(read("appearance.js"), context); } catch { /* only the pure helpers are read below */ }
// A top-level const in a plain script is not a property of the context, so names are read from inside its scope.
const of = (name) => vm.runInContext(name, context);

test("a person who chose Christmas or Ramadan keeps a theme, under its new name", () => {
  const normalize = of("normalizeAppearance");
  const base = {version:1, style:"family", appearance:"auto", decoration:"none", motion:"standard"};
  assert.equal(normalize({...base, theme:"christmas"}).theme, "snow");
  assert.equal(normalize({...base, theme:"ramadan"}).theme, "lanterns");
  // The new names still work, and a name nobody knows still falls back to no theme at all.
  assert.equal(normalize({...base, theme:"snow"}).theme, "snow");
  assert.equal(normalize({...base, theme:"lanterns"}).theme, "lanterns");
  assert.equal(normalize({...base, theme:"easter"}).theme, undefined);
});

test("no Christmas tree, star or garland is left anywhere in the themes", () => {
  assert.ok(!fs.existsSync(web("themes/christmas")), "the christmas folder is gone");
  assert.ok(!fs.existsSync(web("themes/ramadan")), "the ramadan folder is gone");
  const themes = of("UI_THEMES");
  assert.deepEqual(Object.keys({...themes}).slice(0, 2), ["snow", "lanterns"]);
  for (const file of ["appearance.css", "appearance.js", "chrome.js", "i18n/en.js", "i18n/de.js"]) {
    assert.ok(!/christmas|weihnacht|ramadan/i.test(read(file).replace(/UI_THEMES_RENAMED = \{[^}]*\}/, "")),
      `${file} still names a removed theme`);
  }
});

test("every picture a theme asks for is really there", () => {
  const css = read("appearance.css");
  for (const url of new Set([...css.matchAll(/themes\/[a-z]+\/[a-z-]+\.(?:webp|svg)/g)].map((m) => m[0]))) {
    assert.ok(fs.existsSync(web(url)), `${url} is named by the stylesheet but missing`);
  }
});

test("Snow shows its own routine pictures, including one for waking up", () => {
  const themedArt = of("themedArt");
  context.document.documentElement.dataset.uiTheme = "snow";
  assert.equal(themedArt("routine-icons/blue/brush_teeth_blue.webp"), "themes/snow/routines/blue/brush_teeth_blue.webp");
  // Snow's set is the only seasonal one drawn for every activity, waking up included.
  assert.equal(themedArt("routine-icons/blue/wake_up_blue.webp"), "themes/snow/routines/blue/wake_up_blue.webp");
  context.document.documentElement.dataset.uiTheme = "lanterns";
  assert.equal(themedArt("routine-icons/blue/brush_teeth_blue.webp"), "themes/lanterns/routines/blue/brush_teeth_blue.webp");
});

test("no shared rule reads a theme property without a fallback that some theme forgets to set", () => {
  // Hadi found the Snow board missing on his phone. The cause: the phone rule read var(--th-top-phone) with no
  // fallback, Snow no longer set it, and CSS throws away the WHOLE declaration -- board picture and board colour
  // with it. The rule stayed, so nothing was obviously wrong; only the running app showed it.
  const css = plain(fs.readFileSync(web("appearance.css"), "utf8"));
  const themeNames = Object.keys(JSON.parse(vm.runInContext("JSON.stringify(UI_THEMES)", context)));
  // What each theme sets, from its own block.
  const sets = {};
  for (const name of themeNames) {
    const m = css.match(new RegExp(`\\[data-ui-theme=${name}\\] \\{([^}]*)\\}`));
    assert.ok(m, `${name} has no block`);
    sets[name] = new Set([...m[1].matchAll(/(--[a-z0-9-]+)\s*:/g)].map((x) => x[1]));
  }
  // Every --th-* read with no fallback anywhere in the stylesheet, outside a single theme's own rules.
  // A declaration belongs to the rule it sits in, which may open lines above it, so follow the selector.
  const noFallback = new Set();
  let selector = "";
  for (const line of css.split("\n")) {
    if (line.trimEnd().endsWith("{")) selector = line;
    // A rule written for one named theme is that theme's business; only shared rules bind every theme.
    if (!/\[data-ui-theme=[a-z]+\]/.test(selector))
      for (const m of line.matchAll(/var\((--th-[a-z0-9-]+)\)/g)) noFallback.add(m[1]);
  }
  assert.ok(noFallback.size > 0, "found no properties to check -- the test would pass for the wrong reason");
  const holes = [];
  for (const prop of noFallback)
    for (const name of themeNames)
      if (!sets[name].has(prop)) holes.push(`${name} never sets ${prop}`);
  assert.deepEqual(holes, [], `a theme would lose the whole declaration:\n  ${holes.join("\n  ")}`);
});

test("nothing in Snow is green: the three home chips are blue too", () => {
  // Hadi asked twice. Every other theme tints Tasks, Bins and List green, honey and peach; in Snow all three
  // are blue, in three steps so one area still reads differently from another.
  const css = plain(fs.readFileSync(web("appearance.css"), "utf8"));
  const block = css.match(/\[data-ui-theme=snow\] \{([\s\S]*?)\n\}/)[1];
  const chips = [...block.matchAll(/--th-(sage|honey|peach):#([0-9A-F]{6})/g)].map((m) => [m[1], m[2]]);
  assert.equal(chips.length, 3, "Snow must set all three chip colours");
  const seen = [];
  for (const [name, hex] of chips) {
    const [r, g, b] = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16));
    assert.ok(b > r && b > g, `--th-${name} #${hex} is not blue: red ${r}, green ${g}, blue ${b}`);
    assert.ok(b - g >= 8, `--th-${name} #${hex} is barely blue at all (blue ${b} over green ${g})`);
    seen.push(hex);
  }
  assert.equal(new Set(seen).size, 3, "the three chips must still differ from one another");
  // The words on them keep their contrast: Snow's ink on the deepest chip.
  const ink = [0x14, 0x33, 0x4a];
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  for (const hex of seen) {
    const bg = [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16));
    const [hi, lo] = [Math.max(lum(ink), lum(bg)), Math.min(lum(ink), lum(bg))];
    const ratio = (hi + 0.05) / (lo + 0.05);
    assert.ok(ratio >= 4.5, `the ink reads only ${ratio.toFixed(2)}:1 on #${hex}`);
  }
});

test("Snow's two big flakes pass in front of the cards, on the phone too", () => {
  const css = plain(fs.readFileSync(web("appearance.css"), "utf8"));
  for (const f of ["flake-big.svg", "flake-big-phone.svg"]) {
    assert.ok(fs.existsSync(web("themes/snow", f)), f);
    // Two flakes, no more: Hadi asked for two, and anything in front of a card sits over words.
    const svg = plain(fs.readFileSync(web("themes/snow", f), "utf8"));
    // One <g opacity=> per flake; inside it the shadow and the white flake each get their own group.
    assert.equal((svg.match(/<g opacity=/g) || []).length, 2, `${f} must hold exactly two flakes`);
    // Hadi wants them white. A bare white flake vanishes on a near-white card, so each is drawn twice:
    // a soft shadow underneath, the white flake over it. The flake itself must stay white.
    assert.ok(svg.includes('stroke="#FFFFFF"'), `${f}: the flake is white`);
    assert.equal((svg.match(/stroke="#FFFFFF"/g) || []).length, 2, `${f}: one white flake drawn per flake`);
    assert.ok(svg.includes('stroke="#5E86A6"'), `${f}: a soft shadow gives each white flake an edge`);
  }
  // In front of the content, and never swallowing a tap.
  assert.match(css, /\[data-ui-theme=snow\] header::after \{\n  content:""; position:fixed; inset:-700px 0 0 0; z-index:9; pointer-events:none;/);
  // The wide tile is 1400 across -- wider than a phone, so only one of its flakes could ever show there.
  assert.match(css, /flake-big\.svg"\) 0 0 \/ 1400px 700px repeat/);
  assert.match(css, /flake-big-phone\.svg"\) 0 0 \/ 360px 620px repeat/);
  // Each step is the tile's own height, or the fall jumps once a loop.
  assert.match(css, /@keyframes snow-falling-front \{ from \{ transform:translate3d\(0,0,0\); \} to \{ transform:translate3d\(0,700px,0\); \} \}/);
  assert.match(css, /@keyframes snow-falling-front-phone \{ from \{ transform:translate3d\(0,0,0\); \} to \{ transform:translate3d\(0,620px,0\); \} \}/);
  assert.match(css, /@media \(prefers-reduced-motion:reduce\) \{ [^\n]*\[data-ui-theme=snow\] header::after \{ animation:none; \} \}/);
  // Not over the sign-in page.
  assert.match(css, /\[data-ui-theme=snow\] body:has\(header\.ui-login-header\) header::after \{ display:none; \}/);
});

test("every picture Snow asks for is really in its own folder", () => {
  const snow = vm.runInContext("JSON.stringify(UI_THEMES.snow)", context);
  const {folder, missing, routines} = JSON.parse(snow);
  assert.equal(folder, "themes/snow");
  assert.equal(missing, undefined, "Snow is drawn for every activity, so it needs no list of gaps");
  assert.equal(routines, undefined, "Snow has its own pictures and borrows from no one");
  for (const [set, color] of [["neutral", "green"], ["pink", "pink"], ["blue", "blue"]])
    for (const f of fs.readdirSync(web("routine-icons", set))) {
      const file = f.replace(/_(green|pink|blue)\.webp$/, `_${color}.webp`);
      assert.ok(fs.existsSync(web(folder, "routines", set, file)), `Snow asks for ${set}/${file} and it is not there`);
    }
});

test("snow falls from the top, on the phone too, and stands still for reduced motion", () => {
  const css = plain(fs.readFileSync(web("appearance.css"), "utf8"));
  const snow = "[data-ui-theme=snow]";
  // The flakes are drawn on body::after, the layer Snow's missing bottom strip leaves free.
  assert.match(css, /\[data-ui-theme=snow\] body::after \{\n  content:""; position:fixed; inset:-240px 0 0 0;/);
  for (const n of [1, 2, 3]) {
    assert.ok(fs.existsSync(web("themes/snow", `flake-${n}.svg`)), `flake-${n}.svg`);
    assert.ok(css.includes(`themes/snow/flake-${n}.svg`), `flake-${n} is not used`);
  }
  // One 120px step must put every flake size back where it started, or the fall jumps once a loop.
  const sizes = [...css.matchAll(/flake-\d\.svg"\) [^,;]*? \/ (\d+)px \1?px/g)].map((m) => Number(m[1]));
  assert.deepEqual(sizes, [240, 240, 240], "all three tiles are the same size, so one step suits them all");
  for (const size of sizes) assert.equal(240 % size, 0, `${size} does not divide the 240px step`);
  assert.match(css, /@keyframes snow-falling \{ from \{ transform:translate3d\(0,0,0\); \} to \{ transform:translate3d\(0,240px,0\); \} \}/);
  // The bottom strips are hidden on a phone; Snow's flakes must be put back.
  assert.match(css, /\[data-ui-theme=snow\] body::after \{ display:block; \}/);
  // Less movement means the flakes hold still, not that they disappear.
  assert.match(css, /@media \(prefers-reduced-motion:reduce\) \{ [^\n]*\[data-ui-theme=snow\] body::after \{ animation:none; \} \}/);
});

test("each celebration the drop-down offers can really be drawn, and the server accepts it", () => {
  const effects = vm.createContext({});
  vm.runInContext(read("celebration.js"), effects);
  const names = Object.keys({...vm.runInContext("REWARD_EFFECTS", effects)});
  for (const wanted of ["snow", "bubbles", "petals", "sparkles"]) assert.ok(names.includes(wanted), `${wanted} is missing`);
  const counts = read("celebration.js");
  const en = read("i18n/en.js"), de = read("i18n/de.js");
  const css = read("style.css");
  for (const name of names) {
    assert.ok(new RegExp(`\\b${name}:\\d`).test(counts), `${name} has no number of pieces`);
    assert.ok(en.includes(`ui_reward_effect_${name}:`), `${name} has no English word`);
    assert.ok(de.includes(`ui_reward_effect_${name}:`), `${name} has no German word`);
    // Balloons, confetti and bubbles carry no glyph, so they must be drawn by the stylesheet instead.
    const glyphless = !vm.runInContext(`REWARD_EFFECTS["${name}"][0]`, effects);
    if (glyphless) assert.ok(css.includes(`[data-effect="${name}"]`), `${name} has no picture and no stylesheet rule`);
  }
  const schemas = plain(fs.readFileSync(path.join(__dirname, "../../household/schemas.py"), "utf8"));
  const allowed = /RewardEffect = Literal\[([\s\S]*?)\]/.exec(schemas)[1];
  for (const name of names) assert.ok(allowed.includes(`"${name}"`), `the server would refuse ${name}`);
});
