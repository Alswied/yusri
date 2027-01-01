// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The phone on a slow or lossy line (Hadi, 26 Dec 2026: "it hangs, once it said unreachable, then it works again"). Runs the
// real service worker with a made-up line and a clock of its own.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs"), vm = require("node:vm"), path = require("node:path"), { createHash } = require("node:crypto");
const { plain } = require("./sources.cjs");
const web = (...p) => path.join(__dirname, "../../household/web", ...p);
const sw = fs.readFileSync(web("sw.js"), "utf8"), core = plain(fs.readFileSync(web("core.js"), "utf8"));
// The made-up clock may only go on once the real work is done: hashing runs beside the program, and on a busy computer it answered after the clock
// had run on (GitHub, 28 Dec 2026). `work` counts what is still open and what was ever begun; it is quiet when a whole round changes neither.
const flush = async (work = { open: 0, begun: 0 }) => { for (;;) { const before = work.begun; for (let i = 0; i < 12; i += 1) await new Promise(setImmediate); if (!work.open && work.begun === before) return; } };

/** line(path, method, n) says what happens to the n-th request for a path: { ms, body, status } answers, { ms, lost } fails, null never answers. */
function phone(line, digestMs = Number(process.env.YUSRI_SLOW_DIGEST || 0)) {
  const work = { open: 0, begun: 0 }, digest = async (...a) => { work.open += 1; work.begun += 1; try { if (digestMs) await new Promise((r) => setTimeout(r, digestMs)); return await globalThis.crypto.subtle.digest(...a); } finally { work.open -= 1; } };
  let now = 1e12, timers = [], n = 0; const asked = [], told = [], on = {}, boxes = new Map(), counts = {};
  const box = (name) => { if (!boxes.has(name)) boxes.set(name, new Map()); const b = boxes.get(name), key = (k) => (typeof k === "string" ? k : new URL(k.url).pathname);
    return { put: async (k, v) => { b.set(key(k), v); }, match: async (k) => b.get(key(k))?.clone(), keys: async () => [...b.keys()], delete: async (k) => b.delete(key(k)) }; };
  const caches = { keys: async () => [...boxes.keys()], open: async (name) => box(name), delete: async (name) => boxes.delete(name), match: async (k, { cacheName }) => (boxes.has(cacheName) ? box(cacheName).match(k) : undefined) };
  const later = (f, ms) => { timers.push({ id: ++n, at: now + (ms || 0), f }); return n; };
  const ctx = vm.createContext({ caches, URL, Headers, Response, AbortController, Promise, Date: class extends Date { constructor(...a) { super(...(a.length ? a : [now])); } static now() { return now; } }, console, crypto: { subtle: { digest } }, Uint8Array,
    setTimeout: later, clearTimeout: (id) => { timers = timers.filter((t) => t.id !== id); },
    fetch: (what, options = {}) => new Promise((ok, no) => { const p = typeof what === "string" ? what : new URL(what.url).pathname, method = what.method || options.method || "GET"; counts[p] = (counts[p] || 0) + 1; asked.push({ p, method, at: now });
      const r = line(p, method, counts[p], now); options.signal?.addEventListener("abort", () => no(new Error("stopped"))); if (r) later(() => (r.lost ? no(new TypeError("lost")) : ok(new Response(r.body ?? "{}", { status: r.status || 200 }))), r.ms || 0); }),
    self: { addEventListener: (k, f) => { on[k] = f; }, location: { origin: "https://home" }, skipWaiting() {}, registration: {}, navigator: {}, clients: { claim: async () => {}, matchAll: async () => [{ postMessage: (m) => told.push(m) }] } } });
  vm.runInContext(sw, ctx);
  const run = async (ms) => { const end = now + ms; await flush(work); for (;;) { const t = timers.sort((a, b) => a.at - b.at)[0]; if (!t || t.at > end) break; timers.shift(); now = Math.max(now, t.at); t.f(); await flush(work); } now = end; };
  const ask = (p, method = "GET") => { const got = { at: null, from: now }; let answer = null; on.fetch({ request: { url: "https://home" + p, method, mode: "cors" }, respondWith: (x) => { answer = x; }, waitUntil() {} });
    got.own = answer !== null; if (answer) Promise.resolve(answer).then(async (r) => { got.at = now - got.from; got.status = r.status; got.offline = r.headers.get("x-yusri-offline"); got.text = await r.text(); }, () => { got.at = now - got.from; got.failed = true; }); return got; };
  return { ask, run, asked, told, boxes, changed: async () => { on.message({ data: { changed: true }, waitUntil() {} }); await flush(work); }, sleep: () => vm.runInContext("wrote = 0", ctx), shown: async (list) => { on.message({ data: { shown: list }, waitUntil() {} }); await flush(work); }, check: async () => { on.message({ data: { check: true }, waitUntil() {}, source: { postMessage() {} } }); await flush(work); }, count: (p, method = "GET") => asked.filter((x) => x.p === p && x.method === method).length };
}
const good = (body = "[1]") => ({ ms: 50, body });

