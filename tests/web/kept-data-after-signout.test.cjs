// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// What the phone keeps so the shopping list opens without a connection belongs to the person who fetched it.
// /api/people answers differently depending on who asks: an admin's copy carries every person's full name and
// date of birth, a member's copy carries neither. The copy is kept per device, not per person, so without this
// an admin's copy stayed on the phone after they signed out and was handed to the next person while the phone
// was offline. Measured on 9 December 2026 against the real service worker, not a retelling of it.
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const sw = fs.readFileSync(path.join(WEB, "sw.js"), "utf8");

// The service worker's own listener, run as it is written, with the cache names it really uses.
function runListener() {
  const deleted = [], handlers = {};
  const ctx = {
    caches: { delete: async (name) => { deleted.push(name); return true; } },
    self: { addEventListener: (kind, fn) => { handlers[kind] = fn; } },
    fetch: async () => { throw new Error("this listener must never reach for the network"); },
    Date, console,
  };
  vm.createContext(ctx);
  const headAt = sw.indexOf("const SHELL =");
  const head = sw.slice(headAt, sw.indexOf("\n", headAt));
  const from = sw.indexOf('self.addEventListener("message"');
  assert.ok(from > 0, "the message listener moved");
  const listener = sw.slice(from, sw.indexOf("\n});", from) + 4);
  const wipe = sw.slice(sw.indexOf("let owner = 0;"), sw.indexOf("async function appFile"));
  vm.runInContext(head + "\n" + wipe + "\n" + listener, ctx);
  return { handlers, deleted };
}

const deliver = async (handlers, data) => {
  const waited = [];
  handlers.message({ data, waitUntil: (p) => waited.push(p) });
  await Promise.all(waited);
};

test("signing out drops the family data kept on this phone", async () => {
  const { handlers, deleted } = runListener();
  await deliver(handlers, { forget: true });
  assert.deepStrictEqual(deleted, ["yusri-data-1", "yusri-shared"],
    "the kept answers and files shared but not taken go, and only those: the app's own files stay, or opening would need a connection");
});

test("an ordinary message leaves the kept data where it is", async () => {
  const { handlers, deleted } = runListener();
  await deliver(handlers, {});
  assert.deepStrictEqual(deleted, [], "nothing is thrown away unless asked");
});

// The page's side of it, on sign-out, on a takeover and when a session is ended from afar: ended-session.test.cjs.

test("an answer asked for in the last person's time is never kept in the next one's", async () => {
  // Signing out empties the copies. A list still on its way then arrived after that and was put back.
  const kept = [], from = sw.indexOf("const WAIT ="), to = sw.indexOf("// Share → Yusri: the files stay");
  let answer;
  const ctx = vm.createContext({ caches: { delete: async () => true, open: async () => ({ put: (k) => kept.push(k) }), match: async () => null },
    fetch: () => new Promise((ok) => { answer = ok; }), Headers, Response, Date, Promise, setTimeout, clearTimeout });
  const headAt = sw.indexOf("const SHELL =");
  vm.runInContext(sw.slice(headAt, sw.indexOf("\n", headAt)) + "\n" + sw.slice(sw.indexOf("let owner = 0;"), sw.indexOf("async function appFile")) + "let waiting = 0; const rest = (ms) => new Promise((r) => setTimeout(r, ms));" + sw.slice(from, to) + ";globalThis.fresh = fresh; globalThis.forget = forget; globalThis.DATA_NAME = DATA;", ctx);
  let going = ctx.fresh("/api/shopping", ctx.DATA_NAME); await ctx.forget(); answer(new Response("[]")); await going;
  assert.deepEqual(kept, [], "asked for before the sign-out, arrived after it");
  // and when the sign-out falls between the answer and the moment it is written down
  const open = ctx.caches.open; ctx.caches.open = async (...a) => { await ctx.forget(); return open(...a); };
  going = ctx.fresh("/api/shopping", ctx.DATA_NAME); answer(new Response("[]")); await going; ctx.caches.open = open;
  assert.deepEqual(kept, [], "she signed out while her list was being put away");
  going = ctx.fresh("/api/shopping", ctx.DATA_NAME); answer(new Response("[]")); await going;
  assert.deepEqual(kept, ["/api/shopping"], "the next person's own list is kept as before");
});
