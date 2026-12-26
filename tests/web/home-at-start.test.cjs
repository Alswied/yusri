// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Hadi, 10 Dec 2026: opened from the iPhone's home screen at home, Yusri often showed only the shop, because the
// phone's first request came back too late and the service worker answered from its saved copy. This runs the real
// start code out of start.js with a fake connection: home is asked again before the shop is believed, and when home
// answers later Home opens by itself, unless the person has gone somewhere else.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { plain } = require("./sources.cjs");

const start = plain(fs.readFileSync(path.join(__dirname, "../../household/web/start.js"), "utf8"));
const part = start.slice(start.indexOf("const START_TRIES"), start.indexOf("// The page is loaded now"));

/** answers: for each request, true = home answered, false = the saved copy. */
function phone(answers) {
  const seen = { asked: [], went: [], shown: 0 };
  const ctx = vm.createContext({
    offlineSince: "1", navSeq: 1,
    setTimeout: (f) => setImmediate(f), Date,
    show: () => { seen.shown++; }, el: () => ({}), t: (k) => k, drawChrome: () => {},
    go: (name) => { seen.went.push(name); ctx.navSeq++; },
    api: async (p) => { seen.asked.push(p); const home = answers.shift() ?? false; ctx.offlineSince = home ? null : "1"; return home ? ["fresh"] : ["saved"]; },
  });
  vm.runInContext(part + "\nglobalThis.askHomeAgain = askHomeAgain; globalThis.homeLater = homeLater;", ctx);
  return { ctx, seen };
}
const settle = () => new Promise((r) => setTimeout(r, 50));

test("home is asked again at start, and its answer is used once it comes", async () => {
  const { ctx, seen } = phone([false, true]);
  assert.deepEqual(await ctx.askHomeAgain(["saved"]), ["fresh"]);
  assert.equal(ctx.offlineSince, null);
  assert.equal(seen.asked.length, 2);
  assert.ok(seen.shown >= 1, "the person sees that Yusri is looking for home");
});

test("away from home the saved copy stands after a few tries", async () => {
  const { ctx, seen } = phone([]);
  assert.deepEqual(await ctx.askHomeAgain(["saved"]), ["saved"]);
  assert.equal(seen.asked.length, 2, "the service worker has asked twice itself before it says away");
  assert.equal(ctx.offlineSince, "1");
});

test("at home nothing waits", async () => {
  const { ctx, seen } = phone([]);
  ctx.offlineSince = null;
  assert.deepEqual(await ctx.askHomeAgain(["fresh"]), ["fresh"]);
  assert.equal(seen.asked.length, 0);
});

test("opened on the shop, Home opens by itself once home answers", async () => {
  const { ctx, seen } = phone([false, false, true]);
  ctx.homeLater();
  await settle();
  assert.deepEqual(seen.went, ["scan"]);
});

test("once the person has moved on, nothing moves under them", async () => {
  const { ctx, seen } = phone([false, true]);
  ctx.homeLater();
  ctx.navSeq++;  // they opened something else in the shop
  await settle();
  assert.deepEqual(seen.went, []);
});

test("who is signed in and what they may do comes from the home, not from a kept list of people (review of 1.4.1, finding 6)", () => {
  const ctx = vm.createContext({}); vm.runInContext(start.match(/const signedInAs = [^\n]+/)[0] + "\nglobalThis.who = signedInAs;", ctx);
  const plainly = (x) => JSON.parse(JSON.stringify(x)), kept = [{ id: 4, name: "Mia", colour: "red", may: { shopping: "off" } }];
  assert.deepEqual(plainly(ctx.who(kept, { id: 4, name: "Mia", may: { shopping: "all" } })), { id: 4, name: "Mia", colour: "red", may: { shopping: "all" } });
  assert.equal(ctx.who([], { id: 9, name: "Ida", may: {} }).id, 9, "somebody the kept list does not know yet is signed in all the same");
  assert.match(start, /if \(session\?\.person\) \{ setPerson\(signedInAs\(family, session\.person\)\);/);
});