test("one lost request never makes the home unreachable: the kept copy shows and every other page is asked for as before", async () => {
  let cut = false; const p = phone((path) => (cut && path === "/api/shopping" ? { lost: true, ms: 20 } : good()));
  p.ask("/api/shopping"); await p.run(100); cut = true;
  const shop = p.ask("/api/shopping"); await p.run(2500);
  assert.equal(shop.status, 200); assert.equal(shop.offline, null, "a copy, but the home is not away");
  assert.ok(p.count("/api/changes") >= 1, "one small thing is asked at once"); cut = false;
  const stock = p.ask("/api/stock"); await p.run(200); assert.equal(stock.status, 200); assert.ok(!p.told.some((m) => m.away));
});

test("a late answer: the kept copy after a second, and the page hears of the new one only if it says something else", async () => {
  let late = null; const p = phone((path) => (late && path === "/api/shopping" ? late : good()));
  p.ask("/api/shopping"); await p.run(100); late = { ms: 6000, body: "[1,2]" };
  const shop = p.ask("/api/shopping"); await p.run(1100); assert.equal(shop.text, "[1]"); assert.ok(shop.at <= 1000); assert.equal(shop.offline, null);
  await p.run(7000); assert.equal(JSON.stringify(p.told.filter((m) => m.refreshed)), '[{"refreshed":"/api/shopping"}]');
  late = { ms: 3000, body: "[1,2]" }; p.ask("/api/shopping"); await p.run(4000); assert.equal(p.told.filter((m) => m.refreshed).length, 1, "the same again: nothing to say");
});

test("after somebody's own change a copy from before it is never shown while the home is there", async () => {
  let slow = false; const p = phone((path) => (slow && path === "/api/shopping" ? { ms: 3000, body: "[new]" } : good("[old]")));
  p.ask("/api/shopping"); await p.run(100); slow = true;
  const tick = p.ask("/api/shopping/4", "PATCH"); assert.equal(tick.own, false, "a change goes to the home untouched");
  await p.run(50); const shop = p.ask("/api/shopping"); await p.run(4000); assert.equal(shop.text, "[new]");
});

