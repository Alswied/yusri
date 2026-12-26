// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Ticking a task off used to blink: the circle filled while the finger was down, because that was done with :active,
// emptied the instant the finger lifted, and filled again a moment later when the list redrew with the task done.
// Hadi saw it on 9 December 2026 and asked for one steady circle. This runs the real taskRow out of calendar.js and
// presses its button, rather than reading the source and hoping.
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const page = fs.readFileSync(path.join(WEB, "pages", "calendar.js"), "utf8");
const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");

/** The real taskRow, with everything around it faked, and the tick button it builds. */
function tickButton({ fails = false } = {}) {
  const from = page.indexOf("function taskRow(");
  const to = page.indexOf("function doneRow(");
  assert.ok(from > 0 && to > from, "taskRow moved");

  const made = [];
  const toasts = [];
  let redrawn = 0;
  const ctx = {
    familyOwners: () => [],
    weekOwnerIcons: () => null,
    familyTone: () => "#abcdef",
    whoOf: () => "Hanna",
    titleOf: (x) => x.title,
    taskForm: () => {},
    taskDetailsView: () => {},
    bookedForm: () => {},
    el: (tag, props, ...kids) => { const node = { tag, props: props || {}, kids }; made.push(node); return node; },
    icon: (n) => ({ tag: "svg", name: n }),
    t: (k) => k,
    childMay: () => true,
    colour: () => "#abcdef",
    taskDetails: () => ({ tag: "div" }),
    prioNote: () => null,
    niceDate: () => "today",
    toast: (m) => toasts.push(m),
    problem: () => {},
    person: { id: 1 },
    post: async () => { if (fails) throw new Error("no connection"); return { ok: true }; },
    console,
  };
  // taskRow brings its own `act`, which redraws by calling `back` when the tick worked and only reports the trouble
  // when it did not. So counting calls to `back` counts redraws, and the real one is the one being run.
  vm.createContext(ctx);
  vm.runInContext(page.slice(from, to) + "\nglobalThis.row = taskRow;", ctx);
  ctx.row({ id: 7, title: "Bins out", person_id: 1, repeat: "none" }, () => { redrawn += 1; }, false);
  const button = made.find((n) => n.props.class === "tick-done");
  assert.ok(button, "the tick button is not there any more");
  // What a browser gives the handler: a real element keeps its own classes.
  const classes = new Set(["tick-done"]);
  const element = {
    disabled: false, attrs: {},
    classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), has: (c) => classes.has(c) },
    setAttribute: (k, v) => { element.attrs[k] = v; }, removeAttribute: (k) => { delete element.attrs[k]; },
  };
  return { button, element, classes, toasts, redraws: () => redrawn };
}

test("the circle is marked from the tap, not from the answer", async () => {
  const { button, element, classes } = tickButton();
  const running = button.props.onclick({ currentTarget: element });
  // Before the answer comes back at all. This is the moment the flicker used to happen in: the finger has lifted,
  // :active is over, and the list has not redrawn yet.
  assert.ok(classes.has("on"), "the circle empties between the finger lifting and the list redrawing");
  assert.equal(element.disabled, true, "it can be tapped twice while the first tap is still going");
  await running;
  assert.ok(classes.has("on"), "the mark was taken off again after the task was ticked");
  assert.equal(element.disabled, false);
});

test("a tick that does not happen does not leave a task looking done", async () => {
  const { button, element, classes, redraws } = tickButton({ fails: true });
  await button.props.onclick({ currentTarget: element });
  assert.ok(!classes.has("on"), "the task was not ticked, but its circle stayed filled");
  assert.equal(redraws(), 0, "it redrew as though the tick had worked");
  assert.equal(element.disabled, false);
});

test("the pressed circle and the marked circle are the same circle, in the theme colour", () => {
  // If these two drew differently, the press would still visibly jump into the mark. The theme decides both: the
  // face and ink of every highlighted button (a value that is chosen, Hadi, 26 Dec 2026).
  const pressed = css.match(/\.tick-done:not\(\.later\):active::before \{([^}]*)\}/);
  const marked = css.match(/\.tick-done\.on:not\(\.later\)::before \{([^}]*)\}/);
  assert.ok(pressed && marked, "one of the two circles is gone");
  const colours = (s) => s[1].match(/var\(--[a-z-]+\)/g).sort();
  assert.deepEqual(colours(pressed), colours(marked), "pressing and being marked draw different colours");
  assert.match(css, /\.tick-done\.on:not\(\.later\) \.ico \{[^}]*color:var\(--family-contrast\)/);
  assert.match(css, /\.tick-done:not\(\.later\):active \.ico \{[^}]*color:var\(--family-contrast\)/);
});
