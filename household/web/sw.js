// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Yusri's service worker (P3). Browsers run it only over HTTPS (P2) or on the computer itself. It keeps the last
// shopping list and the page for the shop with no connection, takes files shared to Yusri, and shows Web Push
// notifications (an online extra). Yusri's own files open from the copy kept on the phone, so opening waits only for
// the family's data; a new version is fetched in the background and used from the next opening. The data goes to the
// network first: what's kept is used when the answer is late, and without a connection.
"use strict";
const SHELL = "yusri-shell-1", DATA = "yusri-data-1", SHARED = "yusri-shared", APP = "yusri-app-";
// The answers the shopping list needs to open with no connection. Nothing else is kept.
const KEEP = ["/api/people", "/api/settings/currency", "/api/names", "/api/shopping", "/api/status"];

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil((async () => {
  for (const name of await caches.keys()) if (![SHELL, DATA, SHARED].includes(name) && !name.startsWith(APP)) await caches.delete(name);
  await self.clients.claim();
  await checkVersion();  // a new service worker looks for a new version of the app at once
})()));

// The app's own files, one version at a time: caches "yusri-app-<fingerprint>". /api/version lists them with the
// fingerprint of the version Yusri serves. When it is a different one, the program (pages, scripts, styles) is fetched
// into a new cache, and only when all of it arrived does it replace the old one, so a page never mixes two versions. The
// open pages hear "updated" and reload the next time they come back to the front.
// Pictures come when they are shown, and what did not change is taken over from the old version. Fetching all 642 files
// at once (11 MB) held the line for a minute after every update, and no page got through (Hadi, 26 Dec 2026).
const PROGRAM = /(?:\/|\.(?:html|js|css|webmanifest))$/, AT_ONCE = 3;
const rest = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
let waiting = 0;  // pages waiting for an answer: their line is not to be shared
const quiet = async () => { for (let i = 0; waiting > 0 && i < 40; i += 1) await rest(150); };
async function unchanged(res, hash) {
  if (!res || !hash) return false;
  const sum = new Uint8Array(await crypto.subtle.digest("SHA-256", await res.clone().arrayBuffer()));
  return [...sum].map((n) => n.toString(16).padStart(2, "0")).join("").startsWith(hash);
}
async function bring(files, hashes, next, old) {
  const wanted = files.filter((f) => PROGRAM.test(f));
  for (const f of files) if (old && !PROGRAM.test(f) && await old.match(f)) wanted.push(f);  // a picture this phone has shown
  const one = async () => {
    for (let f = wanted.shift(); f; f = wanted.shift()) {
      if (await next.match(f)) continue;  // from a try that was cut short
      const had = old && await old.match(f);
      if (await unchanged(had, hashes?.[f])) { await next.put(f, had); continue; }
      await quiet();
      const res = await fetch(f, { cache: "no-store", priority: "low" });
      if (!res.ok || (hashes?.[f] && !(await unchanged(res, hashes[f])))) { wanted.length = 0; return false; }  // or the home was updated again meanwhile
      await next.put(f, res);
    }
    return true;
  };
  return (await Promise.all(Array.from({ length: AT_ONCE }, one))).every(Boolean);
}
async function appCache() {
  const name = (await caches.keys()).find((n) => n.startsWith(APP));
  return name ? { name, cache: await caches.open(name) } : null;
}
// A cache is the version it is named after only once every file is in it. The cache is made before the first file is
// fetched, so a phone put away, or one that loses its connection part way, leaves an empty one behind. The version
// was decided by the name alone: on a first install, with no older version to fall back on, the app took that empty
// cache for a finished install and never fetched a file again - a home-screen app that could not open away from
// home, for good. Measured on 9 December 2026 by cutting an install off after its first file.
const whole = async (cache, files) => (await Promise.all(files.map((f) => cache.match(f)))).every(Boolean);
let checked = 0, checking = null;
function checkVersion(now = false) {
  if (checking || (!now && Date.now() - checked < 60000)) return checking || Promise.resolve();
  checking = (async () => {
    try {
      const res = await fetch("/api/version", { cache: "no-store" });
      if (!res.ok) return;
      const { version, files, hashes } = await res.json();
      const now = await appCache();
      if (now && now.name === APP + version && await whole(now.cache, files.filter((f) => PROGRAM.test(f)))) return;
      const next = await caches.open(APP + version);
      const old = now && now.name !== APP + version ? now.cache : null;
      if (!(await bring(files, hashes, next, old))) { await caches.delete(APP + version); return; }
      // The page itself has no fingerprint, so the home is asked once more whether it is still this version.
      if ((await (await fetch("/api/version", { cache: "no-store" })).json()).version !== version) { await caches.delete(APP + version); return; }
      if (old) await bring(files, hashes, next, old);  // the pictures shown meanwhile; all the rest is there already
      for (const name of await caches.keys()) if (name.startsWith(APP) && name !== APP + version) await caches.delete(name);
      if (now) for (const c of await self.clients.matchAll({ type: "window" })) c.postMessage({ updated: version });
    } catch { /* away from home or no connection: the kept version stays, and it's asked again next time */ }
    finally { checked = Date.now(); checking = null; }
  })();
  return checking;
}
// About → Update now: look at once, and say when it's done so the page can reload into it.
self.addEventListener("message", (e) => {
  if (e.data?.check) e.waitUntil(checkVersion(true).then(() => e.source?.postMessage({ checked: true })));
  // Signing out, or somebody else signing in, drops the answers kept for the shop. They are kept per phone, not per
  // person, and /api/people answers differently depending on who asked: an admin's copy carries every person's full
  // name and date of birth, a member's copy carries neither. Without this the admin's copy stayed on the phone after
  // they signed out, and the next person was handed it whenever the phone could not reach home. Measured 9 December
  // 2026. The app's own files are not touched, or opening would need a connection again.
  // Files shared to Yusri and not taken yet go too: they were for that person.
  if (e.data?.forget) e.waitUntil(forget());
  if (e.data?.changed) e.waitUntil(changeEnded());
  if (Array.isArray(e.data?.shown)) e.waitUntil(keepShown(e.data.shown));
});
// Pictures the page had loaded before this service worker was there (the very first visit): kept as well, or the first journey without a network has
// no board and no leaves.
async function keepShown(paths) {
  const app = await appCache();
  if (!app) return;
  for (const path of paths) {
    if (PROGRAM.test(path) || path.startsWith("/api/") || await app.cache.match(path)) continue;
    try { const res = await fetch(path); if (res.status === 200) await app.cache.put(path, res); } catch { return; /* no connection: kept when it is shown again */ }
  }
}
let owner = 0;  // grows when somebody else's turn begins: an answer asked for before that is never kept after it
const forget = () => { owner += 1; return Promise.all([caches.delete(DATA), caches.delete(SHARED)]); };
async function appFile(request, key) {
  const app = await appCache();
  const kept = app && (await app.cache.match(key));
  if (kept) return kept;
  if (!app || PROGRAM.test(key)) return fresh(request, SHELL, key);  // not kept yet (the first opening): as before
  try {  // a picture shown for the first time: kept with this version from now on
    const res = await fetch(request);
    // The version in use by now: a new one may have taken over while the picture was on its way.
    if (res.status === 200) { const copy = res.clone(); appCache().then((now) => now?.cache.put(key, copy)).catch(() => { /* no room: it is fetched again next time */ }); }
    return res;
  } catch (err) {
    const old = await caches.match(key, { cacheName: SHELL });
    if (old) return old;
    throw err;
  }
}

