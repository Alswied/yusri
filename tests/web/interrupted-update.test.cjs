// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// T-2: the home-screen app fetches a new version into a cache of its own and only then swaps it in, so a page never
// mixes two versions. But the cache is created before the first file is fetched. If the phone is put away, loses its
// connection or has the worker stopped in between, an EMPTY cache for that version is left behind - and the version
// is decided by the cache's name alone. On a first install, where there is no older cache to fall back to, the app
// then believed it already had that version and never fetched anything again. Measured on 9 December 2026 against
// the real service worker, not a retelling of it.
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const sw = fs.readFileSync(path.join(__dirname, "..", "..", "household", "web", "sw.js"), "utf8");
const FILES = ["/core.js", "/style.css", "/index.html"];

/** The caches the browser would keep, as plain maps, so a test can look inside them. */
function fakeCaches() {
  const boxes = new Map();
  const api = {
    keys: async () => [...boxes.keys()],
    open: async (name) => {
      if (!boxes.has(name)) boxes.set(name, new Map());
      const box = boxes.get(name);
      return { put: async (k, v) => { box.set(k, v); }, match: async (k) => box.get(k) };
    },
    delete: async (name) => boxes.delete(name),
  };
  return { api, boxes };
}

/** Runs the real version check out of sw.js. `answer` decides what each fetch does. */
function runCheck(caches, answer) {
  const asked = [];
  const ctx = {
    caches,
    fetch: async (url) => { asked.push(url); return answer(url); },
    self: { addEventListener: () => {}, clients: { matchAll: async () => [] } },
    Date, console, Promise, JSON, setTimeout, crypto: globalThis.crypto, Uint8Array,
  };
  vm.createContext(ctx);
  const headAt = sw.indexOf("const SHELL =");
  const head = sw.slice(headAt, sw.indexOf("\n", headAt));
  const from = sw.indexOf("const PROGRAM =");
  const to = sw.indexOf('self.addEventListener("message"');
  assert.ok(from > 0 && to > from, "the version check moved");
  vm.runInContext(head + "\n" + sw.slice(from, to) + "\nglobalThis.go = () => checkVersion(true);", ctx);
  return { go: ctx.go, asked };
}

const version = async (url) => (url === "/api/version"
  ? { ok: true, json: async () => ({ version: "abc123", files: FILES }) }
  : { ok: true, body: url });

test("a first install cut off part way does not leave the app believing it is installed", async () => {
  const { api, boxes } = fakeCaches();

  // Put the phone away mid-update: the files start arriving and then the connection goes.
  let served = 0;
  const cutOff = async (url) => {
    if (url === "/api/version") return version(url);
    served += 1;
    if (served > 1) throw new Error("the connection went");
    return { ok: true, body: url };
  };
  await runCheck(api, cutOff).go();

  // What the interruption left behind, whatever it is, must not count as a finished install.
  const second = runCheck(api, version);
  await second.go();
  assert.ok(second.asked.some((u) => u !== "/api/version"),
    "it asked only for the version and no files: the half-made cache was taken for a finished install, so this " +
    "phone would never have the app's files and could not open it away from home");

  const box = boxes.get("yusri-app-abc123");
  assert.ok(box, "there is no cache for the version at all");
  for (const f of FILES) assert.ok(box.has(f), `${f} is missing from the version the app thinks it has`);
});

test("an update cut off part way leaves the version in use untouched", async () => {
  const { api, boxes } = fakeCaches();
  await runCheck(api, version).go();                       // installed, whole
  assert.equal(boxes.get("yusri-app-abc123").size, FILES.length);

  const newer = async (url) => {
    if (url === "/api/version") return { ok: true, json: async () => ({ version: "def456", files: FILES }) };
    throw new Error("the connection went");
  };
  await runCheck(api, newer).go();
  const old = boxes.get("yusri-app-abc123");
  assert.ok(old, "the version the family was using was thrown away for one that never arrived");
  for (const f of FILES) assert.ok(old.has(f), `${f} was lost from the version in use`);
});

test("a version whose files answer badly is not kept", async () => {
  const { api, boxes } = fakeCaches();
  const refused = async (url) => (url === "/api/version"
    ? { ok: true, json: async () => ({ version: "abc123", files: FILES }) }
    : { ok: false, status: 404 });
  await runCheck(api, refused).go();
  const box = boxes.get("yusri-app-abc123");
  assert.ok(!box || box.size === 0, "files that never arrived are being served as a version");

  const after = runCheck(api, version);
  await after.go();
  for (const f of FILES) assert.ok(boxes.get("yusri-app-abc123").has(f), `${f} never arrived on the next try`);
});
