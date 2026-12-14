// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
//
// Which name on the page comes from which file.
//
// The page is plain scripts sharing one scope (index.html loads them in order), so any file can use any name any
// earlier file declared, and nothing says so. This works out who really depends on whom, and `tests/web/deps.test.cjs`
// keeps the answer honest: a new reach across files has to be written down, like the Python ratchet in T-6.
//
// It reads the sources as text. Before looking for a name it blanks out comments, strings and regular expressions, so
// the word "store" in a sentence or a label is not mistaken for the function `store`. A name after a dot
// (`place.store`) is a property, not the shared name, and is not counted either.
//
//   node scripts/web_deps.cjs            prints the map
//   node scripts/web_deps.cjs --write    writes tests/web/deps.json again, after a deliberate change

const fs = require('node:fs');
const path = require('node:path');

const WEB = path.join(__dirname, '..', 'household', 'web');
const SNAPSHOT = path.join(__dirname, '..', 'tests', 'web', 'deps.json');

/** The page's files, in the order main.js brings them in. Since T-7 they are ES modules: index.html loads main.js
 *  alone, and main.js lists every file. main.js itself is not one of them. */
function order() {
  const main = fs.readFileSync(path.join(WEB, 'main.js'), 'utf8');
  return [...main.matchAll(/import (?:\{[^}]*\} from )?"\.\/([^"]+)"/g)].map((m) => m[1]);
}

/** The same code with every comment, string and regular expression turned into spaces of the same length. */
function bare(src) {
  const out = src.split('');
  const blank = (from, to) => { for (let i = from; i < to && i < out.length; i++) if (out[i] !== '\n') out[i] = ' '; };
  let i = 0;
  // what came before decides whether a slash opens a regular expression or divides
  let prev = '';
  while (i < src.length) {
    const c = src[i], two = src.slice(i, i + 2);
    if (two === '//') { let j = src.indexOf('\n', i); if (j < 0) j = src.length; blank(i, j); i = j; continue; }
    if (two === '/*') { let j = src.indexOf('*/', i + 2); j = j < 0 ? src.length : j + 2; blank(i, j); i = j; continue; }
    if (c === '"' || c === "'" || c === '`') {
      // A `...` string is text, but what stands inside its ${ } is real code: `--who:${familyEntryTone(e)}` is how the
      // Calendar asks another file for a colour. Blanking the whole thing hid such uses, and the page then broke in the
      // browser with "familyEntryTone is not defined" while every check here passed (found 10 December 2026, T-7).
      // So the text is blanked piece by piece and each ${ } is left as it stands.
      let j = i + 1, from = i + 1;
      while (j < src.length) {
        if (src[j] === '\\') { j += 2; continue; }
        if (c === '`' && src.slice(j, j + 2) === '${') {
          blank(from, j);
          let depth = 1; j += 2;
          while (j < src.length && depth > 0) {       // the code inside may itself hold braces and strings
            if (src[j] === '\\') { j += 2; continue; }
            if (src[j] === '{') depth++;
            else if (src[j] === '}') depth--;
            else if (src[j] === '"' || src[j] === "'" || src[j] === '`') {
              const quote = src[j++];
              while (j < src.length && src[j] !== quote) j += src[j] === '\\' ? 2 : 1;
            }
            j++;
          }
          from = j; continue;
        }
        if (src[j] === c) { j++; break; }
        j++;
      }
      blank(from, j - 1 >= from ? j - 1 : from);
      i = j; prev = 'str'; continue;
    }
    if (c === '/' && !/[\w$)\]]$/.test(prev)) {
      let j = i + 1, ok = false;
      while (j < src.length && src[j] !== '\n') {
        if (src[j] === '\\') { j += 2; continue; }
        if (src[j] === '[') { while (j < src.length && src[j] !== ']' && src[j] !== '\n') j++; }
        if (src[j] === '/') { ok = true; j++; break; }
        j++;
      }
      if (ok) { blank(i + 1, j - 1); i = j; prev = 'rx'; continue; }
    }
    if (!/\s/.test(c)) prev = c;
    i++;
  }
  return out.join('');
}

const DECLARE = /(?:^|[;{}]\s*)(?:export\s+)?(?:async\s+)?(?:const|let|var|function|class)\s+\*?\s*([A-Za-z_$][\w$]*)/g;

/** The parts of `a = 1, b = 2`, split only at a comma that no bracket encloses. */
function outsideBrackets(text) {
  const parts = [];
  let depth = 0, buf = '';
  for (const ch of text) {
    if ('([{'.includes(ch)) depth++;
    else if (')]}'.includes(ch)) depth--;
    if (ch === ',' && depth === 0) { parts.push(buf); buf = ''; continue; }
    buf += ch;
  }
  parts.push(buf);
  return parts;
}