// Is the home there? One request that is lost or late says nothing (a VPN, a phone changing from Wi-Fi to mobile data),
// and once it did: for 30 seconds every page answered "unreachable" without the home being asked (Hadi, 26 Dec 2026). Now
// the home counts as away only when two small questions, a second apart, stay without an answer. Any answer to anything
// ends it, and while it lasts nothing is refused without asking first.
const WAIT = 1000, AGAIN = 2000, KNOCK = 2000, PAUSE = 1000;
let away = false, heard = 0, knocking = null, proving = null, wrote = 0;
const tell = async (what) => { for (const page of await self.clients.matchAll({ type: "window" })) page.postMessage(what); };
function answered() {
  heard += 1;
  if (away) { away = false; tell({ home: true }); }
}
const knock = () => (knocking ||= (async () => {
  const stop = new AbortController(), timer = setTimeout(() => stop.abort(), KNOCK);
  try { await fetch("/api/changes", { cache: "no-store", signal: stop.signal }); answered(); return true; }
  catch { return false; } finally { clearTimeout(timer); knocking = null; }
})());
const isHome = () => (proving ||= (async () => {
  const before = heard, there = () => heard !== before;
  try {
    if (await knock() || there()) return true;
    await rest(PAUSE);
    if (there() || await knock() || there()) return true;
    if (!away) { away = true; tell({ away: true }); }
    return false;
  } finally { proving = null; }
})());
const notHome = () => new Response('{"detail":"away"}', { status: 503, headers: { "content-type": "application/json", "x-yusri-offline": "1" } });

