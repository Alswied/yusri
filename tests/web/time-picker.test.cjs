// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { plain } = require("./sources.cjs");
const vm = require("node:vm");
const context = vm.createContext({});
vm.runInContext(plain(fs.readFileSync(path.join(__dirname, "../../household/web/time-picker.js"), "utf8")), context);

test("the two hour rings cover the full 24-hour day", () => {
  for (let n = 0; n < 24; n++) {
    const angle = n * Math.PI / 6;
    const radius = n === 0 || n >= 13 ? 25 : 40;
    assert.equal(context.clockValueAt(Math.sin(angle) * radius, -Math.cos(angle) * radius, "hour"), n);
  }
});

test("each minute is reachable and the dial wraps at the top", () => {
  for (let n = 0; n < 60; n++) {
    const angle = n * Math.PI / 30;
    assert.equal(context.clockValueAt(Math.sin(angle) * 40, -Math.cos(angle) * 40, "minute"), n);
  }
  assert.equal(context.clockValueAt(-1, -40, "minute"), 0);
  assert.equal(context.clockValueAt(-4, -40, "minute"), 59);
});

// Hadi, 26 Dec 2026: an iPhone writes 12:30 into an empty time box, and it was taken for the time.
const web = (...p) => path.join(__dirname, "../../household/web", ...p);
function box(attrs = {}, picked = "09:15") {
  const node = (tag, given = {}, ...kids) => {
    const n = { tag, value: "", isConnected: true, hidden: false, heard: {}, on: new Set(), ...given, kids: kids.flat().filter((k) => k && typeof k === "object"), text: kids.flat().filter((k) => typeof k === "string").join("") };
    n.addEventListener = (k, f) => (n.heard[k] ||= []).push(f); n.dispatchEvent = (e) => { n["on" + e.type]?.({ target: n }); (n.heard[e.type] || []).forEach((f) => f(e)); };
    n.classList = { toggle: (c, v) => { v ? n.on.add(c) : n.on.delete(c); } }; return n;
  };
  const asked = [], ctx = vm.createContext({ el: node, icon: () => node("i"), t: (k) => k, Event: class { constructor(type) { this.type = type; } } });
  vm.runInContext(plain(fs.readFileSync(web("time-picker.js"), "utf8")), ctx);
  ctx.answer = async (...a) => { asked.push(a); return picked; }; vm.runInContext("clockDial = answer;", ctx);
  const field = ctx.timeField("Start", attrs), control = field.kids.at(-1), [input, none] = control.kids;
  return { asked, control, input, none, button: control.kids.at(-1) };
}
test("an empty time box says No time, a tap on it opens the clock, and the words go as soon as there is a time", async () => {
  const seen = [], b = box({ oninput: (e) => seen.push(e.target.value) });
  assert.equal(b.none.text, "ui_time_none"); assert.equal(b.none.hidden, false); assert.ok(b.control.on.has("is-empty"));
  await b.none.onclick(); assert.equal(b.asked.length, 1); assert.equal(b.input.value, "09:15"); assert.deepEqual(seen, ["09:15"]);
  assert.equal(b.none.hidden, true); assert.ok(!b.control.on.has("is-empty"));
  b.input.value = ""; b.input.dispatchEvent({ type: "input" }); assert.equal(b.none.hidden, false, "cleared: the words are back");
});
test("a time box with a time shows it, and a locked one cannot be tapped", () => {
  const b = box({ value: "17:00" }); assert.equal(b.none.hidden, true); assert.ok(!b.control.on.has("is-empty"));
  assert.equal(box({ disabled: true }).none.disabled, true);
});
test("every time box of the app is this one, in all five languages, and a page that fills one says so", () => {
  for (const f of fs.readdirSync(web("pages")).map((f) => web("pages", f)).concat(web("core.js"), web("chrome.js"), web("schedule-ui.js"), web("index.html")))
    assert.doesNotMatch(plain(fs.readFileSync(f, "utf8")), /el\(\s*"input"\s*,\s*\{[^}]*type:\s*"time"|<input[^>]*type="time"/, path.basename(f));
  const said = ["en", "de", "fr", "es", "ar"].map((l) => /\bui_time_none: ?"([^"]+)"/.exec(fs.readFileSync(web("i18n", l + ".js"), "utf8"))?.[1]);
  assert.ok(said.every(Boolean), String(said)); assert.equal(new Set(said).size, 5);
  assert.match(plain(fs.readFileSync(web("pages/calendar.js"), "utf8")), /box\.value = end\.after\([^;]*; box\.dispatchEvent\(new Event\("change"/);
  const css = fs.readFileSync(web("style.css"), "utf8"); assert.match(css, /\.time-control\.is-empty > input:not\(:focus\) \{ color:transparent; \}/);
});
