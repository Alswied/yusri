// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const { plain: noModuleLines } = require("./sources.cjs");  // this file has a plain() of its own, for copying
const source = noModuleLines(fs.readFileSync(path.join(__dirname, '../../household/web/appearance.js'), "utf8"));
function harness(initial = {}, options = {}) {
  const storage = new Map(Object.entries(initial)), tokens = new Map(), events = {}, media = {};
  const root = { dataset: { theme: initial.theme || 'burgundy' }, style: { setProperty: (k,v) => tokens.set(k,v), removeProperty: (k) => tokens.delete(k) } };
  const links = new Map();
  const ctx = vm.createContext({ JSON, Object, document: { documentElement: root,
    querySelector: (selector) => ({ setAttribute: (k,v) => links.set(selector + ':' + k,v) }) },
    person: null,
    window: { addEventListener: (event,fn) => { events[event] = fn; } },
    matchMedia: (query) => (media[query] ||= { matches:query.includes('color-scheme') ? !!options.dark : !!options.reduced,
      addEventListener(event, fn) { this.change = fn; } }),
    store: { get: (key) => storage.has(key) ? storage.get(key) : null, set: (key,value) => { if (!options.blocked) storage.set(key,value); } },
    logoSvg: (colour) => colour,
    stopRoutineCelebration: () => {},
    themeMotion: () => {},
    applyLook: () => { ctx.applyAppearance(); }
  });
  vm.runInContext(source,ctx);
  return { ctx, storage, root, tokens, links, events, media, run: (js) => vm.runInContext(js,ctx) };
}
const plain = (x) => JSON.parse(JSON.stringify(x));

test('new devices default to Family, Burgundy, device appearance and Botanical decoration', () => {
  const h = harness({}, { dark:true }); h.ctx.applyAppearance();
  assert.equal(h.root.dataset.uiStyle,'family'); assert.equal(h.root.dataset.mode,'dark');
  assert.equal(h.root.dataset.uiDecoration,'botanical');
  assert.equal(JSON.parse(h.storage.get('appearance.v1')).appearance,'auto');
  h.storage.set('theme','blue'); // a preexisting person chooses their identity accent
  h.ctx.applyAppearance(); assert.equal(h.root.dataset.uiStyle,'family');
});

test('a device with the old accent/mode keys gets the family board too, and its old keys stay', () => {
  // The old look is gone (Hadi, 4 Dec 2026): one layout for everyone, signed in or not.
  const h = harness({ theme:'blue', mode:'dark' });
  assert.equal(h.ctx.appearancePreference().style,'family'); h.ctx.applyAppearance();
  assert.equal(h.root.dataset.uiStyle,'family');
  h.ctx.setAppearance({ scheme:'olive' });
  assert.equal(h.root.dataset.uiStyle,'family'); assert.equal(h.storage.get('theme'),'blue');
});

test('retired Plain preferences migrate to Family while preserving the chosen palette and settings', () => {
  const saved = {version:1,style:'plain',appearance:'dark',canvas:'white',scheme:'forest',typography:'sans',decoration:'botanical',motion:'reduced'};
  const h = harness({'appearance.v1':JSON.stringify(saved)});
  h.ctx.applyAppearance();
  assert.equal(h.root.dataset.uiStyle,'family');
  assert.equal(h.root.dataset.uiScheme,'forest');
  assert.equal(h.root.dataset.uiDecoration,'botanical');
  assert.equal(h.tokens.get('--brand'),'#A9D6B2');
  assert.deepEqual(plain(JSON.parse(h.storage.get('appearance.v1'))),{...saved,style:'family',textSize:100});
});

test('Family palette, mode, decoration and motion round-trip through device storage', () => {
  const h = harness(); h.ctx.setAppearance({ appearance:'dark',decoration:'botanical',motion:'reduced' });
  const next = harness(Object.fromEntries(h.storage)); next.ctx.applyAppearance();
  assert.deepEqual(plain(next.ctx.appearancePreference()), { version:1,style:'family',appearance:'dark',canvas:'rosewood',typography:'playful',decoration:'botanical',motion:'reduced',textSize:100 });
  next.ctx.setAppearance({ scheme:'rose' }); assert.equal(next.root.dataset.uiDecoration,'botanical');
  assert.equal(next.ctx.appearancePreference().decoration,'botanical');
  assert.equal(next.tokens.get('--bg'),'#0C0909');
});

test('text size uses 90–125% bounds in five-percent steps and resets to the default', () => {
  const h = harness();
  h.ctx.setAppearance({textSize:125});
  assert.equal(h.ctx.appearancePreference().textSize,125);
  assert.equal(h.tokens.get('--ui-text-scale'),'1.25');
  h.ctx.setAppearance({textSize:130});
  assert.equal(h.ctx.appearancePreference().textSize,100);
  h.ctx.setAppearance({textSize:90});
  assert.equal(h.tokens.get('--ui-text-scale'),'0.9');
  h.ctx.setAppearance({},true);
  assert.equal(h.ctx.appearancePreference().textSize,100);
});

test('color combinations and typography change the selected theme independently', () => {
  const h = harness();
  h.ctx.setAppearance({style:'family',scheme:'olive',typography:'readable',appearance:'light'});
  const next = harness(Object.fromEntries(h.storage));
  next.ctx.applyAppearance();
  assert.equal(next.root.dataset.uiStyle,'family');
  assert.equal(next.root.dataset.uiScheme,'olive');
  assert.equal(next.tokens.get('--brand'),'#455631');
  assert.match(next.tokens.get('--ui-body-font'), /Verdana/);
  next.ctx.setAppearance({scheme:'burgundy',typography:'default'});
  assert.equal(next.tokens.get('--brand'),'#7B1E3A');
  assert.match(next.tokens.get('--ui-heading-font'), /Georgia/);
});

