// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// On a shared device only the person who is in gets reminders, and theirs come back by themselves. Runs pushBack() out of core.js.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");
const read = (f) => plain(fs.readFileSync(path.join(__dirname, "../../household/web", f), "utf8"));
const core = read("core.js"), online = read("pages/online.js"), home = read("pages/home.js"), start = read("start.js");
const cut = (s, a, b) => { const i = s.indexOf(a), j = s.indexOf(b, i); assert.ok(i >= 0 && j > i, a); return s.slice(i, j); };
const NOTE = JSON.stringify({ kinds: ["bins", "tasks"], since: "S1" });

async function open({ note = null, sub = "E1", state = {}, permission = "granted", person = { id: 1 }, fails = false, leaves = false } = {}) {
  const stored = note ? { "push:1": note } : {}, sent = [], address = (e) => ({ endpoint: e, toJSON: () => ({ endpoint: e, keys: { p256dh: "p", auth: "a" } }) });
  const ctx = vm.createContext({ person, offlineSince: null, store: { get: (k) => stored[k] ?? null, set: (k, v) => { stored[k] = v; } }, window: { Notification: { permission } }, atob, Uint8Array,
    pushHere: async () => (sub ? address(sub) : null), navigator: { serviceWorker: { ready: Promise.resolve({ pushManager: { subscribe: async () => { sent.push("new address"); return address("E2"); } } }) } },
    api: async () => { if (fails) throw new Error("network"); if (leaves) ctx.person = { id: 2 }; return { on: true, since: "S1", this_phone: false, kinds: [], key: "AAAA", ...state }; }, post: async (u, b) => { sent.push([u, b]); } });
  vm.runInContext(cut(core, "const pushKey =", "async function api(").replace(/export\s*$/, "") + ";globalThis.pushBack = pushBack;", ctx); await ctx.pushBack();
  return { sent: JSON.parse(JSON.stringify(sent)), note: stored["push:1"] ?? null };
}
const back = (endpoint) => ["/api/push/subscribe", { person_id: 1, endpoint, p256dh: "p", auth: "a", kinds: ["bins", "tasks"] }];

test("signed in again: her reminders come back with the kinds she had, and nobody is asked", async () => {
  assert.deepEqual(await open({ note: NOTE }), { sent: [back("E1")], note: NOTE });
  assert.deepEqual(await open({ note: NOTE, sub: null }), { sent: ["new address", back("E2")], note: NOTE }, "the browser had given its address up");
  assert.doesNotMatch(cut(core, "async function pushBack()", "async function api("), /requestPermission/);
});

test("never for somebody who had none, switched off by an admin, or no longer allowed by the browser", async () => {
  assert.deepEqual(await open(), { sent: [], note: null }, "somebody else's address on this device is no reason");
  for (const x of [{ state: { on: false, since: null } }, { state: { since: "S2" } }, { permission: "denied" }, { permission: "default" }]) assert.deepEqual(await open({ note: NOTE, ...x }), { sent: [], note: "" }, JSON.stringify(x));
});

test("a phone that has them on learns to remember it; no answer keeps the note; a person who left meanwhile gets nothing", async () => {
  assert.deepEqual(await open({ state: { this_phone: true, kinds: ["day"] } }), { sent: [], note: JSON.stringify({ kinds: ["day"], since: "S1" }) });
  assert.deepEqual(await open({ note: NOTE, fails: true }), { sent: [], note: NOTE }); assert.deepEqual(await open({ note: NOTE, leaves: true }), { sent: [], note: NOTE }); assert.deepEqual((await open({ note: NOTE, person: null })).sent, []);
});

test("stopping them oneself wipes the note, choosing kinds updates it, and every sign-in says which device this is", () => {
  assert.match(online, /api\/push\/unsubscribe", \{ endpoint: sub\.endpoint \}\); forgetPush\(\);/); assert.match(online, /kinds: \[\.\.\.kinds\] \}\); rememberPush\(\[\.\.\.kinds\], s\.since\);/); assert.match(online, /t\("push_shared"\)/);
  for (const [name, s, n] of [["home", home, 1], ["start", start, 1], ["core", core, 1]]) assert.equal(s.split("endpoint: (await pushHere())?.endpoint").length - 1, n, name);
  assert.match(start, /pushBack\(\);/); assert.match(home, /go\("scan"\); pushBack\(\);/); assert.doesNotMatch(cut(home, "async function signOut()", "function reminderText"), /forgetPush/);
});
