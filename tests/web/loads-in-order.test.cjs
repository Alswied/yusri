// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The page's real files, loaded in their real order by a real module loader. The files name each other in circles, so a file may
// not use another one's names while it is still being read: that throws "Cannot access '$' before initialization", nothing of
// Yusri opens at all, and every test that reads the files as text stays green (it nearly happened on 24 December 2026).
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const { pathToFileURL } = require("node:url");

const WEB = path.join(__dirname, "../../household/web");
// Just enough of a browser for the files to be read: every element answers everything, observers never fire, the network never answers.
const BROWSER = `
const listen = () => {};
const any = () => new Proxy(function () {}, { get: (o, k) => (k === Symbol.toPrimitive ? () => "" : k === Symbol.iterator ? function* () {} : k === "then" ? undefined : k === "length" ? 0 : any()), set: () => true, apply: () => any(), construct: () => any(), has: () => true });
class Observer { observe() {} disconnect() {} unobserve() {} }
const kept = new Map();
const store = { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, String(v)), removeItem: (k) => kept.delete(k), key: () => null, length: 0 };
const put = (name, value) => Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
put("window", globalThis); put("self", globalThis); put("document", new Proxy({ fonts: { ready: new Promise(listen) }, hidden: false }, { get: (o, k) => (k in o ? o[k] : any()) })); put("navigator", { language: "de", userAgent: "", standalone: false }); put("localStorage", store); put("sessionStorage", store);
put("location", { href: "http://localhost/", search: "", hash: "", pathname: "/", replace: listen, reload: listen }); put("history", { pushState: listen, replaceState: listen, back: listen });
put("addEventListener", listen); put("removeEventListener", listen); put("matchMedia", () => ({ matches: false, addEventListener: listen, addListener: listen })); put("getComputedStyle", () => any());
put("requestAnimationFrame", () => 0); put("cancelAnimationFrame", listen); put("setInterval", () => 0); put("setTimeout", () => 0); put("fetch", () => new Promise(listen)); put("innerWidth", 1180); put("innerHeight", 820); put("scrollTo", listen);
for (const n of ["ResizeObserver", "MutationObserver", "IntersectionObserver"]) put(n, Observer);
for (const n of ["Image", "Audio", "HTMLElement", "Node", "CustomEvent", "MouseEvent"]) put(n, class {});
`;
function load(web) {
  const run = spawnSync(process.execPath, ["--input-type=module", "-e", `${BROWSER}\ntry { await import(${JSON.stringify(pathToFileURL(path.join(web, "main.js")).href)}); console.log("LOADED"); } catch (e) { console.log("BROKEN " + (e.stack || e)); }\nprocess.exit(0);`], { encoding: "utf8", timeout: 60000 });
  return (run.stdout + run.stderr).trim();
}
function changed(edit) {  // a copy of the page with one file changed
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "yusri-order-"));
  try { fs.cpSync(WEB, dir, { recursive: true, filter: (f) => !/themes|routine-icons|icons$/.test(f) }); fs.writeFileSync(path.join(dir, "package.json"), '{"type":"module"}'); edit(dir); return load(dir); }
  finally { fs.rmSync(dir, { recursive: true, force: true }); }
}

test("every file of the page loads, in the order main.js brings them in", () => { assert.match(changed(() => {}), /^LOADED$/m); });

test("the check notices a file that uses another one too early", () => {
  // The very line that stopped the whole app in the first version of the side menu's picture.
  const said = changed((dir) => { const f = path.join(dir, "chrome.js"), s = fs.readFileSync(f, "utf8"), at = "new MutationObserver(() => placeTopArt()).observe(document.documentElement"; assert.ok(s.includes(at)); fs.writeFileSync(f, s.replace(at, 'if (typeof ResizeObserver === "function" && $("tabs")) new ResizeObserver(placeRailArt).observe($("tabs"));\n' + at)); });
  assert.match(said, /^BROKEN ReferenceError: Cannot access '\$' before initialization/m); assert.match(said, /chrome\.js/);
});
