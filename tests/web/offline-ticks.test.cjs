// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// T-2: a tick made in the shop with no connection waits on the phone and is sent when Yusri is reachable again.
// This runs the real queue out of core.js, rather than reading it, because the fault it guards was invisible in the
// source: the code dropped a tick in a `catch` that looked like it was only skipping one that no longer mattered.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { plain } = require("./sources.cjs");
const vm = require("node:vm");

const core = plain(fs.readFileSync(path.join(__dirname, "../../household/web/core.js"), "utf8"));
const queue = core.slice(core.indexOf("let offlineSince = null;"), core.indexOf("const problem = (e) ="));

/** Ticks one item while the phone shows the kept copy, then comes home and meets `code`/`status`. */
async function tickInTheShopThenComeHome(code, status) {
  const kept = { ticks: "[]" }, said = [];
  const ctx = vm.createContext({
    person: { id: 1 },
    crypto: { randomUUID: () => "op-" + said.length + "-" + Math.random().toString(36).slice(2) },
    store: { get: (k) => kept[k], set: (k, v) => { kept[k] = v; } },
    toast: (m) => said.push(m), t: (k) => k, counted: (k) => k,
    setTimeout, clearTimeout, AbortController,
    api: async () => { const e = new Error(code); if (status) e.status = status; throw e; },
  });
  vm.runInContext(queue + "\nglobalThis.sendWaiting = sendWaiting; globalThis.setOffline = (v) => { offlineSince = v; };", ctx);
  ctx.setOffline("1");
  await ctx.sendTick(7, true);
  ctx.setOffline(null);
  await ctx.sendWaiting();
  return { waiting: JSON.parse(kept.ticks).length, said };
}

test("a tick waits through anything that passes, and is never dropped without a word", async () => {
  // Measured 9 December 2026: before this, "sign-in ran out" and "Yusri restarting" both threw the tick away in
  // silence. Somebody shopping with an expired sign-in came home to a list that had forgotten what they bought.
  const passes = [["no connection", "network", null], ["home not answering", "away", null],
                  ["sign-in ran out", "stale", null], ["Yusri restarting", "other", 500],
                  ["Yusri busy", "other", 503], ["too many at once", "other", 429]];
  for (const [what, code, status] of passes) {
    const r = await tickInTheShopThenComeHome(code, status);
    assert.equal(r.waiting, 1, `${what}: the tick was thrown away instead of waiting`);
    assert.deepEqual(r.said, [], `${what}: nothing is wrong yet, so the person is not bothered`);
  }

  // Only Yusri's own final no drops it, and then the person is told, because their list is now not what they left.
  // The message these two get changed in 0.1.189, from one that said both were the item vanishing to one message
  // each, so the keys expected here changed with it. What is being checked has not: the tick stops being retried
  // and the person is told.
  for (const [what, code, status, told] of [["the item is gone from the list", "not_found", 404, "ticks_gone"],
                                            ["this person may not tick it", "untrusted_device", 403, "ticks_refused"]]) {
    const r = await tickInTheShopThenComeHome(code, status);
    assert.equal(r.waiting, 0, `${what}: a final no has to end it, or it would be tried for ever`);
    assert.deepEqual(r.said, [told], `${what}: dropped without telling anybody`);
  }
});

test("a tick that goes through is sent once and the person is told", async () => {
  const kept = { ticks: "[]" }, said = [], sentWith = [];
  const ctx = vm.createContext({
    person: { id: 1 },
    crypto: { randomUUID: () => "op-1" },
    store: { get: (k) => kept[k], set: (k, v) => { kept[k] = v; } },
    toast: (m) => said.push(m), t: (k) => k, counted: (k) => k,
    setTimeout, clearTimeout, AbortController,
    api: async (p, o) => { sentWith.push(JSON.parse(o.body)); return {}; },
  });
  vm.runInContext(queue + "\nglobalThis.sendWaiting = sendWaiting; globalThis.setOffline = (v) => { offlineSince = v; };", ctx);
  ctx.setOffline("1");
  await ctx.sendTick(7, true);
  ctx.setOffline(null);
  await ctx.sendWaiting();
  assert.equal(JSON.parse(kept.ticks).length, 0, "it went through, so nothing is left waiting");
  assert.equal(sentWith.length, 1, "sent once, not twice");
  assert.equal(sentWith[0].ticked, true);
  assert.ok(sentWith[0].op, "it carries its own id, so Yusri counts it once even if it arrives twice");
  assert.deepEqual(said, ["ticks_sent"]);
});

test("the answer's code is kept, or a passing trouble cannot be told from a final no", () => {
  assert.match(core, /status: r\.status/, "api() no longer keeps the answer's code");
  assert.match(core, /failed\.status = res\.status/, "the thrown error no longer carries it");
  assert.match(core, /e\.status >= 500/, "trouble at Yusri's end no longer keeps the tick waiting");
});

