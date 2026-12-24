// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const read = (file) => fs.readFileSync(path.join(__dirname, '../../household/web', file), 'utf8');

test('Calendar is the only task navigation destination', () => {
  const chrome = read('chrome.js');
  const models = read('pages/models.js');
  const calendar = read('pages/calendar.js');
  const choices = chrome.match(/const TAB_CHOICES = \[([^\]]+)\]/)?.[1];
  assert.ok(choices, 'menu choices are declared');
  assert.doesNotMatch(choices, /\btasks\b/);
  assert.match(chrome, /if \(name === "tasks"\) name = "calendar"/,
    'legacy Tasks links still open Calendar');
  assert.doesNotMatch(models, /tasks\s*:\s*viewFamilyTasks|CHILD_PAGES[^;]*tasks/);
  assert.doesNotMatch(calendar, /function viewFamilyTasks\s*\(/);
  assert.match(calendar, /function viewCalendar\s*\(/,
    'Calendar continues to render the existing task workflows');
});

test('a saved Tasks menu selection migrates to Calendar', () => {
  const chrome = read('chrome.js');
  const declarations = chrome.match(/const TAB_CHOICES = \[[^\]]+\], MOST_TABS = \d+;/)?.[0];
  const plan = chrome.match(/function tabPlan\(\) \{[\s\S]*?\n\}/)?.[0];
  assert.ok(declarations && plan, 'menu plan is present');
  const saved = JSON.stringify({ order:['tasks','shop'], on:['tasks'] });
  const context = vm.createContext({ store:{ get:() => saved }, familyBoardOn:() => true, pageAllowed:() => true });
  const result = vm.runInContext(`${declarations}\n${plan}\ntabPlan()`, context);
  assert.ok(result.order.includes('calendar'));
  assert.ok(result.on.includes('calendar'));
  assert.ok(!result.order.includes('tasks'));
  assert.ok(!result.on.includes('tasks'));
});

test('the Shop navigation label stays Shop across screen sizes and themes', () => {
  const chrome = read('chrome.js');
  assert.match(chrome, /const label = t\(TAB_LABELS\[k\] \|\| k\);/);
  assert.doesNotMatch(chrome, /matchMedia\(SIDE_MENU\)\.matches \? "ui_shopping" : "ui_lists"/);
});

test('Family page headers share Home title styling and show back only for pages currently under More', () => {
  const chrome = read('chrome.js');
  const core = read('core.js');
  const css = fs.readFileSync(path.join(__dirname, '../../household/web/appearance.css'), 'utf8');
  assert.match(chrome, /\$\("title"\)\.parentElement\.classList\.add\("ui-family-header"\)/);
  assert.match(core, /back\?\.tapped === viewMore/,
    'the header recognizes links that return to More');
  const decision = chrome.match(/const HEADER_TAB_KEYS = \{[^}]+\};\s*function headerTabKey\([^}]+\n\}\s*function listedUnderMore\([^}]+\n\}\s*function showHeaderBack\([^}]+\n\}/)?.[0];
  assert.ok(decision, 'More return visibility follows the current menu configuration');
  const context = vm.createContext({ settingOf: () => null, moreIsSettings: () => false });
  const choices = chrome.match(/const TAB_CHOICES = \[[^\]]+\], MOST_TABS = \d+;/)?.[0];
  const models = read('pages/models.js');
  const places = [/export const PLACES = \{[^;]+\};/, /export const placeOf = [^;]+;/].map((r) => models.match(r)?.[0].replace('export ', ''));
  assert.ok(places.every(Boolean), 'the two places are declared in pages/models.js');
  const check = vm.runInContext(`${choices}\n${places.join('\n')}\n${decision}\n;({listedUnderMore,showHeaderBack})`, context);
  assert.equal(check.showHeaderBack('stock', 'stock', false, false, ['calendar']), true,
    'Stock gets a back arrow when moved under More');
  assert.equal(check.showHeaderBack('waste', 'waste', true, true, ['calendar', 'waste']), false,
    'Bin collection loses the redundant arrow when moved into the bottom bar');
  assert.equal(check.showHeaderBack('waste', 'waste', true, true, ['calendar']), true,
    'Bin collection keeps its More return when not in the navigation');
  assert.equal(check.showHeaderBack('home', 'scan', false, false, ['calendar', 'shop']), false,
    'Home never gets a back arrow, for any account (a child included)');
  assert.equal(check.showHeaderBack('who', 'scan', false, false, ['calendar']), false,
    'the sign-in page never gets a back arrow');
  assert.equal(check.showHeaderBack('routines', 'routines', false, false, ['routines']), false,
    'a page directly in the side rail has no More arrow');
  assert.equal(check.showHeaderBack('routines', 'routines', false, false, ['calendar']), true,
    'a page gains a More arrow if resizing moves it out of the side rail');
  assert.equal(check.showHeaderBack('routine_detail', 'routines', true, false, ['routines']), true,
    'detail and edit flows retain their own back navigation');
  // Products and Purchases (Hadi, 11 Dec 2026): a tab of a place opened from its own tab on the bar has no
  // way back to More; opened from More it has.
  assert.equal(check.showHeaderBack('names', 'products', false, false, ['calendar', 'products']), false,
    'Names, opened from a pinned Products tab, has no More arrow');
  assert.equal(check.showHeaderBack('pricecheck', 'purchases', false, false, ['purchases']), false,
    'Price check, opened from a pinned Purchases tab, has no More arrow');
  assert.equal(check.showHeaderBack('names', 'more', false, false, ['calendar', 'shop']), true,
    'Names opened from More keeps its More arrow');
  assert.match(chrome, /window\.addEventListener\("resize", refreshBackVisibility\)/,
    'moving between screen sizes refreshes the header arrow');
  assert.ok(chrome.indexOf('$("back").onclick = back || null;') < chrome.indexOf('refreshBackVisibility();', chrome.indexOf('function topBar')),
    'the page back action is set before a generated More action is applied');
  assert.match(css, /:is\(\.ui-family-header #title, \.ui-family-home-header #title, \.ui-family-home \.greet-hi\)\s*\{[^}]*font:500 clamp\(calc\(24px \* var\(--ui-text-scale, 1\)\),calc\(2\.4vw \* var\(--ui-text-scale, 1\)\),calc\(34px \* var\(--ui-text-scale, 1\)\)\)\/1\.25 var\(--ui-heading-font\)[^}]*color:var\(--family-label\)/s,
    'page titles and the Home greeting share one type scale and color rule');
  assert.match(css, /@media \(min-width:1000px\)\s*\{\s*html\[data-ui-style\] #back\.menu-return \{ display:none !important; \}/);
  assert.doesNotMatch(css, /ui-family-week-header h1\s*\{/,
    'Calendar has no competing title override');
});

