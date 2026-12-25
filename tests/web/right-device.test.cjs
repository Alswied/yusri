// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Steps that differ between devices (Hadi, 25 Dec 2026): somebody with an Android phone or a computer was told what to do on an iPhone.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { plain } = require("./sources.cjs");

const WEB = path.join(__dirname, "../../household/web"), read = (f) => plain(fs.readFileSync(path.join(WEB, f), "utf8"));
const book = (lang) => Object.fromEntries([...fs.readFileSync(path.join(WEB, `i18n/${lang}.js`), "utf8").matchAll(/(?<![\w])([a-z]\w*):"((?:[^"\\]|\\.)*)"/g)].map((m) => [m[1], m[2]]));
const APPLE = /iPhone|iPad|AirDrop|آيفون/;
// These may name the iPhone: its own row beside Android's, the Yusri app for iPhone, and who runs which push service.
const MAY = /^(feed_how_iphone|imp_phone_iphone|https_steps_iphone|https_iphone_1$|online_webpush_sees$|move_|restore_hint$|lock_text$|login_first_hint$|set_words_data$)/;

function on(agent, { secure = true, home = false, touch = 0, platform = "" } = {}) {
  const core = read("core.js"), online = read("pages/online.js"), from = core.indexOf("const onIphone"), at = online.indexOf("const pushMissing");
  const ctx = vm.createContext({ navigator: { userAgent: agent, standalone: home, maxTouchPoints: touch, platform }, window: { isSecureContext: secure } });
  vm.runInContext(core.slice(from, core.indexOf("\n", core.indexOf("const deviceKind"))) + "\n" + online.slice(at, online.indexOf("\n", at)) + ";globalThis.kind = deviceKind(); globalThis.missing = pushMissing();", ctx);
  return [ctx.kind, ctx.missing];
}

test("each device gets its own steps", () => {
  assert.deepEqual(on("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"), ["iphone", "push_needs_home"]);
  assert.deepEqual(on("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)", { secure: false }), ["iphone", "push_needs_https"]);
  assert.deepEqual(on("Mozilla/5.0 (Macintosh)", { platform: "MacIntel", touch: 5 }), ["iphone", "push_needs_home"], "an iPad calls itself a Mac");
  assert.deepEqual(on("Mozilla/5.0 (Linux; Android 15; Pixel 9)", { secure: false }), ["android", "push_needs_https"]);
  assert.deepEqual(on("Mozilla/5.0 (Linux; Android 15; Pixel 9)"), ["android", "push_no_browser"]);
  assert.deepEqual(on("Mozilla/5.0 (Windows NT 10.0)"), ["computer", "push_no_browser"]);
});

test("no text of the page speaks of an Apple device to everybody, in any language, and every step is there in each", () => {
  for (const lang of ["en", "de", "fr", "es", "ar"]) {
    const words = book(lang);
    for (const [key, text] of Object.entries(words)) if (APPLE.test(text)) assert.match(key, MAY, `${lang} ${key}: ${text}`);
    for (const key of ["push_needs_https", "push_needs_home", "push_no_browser"]) assert.ok(words[key] && words[key + "_how"], `${lang} ${key}`);
    for (const kind of ["iphone", "android", "computer"]) assert.ok(words["push_allow_" + kind], `${lang} ${kind}`);
    for (const key of ["push_needs_https", "push_needs_home", "push_no_browser", "push_denied"]) assert.ok(words[key].length <= 75, `${lang} ${key}: one short line, the rest behind the ⓘ`);
  }
});