test("a list read while a tick was still on its way is from before it (finding 4), also after the worker has slept", async () => {
  let mode = "old"; const p = phone((path, m) => (path === "/api/shopping" ? (mode === "slow" ? { ms: 4000, body: "[ticked]" } : { ms: 50, body: "[open]" }) : good()));
  p.ask("/api/shopping"); await p.run(100); p.ask("/api/shopping/4", "PATCH"); await p.run(10); p.ask("/api/shopping"); await p.run(300);  // the look of every 8 seconds, answered with the old list
  await p.changed(); mode = "slow"; const look = p.ask("/api/shopping"); await p.run(6000); assert.equal(look.text, "[ticked]");
  mode = "old"; p.ask("/api/shopping"); await p.run(100); await p.changed(); p.sleep(); mode = "slow"; const later = p.ask("/api/shopping"); await p.run(6000); assert.equal(later.text, "[ticked]", "the worker had been put away meanwhile");
  assert.match(core, /finally \{ if \(!reads\) \{ forgetKnown\(\); changeDone\(\); \} \}/);
});
test("a page whose answer is lost or late is asked for once more, and no change ever is", async () => {
  const p = phone((path, method, n) => (path === "/api/stock" && n === 1 ? null : good()));
  const stock = p.ask("/api/stock"); await p.run(5000); assert.equal(stock.status, 200); assert.ok(stock.at < 3500, String(stock.at)); assert.equal(p.count("/api/stock"), 2);
  for (const [path, method] of [["/api/tasks", "POST"], ["/api/tasks/1", "DELETE"], ["/api/ask", "POST"]]) assert.equal(p.ask(path, method).own, false);
  for (const long of ["/api/models/test", "/api/market/check", "/api/backup", "/api/scan/result"]) assert.equal(p.ask(long).own, false, `${long} takes its time and is asked for once`);
});

test("both tries lost, in whichever order: the page hears it and never waits for ever", async () => {
  for (const [one, two] of [[{ lost: true, ms: 5000 }, { lost: true, ms: 10 }], [{ lost: true, ms: 10 }, { lost: true, ms: 5000 }], [{ lost: true, ms: 10 }, { lost: true, ms: 10 }]]) {
    const p = phone((path, m, n) => (path === "/api/stock" ? (n === 1 ? one : two) : good())), stock = p.ask("/api/stock"); await p.run(12000); assert.equal(stock.failed, true, JSON.stringify([one, two])); }
});
test("a late answer never draws the old page over one that is still opening", async () => {
  const chrome = plain(fs.readFileSync(web("chrome.js"), "utf8")), from = chrome.indexOf("async function newerAnswer"); const drawn = [];
  const ctx = vm.createContext({ nextPage: "stock", live: () => {}, person: { id: 1 }, document: { hidden: false }, inUse: () => false, stay: async () => drawn.push("old"), changesSeen: "7", setTimeout: (f) => setImmediate(f), loadNames: async () => {}, loadCategories: async () => {}, loadCurrency: async () => {} });
  vm.runInContext(chrome.slice(from, chrome.indexOf("\n}\n", from) + 3) + ";globalThis.go = newerAnswer; globalThis.seen = () => changesSeen;", ctx);
  ctx.go("/api/waste"); await rest(60); assert.deepEqual(drawn, []); assert.equal(ctx.changesSeen, "", "the next look at the changes draws it");
  ctx.nextPage = null; await ctx.go("/api/waste"); assert.deepEqual(drawn, ["old"]);
  ctx.loadNames = async () => { ctx.nextPage = "shop"; }; await ctx.go("/api/names"); await rest(60); assert.equal(drawn.length, 1, "somebody tapped a tab meanwhile");
});
test("a line that stops for five seconds is not away", async () => {
  let from = Infinity, t = 0; const p = phone((path, m, n, now) => (now >= from && now < from + 5000 ? { ms: from + 5000 - now + 100, body: "[1]" } : good()));
  p.ask("/api/shopping"); p.ask("/api/people"); await p.run(100); from = 1e12 + 100;
  const all = ["/api/people", "/api/stock", "/api/shopping"].map((x) => p.ask(x)); await p.run(9000);
  for (const a of all) { assert.equal(a.status, 200); assert.equal(a.offline, null); } assert.ok(!p.told.some((m) => m.away));
});

