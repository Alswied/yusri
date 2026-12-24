// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// D7: a routine says why its ticks earn no stars. D8: Download latest backup makes a new one first.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const read = (f) => fs.readFileSync(path.join(__dirname, "../../household/web", f), "utf8");
const routines = read("pages/routines.js"), data = read("pages/data.js");

test("the reason a tick earns no stars, as the server counts them", () => {
  const people = [{ id: 1, name: "Lena", role: "admin", child: false }, { id: 2, name: "Omar", role: "member", child: false }, { id: 3, name: "Mia", role: "member", child: true }, { id: 4, name: "Jonas", role: "admin", child: true }];
  const why = vm.runInNewContext(`${/function whyNoStars[\s\S]*?\n}/.exec(routines)[0]};whyNoStars`, { people, t: (k, v) => k + (v ? ":" + v.name : "") });
  assert.equal(why({ person_id: null, stars: 3 }), "stars_why_everyone"); assert.equal(why({ person_id: 1, stars: 3 }), "stars_why_admin:Lena");
  assert.equal(why({ person_id: 4, stars: 3 }), "stars_why_admin:Jonas", "an admin with a date of birth is told the right reason"); assert.equal(why({ person_id: 2, stars: 3 }), "stars_why_no_birthday:Omar");
  assert.equal(why({ person_id: 3, stars: 0 }), "stars_why_zero"); assert.equal(why({ person_id: 3, stars: 1 }), null); assert.equal(why({ person_id: 99, stars: 1 }), null, "a removed person: nothing is claimed");
});

test("it stands in the form, follows both choices, stands in the month, and is not for a child", () => {
  assert.match(routines, /personSelectOne\(r\.person_id, \(v\) => \{ r\.person_id = v; sayWhy\(\); \}\)/); assert.match(routines, /r\.stars = Number\(e\.target\.value\); sayWhy\(\);/);
  assert.match(routines, /!isChild\(\) && why,/); assert.match(/async function viewRoutine\(id\)[\s\S]*?\n}/.exec(routines)[0], /!isChild\(\) && whyNoStars\(r\) && el\("p"/);
});

test("the download makes a new backup first, and hands over nothing when that failed", async () => {
  const code = /onclick: (async \(e\) => \{  \/\/ a new one first[\s\S]*?\n        \})/.exec(data)[1];
  for (const fails of [false, true]) {
    const did = [], b = { disabled: false };
    const run = vm.runInNewContext(`(${code})`, { post: async (u) => { did.push("post " + u); if (fails) throw new Error("full"); }, location: { set href(u) { did.push("open " + u); } }, toast: () => did.push("toast"), t: (k) => k, problem: (e) => did.push("problem " + e.message) });
    await run({ currentTarget: b });
    assert.deepEqual(did, fails ? ["post /api/backup", "problem full"] : ["post /api/backup", "open /api/backup", "toast"]); assert.equal(b.disabled, false);
  }
});