test('OS appearance updates auto mode; explicit light ignores dark OS; reduced motion always wins', () => {
  const h = harness(); h.ctx.applyAppearance();
  const dark = h.media['(prefers-color-scheme: dark)']; dark.matches = true; dark.change();
  assert.equal(h.root.dataset.mode,'dark');
  h.ctx.setAppearance({ appearance:'light',motion:'standard' }); assert.equal(h.root.dataset.mode,'light');
  const reduced = h.media['(prefers-reduced-motion: reduce)']; reduced.matches = true; reduced.change();
  assert.equal(h.root.dataset.uiMotion,'reduced'); reduced.matches = false; reduced.change();
  assert.equal(h.root.dataset.uiMotion,'standard');
});

test('explicit reset restores defaults without erasing legacy identity choices', () => {
  const h = harness({theme:'blue',mode:'dark'}); h.ctx.setAppearance({decoration:'atmosphere'});
  h.ctx.setAppearance({},true);
  assert.deepEqual(plain(h.ctx.appearancePreference()), {version:1,style:'family',appearance:'auto',canvas:'rosewood',typography:'playful',decoration:'botanical',motion:'standard',textSize:100});
  assert.equal(h.storage.get('theme'),'blue'); assert.equal(h.storage.get('mode'),'dark');
});

test('White keeps a white canvas and palette-tinted surfaces and restores Family decoration in dark or Rosewood', () => {
  const h = harness();
  h.ctx.setAppearance({canvas:'white',decoration:'botanical'});
  const next = harness(Object.fromEntries(h.storage));
  next.ctx.applyAppearance();
  assert.equal(next.root.dataset.uiCanvas,'white');
  assert.equal(next.tokens.get('--bg'),'#FFFFFF');
  assert.equal(next.tokens.get('--card'),'#F2EFF0');
  assert.equal(next.root.dataset.uiDecoration,'none');
  assert.equal(next.ctx.appearancePreference().decoration,'botanical');
  const dark = next.media['(prefers-color-scheme: dark)'];
  dark.matches = true; dark.change();
  assert.equal(next.tokens.get('--bg'),'#0C0809');
  assert.equal(next.root.dataset.uiDecoration,'botanical');
  dark.matches = false; dark.change();
  assert.equal(next.root.dataset.uiCanvas,'white');
  next.ctx.setAppearance({canvas:'unknown'});
  assert.equal(next.ctx.appearancePreference().canvas,'rosewood');
  assert.equal(next.tokens.get('--bg'),'#EFE9EC');
  assert.equal(next.root.dataset.uiDecoration,'botanical');
});

test('corrupt/future preferences do not erase saved data or activate invalid style names', () => {
  for (const raw of ['{broken','{"version":99,"style":"kids"}','{"version":1,"style":"__proto__"}']) {
    const h = harness({theme:'blue','appearance.v1':raw}); h.ctx.applyAppearance();
    assert.equal(h.root.dataset.uiStyle,'family'); assert.equal(h.storage.get('appearance.v1'),raw);
  }
});

test('storage failure reports non-persistence but still applies the choice in this tab', () => {
  const h = harness({}, {blocked:true});
  assert.equal(h.ctx.setAppearance({scheme:'olive'}),false);
  assert.equal(h.root.dataset.uiStyle,'family'); assert.equal(h.ctx.appearancePreference().scheme,'olive');
  assert.equal(h.storage.has('appearance.v1'),false);
});

test('another tab updates the current appearance through the storage event', () => {
  const h = harness(); h.ctx.setAppearance({scheme:'rose'});
  h.storage.set('appearance.v1',JSON.stringify({version:1,style:'family',appearance:'light'}));
  h.events.storage({key:'appearance.v1'}); assert.equal(h.root.dataset.uiStyle,'family');
});

function rgb(hex) { return hex.slice(1).match(/../g).map((s) => parseInt(s,16)/255); }
function luminance(hex) { return rgb(hex).map((n) => n <= .04045 ? n/12.92 : ((n+.055)/1.055)**2.4).reduce((sum,n,i) => sum+n*[.2126,.7152,.0722][i],0); }
function contrast(a,b) { const x=luminance(a), y=luminance(b); return (Math.max(x,y)+.05)/(Math.min(x,y)+.05); }
const palettes = harness().run('UI_COLOR_SCHEMES');
assert.equal(Object.keys(palettes).length,7);
assert.equal(harness().run('Object.keys(UI_STYLES).join(",")'),'family');
for (const [name,palette] of Object.entries(palettes)) for (const mode of ['light','dark']) test(`${name}/${mode}: text, muted text, primary text and input boundaries meet token contrast targets`, () => {
  const p=palette[mode];
  for (const bg of [p.bg,p.card]) {
    assert.ok(contrast(p.ink,bg)>=4.5, `ink: ${contrast(p.ink,bg)}`);
    assert.ok(contrast(p.soft,bg)>=4.5, `soft: ${contrast(p.soft,bg)}`);
    assert.ok(contrast(p.line,bg)>=3, `boundary: ${contrast(p.line,bg)}`);
  }
  assert.ok(contrast(p.foreground,p.brand)>=4.5, `button: ${contrast(p.foreground,p.brand)}`);
});

