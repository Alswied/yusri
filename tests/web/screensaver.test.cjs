// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const { plain } = require("./sources.cjs");
const source = plain(fs.readFileSync(path.join(__dirname, '../../household/web/screensaver.js'), "utf8"));

function harness() {
  const listeners = {}, timeouts = new Map(), panels = [{ inert: false, dataset: {} }];
  let interval, config = {}, now = 0, nextTimer = 1;
  const node = (tag, attrs = {}, ...children) => ({ tag, ...attrs, children, isConnected: true,
    focus() {}, remove() { this.isConnected = false; } });
  const context = vm.createContext({ Date: { now: () => now }, Math, Number, JSON, Set,
    person: { id: 1 }, isChild: () => false, tab: 'calendar', shownKey: 'calendar', nextPage: null, t: (key) => key,
    el: node, toast() {}, store: { get: () => JSON.stringify(config) },
    api: async () => ({ photos: [{ id: 1, albums: [2] }, { id: 3, albums: [] }] }),
    setInterval: (fn) => { interval = fn; }, clearTimeout: (id) => timeouts.delete(id),
    setTimeout: (fn) => { const id = nextTimer++; timeouts.set(id, fn); return id; },
    document: { hidden: false, activeElement: node('button'),
      body: { dataset: { page: 'calendar' }, append() {} },
      addEventListener: (name, fn) => { (listeners[name] ||= []).push(fn); },
      querySelector: () => null,
      querySelectorAll: (selector) => selector === '[data-photo-inert]' ? panels.filter((p) => p.dataset.photoInert) : panels }
  });
  vm.runInContext(source, context);
  const run = (text) => vm.runInContext(text, context);
  return { context, run, panels, timeouts,
    config(value) { config = value; }, advance(ms) { now += ms; }, tick: () => interval(),
    event(name) { const e = { prevented: false, stopped: false, preventDefault() { this.prevented = true; }, stopImmediatePropagation() { this.stopped = true; } }; for (const fn of listeners[name] || []) fn(e); return e; } };
}

test('off by default and never starts over a form, outside calendar, or for a child', async () => {
  const h = harness(); h.advance(600000); h.tick();
  assert.equal(h.run('photoSaverOverlay'), null);
  h.config({ on: true, idle: 1 }); h.context.document.querySelector = () => ({}); h.tick();
  assert.equal(h.run('photoSaverOverlay'), null);
  h.context.document.querySelector = () => null; h.context.tab = 'shop'; h.tick();
  assert.equal(h.run('photoSaverOverlay'), null);
  h.context.tab = 'calendar'; h.context.isChild = () => true; h.tick();
  assert.equal(h.run('photoSaverOverlay'), null);
});

test('album selection, protected URL, inert page, wake tap consumed, timer removed', async () => {
  const h = harness(); h.config({ on: true, albums: [2], interval: 5 });
  await h.run('photoSaverStart(true)');
  assert.equal(h.run('photoSaverOverlay.children[0].src'), '/api/photos/1/image');
  assert.equal(h.panels[0].inert, true);
  const wake = h.event('pointerdown');
  assert.equal(wake.prevented, true); assert.equal(wake.stopped, true);
  assert.equal(h.run('photoSaverOverlay'), null); assert.equal(h.panels[0].inert, false);
  assert.equal(h.event('click').prevented, true);
  assert.equal(h.event('click').prevented, false);
  assert.equal(h.timeouts.size, 1); // only the short wake-click guard, no slideshow timer
});

test('normal taps stay functional and keyboard wakes safely', async () => {
  const h = harness(); assert.equal(h.event('pointerdown').prevented, false);
  assert.equal(h.event('click').prevented, false);
  await h.run('photoSaverStart(true)');
  assert.equal(h.event('keydown').prevented, true);
  assert.equal(h.run('photoSaverOverlay'), null);
});

test('sign-out and tab hiding immediately clear displayed images', async () => {
  const h = harness(); await h.run('photoSaverStart(true)');
  h.context.person = null; h.tick(); assert.equal(h.run('photoSaverOverlay'), null);
  h.context.person = { id: 1 }; await h.run('photoSaverStart(true)');
  h.context.document.hidden = true; h.event('visibilitychange');
  assert.equal(h.run('photoSaverOverlay'), null);
});

test('in-flight response cannot reopen screensaver after a wake interaction', async () => {
  const h = harness(); let complete;
  h.context.api = () => new Promise((resolve) => { complete = resolve; });
  const opening = h.run('photoSaverStart(true)'); h.event('pointerdown');
  complete({ photos: [{ id: 1, albums: [] }] }); await opening;
  assert.equal(h.run('photoSaverOverlay'), null);
});

test('empty and inaccessible libraries leave the calendar usable', async () => {
  const h = harness(); h.context.api = async () => ({ photos: [] });
  await h.run('photoSaverStart(true)'); assert.equal(h.run('photoSaverOverlay'), null);
  assert.equal(h.panels[0].inert, false);
  h.context.api = async () => { throw new Error('network'); };
  await assert.rejects(h.run('photoSaverStart(true)'));
  assert.equal(h.run('photoSaverLoading'), false); assert.equal(h.panels[0].inert, false);
});

test('deleted photos or revoked access close an active slideshow', async () => {
  const h = harness(); await h.run('photoSaverStart(true)');
  h.context.api = async () => ({ photos: [] });
  await [...h.timeouts.values()][0]();
  assert.equal(h.run('photoSaverOverlay'), null); assert.equal(h.panels[0].inert, false);
});


test('new featured uploads join playback without waking the display', async () => {
  const h = harness(); await h.run('photoSaverStart(true)');
  h.context.api = async () => ({ photos: [{ id: 1, albums: [] }, { id: 3, albums: [] }, { id: 4, albums: [] }] });
  await [...h.timeouts.values()].at(-1)();
  await [...h.timeouts.values()].at(-1)();
  assert.equal(h.run('photoSaverOverlay.children[0].src'), '/api/photos/4/image');
});
