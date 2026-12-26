// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Synthetic DOM interaction checks; real rendering and native drag behavior need browser QA.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const { plain } = require("./sources.cjs");
const source = plain(fs.readFileSync(path.join(__dirname, '../../household/web/pages/photos.js'), "utf8"));
function harness() {
  let root, modalResult = null, confirmed = false, interactiveModal = false, modalView = null;
  const requests = [], errors = [];
  class Element {
    constructor(tag, attrs, kids) {
      this.tag = tag; this.attrs = attrs; this.children = []; Object.assign(this, attrs);
      this.className = attrs.class || ''; this.hidden = !!attrs.hidden;
      this.classList = { toggle: (name, on) => { const parts = new Set(this.className.split(' ')); if (on) parts.add(name); else parts.delete(name); this.className = [...parts].join(' '); } };
      this.append(...kids.flat().filter((x) => x !== false && x != null));
    }
    append(...kids) { for (const k of kids) { this.children.push(k); if (k instanceof Element) k.parent = this; } }
    replaceChildren(...kids) { this.children = []; this.append(...kids); }
    addEventListener(type, callback) { this.attrs['on' + type] = callback; }
    setAttribute(k, v) { this.attrs[k] = v; }
    focus() { this.focused = true; }
    contains(target) { return this === target || this.children.some((n) => n instanceof Element && n.contains(target)); }
    closest(selector) { return this.className.split(' ').includes(selector.slice(1)) ? this : this.parent?.closest(selector); }
    get textContent() { return this._text ?? this.children.map((n) => n instanceof Element ? n.textContent : String(n)).join(''); }
    set textContent(value) { this._text = value; }
  }
  const el = (tag, attrs = {}, ...kids) => new Element(tag, attrs, kids);
  const walk = (n) => n instanceof Element ? [n, ...n.children.flatMap(walk)] : [];
  const data = { photos: [1, 2, 3].map((id) => ({ id, name: 'Photo ' + id, albums: [], featured: true })), albums: [{ id: 7, name: 'Holiday' }], bytes: 100 };
  const context = vm.createContext({ console, JSON, Set, Math, Number, String,
    counted: (key, n, values = { n }) => key + ':' + values.n,
    el, t: (key, values = {}) => key + (values.n == null ? '' : ':' + values.n),
    person: { id: 1 }, isAdmin: () => true, isChild: () => false, lang: 'en', backTo: null,
    setBackTo(v) { this.backTo = v; },  // chrome.js owns backTo, so the page asks it to change (ES modules)
    icon: (name) => el('svg', {}, name), emptyState: (name, text) => el('p', {}, text), page() {}, go() {}, toast() {}, problem: (e) => errors.push(e),
    sizeText: () => '100 B', filterBar: () => el('div'),
    subPage: (title, ...kids) => { root = el('main', {}, ...kids); },
    photoSaverConfig: () => ({ on: false, idle: 5, interval: 10, shuffle: false, albums: [] }),
    photoSaverStart: async () => {}, store: { set() {} },
    api: async (url, options = {}) => { if (!options.method) return structuredClone(data); requests.push({ url, method: options.method, body: JSON.parse(options.body) }); return {}; },
    modal: async (build) => {
      if (!interactiveModal) return modalResult;
      return new Promise((resolve) => { modalView = el('dialog', {}, ...build((value) => { modalView = null; resolve(value); })); });
    }, sure: async () => confirmed,
    document: { addEventListener() {}, contains: (n) => root.contains(n), querySelectorAll: () => walk(root).filter((n) => n.tag === 'details' && n.open) }
  });
  vm.runInContext(source, context);
  const nodes = () => [...walk(root), ...walk(modalView)];
  return { context, requests, errors, nodes,
    open: () => vm.runInContext('viewPhotos()', context),
    byKey: (key) => nodes().find((n) => n.tag === 'button' && n.textContent === key),
    byClass: (name) => nodes().filter((n) => n.className.split(' ').includes(name)),
    useDialog: () => { interactiveModal = true; }, setModal: (value) => { modalResult = value; }, confirm: (value) => { confirmed = value; },
    select: (index) => { const tile = nodes().filter((n) => n.className.split(' ').includes('photo-tile'))[index]; const input = walk(tile).find((n) => n.tag === 'input'); input.checked = true; input.attrs.onchange({ target: input }); }
  };
}