/** Ticks several named items in the shop, comes home, and each one meets the answer given for it. */
async function tickTheseThenComeHome(items) {
  const kept = { ticks: "[]" }, said = [];
  let n = 0, home = false;
  const ctx = vm.createContext({
    person: { id: 1 },
    crypto: { randomUUID: () => "op-" + (n += 1) },
    store: { get: (k) => kept[k], set: (k, v) => { kept[k] = v; } },
    toast: (m) => said.push(m),
    t: (k, vars) => k + "(" + JSON.stringify(vars || {}) + ")", counted: (k, n) => k + "(" + JSON.stringify({ n }) + ")",
    setTimeout, clearTimeout, AbortController,
    api: async (path) => {
      // While the phone is in the shop every call fails the way no connection fails, so the ticks really do pile up
      // on the phone. Answering 404 straight away instead let each tick drain on its own, one message each, and a
      // test for how several are reported together then proved nothing.
      if (!home) throw new Error("network");
      const id = Number(path.split("/").pop());
      const meets = items.find((x) => x.id === id);
      const e = new Error(meets.code || "other");
      if (meets.status) e.status = meets.status;
      throw e;
    },
  });
  vm.runInContext(queue + "\nglobalThis.sendWaiting = sendWaiting; globalThis.setOffline = (v) => { offlineSince = v; };", ctx);
  ctx.setOffline("1");
  for (const i of items) await ctx.sendTick(i.id, true, i.name);
  assert.equal(JSON.parse(kept.ticks).length, items.length, "the ticks did not pile up on the phone");
  // Ticking starts a run through the queue without waiting for it, and a second call joins the run already going
  // rather than starting a new one. Let the one from the shop finish, or coming home would wait on its answer.
  await ctx.sendWaiting();
  assert.equal(JSON.parse(kept.ticks).length, items.length, "a tick was lost while there was no connection");
  home = true;
  ctx.setOffline(null);
  said.length = 0;                             // only what is said on coming home matters here
  await ctx.sendWaiting();
  return said;
}

test("a tick Yusri refuses says which thing it was, and the real reason", async () => {
  // The one message said "those items are no longer on the list" whatever happened. A child whose right to tick had
  // been taken away was told their shopping had vanished, which was not true: it was still there, and they were not
  // allowed to tick it. Neither message named the thing, so nobody could tell what to check. Measured 9 December 2026.
  const said = await tickTheseThenComeHome([
    { id: 7, name: "Milk", status: 404 },
    { id: 8, name: "Tee", status: 403 },
  ]);
  const whole = said.join(" | ");
  assert.match(whole, /ticks_gone/, "a thing that is no longer on the list is not reported as gone");
  assert.match(whole, /ticks_refused/, "a tick the person was not allowed to make is reported as the thing vanishing");
  assert.match(whole, /Milk/, "the thing that went missing is not named, so nobody knows what to check");
  assert.match(whole, /Tee/, "the thing that was refused is not named");
  const gone = said.find((m) => m.startsWith("ticks_gone"));
  const refused = said.find((m) => m.startsWith("ticks_refused"));
  assert.ok(!gone.includes("Tee"), "a refused tick is counted among the things that vanished");
  assert.ok(!refused.includes("Milk"), "a missing thing is counted among the refused ticks");
});

test("a tick kept by an older version of the app still gets reported, by its number", async () => {
  // Ticks already waiting on a phone were kept without the thing's name. They must still be reported rather than
  // dropped in silence, even if all Yusri can say is the line's number.
  const kept = { ticks: JSON.stringify([{ id: 42, ticked: true, op: "old-op" }]) }, said = [];
  const ctx = vm.createContext({
    person: { id: 1 },
    crypto: { randomUUID: () => "op-new" },
    store: { get: (k) => kept[k], set: (k, v) => { kept[k] = v; } },
    toast: (m) => said.push(m), t: (k, vars) => k + "(" + JSON.stringify(vars || {}) + ")", counted: (k, n) => k + "(" + JSON.stringify({ n }) + ")",
    setTimeout, clearTimeout, AbortController,
    api: async () => { const e = new Error("not_found"); e.status = 404; throw e; },
  });
  vm.runInContext(queue + "\nglobalThis.sendWaiting = sendWaiting;", ctx);
  await ctx.sendWaiting();
  assert.match(said.join(" "), /42/, "a tick kept by an older version was dropped without saying which it was");
  assert.equal(JSON.parse(kept.ticks).length, 0, "it was left waiting for ever");
});

test("a whole shop's worth of refused ticks still fits on a phone", async () => {
  // The message is as wide as the phone and nothing caps its height, so every name would have covered the screen.
  const many = Array.from({ length: 9 }, (_, i) => ({ id: i + 1, name: "Thing " + (i + 1), status: 404 }));
  const said = await tickTheseThenComeHome(many);
  const gone = said.find((m) => m.startsWith("ticks_gone"));
  assert.match(gone, /Thing 1/, "the first things are not named");
  assert.match(gone, /\(\+6\)/, "nine names were all listed, which would cover a phone's screen");
  assert.ok(!gone.includes("Thing 9"), "every name is still being listed");
});
