// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
//
// The page's files are plain scripts sharing one scope, so any file may use any name an earlier file declared and
// nothing in the code says so. This is the ratchet: the map of who really depends on whom is written down in
// deps.json, and a new reach across files fails here until somebody writes it down. Same idea as T-6 for Python.
//
// When a change really does need a new name from another file:  node scripts/web_deps.cjs --write
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { map, SNAPSHOT } = require('../../scripts/web_deps.cjs');

const recorded = JSON.parse(fs.readFileSync(SNAPSHOT, 'utf8'));
const now = map();

test('The scripts index.html loads, and their order, are the ones written down', () => {
  assert.deepEqual(now.files, recorded.files,
    'index.html loads different scripts than deps.json records. Run: node scripts/web_deps.cjs --write');
});

test('No file reaches for a name in another file without it being written down', () => {
  const added = [], gone = [];
  for (const f of now.files) {
    const before = recorded.needs[f] || {}, after = now.needs[f] || {};
    for (const [home, names] of Object.entries(after))
      for (const n of names) if (!(before[home] || []).includes(n)) added.push(`${f} now uses ${n} from ${home}`);
    for (const [home, names] of Object.entries(before))
      for (const n of names) if (!(after[home] || []).includes(n)) gone.push(`${f} no longer uses ${n} from ${home}`);
  }
  assert.deepEqual(added, [],
    'a file reaches into another file for a name that was not written down. If the change needs it, run '
    + 'node scripts/web_deps.cjs --write and say in the commit why the page gained a dependency');
  assert.deepEqual(gone, [],
    'these dependencies are gone, which is good: run node scripts/web_deps.cjs --write to record it');
});

test('No name is declared at the top level of two files', () => {
  assert.deepEqual(now.twice, {},
    'two scripts declare the same top-level name. They share one scope, so the later one silently wins: '
    + 'rename one. ' + JSON.stringify(now.twice));
});

test('Which files use a name from a file loaded after them is written down', () => {
  // This is allowed - nothing calls it while the page loads - but it is the fragile kind, so it is recorded.
  assert.deepEqual(now.later, recorded.used_before_it_loads,
    'a file now uses a name from a file loaded later, or stopped. Run: node scripts/web_deps.cjs --write');
});

test('The map is honest: it claims no name that the using file declares itself', () => {
  const { anyDeclared, bare } = require('../../scripts/web_deps.cjs');
  const path = require('node:path');
  const WEB = path.join(__dirname, '..', '..', 'household', 'web');
  const wrong = [];
  for (const f of now.files) {
    const mine = anyDeclared(bare(fs.readFileSync(path.join(WEB, f), 'utf8')));
    for (const [home, names] of Object.entries(now.needs[f]))
      for (const n of names) if (mine.has(n)) wrong.push(`${f}: ${n} is its own, not ${home}'s`);
  }
  assert.deepEqual(wrong, [], 'the analyser counted a file\'s own local name as a dependency');
});

test('The map is honest: a word in a comment or a string is not a dependency', () => {
  const { bare } = require('../../scripts/web_deps.cjs');
  const blanked = bare('const a = 1; // store el t\nconst b = "store el t"; /* api */ const c = `t ${a}`;');
  assert.doesNotMatch(blanked, /store/, 'a word in a comment or a string was left in');
  assert.doesNotMatch(blanked, /\bapi\b/, 'a word in a block comment was left in');
  assert.match(blanked, /const a = 1;/, 'real code was blanked');
  assert.match(blanked, /const b = "\s+";/, 'a string keeps its quotes and its length, so offsets still line up');
  assert.equal(blanked.length, 'const a = 1; // store el t\nconst b = "store el t"; /* api */ const c = `t ${a}`;'.length,
    'blanking must not change the length of the file');
});