test("really away: known after two small questions, quick from then on, and the first answer ends it", async () => {
  let home = true; const p = phone(() => (home ? good() : null));
  p.ask("/api/shopping"); await p.run(100); home = false;
  const stock = p.ask("/api/stock"), first = p.ask("/api/shopping"); await p.run(8000);
  assert.ok(first.at <= 1000); assert.equal(stock.status, 503); assert.equal(stock.offline, "1"); assert.ok(stock.at <= 7000, String(stock.at)); assert.equal(p.told.filter((m) => m.away).length, 1);
  const again = p.ask("/api/shopping"); await p.run(10); assert.equal(again.at, 0, "the kept list at once"); assert.ok(again.offline);
  const other = p.ask("/api/stock"); await p.run(2100); assert.equal(other.status, 503); assert.ok(other.at <= 2000, "never without asking, and never long");
  home = true; const back = p.ask("/api/stock"); await p.run(200); assert.equal(back.status, 200); assert.ok(p.told.some((m) => m.home));
  const shop = p.ask("/api/shopping"); await p.run(100); assert.equal(shop.offline, null);
});

test("no network at all is known within about a second, and Ask is tried even then", async () => {
  let home = true; const p = phone(() => (home ? good() : { lost: true, ms: 1 }));
  p.ask("/api/shopping"); await p.run(100); home = false; const stock = p.ask("/api/stock"); await p.run(1300); assert.equal(stock.status, 503);
  const none = p.ask("/api/ask", "POST"); await p.run(1500); assert.equal(none.status, 503); assert.equal(p.count("/api/ask", "POST"), 0, "nothing was sent that might arrive twice");
  home = true; const asked = p.ask("/api/ask", "POST"); await p.run(300); assert.equal(asked.status, 200); assert.equal(p.count("/api/ask", "POST"), 1);
});