// Asked, and asked once more when the answer is lost, or late although the home is there. Only ever a read.
function asked(load, first, late) {
  waiting += 1;
  return new Promise((resolve, reject) => {
    let left = 1, twice = false;
    const missed = (err) => { left -= 1; if (!left && twice) reject(err); };
    const again = async () => {
      if (twice) return;
      twice = true; left += 1;
      if (!(await isHome())) { resolve(null); return; }
      load().then(resolve, missed);
    };
    first.then(resolve, (err) => { missed(err); again(); });
    rest(late).then(again);
    first.then(() => { twice = true; }, () => {});
  }).finally(() => { waiting -= 1; });
}
// The answers a page is drawn from. What takes its time on purpose (a test of the AI, a price check, a backup) is not here.
const READS = /^\/api\/(session|changes|home-start|people|names|categories|stock|shopping|products|purchases|agenda|next-up|imports|routines|stars|rewards|waste|contracts|kids|stats|analytics|insights|settings|prefs|status)(\/(?!read\/)[\w-]+)*$/;
// Past the browser's own cache: it keeps a second request for the same address waiting until the first has its answer (measured in Chrome, 26 Dec 2026).
const PAST_CACHE = { cache: "no-store" };
// When this phone last changed something. Written down as well, because a browser puts the worker to sleep and it forgets.
const WROTE = "/wrote";
async function changeEnded() { wrote = Date.now(); await (await caches.open(DATA)).put(WROTE, new Response(String(wrote))); }
async function lastChange() { return wrote ||= Number(await (await caches.match(WROTE, { cacheName: DATA }))?.text()) || 0; }
async function ask(request) {
  if (away && !(await knock())) return notHome();
  const load = () => fetch(request, PAST_CACHE).then((res) => { answered(); return res; });
  return (await asked(load, load(), AGAIN)) || notHome();
}

// The answers kept for the shop. A good one is kept, marked with when it was asked for. A late one: the kept copy shows
// after WAIT, and the page hears when the answer says something else. While the home is away the kept copy comes at once,
// and x-yusri-offline tells the page that it is an old one.
async function fresh(request, cacheName, key = request) {
  const turn = owner;
  const load = async () => {
    const at = Date.now(), res = await (cacheName === DATA ? fetch(request, PAST_CACHE) : fetch(request));
    answered();
    if (res.status === 401 && cacheName === DATA) await forget();  // the sign-in ended: what was kept goes, even with no page open to say so
    const mine = () => cacheName !== DATA || turn === owner;
    if (res.ok && mine()) {
      const headers = new Headers(res.headers);
      headers.set("x-yusri-saved", new Date(at).toISOString());
      const body = await res.clone().blob(), cache = await caches.open(cacheName);
      if (mine()) cache.put(key, new Response(body, { status: res.status, headers }));
    }
    return res;
  };
  const keptCopy = async (offline) => {
    const kept = await caches.match(key, { cacheName });
    if (!kept) return null;
    const headers = new Headers(kept.headers);
    if (offline) headers.set("x-yusri-offline", kept.headers.get("x-yusri-saved") || "1");
    return new Response(await kept.blob(), { status: kept.status, headers });
  };
  const first = load();
  first.catch(() => {});
  if (away) {  // still asked, so the first answer ends it
    const kept = await keptCopy(true);
    if (kept) return kept;
  }
  const got = asked(load, first, WAIT);
  got.catch(() => {});
  const soon = await Promise.race([first.catch(() => null), rest(WAIT)]);
  if (soon) return soon;
  const kept = await keptCopy(away);
  // A copy from before this phone's own last change would show it undone: wait for the answer instead.
  if (kept && (away || !(Date.parse(kept.headers.get("x-yusri-saved")) <= await lastChange()))) {
    if (cacheName === DATA) got.then(async (res) => { if (turn === owner && res?.ok && await res.clone().text() !== await copy.text()) tell({ refreshed: key.url ? new URL(key.url).pathname : key }); }).catch(() => {});
    const copy = kept.clone();
    return kept;
  }
  return (await got) || (await keptCopy(true)) || notHome();
}

