// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// My profile → Your PIN: the card must say what the server now holds, not what it held when the app was loaded.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { plain } = require("./sources.cjs");
const vm = require("node:vm");

const source = plain(fs.readFileSync(path.join(__dirname, "../../household/web/pages/settings.js"), "utf8"));

// A stand-in page: el() builds plain objects, so a test can read the card that was built, and viewProfile() keeps
// every redraw. Every PIN box holds the same four digits, so both boxes match and the current one is filled in.
function pinPage(hasPin, answer) {
  const drawn = [], toasts = [], sent = [];
  const context = vm.createContext({
    el: (tag, attrs, ...children) => ({ tag, attrs: attrs || {}, children: children.flat().filter(Boolean) }),
    t: (key) => key,
    icon: (name) => name,
    titleRow: (tag, title, ...rest) => ({ tag, attrs: {}, children: [title, ...rest].filter(Boolean) }),
    infoTip: () => null,
    pinBox: (label) => ({ input: { value: "1234", focus() {} }, field: { tag: "label", attrs: {}, children: [label] } }),
    toast: (key) => toasts.push(key),
    problem: (e) => { throw e; },
    sure: async () => true,
    putJson: async (path, body) => { sent.push(body); return answer; },
    pushHere: async () => ({ endpoint: "https://push/here" }),
    person: { id: 1, has_pin: hasPin },
  });
  context.viewProfile = () => drawn.push(context.pinCard());
  vm.runInContext(source, context);
  return { context, drawn, toasts, sent, card: context.pinCard() };
}

const words = (node) => typeof node === "string" ? [node]
  : node && node.children ? node.children.flatMap(words) : [];
const button = (card, kind) => card.children.find((c) => c && c.tag === "button" && c.attrs.class.startsWith(kind));

test("saving a PIN leaves the card saying the PIN is on, with Change and Remove", async () => {
  const page = pinPage(false, { has_pin: true });
  assert.ok(words(page.card).includes("pin_yours_off"), "it starts off");
  assert.ok(words(button(page.card, "primary")).includes("pin_set"));
  assert.equal(button(page.card, "secondary"), undefined, "nothing to remove yet");

  await button(page.card, "primary").attrs.onclick();

  assert.equal(page.context.person.has_pin, true, "the server's answer is kept");
  assert.deepEqual(page.toasts, ["pin_saved"]);
  const after = page.drawn.at(-1);
  assert.ok(words(after).includes("pin_yours_on"), "the card no longer says the PIN is off");
  assert.ok(words(button(after, "primary")).includes("pin_change_btn"));
  assert.ok(words(button(after, "secondary")).includes("pin_remove"), "the PIN can be removed without a reload");
});

test("removing a PIN leaves the card saying the PIN is off", async () => {
  const page = pinPage(true, { has_pin: false });
  await button(page.card, "secondary").attrs.onclick();

  assert.equal(page.context.person.has_pin, false);
  assert.deepEqual(page.toasts, ["pin_removed"]);
  const after = page.drawn.at(-1);
  assert.ok(words(after).includes("pin_yours_off"));
  assert.ok(words(button(after, "primary")).includes("pin_set"));
  assert.equal(button(after, "secondary"), undefined, "no Remove button once there is no PIN");
});

test("a new or removed PIN says where this phone gets reminders, so only the others' stop", async () => {
  for (const [has, kind] of [[false, "primary"], [true, "secondary"]]) {
    const page = pinPage(has, { has_pin: !has });
    await button(page.card, kind).attrs.onclick();
    assert.equal(page.sent[0].endpoint, "https://push/here");
  }
});

test("the card redraws from the server's answer, not from a guess", () => {
  assert.match(source, /Object\.assign\(person, \{ has_pin: !!saved\.has_pin \}\)/);
});