test('seven palettes avoid blue, cyan and cold violet; their tint applies to Family tree paper', () => {
  for (const style of Object.values(palettes)) for (const mode of ['light','dark']) for (const hex of Object.values(style[mode])) {
    const [r,g,b]=rgb(hex), hi=Math.max(r,g,b), lo=Math.min(r,g,b), d=hi-lo;
    if (d<.05) continue;
    let hue=hi===r ? ((g-b)/d)%6 : hi===g ? (b-r)/d+2 : (r-g)/d+4;
    hue=(hue*60+360)%360;
    assert.ok(hue<170 || hue>285, `${hex} has excluded hue ${hue}`);
  }
  const css = noModuleLines(fs.readFileSync(path.join(__dirname, '../../household/web/appearance.css'), "utf8"));
  assert.match(css,/html\[data-ui-scheme=terracotta\] \{ --botanical-filter:hue-rotate\(15deg\); \}/);
  assert.match(css,/html\[data-ui-scheme=graphite\] \{ --botanical-filter:grayscale\(/);
  assert.match(css,/html\[data-ui-style=family\]\[data-ui-decoration=botanical\] \.ui-family-hero::before/);
  assert.match(css,/html\[data-ui-style\] \.ui-family-home \.ui-family-board-grid/);
  assert.match(css,/html\[data-ui-style\] \.ui-rail-brand/);
  const page = ['schedule-ui.js','chrome.js','pages/home.js','pages/calendar.js','pages/scan.js']
    .map((f) => noModuleLines(fs.readFileSync(path.join(__dirname, '../../household/web', f), "utf8"))).join('\n');
  assert.doesNotMatch(page,/familyBoardOn|scheduleStyleOn/, 'no old-layout switch is left');
});

test('the retired Plain style has no renderer or selector; Family keeps its themed board layout', () => {
  const css = noModuleLines(fs.readFileSync(path.join(__dirname, '../../household/web/appearance.css'), "utf8"));
  const appearance = noModuleLines(fs.readFileSync(path.join(__dirname, '../../household/web/appearance.js'), "utf8"));
  assert.doesNotMatch(css,/data-ui-style=plain|appearance-style/);
  assert.doesNotMatch(appearance,/ui_style_plain|class:"appearance-style"/);
  assert.match(appearance,/saved\.style !== value\.style/); // saved Plain palettes migrate to Family
  assert.match(css,/html\[data-ui-style\] \.ui-family-home \.ui-family-board-grid/);
});

test('Snow theme: one choice sets a fixed look; font, text size and motion stay free; Standard brings the old look back', () => {
  const h = harness({}, { dark:true });
  h.ctx.setAppearance({ scheme:'olive', appearance:'dark', decoration:'botanical' });
  const before = plain(JSON.parse(h.storage.get('appearance.v1')));
  h.ctx.setAppearance({ theme:'snow' });
  assert.equal(h.root.dataset.uiTheme,'snow'); assert.equal(h.root.dataset.uiScheme,'snow');
  assert.equal(h.root.dataset.uiDecoration,'none');
  // Light or dark stays the person's own choice, over the device's; each theme has both (VD-04).
  assert.equal(h.root.dataset.mode,'dark'); assert.equal(h.tokens.get('--bg'),'#08131F'); assert.equal(h.tokens.get('--brand'),'#84ACD0'); assert.equal(h.tokens.get('--ui-on-board'),'#F2F0ED');
  h.ctx.setAppearance({ appearance:'light' });
  assert.equal(h.root.dataset.mode,'light'); assert.equal(h.tokens.get('--bg'),'#CFE2F5'); assert.equal(h.tokens.get('--brand'),'#095AA0'); assert.equal(h.tokens.get('--ui-on-board'),'#14334A');
  h.ctx.setAppearance({ appearance:'auto' }); assert.equal(h.root.dataset.mode,'dark','this device is dark');
  h.ctx.setAppearance({ appearance:'dark' });
  h.ctx.setAppearance({ typography:'classic', textSize:110, motion:'reduced' });
  assert.equal(h.root.dataset.uiTheme,'snow');
  const saved = JSON.parse(h.storage.get('appearance.v1'));
  assert.equal(saved.typography,'classic'); assert.equal(saved.textSize,110); assert.equal(saved.motion,'reduced');
  h.ctx.setAppearance({ theme:undefined });
  assert.equal(h.root.dataset.uiTheme,undefined); assert.equal(h.root.dataset.uiScheme,'olive');
  assert.equal(h.root.dataset.mode,'dark'); assert.equal(h.root.dataset.uiDecoration,before.decoration);
});

test('an unknown theme name is dropped and changes nothing', () => {
  const h = harness(); h.ctx.setAppearance({ theme:'nope' });
  assert.equal(h.root.dataset.uiTheme,undefined);
  assert.equal(JSON.parse(h.storage.get('appearance.v1')).theme,undefined);
});

test('every theme has its art, routine pictures and words in both languages', () => {
  const web = path.join(__dirname,'../../household/web');
  const h = harness();
  const themes = h.run('JSON.stringify(Object.fromEntries(Object.entries(UI_THEMES).map(([k,v]) => [k,{missing:v.missing || [], routines:v.routines ?? true}])))');
  const css = noModuleLines(fs.readFileSync(path.join(web,'appearance.css'), "utf8"));
  for (const [key,{missing,routines}] of Object.entries(JSON.parse(themes))) {
    // Lanterns uses one full board picture plus a top one; the light themes a top and a bottom picture.
    // Snow's board picture already holds the corner branches, so it needs no top picture of its own.
    const art = key === 'snow' ? ['board','hero']
      : key === 'lanterns' ? ['board','top','hero'] : ['top','bottom','hero','sidebar'];
    for (const f of art) assert.ok(fs.existsSync(path.join(web,'themes',key,f+'.webp')),`${key} ${f}`);
    assert.match(css,new RegExp(`\\[data-ui-theme=${key}\\] \\{`),`${key} css`);
    // A theme may bring no routine pictures at all; then every activity keeps the one it usually has.
    if (routines === true) for (const [set,color] of [['neutral','green'],['pink','pink'],['blue','blue']])
      for (const f of fs.readdirSync(path.join(web,'routine-icons',set))) {
        const name = f.replace(/_(green|pink|blue)\.webp$/,`_${color}.webp`);
        if (missing.some((a) => name.startsWith(a + '_'))) continue;
        assert.ok(fs.existsSync(path.join(web,'themes',key,'routines',set,name)),`${key} ${set}/${name}`);
      }
    for (const lang of ['en','de'])
      assert.match(noModuleLines(fs.readFileSync(path.join(web,`i18n/${lang}.js`), "utf8")),new RegExp(`\\bui_theme_${key}:`),`${lang} ${key}`);
  }
  const routines = noModuleLines(fs.readFileSync(path.join(web,'pages/routines.js'), "utf8"));
  assert.match(routines,/uiTheme\(\)\?\.folder\) img\.setAttribute\("src", themedArt\(img\.getAttribute\("src"\)\)\)/);
  h.ctx.setAppearance({ theme:'snow' });
  assert.equal(h.run("themedArt('routine-icons/pink/read_pink.webp')"),'themes/snow/routines/pink/read_pink.webp');
  h.ctx.setAppearance({ theme:'lanterns' });
  assert.equal(h.run("themedArt('routine-icons/pink/read_pink.webp')"),'themes/lanterns/routines/pink/read_pink.webp');
  h.ctx.setAppearance({ theme:'garden' });
  assert.equal(h.run("themedArt('routine-icons/pink/read_pink.webp')"),'themes/garden/routines/pink/read_pink.webp');
  // A theme without its own picture shows the usual one.
  assert.equal(h.run("themedArt('routine-icons/pink/wake_up_pink.webp')"),'routine-icons/pink/wake_up_pink.webp');
  h.ctx.setAppearance({ theme:undefined });
  assert.equal(h.run("themedArt('routine-icons/pink/read_pink.webp')"),'routine-icons/pink/read_pink.webp');
  for (const lang of ['en','de']) {
    const text = noModuleLines(fs.readFileSync(path.join(web,`i18n/${lang}.js`), "utf8"));
    for (const k of ['ui_theme','ui_theme_none','ui_theme_locked','ui_appearance_info_theme']) assert.match(text,new RegExp(`\\b${k}:`),`${lang} ${k}`);
  }
});

test('sign-in shows no theme pictures and keeps its own title colour', () => {
  const css = noModuleLines(fs.readFileSync(path.join(__dirname,'../../household/web/appearance.css'), "utf8"));
  assert.match(css,/body:has\(header\.ui-login-header\)::before \{ background:var\(--th-board\); \}/);
  assert.match(css,/body:has\(header\.ui-login-header\)::after \{ display:none; \}/);
  assert.match(css,/header:not\(\.ui-login-header\) h1#title/);
});

test('the sidebar logo and Yusri line up with the menu icons and words', () => {
  const css = noModuleLines(fs.readFileSync(path.join(__dirname,'../../household/web/appearance.css'), "utf8"));
  assert.match(css,/nav:not\(\[data-collapsed=true\]\) \.ui-rail-brand \{ padding-inline:9px 8px; gap:8px; \}/);
  assert.match(css,/\.ui-rail-brand \.ui-brand-logo \{ width:30px; height:30px;/);
});

test('Lanterns has the shiny look and its reward mark; the sidebar picture never covers the menu', () => {
  const web = path.join(__dirname,'../../household/web');
  const css = noModuleLines(fs.readFileSync(path.join(web,'appearance.css'), "utf8"));
  for (const key of ['lanterns']) {
    assert.ok(!fs.existsSync(path.join(web,'themes',key,'reward-star.svg')),'its own star went: gold is the same in every theme (Hadi, 26 Dec 2026)');
    assert.match(css,new RegExp(`\\[data-ui-theme=${key}\\] \\{\\n  --gd-ink:`),key);
  }
  // Snow left the shiny group on 10 December 2026: no gold rule may name it again.
  assert.doesNotMatch(css,/data-ui-theme=snow[^{]*--gd-/);
  assert.ok(!css.includes(':is([data-ui-theme=snow],[data-ui-theme=lanterns])'),'Snow is out of the shiny group');
  // Hadi, 23 December 2026: text stays clear. The picture stands in the free space under the last menu entry, never behind a word,
  // and never cut or faded: where there is too little room it is left out (rail-picture.test.cjs runs the measuring).
  assert.match(css,/nav::after \{\n    content:""; position:absolute; inset:auto 0 var\(--rail-art-foot,58px\); height:var\(--rail-art,0px\); z-index:-1; pointer-events:none;\n    background:var\(--th-sidebar\) center bottom \/ contain no-repeat;\n  \}/);
  // Every theme but Snow sets its own picture (its page is full of trees: Hadi, 24 December 2026), so clicking the foot of the rail folds the bar in all of them.
  assert.equal((css.match(/--th-sidebar:url\("themes\//g)||[]).length, 5, 'Snow and Lanterns have none (Hadi, 24 and 26 Dec 2026)');
  // ...and clicking that picture folds the bar, as the ‹ button does. It used to work only for the botanical
  // decoration; Hadi asked for it on the themed pictures too (10 December 2026).
  const chrome = noModuleLines(fs.readFileSync(path.join(__dirname, "../../household/web/chrome.js"), "utf8"));
  // "tabs.onclick" appears twice in the file -- the other is a plain "= null" -- so anchor on the handler itself.
  const at = chrome.indexOf("tabs.onclick = (event)");
  assert.ok(at > 0, "the rail click handler is gone");
  const handler = chrome.slice(at, at + 900);
  assert.doesNotMatch(handler, /uiDecoration !== "botanical"/, 'the fold must not be limited to one decoration');
  assert.match(handler, /if \(art\.backgroundImage === "none"\) return;/, 'no picture, no fold');
  assert.match(handler, /if \(!\(height > 0\) \|\| Number\.isNaN\(up\)\) return;/);
  assert.match(handler, /event\.clientY >= bottom - height && event\.clientY <= bottom\) toggleSidebar\(\)/);
  assert.match(css,/nav :is\(\.ui-rail-brand,\.ui-rail-pages\) \{ flex-shrink:0; \}/);
});

test('theme touch-ups (4 Dec 2026): highlight colours, Ask Yusri, notices, pictures and a narrower sidebar', () => {
  const web = path.join(__dirname,'../../household/web');
  const css = noModuleLines(fs.readFileSync(path.join(web,'appearance.css'), "utf8"));
  // Snow (10 December 2026): a light theme built from Hadi's mockup, so its colours are plain --family-* ones.
  assert.match(css,/--family-label:#095AA0; --family-action:#095AA0;/);
  // Lanterns: buttons in its green.
  assert.match(css,/--gd-capture:linear-gradient\(100deg,#0B5C5A,#043B3C\)/);
  // Ask Yusri always takes the highlighted buttons' colour.
  assert.match(css,/\.ui-ask-launcher \{\n  background:var\(--gd-capture\);/);
  assert.match(css,/background:var\(--family-action,var\(--brand\)\);/);
  // Notices are white on their dark bar in every theme.
  assert.match(css,/html\[data-ui-style\]\[data-ui-theme\] :is\(\.toast,\.toast \.grow,\.toast-act\) \{ color:#FFFFFF; \}/);
  // Light themes: the top picture is measured into the free space (0.1.162), sidebar picture under the menu.
  assert.equal((css.match(/--th-top-keep:0; --th-top-x:\.45; --th-top-f:\.5; --th-top-w:min\(\d+px,\d+vw\);/g)||[]).length,5);
  // The focus of a top picture sits at --th-top-x of the page area beside the side menu, --th-top-y under the top edge.
  assert.match(css,/var\(--th-top\) var\(--th-top-pos,calc\(var\(--content-side-offset,0px\) \+ \(100vw - var\(--content-side-offset,0px\)\) \* var\(--th-top-x,\.5\) - var\(--th-top-w,min\(230px,17vw\)\) \* var\(--th-top-f,0\)\)\) var\(--th-top-y,0\)/);
  // Nothing lies over Snow's board picture: the haze that used to hid the branches in its corners is gone, and
  // the greeting and date keep their contrast with a glow on the letters instead (measured 3.94:1 for the 48px
  // greeting, which needs 3:1, and 4.76:1 for the small date, which needs 4.5:1).
  assert.match(css,/--th-tile:url\("themes\/snow\/board\.webp"\);/);
  assert.doesNotMatch(css,/--th-tile:linear-gradient[^;]*themes\/snow\/board/);
  // The sky itself is lighter behind the words since 25 December 2026 (Hadi: no other theme has boxes): 8.4 at the lowest, measured. The picture stays as it is.
  assert.match(css,/\.snowfall:not\(\.snowfront\) \{ background:linear-gradient\(rgb\(240 247 255 \/ \.6\) 0 120px,/);
  assert.doesNotMatch(css,/text-shadow:0 0 3px #F4F9FF/);
  assert.doesNotMatch(css,/\[data-ui-theme=snow\][^{}]*(?:\.greet-date|h1#title|\.ui-home-controls|\.greet)[^{}]*\{[^}]*background:var\(--family-panel\)/,"no box round the greeting, the date or the people");
  assert.match(css,/@media \(min-width:778px\) \{ html\[data-ui-style\] header :is\(#help,#who,#back\) \{ background:var\(--family-panel\); \} \}/);
  // The corner branches I drew into a phone's header lay right over its controls: measured on a 375px screen the
  // right one covered x 271-375 with the ⓘ at 238-282 and the person's button at 288-363 underneath it. Nothing
  // decorative may sit on top of them, so a phone goes without (Hadi, 10 December 2026).
  assert.doesNotMatch(css,/corner-(left|right)\.webp/, 'no rule may put a branch over a phone\'s controls');
  for (const f of ["corner-left.webp","corner-right.webp"])
    assert.ok(!fs.existsSync(path.join(__dirname, "../../household/web/themes/snow", f)), `${f} is no longer used`);
  assert.match(css,/\[data-ui-theme=snow\] \{\n(?:.*\n)*?  --th-top:none;/);
  assert.match(css,/--th-top:url\("themes\/lanterns\/top\.webp"\); --th-top-x:\.4; --th-top-f:\.55;/);
  assert.match(css,/url\("themes\/lanterns\/top-glow\.svg"\) var\(--th-top-pos,calc\(var\(--content-side-offset,0px\) \+ \(100vw - var\(--content-side-offset,0px\)\) \* var\(--th-top-x\) - var\(--th-top-w\) \* var\(--th-top-f,0\)\)\) 0/);
  assert.match(css,/--rail-width:var\(--rail-fit,clamp\(164px,12vw,180px\)\);/);
  const js = noModuleLines(fs.readFileSync(path.join(web,'appearance.js'), "utf8"));
  assert.match(js,/brand:"#0B5C5A"/);
});

test('signed out, the sign-in page shows the look of the last person who signed in on this device', () => {
  const web = path.join(__dirname,'../../household/web');
  const js = noModuleLines(fs.readFileSync(path.join(web,'appearance.js'), "utf8"));
  const fn = js.match(/function signedOutAppearanceKey\(\) \{[\s\S]*?\n\}/)[0];
  const data = new Map();
  const store = { get:(k) => data.has(k) ? data.get(k) : null, set:(k,v) => data.set(k,v) };
  const key = new Function('store','UI_APPEARANCE_KEY','userAppearanceKey', `${fn}; return signedOutAppearanceKey;`)(store,'appearance.v1',(id) => `appearance.v1.user.${id}`);
  assert.equal(key(),'appearance.v1');
  data.set('lastPerson','7');
  assert.equal(key(),'appearance.v1','no saved look for that person yet: the device look');
  data.set('appearance.v1.user.7','{"theme":"lanterns"}');
  assert.equal(key(),'appearance.v1.user.7');
  assert.match(js,/if \(!person\) store\.set\("lastPerson", ""\);/);
  assert.match(noModuleLines(fs.readFileSync(path.join(web,'pages/home.js'), "utf8")),/store\.set\("lastPerson", String\(p\.id\)\)/);
  assert.match(noModuleLines(fs.readFileSync(path.join(web,'start.js'), "utf8")),/if \(person\) store\.set\("lastPerson", String\(person\.id\)\)/);
});

test('the side menu is as wide as its longest word; the sign-in page and its account icons wear the theme', () => {
  const web = path.join(__dirname,'../../household/web');
  const chrome = noModuleLines(fs.readFileSync(path.join(web,'chrome.js'), "utf8"));
  assert.match(chrome,/function fitRail\(\) \{/);
  assert.match(chrome,/document\.body\.style\.setProperty\("--rail-fit"/);
  assert.match(chrome,/showMenu\(!menuOff\);\n  fitRail\(\);/);
  assert.match(noModuleLines(fs.readFileSync(path.join(web,'core.js'), "utf8")),/requestAnimationFrame\(fitRail\)/);
  const css = noModuleLines(fs.readFileSync(path.join(web,'appearance.css'), "utf8"));
  assert.match(css,/\[data-ui-theme=lanterns\] \.login-band \{ background:var\(--gd-capture\);/);
  assert.match(css,/\[data-ui-theme=lanterns\] \.login-avatar:not\(\.login-icon\) \{ background:var\(--gd-chip\);/);
  assert.match(css,/\[data-mode\] \.login-band \{ background:var\(--family-action,var\(--brand\)\);/);
});

test('Ramadan lanterns glow on the board, the Next card and the sidebar, and stay still with less motion', () => {
  const web = path.join(__dirname,'../../household/web');
  const css = noModuleLines(fs.readFileSync(path.join(web,'appearance.css'), "utf8"));
  for (const f of ['board-glow.svg','hero-glow.svg','top-glow.svg']) assert.ok(fs.existsSync(path.join(web,'themes/lanterns',f)),f);
  assert.match(css,/\[data-ui-theme=lanterns\]\[data-ui-scheme\]\[data-mode\] body::after \{\n  display:block; inset:0;/);
  assert.match(css,/url\("themes\/lanterns\/board-glow\.svg"\) right bottom \/ cover no-repeat;/);
  assert.match(css,/background:url\("themes\/lanterns\/hero-glow\.svg"\) right bottom \/ auto 100% no-repeat;/);
  // The Next picture fills the card's height and takes its rounded corners, so its own edges never show.
  assert.match(css,/\.ui-family-hero::after \{ mask-image:linear-gradient\(to right,var\(--hero-fade\)\);/);
  assert.match(css,/ \.ui-family-hero::after \{ inset-block:0; inset-inline:auto 0; width:var\(--hero-reach\); background-position:right bottom; background-size:auto 100%; border-start-end-radius:inherit; border-end-end-radius:inherit; \}/);
  assert.match(css,/@media \(prefers-reduced-motion:no-preference\) \{\n  html\[data-ui-glow\]\[data-ui-style\]\[data-ui-theme=lanterns\]\[data-ui-scheme\]\[data-mode\]:not\(\[data-ui-motion=reduced\]\) body::after/);
  assert.match(css,/@keyframes lantern-glow \{/); assert.doesNotMatch(css,/lantern-glow-rail/,'no picture in the bar, so nothing glows there');
});

test('only the iPhone/iPad home-screen app gets the solid, unblurred top bar', () => {
  const web = path.join(__dirname,'../../household/web');
  const core = noModuleLines(fs.readFileSync(path.join(web,'core.js'), "utf8"));
  assert.match(core,/if \(navigator\.standalone === true\) document\.documentElement\.dataset\.app = "ios-home";/);
  const css = noModuleLines(fs.readFileSync(path.join(web,'appearance.css'), "utf8"));
  const rules = css.split('\n').filter((l) => l.includes('ios-home'));
  assert.ok(rules.length >= 2);
  for (const l of rules) assert.match(l,/^\s*(\/\*|  [^ ]|html\[data-app=ios-home\])/,l);
  // Every glass surface, not only the bars: an iPad in the home-screen app still showed blur (Hadi, 4 Dec 2026).
  assert.match(css,/html\[data-app=ios-home\] :is\(header,nav,\.card,[^)]*\) \{\n\s*-webkit-backdrop-filter:none !important; backdrop-filter:none !important;\n\}/);
  assert.match(css,/padding-top:calc\(6px \+ env\(safe-area-inset-top\)\)/);
});

test('the Christmas garland keeps its full size, centred in the free space of the top bar and kept whole', () => {
  const web = path.join(__dirname,'../../household/web');
  const chrome = noModuleLines(fs.readFileSync(path.join(web,'chrome.js'), "utf8"));
  assert.match(chrome,/function placeTopArt\(\) \{/);
  assert.match(chrome,/body\.style\.setProperty\("--th-top-size"/);
  assert.doesNotMatch(chrome,/room < 80/);
  assert.match(chrome,/pos = Math\.max\(menu, Math\.min\(edge - width, centred\)\);/);
  // Home decides the place and every other page reuses it, so the garland never jumps between pages.
  assert.match(chrome,/if \(!isHome && topArtHome\.has\(look\)\) pos = topArtHome\.get\(look\);/);
  assert.match(chrome,/if \(isHome\) topArtHome\.set\(look, pos\);/);
  assert.match(chrome,/for \(const done of \["animationend", "transitionend"\]\) bar\?\.addEventListener\(done, placeTopArt\);/);
  assert.match(chrome,/fitRail\(\);\n  placeTopArt\(\);/);
  assert.match(chrome,/addEventListener\("resize", \(\) => \{ fitRail\(\); placeTopArt\(\); \}\);/);
  const css = noModuleLines(fs.readFileSync(path.join(web,'appearance.css'), "utf8"));
  assert.match(css,/var\(--th-top\) var\(--th-top-pos,calc\(/);
  assert.match(css,/\[data-ui-theme=lanterns\] \{ overflow-y:scroll; \}/);
  assert.match(css,/\/ var\(--th-top-size,var\(--th-top-w,min\(230px,17vw\)\)\) auto no-repeat/);
  assert.match(css,/url\("themes\/lanterns\/top-glow\.svg"\) var\(--th-top-pos,calc\(/);
  assert.match(css,/url\("themes\/snow\/board\.webp"\);/);
  // Only Christmas is measured: Ramadan keeps its approved full size (Hadi, 4 Dec 2026).
  assert.match(chrome,/if \(!keepSet\) return clear\(\);/);
  const lanterns = css.match(/--th-top:url\("themes\/lanterns\/top\.webp"\);[^\n]*/)[0];
  assert.doesNotMatch(lanterns,/--th-top-keep/);
});

test("the icons at the top of a phone line up with each other and match the circles below", () => {
  // Hanna twice. Measured on a 375px screen before the fix: the ⓘ was a 44px ring with a 21px glyph while every
  // circle on the row under it is 32px; the Yusri mark sat on its heading's text baseline (centre 24.5 against
  // the buttons' 28); and in the row below, Lena and Mia centred on 128 but Jonas's button, Add and Edit on 124,
  // because each is a column that starts at the top and keeps its 44px tap height once the label is hidden.
  const css = noModuleLines(fs.readFileSync(path.join(__dirname, "../../household/web/appearance.css"), "utf8"));
  const at = css.indexOf("@media (max-width:777px) {");
  assert.ok(at > 0, "the phone block is gone");
  const phone = css.slice(at, css.indexOf("\n@media", at + 10));
  // the circles and their buttons share one middle
  assert.match(phone, /\.ui-home-controls :is\(\.ui-home-add,\.greet-edit,\.ui-family-roster > span,\.ui-family-roster > button\) \{\n    justify-content:center;\n  \}/,
    "the row's buttons must centre their circle once the label is hidden");
  // the heading is a row, so the mark sits in the middle of it rather than on the text baseline
  assert.match(phone, /\.ui-family-header #title \{ display:flex; align-items:center; \}/);
  // the ⓘ and Back rings are 32px inside a 44px tap area, with an 18px glyph
  assert.match(phone, /\.ui-family-header :is\(#back,#help\) \{\n    position:relative; display:grid; place-items:center; width:44px; height:44px; min-width:44px; min-height:44px;/,
    "the tap area must stay 44px");
  assert.match(phone, /:is\(#back,#help\)::before \{\n    content:""; position:absolute; inset:6px; border-radius:50%;/,
    "inset:6px on 44px is what makes the ring 32px, the size of every circle below it");
  assert.match(phone, /:is\(#back,#help\) \.ico \{ position:relative; width:18px; height:18px; \}/);
  // the person's pill is the same 32px, drawn inside a button that stays 44px tall so the tap area and the
  // name are untouched. inset is 5px and not 6px because it counts from the padding box, already inside the
  // button's own 1px border: 6px measured 30px in the browser, a pixel short of the circles.
  assert.match(phone, /\.ui-family-header #who \{\n    position:relative; isolation:isolate; height:44px; line-height:42px; padding-block:0;\n    border-color:transparent; background:none; box-shadow:none;\n  \}/);
  assert.match(phone, /#who::before \{\n    content:""; position:absolute; inset:5px 0; z-index:-1; border-radius:999px;/);
  assert.doesNotMatch(phone, /#who \{[^}]*min-height:32px/, 'shrinking the button itself clips the name and the tap area');

  // The mark's own layout must stay inside a phone query. Written without one it beat the `display:none` that
  // hides the brand at 768px and up -- it is the more specific selector -- and the Yusri mark appeared beside
  // the greeting on every wide screen. Caught at 1440px, where the brand measured 110x32 instead of nothing.
  const brandRule = /#title \.ui-home-brand \{ display:inline-flex; align-items:center; gap:\.35em; \}/;
  const at767 = css.indexOf("@media (max-width:767px) {\n  .ui-family-home-header #title .ui-home-brand");
  assert.ok(at767 > 0, "the mark's layout must sit in a max-width:767px query, not in the base rule");
  const base = css.match(/\.ui-family-home-header #title \.ui-home-brand \{\n  font-family[^}]*\}/)[0];
  assert.doesNotMatch(base, /display:/, 'the base rule must not set display: it outranks the wide display:none');
  assert.match(css.slice(at767, at767 + 200), brandRule);
});

test("A theme that paints the top-bar buttons paints the phone's inner circle, never a second ring", () => {
  // On a phone the ⓘ, Back and the person's pill are a 32px layer (::before) inside a 44px button. A theme that
  // also painted the button drew two rings round each of them (Lanterns, Hadi, 11 Dec 2026). The first check of
  // the 32px circles looked at the everyday look only, so every theme that paints these buttons is checked here.
  const css = fs.readFileSync(path.join(__dirname, "../../household/web/appearance.css"), "utf8");
  const themes = [...css.matchAll(/\[data-ui-theme=([a-z-]+)\] header :is\(#back,#help,#who\)[^{]*\{[^}]*(background|border|box-shadow)/g)].map((m) => m[1]);
  assert.ok(themes.includes("lanterns"), "the check must find the themes that paint the top-bar buttons");
  for (const theme of new Set(themes)) {
    const sel = `[data-ui-theme=${theme}] .ui-family-header`;
    const at = css.indexOf(`@media (max-width:777px) {\n  html[data-ui-style][data-ui-theme][data-ui-scheme][data-mode]${sel} :is(#back,#help)`);
    assert.ok(at > 0, `${theme}: needs a phone rule that leaves the 44px buttons bare`);
    const block = css.slice(at, css.indexOf("\n}\n", at));
    assert.match(block, /:is\(#back,#help\) \{ border:0; background:none; box-shadow:none; \}/, `${theme}: ⓘ and Back bare on a phone`);
    assert.match(block, /#who \{ border-color:transparent; background:none; box-shadow:none; \}/, `${theme}: the person's button bare on a phone`);
    assert.match(block, /:is\(#back,#help,#who\)::before \{ background:/, `${theme}: its look goes on the 32px circle`);
  }
});

test('a new person starts with the normal look, burgundy, the device light or dark, and the playful typeface', () => {
  // Hadi, 19 Dec 2026: normal theme (none), burgundy (no scheme), appearance by device, last typeface in the list.
  const h = harness(); const p = plain(h.ctx.appearancePreference());
  assert.equal(p.appearance, 'auto'); assert.equal(p.typography, 'playful');
  assert.ok(!('theme' in p) && !('scheme' in p), 'no seasonal theme and no palette other than burgundy');
});

test("one font per page: no place has a typewriter face of its own (Hadi, 23 Dec 2026)", () => {
  const web = path.join(__dirname, "../../household/web");
  for (const file of ["style.css", "appearance.css"]) {
    const css = fs.readFileSync(path.join(web, file), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    assert.doesNotMatch(css, /monospace|Menlo|Consolas|Courier/, file);
    // What names a font takes the chosen one. The two body rules before a style is set hold the plain system font.
    for (const [, value] of css.matchAll(/font-family:([^;}]+)/g)) assert.match(value, /^(?:inherit|var\(--ui-(?:body|heading)-font)/, `${file}: ${value}`);
  }
  const table = fs.readFileSync(path.join(web, "appearance.js"), "utf8").match(/const UI_TYPE_STYLES = \{([\s\S]*?)\n\};/)[1];
  for (const [, heading, body] of table.matchAll(/heading:'([^']*)', body:'([^']*)'/g)) assert.equal(heading, body, "titles and text in one font");
});

test("theme tiles: one width, the picture is the tile, the chosen one has a ring and a check mark", () => {
  const css = require("node:fs").readFileSync(require("node:path").join(__dirname, "../../household/web/appearance.css"), "utf8");
  assert.match(css, /\.appearance-theme-grid \{ display:grid; grid-template-columns:repeat\(auto-fill,minmax\(min\(140px,46%\),1fr\)\)/);
  assert.match(css, /\.appearance-theme \{[^}]*background:none;[^}]*overflow-wrap:anywhere/);
  assert.match(css, /\.appearance-theme\[aria-pressed=true\] \.appearance-theme-preview::after \{ content:"✓"/);
});
