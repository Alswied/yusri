// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Notifications: every grown-up sets their own device; the household's days and what a message carries are an admin's.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { node, load, drawn } = require("./drawn.cjs");

async function page({ admin, on, mode = "text" }) {
  const asked = [], window = { scrollY: 0, addEventListener() {}, isSecureContext: true, PushManager: 1, Notification: 1 };
  const ctx = load(["pages/online.js"], { isAdmin: () => admin, window, PushManager: 1, Notification: { permission: "default" }, needsNet: () => node("span", {}, "net"), infoTip: () => node("button", { class: "info-tip" }),
    catName: (c) => c, switchRow: () => node("div", {}), backLink: () => null, deviceKind: () => "android", onIphone: () => false, loadFailed: (e) => { throw e; },
    navigator: { serviceWorker: { ready: Promise.resolve({ pushManager: { getSubscription: async () => null } }) } }, subPage: (title, ...n) => ctx.show(...n),
    api: async (p) => { asked.push(p.split("?")[0]); if (p.startsWith("/api/online")) throw new Error("admin_only"); return p.startsWith("/api/push") ? { on, mode, key: "k", kinds: [], this_phone: false } : { food: 3 }; } });
  await ctx.viewNotifications(); await new Promise((r) => setTimeout(r, 5));
  return { asked, main: drawn(ctx), button: (w) => drawn(ctx).all("button").find((b) => b.words.includes(w)) };
}

test("a grown-up who is no admin switches their own device on, and sees no control the server would refuse", async () => {
  const p = await page({ admin: false, on: true });
  assert.ok(p.button("push_phone_btn")); assert.equal(p.button("push_mode_plain"), undefined); assert.match(p.main.words, /push_mode_text/, "what a message carries is said");
  assert.doesNotMatch(p.main.words, /notify_early/); assert.ok(!p.asked.includes("/api/settings/warning-days") && !p.asked.includes("/api/online"));
});

test("switched off for the home: an admin gets the shortcut to Connected features, another grown-up is told who can switch it on", async () => {
  const member = await page({ admin: false, on: false }), admin = await page({ admin: true, on: false });
  assert.equal(member.button("online_title"), undefined); assert.match(member.main.words, /notify_off.*notify_admin_on/);
  assert.ok(admin.button("online_title")); assert.doesNotMatch(admin.main.words, /notify_admin_on/); assert.match(admin.main.words, /notify_early/);
});

test("an admin still chooses what a message carries", async () => {
  const p = await page({ admin: true, on: true }); assert.ok(p.button("push_mode_plain") && p.button("push_mode_text"));
});
