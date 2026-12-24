// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Products (Products, Names) and Purchases (Purchases, Price check): two places in More, each a page with two
// tabs at the top (Hadi, 11 Dec 2026, option B). The pages keep their own search, Filter and ⓘ.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const read = (file) => fs.readFileSync(path.join(__dirname, '../../household/web', file), 'utf8');

// The More row of each place, run with a made-up account: who may see what, and what is on the menu bar.
function rows(allowed, onBar) {
  const models = read('pages/models.js');
  const pick = [/export const PLACES = \{[^;]+\};/, /export const placeOf = [^;]+;/, /export const placeKeys = [^;]+;/,
    /function placeRow\(place, onBar\) \{[\s\S]*?\n\}/].map((r) => models.match(r)?.[0].replace('export ', ''));
  assert.ok(pick.every(Boolean), 'the places and their More row are declared in pages/models.js');
  const context = vm.createContext({ pageAllowed: (k) => allowed.includes(k), pageRow: (icon, title, hint) => ({ title, hint }) });
  return vm.runInContext(`${pick.join('\n')}\n;({ have: placeRow("have", ${JSON.stringify(onBar)}), paid: placeRow("paid", ${JSON.stringify(onBar)}) })`, context);
}

test('More shows the two places instead of four rows', () => {
  const all = rows(['products', 'names', 'purchases', 'pricecheck'], ['calendar', 'shop']);
  assert.deepEqual(all.have, { title: 'place_have', hint: 'menu_have' });
  assert.deepEqual(all.paid, { title: 'place_paid', hint: 'menu_paid' });
  const models = read('pages/models.js');
  const pages = models.match(/const pages = \{[^}]+\};/)[0];
  for (const gone of ['products', 'purchases', 'pricecheck']) assert.doesNotMatch(pages, new RegExp(`\\b${gone}:`), `${gone} is no row of its own`);
});

test('a child never sees Purchases, and Products only as far as allowed', () => {
  const child = rows(['products', 'names'], ['calendar']);
  assert.equal(child.paid, null, 'no money for a child');
  assert.equal(child.have.title, 'place_have');
  const onlyNames = rows(['names'], ['calendar']);
  assert.equal(onlyNames.have.hint, 'menu_names', 'one page left: its own hint, and no tabs');
  assert.equal(rows([], ['calendar']).have, null, 'neither page: no row');
  const models = read('pages/models.js');
  assert.match(models, /if \(isChild\(\) && \["kids", "statistics", "purchases", "contracts", "pricecheck"\]\.includes\(k\)\) return false;/);
  assert.match(models, /if \(keys\.length < 2\) return null;/, 'one page: no tab row');
});

test('a page pinned to the menu bar takes its place out of More, and the bar choices stay', () => {
  assert.equal(rows(['products', 'names', 'purchases', 'pricecheck'], ['products']).have, null);
  assert.equal(rows(['products', 'names', 'purchases', 'pricecheck'], ['pricecheck']).paid, null);
  const choices = read('chrome.js').match(/const TAB_CHOICES = \[([^\]]+)\]/)[1];
  for (const k of ['products', 'purchases', 'pricecheck']) assert.match(choices, new RegExp(`"${k}"`));
});

test('every tab draws the tab row and its own page; Names is no longer a row on Products', () => {
  const tabs = { 'pages/stock.js': 'products', 'pages/names.js': 'names', 'pages/purchases.js': 'purchases', 'pages/market.js': 'pricecheck' };
  for (const [file, key] of Object.entries(tabs)) {
    const js = read(file);
    assert.match(js, new RegExp(`placeTabs\\("${key}"\\)`), `${file} shows the tabs`);
    assert.match(js, new RegExp(`page\\("${key}"\\)`), `${file} keeps its own page key, so its ⓘ stays`);
  }
  assert.doesNotMatch(read('pages/stock.js'), /menu_names|viewNames/);
  assert.match(read('style.css'), /\.place-tabs \{/);
});

test('market data is imported under Data and backup', () => {
  assert.match(read('pages/data.js'), /menuRow\("data", "market_title", "menu_market", via\(viewData, "set_data", viewMarket\)/);
  assert.match(read('i18n/en.js'), /market_title:"Import market data"/);
  assert.match(read('i18n/de.js'), /market_title:"Marktdaten importieren"/);
});