// Share → Yusri: the files stay on this phone until the page takes them (a receipt or a plan), and are then removed.
async function takeShare(request) {
  const form = await request.formData();
  const files = form.getAll("file").filter((f) => f && f.size);
  const box = await caches.open(SHARED);
  for (const old of await box.keys()) await box.delete(old);
  await Promise.all(files.map((f, i) => box.put(`/shared/${i}`, new Response(f, { headers: { "content-type": f.type || "application/octet-stream", "x-name": encodeURIComponent(f.name || "shared") } }))));
  return Response.redirect(`/?shared=${files.length}`, 303);
}

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (url.origin !== self.location.origin) return;
  if (e.request.method === "POST" && url.pathname === "/share") { e.respondWith(takeShare(e.request)); return; }
  if (e.request.method !== "GET" && url.pathname.startsWith("/api/")) {
    wrote = Date.now();
    // Never sent a second time by itself. While the home seemed away it is asked for first, twice: a question can be an
    // emergency. If it stays silent, nothing was sent.
    if (away) e.respondWith(isHome().then((there) => (there ? fetch(e.request) : notHome())));
    return;
  }
  if (e.request.method !== "GET" || url.pathname.startsWith("/cal/")) return;
  if (url.pathname.startsWith("/api/")) {
    if (KEEP.includes(url.pathname) && !url.search) e.respondWith(fresh(e.request, DATA));
    else if (READS.test(url.pathname) && e.request.mode !== "navigate") e.respondWith(ask(e.request));
    return;
  }
  // The version check runs beside the answer, and waitUntil keeps the service worker alive until it's done: a phone
  // stops a service worker as soon as the page has its answer, which used to cut the download of a new version short.
  e.waitUntil(checkVersion());
  if (e.request.mode === "navigate") { e.respondWith(appFile(e.request, "/")); return; }
  e.respondWith(appFile(e.request, url.pathname));
});

// The device's own language: this file knows nobody's name or settings.
const REMINDER = { en: "Yusri has a reminder for you.", de: "Yusri hat eine Erinnerung für dich.", fr: "Yusri a un rappel pour vous.", es: "Yusri tiene un recordatorio para ti.", ar: "لدى يُسري تذكير لك." };
// Web Push: with no content the phone says only that there is a reminder; with the text, it was encrypted for this
// phone, so the push service on the way couldn't read it.
self.addEventListener("push", (e) => {
  let data = null;
  try { data = e.data ? e.data.json() : null; } catch { data = null; }
  const body = data?.body || REMINDER[(self.navigator.language || "").slice(0, 2)] || REMINDER.en;
  e.waitUntil(self.registration.showNotification(data?.title || "Yusri", { body, icon: "/icons/192.png", badge: "/icons/192.png", tag: "yusri", data: { url: "/?open=today" } }));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil((async () => {
    const open = (await self.clients.matchAll({ type: "window", includeUncontrolled: true }))[0];
    if (open) { await open.focus(); open.postMessage({ open: "today" }); return; }
    await self.clients.openWindow(e.notification.data?.url || "/");
  })());
});