/** Every name a file declares at the top level, so outside any brace. */
function declared(code) {
  const names = new Set();
  // depth of braces, counted on the blanked code so a brace in a string cannot move it
  let depth = 0, at = 0;
  const lines = code.split('\n');
  for (const line of lines) {
    if (depth === 0) {
      for (const m of line.matchAll(/^(?:export\s+)?(?:async\s+)?(?:const|let|var|function|class)\s+([A-Za-z_$][\w$]*)/g)) names.add(m[1]);
      // several on one line: const a = 1, b = 2. Split only on a comma that is outside every bracket, counted here
      // rather than guessed with a pattern: `const titleRow = (tag, title) => …` is one name, not two, and reading
      // the comma inside its brackets as a second name gave market.js a dependency on a name that is a parameter.
      const multi = line.match(/^(?:export\s+)?(?:const|let|var)\s+(.*)$/);
      if (multi && !/[{[]/.test(multi[1].split('=')[0] || '')) {
        for (const part of outsideBrackets(multi[1])) {
          const n = part.trim().match(/^([A-Za-z_$][\w$]*)\s*(=|$)/);
          if (n) names.add(n[1]);
        }
      }
    }
    for (const ch of line) { if (ch === '{' || ch === '(' || ch === '[') depth++; else if (ch === '}' || ch === ')' || ch === ']') depth--; }
    if (depth < 0) depth = 0;
    at++;
  }
  return names;
}

/** Every name a file mentions as a name of its own: not after a dot, not a property key. */
function mentioned(code) {
  const names = new Set();
  // No \b around the name: a word boundary does not see a $, so `$("view")` - core.js's own shorthand, used on
  // nearly every page - was never counted as a use of anything. What comes before and after is checked by hand here.
  // The prefix is a dot, or the dot of an a?.b - not a lone ? : `x ? entryRows(…) : …` is a use of entryRows, and
  // reading the ternary's ? as "this is a property" hid such uses until the page broke in the browser with
  // "entryRows is not defined" (found 10 December 2026, T-7).
  for (const m of code.matchAll(/((?:\?\.|\.)\s*)?([A-Za-z_$][\w$]*)/g)) {
    // place.store is a property, not the shared name - but the dots of a spread are not a property's dot:
    // `...familyOverdue(rows)` is a use of familyOverdue, and reading it as a property hid such uses until the
    // Calendar broke in the browser with "familyOverdue is not defined" (found 10 December 2026, T-7).
    if (m[1] && code[m.index - 1] !== '.') continue;
    const before = code[m.index - 1];
    if (before && /[\w$]/.test(before)) continue;   // the tail of a longer name
    names.add(m[2]);
  }
  return names;
}

/** Every name a file declares anywhere, at any depth: its own, whatever another file calls the same thing. */
function anyDeclared(code) {
  const names = new Set();
  for (const m of code.matchAll(/\b(?:const|let|var|function|class)\s+([A-Za-z_$][\w$]*)/g)) names.add(m[1]);
  for (const m of code.matchAll(/(?:function\s*\*?\s*[\w$]*\s*|\b(?:catch|for)\s*)\(([^)]*)\)/g))
    for (const part of m[1].split(',')) {
      const n = part.trim().match(/^([A-Za-z_$][\w$]*)/);
      if (n) names.add(n[1]);
    }
  for (const m of code.matchAll(/(?:^|[(,=:[]\s*|=>\s*)\(?\s*([A-Za-z_$][\w$]*)\s*\)?\s*=>/g)) names.add(m[1]);
  return names;
}

function map() {
  const files = order();
  const code = {}, owns = {}, owner = {}, twice = {};
  for (const f of files) {
    code[f] = bare(fs.readFileSync(path.join(WEB, f), 'utf8'));
    owns[f] = [...declared(code[f])].sort();
  }
  for (const f of files) for (const n of owns[f]) {
    if (owner[n] !== undefined) (twice[n] = twice[n] || [owner[n]]).push(f);
    else owner[n] = f;
  }
  const needs = {}, later = {};
  for (const f of files) {
    // A name this file declares itself, at any depth, is its own - a local `n` is not market.js's `n`.
    const mine = anyDeclared(code[f]), seen = mentioned(code[f]), from = {};
    for (const n of seen) {
      const home = owner[n];
      if (home === undefined || home === f || mine.has(n)) continue;
      (from[home] = from[home] || []).push(n);
    }
    for (const k of Object.keys(from)) from[k].sort();
    needs[f] = Object.fromEntries(Object.keys(from).sort().map((k) => [k, from[k]]));
    // A name from a file loaded after this one: it works only because nothing calls it while the page loads.
    const after = files.slice(files.indexOf(f) + 1);
    const back = Object.keys(needs[f]).filter((h) => after.includes(h)).sort();
    if (back.length) later[f] = back;
  }
  return { files, needs, later,
    twice: Object.fromEntries(Object.keys(twice).sort().map((n) => [n, twice[n]])) };
}

module.exports = { map, order, bare, declared, anyDeclared, mentioned, outsideBrackets, SNAPSHOT };

if (require.main === module) {
  const m = map();
  if (process.argv.includes('--write')) {
    fs.writeFileSync(SNAPSHOT, JSON.stringify(
      { files: m.files, needs: m.needs, used_before_it_loads: m.later, declared_twice: m.twice }, null, 1) + '\n');
    console.log('written:', path.relative(process.cwd(), SNAPSHOT));
  } else {
    let pairs = 0;
    for (const f of m.files) {
      const from = m.needs[f], total = Object.values(from).reduce((a, b) => a + b.length, 0);
      pairs += total;
      console.log(`${f}  needs ${total} names from ${Object.keys(from).length} files`);
    }
    console.log('\ntotal cross-file uses:', pairs);
    const t = Object.keys(m.twice);
    console.log('names declared in more than one file:', t.length, t.length ? '-> ' + t.join(', ') : '');
    console.log('files using a name from a file loaded later:', Object.keys(m.later).length);
  }
}
