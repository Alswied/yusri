// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// T19: a session ended from another device, a sign-out, or somebody else taking over leaves nothing of the last person on
// the screen, in memory or waiting. Runs the real code out of core.js, chrome.js and home.js.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");

const read = (f) => plain(fs.readFileSync(path.join(__dirname, "../../household/web", f), "utf8"));
const core = read("core.js"), chrome = read("chrome.js"), home = read("pages/home.js"), start = read("start.js");
const cut = (s, a, b) => { const i = s.indexOf(a), j = s.indexOf(b, i); assert.ok(i >= 0 && j > i, a); return s.slice(i, j); };

function device({ stored = {}, person = { id: 1, name: "Lena" }, api = async () => ({}) } = {}) {
  const seen = { opened: 0, removed: 0, view: 1, forgot: 0, calls: [], on: {} };
  const node = { remove: () => { seen.removed += 1; } };
  const ctx = vm.createContext({ seen, person, signInEnds() {}, prefsTimer: null, prefsWaiting: { tabs: "x" }, clearTimeout, console, offlineSince: null,
    store: { get: (k) => stored[k] ?? null, set: (k, v) => { stored[k] = v; } },
    navigator: { serviceWorker: { controller: { postMessage: (m) => { if (m.forget) seen.forgot += 1; } }, getRegistration: async () => ({ pushManager: { getSubscription: async () => seen.sub || null } }) } },
    document: { hidden: false, querySelectorAll: (q) => (q.includes("dialog") ? [node] : []), addEventListener() {}, querySelector: () => null },
    window: { addEventListener: (kind, fn) => { seen.on[kind] = fn; } }, $: () => ({ replaceChildren: () => { seen.view = 0; }, querySelector: () => null }),
    location: { replace: () => { seen.opened += 1; } }, api: async (p, o) => { seen.calls.push((o?.method || "GET") + " " + p); return api(p, o); },
    post: async (p, b) => { seen.calls.push("POST " + p + " " + JSON.stringify(b)); return api(p, b); }, setInterval() {}, setTimeout, Promise,
    fetch: async (p) => { seen.asked = (seen.asked || 0) + 1; return seen.session ? seen.session(p) : { ok: false }; } });
  vm.runInContext(cut(core, "let signedHere = false;", "async function api("), ctx);
  return { ctx, seen, stored, person: () => vm.runInContext("person", ctx) };
}
const empty = (d, why) => { assert.equal(d.person(), null, why); assert.equal(d.seen.view, 0, "the page is empty"); assert.equal(d.seen.removed, 1, "an open pop-up is gone"); assert.equal(d.seen.opened, 1, "and Yusri opens afresh, so nothing typed or asked is left in memory"); assert.equal(d.seen.forgot, 1, "the copies for a journey go"); assert.equal(d.stored["yusri-scan"], ""); };

test("the server no longer knows this person here: everything of theirs goes at once", () => {
  const d = device({ stored: { person: "1", "yusri-scan": "job" } });
  assert.equal(d.ctx.stillMe(1), true); assert.equal(d.seen.opened, 0);
  assert.equal(d.ctx.stillMe(null), false); empty(d, "ended"); assert.equal(d.stored.person, "", "and a reload does not know them either");
});

test("somebody else is signed in on this device now", () => { const d = device(); assert.equal(d.ctx.stillMe(2), false); empty(d, "another person"); });

test("a browser that keeps no cookies was never signed in, so it is not thrown out", () => { const d = device(); assert.equal(d.ctx.stillMe(null), true); assert.equal(d.seen.opened, 0); });

test("the ten-second look at the server notices it, and so do another tab and a page the browser brings back", async () => {
  const code = cut(chrome, "async function checkChanges()", "setInterval(checkChanges") + cut(chrome, 'window.addEventListener("storage"', "// Home is always first");
  const make = (stored, api) => { const d = device({ stored, api }); vm.runInContext("let nextPage = null, changesSeen = null, ownChange = false, live = null;" + code + ";globalThis.checkChanges = checkChanges;", d.ctx); return d; };
  let d = make({ person: "1" }, async () => ({ at: "a-1", who: d.answer })); d.answer = 1; await d.ctx.checkChanges(); assert.equal(d.seen.opened, 0);
  d.answer = null; await d.ctx.checkChanges(); empty(d, "ended elsewhere");
  d = make({ person: "1" }); d.seen.on.storage({ key: "person", newValue: "1" }); assert.equal(d.seen.opened, 0); d.seen.on.storage({ key: "person", newValue: "2" }); empty(d, "another tab");
  d = make({ person: "" }); d.seen.on.pageshow({ persisted: true }); empty(d, "brought back by the browser");
});

