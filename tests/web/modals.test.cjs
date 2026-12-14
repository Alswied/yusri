// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const { readPlain } = require('./sources.cjs');
const core = readPlain(path.join(__dirname, '../../household/web/core.js'));  // without the module lines (T-7)
// From the counter above modal(), because the box names itself from its own heading now and the counter
// keeps two open boxes apart (V3).
const modalSource = core.slice(core.indexOf('let modalTitles = 0;'), core.indexOf('// One filter bar for every list'));
function harness() {
  const dialogs = [];
  class Dialog {
    constructor() { this.handlers = {}; this.removed = false; this.closed = 0; }
    addEventListener(name, fn) { this.handlers[name] = fn; }
    append(...nodes) { this.nodes = nodes; }
    showModal() { this.open = true; }
    close() { this.open = false; this.closed++; }
    remove() { this.removed = true; }
    getBoundingClientRect() { return { left: 50, top: 50, right: 250, bottom: 250 }; }
    // A real <dialog> can be searched and copied, and modal() does both to give the box a name (V3). These stand-ins
    // say "no heading, no words", which is the plainest case: a box built here is not what these tests are about.
    querySelector() { return null; }
    querySelectorAll() { return []; }
    cloneNode() { return { querySelectorAll: () => [], textContent: '' }; }
    setAttribute(name, value) { (this.attrs ||= {})[name] = value; }
    getAttribute(name) { return this.attrs?.[name] ?? null; }
    get textContent() { return ''; }
    fire(name, x = 10, y = 10, target = this, pointerType = 'mouse') {
      const event = { target, clientX: x, clientY: y, pointerType, prevented: false, stopped: false,
        preventDefault() { this.prevented = true; }, stopPropagation() { this.stopped = true; } };
      this.handlers[name]?.(event); return event;
    }
  }
  const ctx = vm.createContext({ document: { body: { append: (box) => dialogs.push(box) } }, el: () => new Dialog() });
  vm.runInContext(modalSource, ctx);
  let finish;
  const open = () => ctx.modal((done) => { finish = done; return [{ tag: 'input' }]; });
  return { dialogs, open, finish: (value) => finish(value) };
}

for (const pointerType of ['mouse', 'touch', 'pen']) test(`${pointerType}: outside dismissal works for a dialog with an input and consumes the click`, async () => {
  const h = harness(), result = h.open(), box = h.dialogs[0];
  box.fire('pointerdown', 10, 10, box, pointerType);
  const click = box.fire('click', 10, 10, box, pointerType);
  assert.equal(await result, null); assert.equal(box.removed, true);
  assert.equal(click.prevented, true); assert.equal(click.stopped, true);
});

test('input, panel padding and inside-to-outside dragging do not dismiss', async () => {
  const h = harness(), result = h.open(), box = h.dialogs[0];
  box.fire('pointerdown', 100, 100, { tag: 'input' }); box.fire('click', 10, 10);
  assert.equal(box.open, true);
  box.fire('pointerdown', 100, 100); box.fire('click', 100, 100);
  assert.equal(box.open, true);
  h.finish('saved'); assert.equal(await result, 'saved');
});

test('a canceled pointer gesture does not dismiss; the next real outside tap does', async () => {
  const h = harness(), result = h.open(), box = h.dialogs[0];
  box.fire('pointerdown'); box.fire('pointercancel'); box.fire('click');
  assert.equal(box.open, true);
  box.fire('pointerdown'); box.fire('click'); assert.equal(await result, null);
});

test('Escape and native close both cancel and clean up the dialog', async () => {
  for (const event of ['cancel', 'close']) {
    const h = harness(), result = h.open(), box = h.dialogs[0];
    box.fire(event); assert.equal(await result, null); assert.equal(box.removed, true);
  }
});

test('outside cancellation cannot confirm a destructive operation or be overwritten by a late callback', async () => {
  const h = harness(); let writes = 0;
  const pending = (async () => { if (await h.open()) writes++; })();
  const box = h.dialogs[0]; box.fire('pointerdown'); box.fire('click');
  h.finish(true); await pending;
  assert.equal(writes, 0); assert.equal(box.closed, 1);
});

test('dismissing the top dialog leaves an earlier dialog open', async () => {
  const h = harness(), first = h.open(), second = h.open();
  h.dialogs[1].fire('pointerdown'); h.dialogs[1].fire('click');
  assert.equal(await second, null); assert.equal(h.dialogs[0].open, true);
  h.dialogs[0].fire('cancel'); assert.equal(await first, null);
});
