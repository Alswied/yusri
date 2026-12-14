// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Lazy pictures and searches that wait for typing to pause (Hadi, 4 Dec 2026).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const web = path.join(__dirname, '../../household/web');
const core = fs.readFileSync(path.join(web, 'core.js'), 'utf8');

test('pictures load lazily and decode without holding up the page', () => {
  assert.match(core, /if \(tag === "img"\) \{ if \(!\("loading" in attrs\)\) node\.loading = "lazy"; if \(!\("decoding" in attrs\)\) node\.decoding = "async"; \}/);
});

test('a search redraws once typing pauses', async () => {
  const code = core.match(/function soon\(fn, ms = 150\) \{[\s\S]*?\n\}/)[0];
  const soon = vm.runInContext(`${code}; soon`, vm.createContext({ setTimeout, clearTimeout }));
  let runs = 0, last = '';
  const typed = soon((v) => { runs += 1; last = v; }, 20);
  for (const v of ['m', 'mi', 'mil']) typed(v);
  await new Promise((r) => setTimeout(r, 60));
  assert.equal(runs, 1); assert.equal(last, 'mil');
  for (const page of ['pages/purchases.js', 'pages/stock.js']) {
    assert.match(fs.readFileSync(path.join(web, page), 'utf8'), /oninput: soon\(\(e\) =>/, page);
  }
});