test("signing out sends her waiting ticks first, stops her reminders on this phone, and then nothing is left", async () => {
  const d = device({ stored: { person: "1" } }); d.seen.sub = { endpoint: "https://push", unsubscribe: async () => d.seen.calls.push("unsubscribed") };
  Object.assign(d.ctx, { sendPersonPrefs: async () => {}, setPrefsWaiting() {}, waitingTicks: () => [1], sendWaiting: async () => d.seen.calls.push("ticks"), problem() {} });
  vm.runInContext(cut(home, "async function signOut()", "function reminderText") .replace(/export\s*$/, "") + ";globalThis.signOut = signOut;", d.ctx); await d.ctx.signOut();
  assert.deepEqual(d.seen.calls, ["ticks", 'POST /api/push/unsubscribe {"endpoint":"https://push"}', "DELETE /api/session"]); empty(d, "signed out"); assert.equal(d.stored.person, "");
});

test("whyever nobody is in any more, nothing typed stays on the device: ended by itself, signed out everywhere, a PIN changed elsewhere, somebody else in", async () => {
  // The page hears the same in all of them, so it may never keep anything for "the same person later" (web-security, 27 Dec 2026).
  const allowed = new Set(["person", "yusri-scan", "yusri-booklet"]);
  for (const now of [null, 2]) {
    const d = device({ stored: { person: "1" } }), before = new Set(Object.keys(d.stored)); d.ctx.review = { correcting: 7, lines: [{ name: "Shampoo 4,50" }] };
    d.ctx.stillMe(1); d.ctx.stillMe(now); empty(d, String(now));  // openAfresh: a new page, so memory is empty as well
    for (const [k, v] of Object.entries(d.stored)) { assert.ok(before.has(k) || allowed.has(k), `${k} was written`); assert.doesNotMatch(String(v), /Shampoo/); }
    const late = asking({ person: { id: 1 }, now, late: 9 }); late.ctx.review = d.ctx.review; await assert.rejects(late.ctx.api("/api/receipts/7", { method: "PUT", body: "Shampoo" }), /stale/); assert.doesNotMatch(JSON.stringify(late.stored), /Shampoo/);
  }
  const scan = read("pages/scan.js"); for (const m of scan.matchAll(/store\.set\((\w+|"[^"]+")/g)) assert.equal(m[1], "SCAN_KEY", "the receipt page keeps the number of a running scan and nothing else"); assert.doesNotMatch(scan + read("unsaved.js"), /localStorage|sessionStorage|indexedDB/);
  assert.match(chrome, /if \(who !== undefined && !\(await stillHere\(who\)\)\) return;[^\n]*\n\s*signInEnds\(ends\);/, "asked only while the same person is in");
});

test("taking over without a sign-out opens Yusri afresh for the next person", async () => {
  const d = device({ stored: { person: "1" } });
  Object.assign(d.ctx, { sendPersonPrefs: async () => {}, setPrefsWaiting() {}, go: () => assert.fail("the last person's page lives on"), problem: (e) => assert.fail(e), activateUserAppearance() {}, setPerson: () => assert.fail("no hand-over in the same page") });
  vm.runInContext(cut(home, "async function pick(p)", "// Sign out on this device") + ";globalThis.pick = pick;", d.ctx); await d.ctx.pick({ id: 2, name: "Mia" });
  empty(d, "Mia"); assert.equal(d.stored.person, "2");
});

test("a reload after an ended session never signs the last person in by itself", () => {
  assert.match(start, /if \(session\.ended\) \{ store\.set\("person", ""\); forgetKeptData\(\); \}\s*else if \(before && !before\.has_pin\)/);
});

test("a waiting tick is neither shown to nor sent as somebody else, and still waits for its own person", async () => {
  const queue = core.slice(core.indexOf("let offlineSince = null;"), core.indexOf("const problem = (e) ="));
  const kept = {}, sent = [];
  const ctx = vm.createContext({ person: { id: 1 }, crypto: { randomUUID: () => "op-" + Math.random() }, store: { get: (k) => kept[k], set: (k, v) => { kept[k] = v; } }, toast() {}, t: (k) => k, counted: (k) => k, setTimeout, clearTimeout, AbortController,
    api: async (p) => { if (ctx.away) throw new Error("network"); sent.push([ctx.person.id, p]); return {}; } });
  vm.runInContext(queue + ";Object.assign(globalThis, { sendWaiting, waitingTicks, sendTick });", ctx);
  ctx.away = true; await ctx.sendTick(7, true, "Milk"); ctx.away = false;
  ctx.person = { id: 2 }; assert.equal(ctx.waitingTicks().length, 0); await ctx.sendWaiting(); assert.deepEqual(sent, []); await ctx.sendTick(7, true, "Milk"); assert.deepEqual(sent, [[2, "/api/shopping/7"]], "Mia's own tick goes at once");
  ctx.person = null; await ctx.sendWaiting(); assert.equal(sent.length, 1);
  ctx.person = { id: 1 }; await ctx.sendWaiting(); assert.deepEqual(sent[1], [1, "/api/shopping/7"]); assert.equal(JSON.parse(kept.ticks).length, 0);
});

test("coming back to the page asks once and quietly: ended goes, no connection stays, the same person sees nothing move", async () => {
  // Hidden for a while, then in front again (visibilitychange), or brought back by the browser (pageshow).
  for (const how of ["visibilitychange", "pageshow"]) for (const [what, answer, gone] of [["ended", async () => ({ at: "a-1", who: null }), true], ["no connection", async () => { throw new Error("network"); }, false], ["away from home", async () => { throw new Error("away"); }, false], ["the same person", async () => ({ at: "a-1", who: 1 }), false]]) {
    const on = {}, d = device({ stored: { person: "1" }, api: answer }); let redrawn = 0;
    d.ctx.document.addEventListener = (kind, fn) => { on[kind] = fn; }; d.ctx.document.activeElement = null; d.ctx.document.querySelector = () => null; d.ctx.stay = async () => { redrawn += 1; };
    vm.runInContext('signedHere = true; let nextPage = null, changesSeen = "a-1", ownChange = false, live = () => {};' + cut(chrome, "async function checkChanges()", "// Home is always first").replace(/^fetch\(.*$/m, ""), d.ctx);
    d.ctx.document.hidden = true; await on.visibilitychange(); assert.deepEqual(d.seen.calls, [], "nothing is asked while it is away");
    d.ctx.document.hidden = false; if (how === "pageshow") d.seen.on.pageshow({ persisted: true }); else on.visibilitychange();
    for (let k = 0; k < 4; k++) await new Promise((ok) => setTimeout(ok));
    assert.deepEqual(d.seen.calls, ["GET /api/changes"], `${how}, ${what}: asked once`);
    assert.equal(d.seen.asked || 0, gone ? 1 : 0, `${how}, ${what}: who is in is asked once more only when nobody seems to be`);
    if (gone) empty(d, `${how}, ${what}`); else { assert.equal(d.person().name, "Lena", `${how}, ${what}`); assert.equal(d.seen.opened, 0); assert.equal(d.seen.view, 1); }
    assert.equal(redrawn, 0, `${how}, ${what}: nothing is redrawn`);
  }
});

// T30: a sign-in ends the session that was there, so questions the old page asked before it are answered 401 afterwards.
function asking({ person, now, stored = {}, late = 1 }) {
  const d = device({ stored: { person: String(person?.id ?? ""), ...stored }, person });
  let left = late; const urls = [];
  Object.assign(d.ctx, { navSeq: 0, setTimeout: () => 0, setOwnChange() {}, choosePerson: () => { d.seen.names = (d.seen.names || 0) + 1; }, drawChrome() {}, toast() {}, t: (k) => k, counted: (k) => k,
    fetch: async (u) => { urls.push(u); if (u === "/api/session") return { ok: true, json: async () => ({ person: now && { id: now } }) }; const ok = left-- <= 0; return { ok, status: ok ? 200 : 401, headers: { get: () => null }, text: async () => (ok ? '{"fine":1}' : '{"detail":"who_needed"}') }; } });
  d.ctx.document.body = { classList: { toggle() {} } }; delete d.ctx.api;
  vm.runInContext(cut(core, "const readsInFlight", "// This device is no longer") + cut(core, "async function api(", "const post = async") .replace(/export\s*$/, "") + ";globalThis.api = api;", d.ctx);
  return { ...d, urls };
}

test("a late refusal in the last person's tab closes that page and leaves the new person's name in place", async () => {
  const d = asking({ person: { id: 1 }, now: 2, late: 9, stored: { person: "2" } });
  await assert.rejects(Promise.all([d.ctx.api("/api/a"), d.ctx.api("/api/b", { method: "POST" })]), /stale/); await new Promise((r) => setImmediate(r));
  empty(d, "Lena's page"); assert.equal(d.stored.person, "2", "her tab would take an empty name for a sign-out"); assert.equal(d.urls.filter((u) => u === "/api/session").length, 1, "asked once, however many answers come back");
});

test("nobody is in any more: the page closes and the name goes", async () => {
  const d = asking({ person: { id: 1 }, now: null, late: 9 }); await assert.rejects(d.ctx.api("/api/a"), /stale/); empty(d, "ended"); assert.equal(d.stored.person, "");
});

test("the same person with a newer sign-in is not thrown out: the request goes once more, and only once", async () => {
  let d = asking({ person: { id: 1 }, now: 1, late: 1 }); assert.deepEqual({ ...(await d.ctx.api("/api/a", { method: "PATCH" })) }, { fine: 1 }); assert.equal(d.seen.opened, 0); assert.equal(d.urls.filter((u) => u === "/api/a").length, 2);
  d = asking({ person: { id: 1 }, now: 1, late: 99 }); await assert.rejects(d.ctx.api("/api/a", { method: "PATCH" }), /stale/); assert.equal(d.urls.filter((u) => u === "/api/a").length, 2);
});

test("a refusal on the list of names: with somebody signed in it opens their page, with nobody it stays", async () => {
  let d = asking({ person: null, now: 2, late: 9, stored: { person: "2" } }); await assert.rejects(d.ctx.api("/api/a"), /stale/); assert.equal(d.seen.opened, 1); assert.equal(d.stored.person, "2"); assert.equal(d.seen.names, undefined);
  d = asking({ person: null, now: null, late: 9 }); await assert.rejects(d.ctx.api("/api/a"), /stale/); assert.equal(d.seen.opened, 0); assert.equal(d.seen.names, 1);
});

test("a short message stays as long as it takes to read", () => {
  const time = vm.runInNewContext(/export const readingTime = (.*);/.exec(fs.readFileSync(path.join(__dirname, "../../household/web/core.js"), "utf8"))[1]);
  assert.equal(time("Saved"), 3500); assert.ok(time("x".repeat(80)) > 5000); assert.equal(time("x".repeat(400)), 10000);
  assert.match(core, /ms \|\| Math\.max\(action \? 7000 : 0, readingTime\(message\)\)/);
});

test("a new message takes the older ones away; an Undo stays and the note stands above it", () => {
  let shown = [];
  const has = (n, q) => n.cls.includes("toast") && (q.includes(":not(.has-action)") ? !n.cls.includes("has-action") : !q.includes(".has-action") || n.cls.includes("has-action"));
  const el = (tag, a, ...c) => { const n = { cls: (a.class || "").split(" "), style: {}, offsetHeight: 50, say: c[0], remove() { shown = shown.filter((x) => x !== n); } }; return n; };
  const ctx = vm.createContext({ el, setTimeout() {}, readingTime: () => 1, document: { querySelectorAll: (q) => shown.filter((n) => has(n, q)), querySelector: (q) => shown.find((n) => has(n, q)) || null, body: { append: (n) => shown.push(n) } } });
  vm.runInContext(cut(core, "function toast(", "let navSeq").replace(/export\s*$/, "") + ";globalThis.toast = toast;", ctx);
  const words = () => shown.map((n) => n.say.say);
  ctx.toast("a long one that stays for ten seconds"); ctx.toast("short"); assert.deepEqual(words(), ["short"]);
  ctx.toast("ticked", { label: "Undo", run() {} }); assert.deepEqual(words(), ["ticked"], "nothing lies under the button");
  ctx.toast("3 sent"); assert.deepEqual(words(), ["ticked", "3 sent"]); assert.equal(shown[1].style.marginBottom, "58px", "above the Undo, not on it"); assert.equal(shown[0].style.marginBottom, undefined);
  ctx.toast("1 refused"); assert.deepEqual(words(), ["ticked", "1 refused"]);
  ctx.toast("ticked too", { label: "Undo", run() {} }); assert.deepEqual(words(), ["ticked too"], "one Undo at a time: the newest"); assert.equal(shown[0].style.marginBottom, undefined);
});

test("an old answer from the moment of a PIN change throws nobody out; one more question decides, and only one", async () => {
  const look = (session) => { const d = device({ stored: { person: "1" }, api: async () => ({ at: "a-2", who: null }) }); d.seen.session = session; let redrawn = 0; d.ctx.stay = async () => { redrawn += 1; }; d.redrawn = () => redrawn;
    d.ctx.document.activeElement = null; vm.runInContext('signedHere = true; let nextPage = null, changesSeen = "a-1", ownChange = false, live = null;' + cut(chrome, "async function checkChanges()", "setInterval(checkChanges") + ";globalThis.checkChanges = checkChanges;", d.ctx); return d; };
  const says = (id) => async () => ({ ok: true, json: async () => ({ person: id && { id } }) });
  let d = look(says(1)); await d.ctx.checkChanges(); assert.equal(d.person()?.name, "Lena"); assert.equal(d.seen.opened, 0); assert.equal(d.seen.asked, 1);
  d = look(says(null)); await d.ctx.checkChanges(); empty(d, "really out"); assert.equal(d.seen.asked, 1); await d.ctx.checkChanges(); assert.equal(d.seen.asked, 1, "a closed page asks nothing more");
  d = look(says(2)); await d.ctx.checkChanges(); empty(d, "somebody else is in"); assert.equal(d.stored.person, "2");
  d = look(async () => { throw new Error("network"); }); await d.ctx.checkChanges(); empty(d, "no answer counts as out");
  d = look(async () => ({ ok: false })); await d.ctx.checkChanges(); empty(d, "neither does a refusal keep anybody in");
});
