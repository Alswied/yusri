// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Yusri's service worker (P3). Browsers run it only over HTTPS (P2) or on the computer itself. It keeps the last
// shopping list and the page for the shop with no connection, takes files shared to Yusri, and shows Web Push
// notifications (an online extra). Yusri's own files open from the copy kept on the phone, so opening waits only for
// the family's data; a new version is fetched whole in the background and used from the next opening. The data goes
// to the network first: what's kept is only used without one.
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
// fingerprint of the version Yusri serves. A different one is fetched whole into a new cache, and only when every
// file arrived does it replace the old one, so a page never mixes two versions. The open pages hear "updated" and
// reload the next time they come back to the front.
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
      const { version, files } = await res.json();
      const now = await appCache();
      if (now && now.name === APP + version && await whole(now.cache, files)) return;
      const next = await caches.open(APP + version);
      const got = await Promise.all(files.map((f) => fetch(f, { cache: "no-store" })));
      if (got.some((r) => !r.ok)) { await caches.delete(APP + version); return; }
      await Promise.all(got.map((r, i) => next.put(files[i], r)));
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
});
let owner = 0;  // grows when somebody else's turn begins: an answer asked for before that is never kept after it
const forget = () => { owner += 1; return Promise.all([caches.delete(DATA), caches.delete(SHARED)]); };
async function appFile(request, key) {
  const app = await appCache();
  const kept = app && (await app.cache.match(key));
  return kept || fresh(request, SHELL, key);  // not kept yet (the first opening): as before
}

// The network first. A good answer is kept, marked with when; without a connection the kept one is used, and the page
// learns from x-yusri-offline that it's showing an old copy. Away from home with mobile data on, the home address
// neither answers nor fails, so after WAIT the kept copy is used; the network's answer, if it comes, is still kept.
// Once home didn't answer, the next AWAY ms take the kept copy at once, so opening the shop waits WAIT only once.
const WAIT = 4000, AWAY = 30000;
let awayUntil = 0;
async function fresh(request, cacheName, key = request) {
  const asked = owner;
  const net = fetch(request).then(async (res) => {
    awayUntil = 0;  // home answered
    if (res.status === 401 && cacheName === DATA) await forget();  // the sign-in ended: what was kept goes, even with no page open to say so
    const mine = () => cacheName !== DATA || asked === owner;
    if (res.ok && mine()) {
      const headers = new Headers(res.headers);
      headers.set("x-yusri-saved", new Date().toISOString());
      const body = await res.clone().blob(), cache = await caches.open(cacheName);
      if (mine()) cache.put(key, new Response(body, { status: res.status, headers }));
    }
    return res;
  });
  const keptCopy = async () => {
    const kept = await caches.match(key, { cacheName });
    if (!kept) return null;
    const headers = new Headers(kept.headers);
    headers.set("x-yusri-offline", kept.headers.get("x-yusri-saved") || "1");
    return new Response(await kept.blob(), { status: kept.status, headers });
  };
  if (Date.now() < awayUntil) {
    net.catch(() => {});  // still asked, so a copy is kept fresh and awayUntil ends once home answers
    const kept = await keptCopy();
    if (kept) return kept;
  }
  let timer;
  const slow = new Promise((resolve) => { timer = setTimeout(() => resolve("slow"), WAIT); });
  try {
    const first = await Promise.race([net, slow]);
    if (first !== "slow") return first;
    awayUntil = Date.now() + AWAY;
    return (await keptCopy()) || (await net);  // nothing kept yet: keep waiting for the network
  } catch (err) {
    awayUntil = Date.now() + AWAY;
    const kept = await keptCopy();
    if (!kept) throw err;
    return kept;
  } finally { clearTimeout(timer); }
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
  const kept = url.pathname.startsWith("/api/") && e.request.method === "GET" && KEEP.includes(url.pathname) && !url.search;
  if (url.pathname.startsWith("/api/") && !kept && Date.now() < awayUntil) {  // home didn't answer just now: say so at once, don't hang
    e.respondWith(new Response('{"detail":"away"}', { status: 503, headers: { "content-type": "application/json" } }));
    return;
  }
  if (e.request.method !== "GET" || url.pathname.startsWith("/cal/")) return;
  if (url.pathname.startsWith("/api/")) { if (kept) e.respondWith(fresh(e.request, DATA)); return; }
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