test('selection reveals actions and clearing hides them without changing server data', async () => {
  const h = harness(); await h.open();
  assert.equal(h.byClass('photo-selection')[0].hidden, true);
  assert.equal(h.byClass('photo-order-controls').length, 0);
  h.select(0);
  assert.equal(h.byClass('photo-selection')[0].hidden, false);
  assert.ok(h.byKey('photo_add_album'));
  await h.byKey('photo_clear').attrs.onclick();
  assert.equal(h.byClass('photo-selection')[0].hidden, true);
  assert.deepEqual(h.requests, []); assert.deepEqual(h.errors, []);
});

test('secondary menu features only selected photos and returns focus to its trigger', async () => {
  const h = harness(); await h.open(); h.select(1);
  const command = h.byKey('photo_unfeature'), menu = command.parent.parent;
  menu.open = true; await command.attrs.onclick();
  assert.equal(menu.open, false); assert.equal(menu.children[0].focused, true);
  assert.deepEqual(h.requests, [{ url: '/api/photos/selection', method: 'PUT', body: { ids: [2], featured: false } }]);
  assert.deepEqual(h.errors, []);
});

test('album picker assigns selection and destructive action respects confirmation', async () => {
  const h = harness(); await h.open(); h.select(0); h.setModal(7);
  await h.byKey('photo_add_album').attrs.onclick();
  assert.deepEqual(h.requests[0].body, { ids: [1], album_id: 7 });
  await h.byKey('photo_delete_all').attrs.onclick();
  assert.equal(h.requests.length, 1);
  h.confirm(true); await h.byKey('photo_delete_all').attrs.onclick();
  assert.deepEqual(h.requests[1], { url: '/api/photos/selection', method: 'DELETE', body: { ids: [1, 2, 3] } });
  assert.deepEqual(h.errors, []);
});

test('reorder mode exposes alternatives and a drag persists the expected order', async () => {
  const h = harness(); await h.open();
  await h.byKey('photo_reorder').attrs.onclick();
  assert.equal(h.byClass('photo-order-controls').length, 3);
  assert.ok(h.byKey('photo_up')); assert.ok(h.byKey('photo_down'));
  const handles = h.byClass('photo-drag'), tiles = h.byClass('photo-tile');
  handles[0].attrs.ondragstart({ dataTransfer: { setData() {} } });
  await tiles[2].attrs.ondrop({ preventDefault() {} });
  assert.deepEqual(h.requests[0], { url: '/api/photos/order', method: 'PUT', body: { ids: [2, 3, 1] } });
  assert.ok(h.byKey('photo_reorder_done')); assert.deepEqual(h.errors, []);
});


test('switching albums clears selection so hidden photos cannot be edited accidentally', async () => {
  const h = harness(); await h.open(); h.select(0);
  const picker = h.nodes().find((n) => n.tag === 'select' && n.attrs['aria-label'] === 'photo_album');
  picker.attrs.onchange({ target: { value: '7' } });
  assert.equal(h.byClass('photo-selection')[0].hidden, true);
  assert.deepEqual(h.requests, []);
});


test('new album dialog binds submit and cancel; blank names stay open and valid names are trimmed', async () => {
  const h = harness(); await h.open(); h.useDialog();
  const creating = h.byKey('photo_new_album').attrs.onclick();
  const form = h.nodes().find((n) => n.tag === 'form' && n.className === 'photo-album-dialog');
  const input = h.nodes().find((n) => n.tag === 'input' && n.attrs['aria-label'] === 'photo_album_name');
  assert.equal(h.byKey('save').attrs.type, 'submit');
  assert.equal(h.byKey('cancel').attrs.type, 'button');
  input.value = '   '; form.attrs.onsubmit({ preventDefault() {} });
  assert.equal(h.nodes().find((n) => n.attrs.role === 'alert').hidden, false);
  assert.equal(h.requests.length, 0);
  input.value = '  Summer  '; form.attrs.onsubmit({ preventDefault() {} });
  await creating;
  assert.deepEqual(h.requests, [{ url: '/api/photo-albums', method: 'POST', body: { name: 'Summer' } }]);
  const canceled = h.byKey('photo_new_album').attrs.onclick();
  h.byKey('cancel').attrs.onclick(); await canceled;
  assert.equal(h.requests.length, 1); assert.deepEqual(h.errors, []);
});

test('delete all is a direct toolbar button, not a single-item management menu', async () => {
  const h = harness(); await h.open();
  const deletion = h.byKey('photo_delete_all');
  assert.equal(deletion.parent.className, 'photo-toolbar');
  assert.ok(deletion.className.includes('danger'));
  assert.equal(h.nodes().some((n) => n.textContent === 'photo_manage'), false);
  await deletion.attrs.onclick(); assert.equal(h.requests.length, 0);
});
