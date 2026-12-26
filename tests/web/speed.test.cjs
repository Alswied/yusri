// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// How fast Home opens (Hadi, 4 Dec 2026): one request per answer, and no second drawing of Home 10 s after opening.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const web = path.join(__dirname, '../../household/web');
const core = fs.readFileSync(path.join(web, 'core.js'), 'utf8');
const chrome = fs.readFileSync(path.join(web, 'chrome.js'), 'utf8');

test('the same read asked for twice at once is sent once', async () => {
  const code = core.match(/const readsInFlight = new Map\(\);\nfunction readOnce\(path\) \{[\s\S]*?\n\}/)[0];
  let sent = 0;
  const context = vm.createContext({ Map, fetch: async () => { sent += 1; await new Promise((r) => setTimeout(r, 5)); return { ok: true, headers: { get: () => null }, text: async () => '{"a":1}' }; } });
  const readOnce = vm.runInContext(`${code}; readOnce`, context);
  const [a, b] = await Promise.all([readOnce('/api/status'), readOnce('/api/status')]);
  assert.equal(sent, 1);
  assert.equal(a.text, b.text);
  await readOnce('/api/status');
  assert.equal(sent, 2, 'a later read asks again: nothing is kept after the answer');
  assert.match(core, /res = reads && !Object\.keys\(options\)\.length \? await readKnown\(path\)/);
  assert.match(core, /if \(reads && asked !== navSeq\) throw new Error\("stale"\);/, 'each caller still checks its own page');
});

test('the first change check only records where things stand', () => {
  assert.match(chrome, /if \(changesSeen === null\) \{ changesSeen = at; return; \}/);
  assert.match(chrome, /fetch\("\/api\/changes"\)\.then\(\(r\) => \(r\.ok \? r\.json\(\) : null\)\)\.then\(\(d\) => \{ if \(d && changesSeen === null\) changesSeen = d\.at; \}\)/);
});