const sha = (s) => createHash("sha256").update(s).digest("hex").slice(0, 16);
function versions() {
  const v = { one: { "/": "page1", "/core.js": "c1", "/style.css": "s1", "/a.webp": "A", "/b.webp": "B", "/c.webp": "C" }, two: { "/": "page2", "/core.js": "c2", "/style.css": "s1", "/a.webp": "A", "/b.webp": "B2", "/c.webp": "C2" } };
  let now = "one", most = 0, open = 0; const list = () => ({ version: now, files: Object.keys(v[now]), hashes: Object.fromEntries(Object.entries(v[now]).filter(([k]) => k !== "/").map(([k, s]) => [k, sha(s)])) });
  return { serve: (path) => { if (path === "/api/version") return { ms: 10, body: JSON.stringify(list()) }; if (path in v[now]) return { ms: 100, body: v[now][path] }; return good(); }, next: () => { now = "two"; } };
}
test("a new version brings the program only; a picture comes when it is shown, and one that did not change is kept", async () => {
  const s = versions(), p = phone((x) => s.serve(x)); await p.check(); await p.run(2000);
  assert.deepEqual([...p.boxes.get("yusri-app-one").keys()].sort(), ["/", "/core.js", "/style.css"]);
  for (const f of ["/a.webp", "/b.webp"]) p.ask(f); await p.run(300); assert.ok(p.boxes.get("yusri-app-one").has("/a.webp"), "shown once, kept for the shop");
  const again = p.ask("/a.webp"); await p.run(5); assert.equal(again.text, "A"); assert.equal(p.count("/a.webp"), 1);
  s.next(); const before = p.asked.length; await p.check(); await p.run(3000);
  const got = p.asked.slice(before).map((x) => x.p).filter((x) => !x.startsWith("/api/")).sort(); assert.deepEqual(got, ["/", "/b.webp", "/core.js"], "only what changed, and no picture nobody has seen");
  assert.deepEqual([...p.boxes.keys()].filter((k) => k.startsWith("yusri-app-")), ["yusri-app-two"]); assert.equal(await p.boxes.get("yusri-app-two").get("/a.webp").clone().text(), "A"); assert.ok(p.told.some((m) => m.updated === "two"));
});
test("a slow computer changes nothing: the clock waits for hashing that is still under way", async () => {
  const s = versions(), p = phone((x) => s.serve(x), 5); await p.check(); await p.run(2000);
  for (const f of ["/a.webp", "/b.webp"]) p.ask(f); await p.run(300); s.next(); await p.check(); await p.run(3000);
  assert.deepEqual([...p.boxes.keys()].filter((k) => k.startsWith("yusri-app-")), ["yusri-app-two"]); assert.ok(p.told.some((m) => m.updated === "two"));
});
test("pictures loaded before the service worker was there are kept too: the first journey without a network has its board and its leaves", async () => {
  const s = versions(), p = phone((x) => s.serve(x)); await p.check(); await p.run(2000);
  await p.shown(["/a.webp", "/core.js", "/api/people", "/not-ours.webp"]); await p.run(500);
  assert.ok(p.boxes.get("yusri-app-one").has("/a.webp")); assert.equal(p.count("/core.js"), 1, "the program is there already"); assert.equal(p.count("/api/people"), 0);
  await p.shown(["/a.webp"]); await p.run(500); assert.equal(p.count("/a.webp"), 1, "kept once");
  assert.match(plain(fs.readFileSync(web("start.js"), "utf8")), /serviceWorker\.ready\.then\([\s\S]{0,400}postMessage\(\{ shown:/);
});
test("a picture shown for the first time while a new version is being fetched is in the new version too", async () => {
  const s = versions(), p = phone((x) => s.serve(x)); await p.check(); await p.run(2000); s.next(); await p.check(); await p.run(50); p.ask("/a.webp"); await p.run(4000);
  assert.deepEqual([...p.boxes.keys()].filter((k) => k.startsWith("yusri-app-")), ["yusri-app-two"]); assert.ok(p.boxes.get("yusri-app-two").has("/a.webp"));
});
test("the home is updated again while a phone still fetches: no file of a third version gets into the second (finding 5)", async () => {
  for (const which of ["/core.js", "/"]) {
    const s = versions(); let third = false; const p = phone((x) => (third && x === which ? { ms: 100, body: "of version three" } : third && x === "/api/version" ? { ms: 10, body: '{"version":"three","files":["/"],"hashes":{}}' } : s.serve(x)));
    await p.check(); await p.run(2000); s.next(); await p.check(); await p.run(50); third = true; await p.run(4000);
    assert.deepEqual([...p.boxes.keys()].filter((k) => k.startsWith("yusri-app-")), ["yusri-app-one"], which); assert.ok(!p.told.some((m) => m.updated), which);
  }
});
test("a new version comes three files at a time and lets the person's page go first", async () => {
  const files = Array.from({ length: 12 }, (_, i) => `/f${i}.js`); let open = 0, most = 0, slow = null;
  const p = phone((x) => (x === "/api/version" ? { ms: 5, body: JSON.stringify({ version: "x", files: ["/", ...files] }) } : x === "/api/stock" ? slow : { ms: 100, body: "x" }));
  await p.check(); await p.run(50); assert.equal(p.asked.filter((x) => x.p !== "/api/version").length, 3); slow = { ms: 900, body: "[]" }; const stock = p.ask("/api/stock"); await p.run(700);
  assert.equal(p.asked.filter((x) => !x.p.startsWith("/api/")).length, 3, "while a page waits, no further file is fetched"); await p.run(3000); assert.equal(stock.status, 200); assert.ok(p.boxes.get("yusri-app-x").has("/f11.js"));
});

// The page's own memory: what this person has seen since Yusri opened is there at once on a slow line, on any page.
function pageReads(answers) {
  const asked = [], newer = [], from = core.indexOf("const readsInFlight"), to = core.indexOf("// This device is no longer");
  const ctx = vm.createContext({ Map, Promise, person: { id: 1 }, offlineSince: null, drawingNewer: false, newerAnswer: (p) => newer.push(p), setTimeout: (f, ms) => setTimeout(f, ms / 20), fetch: (p) => { asked.push(p); const a = answers.shift(); return new Promise((ok, no) => setTimeout(() => (a.lost ? no(new Error("lost")) : ok({ ok: true, status: 200, headers: { get: () => null }, text: async () => a.text })), (a.ms || 0) / 20)); } });
  vm.runInContext(core.slice(from, to) + ";globalThis.read = readKnown; globalThis.changed = forgetKnown;", ctx); return { ...ctx, ctx, asked, newer };
}
const text = async (x) => (await x).text, rest = (ms) => new Promise((r) => setTimeout(r, ms));
test("a page opened again on a slow line shows what is known, then what is new", async () => {
  const p = pageReads([{ text: "a" }, { text: "b", ms: 4000 }, { text: "b", ms: 4000 }]); assert.equal(await text(p.read("/api/stock")), "a");
  assert.equal(await text(p.read("/api/stock")), "a"); assert.deepEqual(p.newer, []); await rest(250); assert.deepEqual(p.newer, ["/api/stock"]);
  assert.equal(await text(p.read("/api/stock")), "b"); await rest(250); assert.equal(p.newer.length, 1, "nothing new: nothing is drawn again");
});
test("an answer that differs only in its clock is the same answer, and a redraw for a newer one never asks for another (review of 1.4.1, finding 1)", async () => {
  const at = (n) => ({ ms: 3000, text: `{"now":"2026-12-26T10:00:0${n}.123456+01:00","event":{"id":4}}` });
  const p = pageReads([{ ...at(1), ms: 0 }, at(2), at(3)]); await p.read("/api/next-up"); for (let i = 0; i < 2; i += 1) { await p.read("/api/next-up"); await rest(200); } assert.deepEqual(p.newer, []);
  const q = pageReads([{ text: "a" }, { text: "b", ms: 3000 }, { text: "c", ms: 3000 }]); await q.read("/api/stock"); q.ctx.drawingNewer = true; await q.read("/api/stock"); q.ctx.drawingNewer = false; await rest(200); assert.deepEqual(q.newer, [], "this read belongs to such a redraw");
  await q.read("/api/stock"); await rest(200); assert.deepEqual(q.newer, ["/api/stock"], "the next page is watched again");
  const chrome = plain(fs.readFileSync(web("chrome.js"), "utf8")); assert.match(chrome, /drawingNewer = true;\s*try \{ await stay\(live\); \} finally \{ drawingNewer = false; \}/);
});
test("after an own change nothing from before it is shown, and what is watched is never remembered", async () => {
  const p = pageReads([{ text: "a" }, { text: "b", ms: 3000 }, { text: "1" }, { text: "2", ms: 3000 }]); await p.read("/api/stock"); p.changed(); assert.equal(await text(p.read("/api/stock")), "b");
  await p.read("/api/changes"); assert.equal(await text(p.read("/api/changes")), "2");
});
test("a lost read is asked for once more by itself", async () => {
  const p = pageReads([{ lost: true }, { text: "a" }]); assert.equal(await text(p.read("/api/stock")), "a"); assert.equal(p.asked.length, 2);
  const q = pageReads([{ lost: true }, { lost: true }]); await assert.rejects(q.read("/api/stock")); assert.equal(q.asked.length, 2);
});
test("Calendar, Stock, Products and Routines ask for everything side by side", () => {
  const of = (f, from) => { const s = plain(fs.readFileSync(web("pages", f), "utf8")); const at = s.indexOf(from); return s.slice(at, s.indexOf("show(", at)); };
  for (const [f, from, both] of [["stock.js", "async function viewProducts()", ["/api/products", "loadCategories()"]], ["stock.js", "async function viewStock()", ["/api/stock", "loadCategories()"]],
    ["routines.js", "async function viewRoutines()", ["/api/people", "/api/routines?"]], ["calendar.js", "async function viewCalendar()", ["/api/people", "agenda()"]]]) {
    const first = /await Promise\.all\(\[[\s\S]*?\]\);/.exec(of(f, from))?.[0] || ""; for (const b of both) assert.ok(first.includes(b), `${from}: ${b}`); }
});
