// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Nothing gets lost (UX-01, UX-02, UX-03, UX-05): what was typed is not thrown away without a question, a page that
// could not be loaded says so and offers Try again, an empty list says what to do, and a question names what it does.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { plain } = require("./sources.cjs");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const read = (f) => fs.readFileSync(path.join(WEB, f), "utf8");
const FILES = [...fs.readdirSync(WEB).filter((f) => f.endsWith(".js")), ...fs.readdirSync(path.join(WEB, "pages")).map((f) => "pages/" + f)];

// ---- the real unsaved.js, in a stand-in for a browser with the few things it touches ----
function harness() {
  const heard = {}, onWindow = {}, moves = [];
  const on = (map) => (kind, fn) => { (map[kind] ||= []).push(fn); };
  const box = { dataset: { keep: "" }, inDialog: null, fields: [],
    querySelectorAll: () => box.fields, closest: (sel) => (sel === "[data-keep]" ? box : null) };
  const field = (value, more = {}) => ({ tagName: "INPUT", type: "text", value, files: [], ...more,
    closest: (sel) => (sel === "[data-keep]" ? box : sel.includes(".pin-field") ? (more.pin ? {} : null) : null) });
  const back = { hidden: false, tapped: 0, dataset: {}, closest: (sel) => (sel.startsWith("#back") ? back : null),
    dispatchEvent: (e) => { fire("click", back, e); if (!e.stopped) back.tapped += 1; } };
  const view = { querySelectorAll: () => [box] };
  const fire = (kind, target, e = {}) => {
    Object.assign(e, { type: kind, target, preventDefault() { e.prevented = true; }, stopPropagation() { e.stopped = true; } });
    for (const fn of heard[kind] || []) fn(e);
    return e;
  };
  const ctx = vm.createContext({ console, JSON, WeakMap, setTimeout, tab: "stock", t: (k) => k, el: null, $: (id) => (id === "view" ? view : back),
    MouseEvent: class { constructor(type) { this.type = type; } }, questions: [], answer: true,
    document: { addEventListener: on(heard), querySelector: () => null, querySelectorAll: () => [] },
    window: { addEventListener: on(onWindow) },
    history: { pushState: () => moves.push("push"), back: () => moves.push("back"), go: (n) => moves.push(n) } });
  ctx.sure = async (text, how) => { ctx.questions.push([text, how]); return ctx.answer; };
  vm.runInContext(plain(read("unsaved.js")), ctx);
  const type = (f, value) => { fire("focusin", f); f.value = value; fire("input", f); };
  const settle = () => new Promise((r) => setTimeout(r));
  return { ctx, box, field, back, fire, type, moves, settle, pop: async () => { for (const fn of onWindow.popstate) await fn(); }, unload: () => { const e = { preventDefault() { e.prevented = true; } }; onWindow.beforeunload[0](e); return !!e.prevented; } };
}

test("one letter changed and the back arrow asks; nothing changed and it goes at once", async () => {
  const h = harness(), name = h.field("Milk"); h.box.fields = [name];
  h.back.dispatchEvent({}); assert.equal(h.back.tapped, 1); assert.equal(h.ctx.questions.length, 0);
  h.type(name, "Milk!");
  h.ctx.answer = false; h.back.dispatchEvent({}); await h.settle();
  assert.equal(h.back.tapped, 1, "Keep editing stays on the page");
  assert.deepEqual(JSON.parse(JSON.stringify(h.ctx.questions[0])), ["leave_q", { yes: "discard", no: "keep_editing", danger: true }]);
  h.ctx.answer = true; h.back.dispatchEvent({}); await h.settle();
  assert.equal(h.back.tapped, 2, "Discard goes on with the same tap");
});

test("put back as it was, or filled in by Yusri before the first touch, is not a change", async () => {
  const h = harness(), name = h.field("Milk"), other = h.field(""); h.box.fields = [name, other];
  other.value = "Milch";  // a translation that arrived by itself
  h.type(name, "Milks"); h.type(name, "Milk");
  assert.equal(vm.runInContext("pageChanged()", h.ctx), false);
});

test("a search box and a PIN never count, a tick and a day button do", () => {
  const h = harness(), find = h.field("", { type: "search" }), pin = h.field("", { pin: true }), tick = h.field("on", { type: "checkbox", checked: false });
  h.box.fields = [find, pin, tick];
  h.type(find, "x"); h.type(pin, "1234");
  assert.equal(vm.runInContext("pageChanged()", h.ctx), false);
  tick.checked = true; h.fire("change", tick);
  assert.equal(vm.runInContext("pageChanged()", h.ctx), true);
});

test("the added step never moves the page: the browser does not restore a place of its own", () => {
  const h = harness(); assert.equal(h.ctx.history.scrollRestoration, "manual");
});

test("back with something typed in a pop-up asks there, and the added step goes when the pop-up closes", async () => {
  const h = harness(), note = h.field(""); h.box.fields = [note];
  let open = [h.box], asked = 0; h.ctx.Event = class { constructor(type) { this.type = type; } };
  h.ctx.document.querySelectorAll = () => open; h.ctx.$ = () => null;  // the page itself holds no form
  h.box.dispatchEvent = (e) => { assert.equal(e.type, "cancel"); asked += 1; };
  h.type(note, "red"); assert.deepEqual(h.moves, ["push"]);
  await h.pop(); assert.equal(asked, 1); assert.deepEqual(h.moves, ["push", "push"], "the next back is held as well");
  const question = { closest: () => null }; open = [h.box, question];
  await h.pop(); assert.equal(asked, 1, "the question itself is open: nothing more is asked"); assert.equal(h.moves.length, 3);
  open = []; vm.runInContext("letBack()", h.ctx); await h.settle(); assert.equal(h.moves.at(-1), "back");
});

test("the browser's back asks too, and closing the tab warns only while something is unsaved", async () => {
  const h = harness(), name = h.field("Milk"); h.box.fields = [name];
  assert.equal(h.unload(), false);
  h.type(name, "Milk!");
  assert.deepEqual(h.moves, ["push"], "one step to go back from");
  assert.equal(h.unload(), true);
  h.ctx.answer = false; await h.pop(); assert.equal(h.back.tapped, 0); assert.equal(h.ctx.questions.length, 1);
  h.ctx.answer = true; await h.pop(); assert.equal(h.back.tapped, 1);
  vm.runInContext("letBack()", h.ctx); await h.settle(); assert.equal(h.moves.at(-1), "back", "the added step goes away with the form");
});

test("a form drawn again with what was typed (Event to Task, a line added to a receipt) asks nothing by itself", async () => {
  const h = harness(); h.box.fields = [h.field("")];
  h.type(h.box.fields[0], "Swimming");
  h.box.fields = [h.field("Swimming")]; vm.runInContext("seen.delete($('view').querySelectorAll()[0]); letBack(); markChanged()", h.ctx); await h.settle();
  assert.deepEqual(h.moves, ["push"], "the step stays, so nothing comes back as the browser's own back");
});

test("every form on a page is watched, or is named here with the reason", () => {
  const free = { "pages/home.js": 1,      // Ask Yusri: its words stay in askDraft
    "chrome.js": 1,                       // the first sign-in page: its words stay in loginDraft
    "pages/photos.js": 1, "pages/scan.js": 1, "pages/shop.js": 2, "start.js": 1 };  // inside a pop-up, which modal() watches
  for (const f of FILES) {
    const all = [...read(f).matchAll(/el\("form", \{([^}]*)/g)].map((m) => m[1]);
    const open = all.filter((attrs) => !attrs.includes('"data-keep": ""'));
    assert.equal(open.length, free[f] || 0, `${f}: a form whose typed text could be lost: ${open}`);
  }
});

test("Cancel in a pop-up with a box to type in carries data-leaves", () => {
  for (const f of FILES) for (const part of read(f).split(/\bmodal\(\(finish\)/).slice(1)) {
    const body = part.split(/\n(?:\}|const |export |function |async )/)[0], cancel = body.search(/t\("cancel"\)/);
    if (cancel < 0 || body.includes("pinBox(") || !/el\("(input|select|textarea)"|dateControl\(/.test(body.slice(0, cancel))) continue;
    const button = body.slice(body.lastIndexOf('el("button"', cancel), cancel);
    assert.match(button, /data-leaves/, `${f}: ${button}`);
  }
});

// ---- UX-05 ----
test("every question says what its button does, and what goes away is red", () => {
  let n = 0;
  for (const f of FILES) for (const m of read(f).matchAll(/await sure\((.*)/g)) {
    n += 1;
    assert.match(m[1], /\{ yes: t\(/, `${f}: ${m[0].slice(0, 90)}`);
    if (/remove|delete|erase|drop|clean_q|keep_q|thrown|discard/.test(m[1].split("yes:")[0])) assert.match(m[1], /danger: true/, `${f}: ${m[0].slice(0, 90)}`);
  }
  assert.ok(n >= 35, `only ${n} questions seen`);
  for (const l of ["en", "de", "fr", "es", "ar"]) assert.doesNotMatch(read(`i18n/${l}.js`), /[\s,{]yes:"/, "no button just says Yes any more");
});

test("the question is the title, in every language, and what follows stands below it", () => {
  const core = plain(read("core.js")), from = core.indexOf("function questionParts");
  const ctx = vm.createContext({}); vm.runInContext(core.slice(from, core.indexOf("\n}", from) + 2), ctx);
  const parts = (s) => [...ctx.questionParts(s)];
  assert.deepEqual(parts("Delete this receipt? It leaves your totals."), ["Delete this receipt?", "It leaves your totals."]);
  assert.deepEqual(parts("Remove this task?"), ["Remove this task?", ""]);
  assert.deepEqual(parts("This removes the 3 oldest backups now. Continue?"), ["Continue?", "This removes the 3 oldest backups now."]);
  assert.deepEqual(parts("المغادرة دون حفظ؟ ما أدخلته هنا لم يُحفظ بعد."), ["المغادرة دون حفظ؟", "ما أدخلته هنا لم يُحفظ بعد."]);
  assert.deepEqual(parts("¿Salir sin guardar? Aún no."), ["¿Salir sin guardar?", "Aún no."]);
});

// ---- UX-02 ----
test("a page opened fresh shows what went wrong with Try again; a refresh keeps the page and only says so", () => {
  const src = plain(read("chrome.js")), cut = (a) => { const i = src.indexOf(a); assert.ok(i >= 0, a); return src.slice(i, src.indexOf("\n}", i) + 2); };
  const ctx = vm.createContext({ shown: [], said: [], nextPage: null, nextLive: null, navSeq: 0, lang: "en", TEXT: { en: { err_not_found: "x" } }, t: (k) => k, icon: (n) => n,
    el: (tag, attrs, ...kids) => ({ tag, attrs, kids }) });
  Object.assign(ctx, { setNavSeq: () => {}, problem: (e) => ctx.said.push(e.message), show: (...n) => { ctx.shown.push(n.filter(Boolean)); vm.runInContext("pageDrawn(nextPage)", ctx); ctx.nextPage = null; } });
  vm.runInContext(src.slice(src.indexOf("let nextWhich"), src.indexOf("// Pages whose own content")) + "\n" + src.slice(src.indexOf("const failedCard"), src.indexOf("// A page that could not be loaded")) + cut("function loadFailed"), ctx);
  const fail = (key, which, message, more = "") => vm.runInContext(`${key ? `page(${JSON.stringify(key)}, ${JSON.stringify(which)});` : ""} loadFailed(new Error(${JSON.stringify(message)}), { title: "T", again: () => {}${more} })`, ctx);
  fail("stock", "", "network");
  assert.equal(ctx.shown.length, 1); const [title, card] = ctx.shown[0];
  assert.deepEqual(title.kids, ["T"]); assert.equal(card.attrs.role, "alert");
  assert.deepEqual(card.kids.at(-1).kids, ["try_again"]); assert.deepEqual(card.kids[1].kids, ["login_offline"]);
  vm.runInContext('page("stock"); show("list")', ctx);
  fail("stock", "", "network");
  assert.equal(ctx.shown.length, 2, "the list stays"); assert.deepEqual(ctx.said, ["network"]); assert.equal(ctx.nextPage, null, "the page is not left waiting");
  fail("kids", "4", "not_found"); assert.equal(ctx.shown.length, 3, "a child opened from the list is a page of its own");
  vm.runInContext('page("kids", "4"); show("child")', ctx);
  fail("kids", "4", "stale"); assert.equal(ctx.shown.length, 4); assert.equal(ctx.said.length, 1, "a page someone moved on from says nothing");
  ctx.nextPage = null; fail(null, "", "network", ", fresh: true"); assert.equal(ctx.shown.length, 5, "one receipt has no page() of its own");
});

test("every page that loads something can say that it could not", () => {
  const without = { "pages/models.js": ["viewAdvanced", "viewMore", "viewProfile", "viewHousehold", "viewAddons", "viewTabs"] };  // read nothing before they draw
  for (const f of FILES.filter((x) => x.startsWith("pages/"))) {
    for (const m of read(f).matchAll(/^(?:export )?async function (view\w+|openReceipt|contractPage|contractYear|kidErase)\([\s\S]*?^\}/gm)) {
      if ((without[f] || []).includes(m[1])) continue;
      assert.match(m[0], /loadFailed\(|failedCard\(/, `${f}: ${m[1]}`);
    }
  }
  assert.doesNotMatch(read("pages/home.js"), /draw\(\[\]\)/, "a failed Home never looks like a day with nothing on it");
});

// ---- UX-03 ----
test("each list has its empty state, and someone who may only look gets no button", () => {
  for (const [f, key] of [["stock", "no_stock"], ["stock", "products_none"], ["shop", "list_empty"], ["kids", "kids_none"], ["waste", "waste_none"], ["contracts", "con_none"],
    ["purchases", "purchases_none"], ["names", "names_none"], ["routines", "routines_none"], ["photos", "photo_empty"]])
    assert.match(read(`pages/${f}.js`), new RegExp(`emptyState\\("\\w+", t\\("${key}"\\)`), `${f}: ${key}`);
  assert.match(read("pages/shop.js"), /list_empty"\), childMay\("shopping", "add"\) &&/);
  assert.match(read("pages/scan.js"), /firstReceipt = \(\) => childMay\("scan", "on"\) &&/);
  assert.match(read("pages/waste.js"), /may && fileButton/); assert.match(read("pages/contracts.js"), /may && !data\.items\.length && el\("div", \{ class: "quick two" \}/);
});

test("an empty list says its words, never the name of its text", () => {
  // The settings search showed "settings_none" to whoever found nothing, in every language.
  const web = path.join(__dirname, "../../household/web"), files = [web, path.join(web, "pages")].flatMap((d) => fs.readdirSync(d).filter((f) => f.endsWith(".js")).map((f) => path.join(d, f)));
  const calls = files.flatMap((f) => [...fs.readFileSync(f, "utf8").matchAll(/(?<!function )emptyState\(\s*("[^"]*"|[^,]+),\s*([^\s)]+)/g)].map((m) => [path.basename(f), m[2]]));
  assert.ok(calls.length > 12, `${calls.length} found`);
  assert.deepEqual(calls.filter(([, second]) => !/^t\(/.test(second)), []);
});

test("whatever opens and closes has the chevron; the arrow with a shaft means a direction", () => {
  const web = path.join(__dirname, "../../household/web"), files = [web, path.join(web, "pages")].flatMap((d) => fs.readdirSync(d).filter((f) => f.endsWith(".js")).map((f) => path.join(d, f)));
  const wrong = [], used = [];
  for (const f of files) {
    const js = fs.readFileSync(f, "utf8");
    // a button that says it is open or closed, or the summary of a fold: from there to its picture
    for (const m of js.matchAll(/(?:"aria-expanded"|el\("summary")[\s\S]{0,420}?icon\(([^;()]*)\)/g)) { if (/"(up|down)"/.test(m[1])) wrong.push(`${path.basename(f)}: ${m[1]}`); if (/unfold/.test(m[1])) used.push(path.basename(f)); }
  }
  assert.deepEqual(wrong, []); for (const f of ["core.js", "home.js", "data.js"]) assert.ok(used.includes(f), f);
});

test("a box that gets its ✕ while somebody is in it keeps the caret: a browser drops the focus of a box that is moved", () => {
  const js = fs.readFileSync(path.join(__dirname, "../../household/web/start.js"), "utf8"), piece = js.slice(js.indexOf("const CLEARABLE"), js.indexOf("new MutationObserver"));
  const doc = { activeElement: null }, el = (tag, attrs = {}, ...kids) => ({ tag, style: {}, kids, append(...k) { for (const x of k) { if (doc.activeElement === x) doc.activeElement = null; this.kids.push(x); } } });
  const box = (more = {}) => ({ tagName: "INPUT", dataset: {}, style: {}, isConnected: true, value: "12", selectionStart: 1, selectionEnd: 2, getAttribute: () => "text", addEventListener() {}, replaceWith() { if (doc.activeElement === this) doc.activeElement = null; },
    focus(how) { doc.activeElement = this; this.how = how; }, setSelectionRange(a, b) { this.caret = [a, b]; }, ...more });
  const ctx = require("node:vm").createContext({ document: doc, el, icon: () => ({}), t: (k) => k, getComputedStyle: () => ({ margin: "0", flex: "none" }), Event: class {} }); require("node:vm").runInContext(piece + ";globalThis.clearable = clearable;", ctx);
  const here = box(), other = box(); doc.activeElement = here; ctx.clearable(here); assert.equal(doc.activeElement, here); assert.deepEqual(here.caret, [1, 2]); assert.equal(here.how.preventScroll, true, "and the page stays where it is");
  ctx.clearable(other); assert.equal(doc.activeElement, here, "a box nobody is in takes nothing over");
  const mail = box({ get selectionStart() { return null; }, setSelectionRange() { throw new Error("no caret in this kind of box"); } }); doc.activeElement = mail; ctx.clearable(mail); assert.equal(doc.activeElement, mail);
});

// ---- the sign-in is about to end: one question, while there is time
function ending() {
  const h = harness(), name = h.field("Milk"), sent = []; h.box.fields = [name];
  Object.assign(h.box, { tagName: "FORM", isConnected: true, matches: (q) => q === "form", querySelector: () => null, requestSubmit: () => sent.push("saved") });
  h.ctx.counted = (k, n) => `${k} ${n}`; const said = (s) => vm.runInContext(`signInEnds(${s})`, h.ctx);
  return { ...h, name, sent, said };
}
test("ten minutes before the sign-in ends, somebody with something unsaved is asked once; Save saves the form", async () => {
  const h = ending(); await h.said(590); assert.equal(h.ctx.questions.length, 0, "nothing typed: nothing to ask");
  h.type(h.name, "Oat milk"); await h.said(601); await h.said("null"); await h.said("undefined"); assert.equal(h.ctx.questions.length, 0, "more time than that, or a sign-in that renews itself");
  await h.said(590); assert.deepEqual(JSON.parse(JSON.stringify(h.ctx.questions)), [["sign_ends 10 sign_ends_q", { yes: "save", no: "sign_ends_later" }]]); assert.deepEqual(h.sent, ["saved"]);
  await h.said(580); assert.equal(h.ctx.questions.length, 1); await h.said(400); assert.equal(h.ctx.questions.length, 2, "still unsaved 3 minutes on, because something was missing: once more");
});
test("Later is never asked again for this sign-in, a new one is asked afresh, and over is over", async () => {
  const h = ending(); h.type(h.name, "Oat milk"); h.ctx.answer = false; await h.said(590); for (const s of [580, 300, 20]) await h.said(s); assert.equal(h.ctx.questions.length, 1); assert.deepEqual(h.sent, []);
  await h.said(2592000); await h.said(500); assert.equal(h.ctx.questions.length, 2); const g = ending(); g.type(g.name, "x"); await g.said(0); assert.equal(g.ctx.questions.length, 0);
  await g.said(35); assert.match(g.ctx.questions[0][0], /^sign_ends 1 /);
});
test("a receipt, which is no form, is saved by its own Save; a page without one only hears that time is short", async () => {
  const h = ending(), pressed = []; h.type(h.name, "Oat milk"); h.box.tagName = "DIV"; h.box.matches = () => false; const save = { tagName: "BUTTON", isConnected: true, dispatchEvent: (e) => pressed.push(e.type) };
  const view = h.ctx.$("view"); view.querySelector = (q) => (q === "[data-saves]" ? save : null); await h.said(590); assert.deepEqual(pressed, ["click"]);
  const g = ending(); g.type(g.name, "x"); g.box.tagName = "DIV"; g.box.matches = () => false; g.ctx.$("view").querySelector = () => null; let told = 0; g.ctx.modal = async () => { told += 1; }; await g.said(590); await g.said(100); assert.equal(told, 1); assert.equal(g.ctx.questions.length, 0);
});
test("Save in a pop-up that only hands its values to the page: the page is asked about at the next look, also with a minute left", async () => {
  // A receipt's discount: its window closes, and the receipt behind it is still not saved.
  const h = ending(), form = { tagName: "FORM", isConnected: true, requestSubmit: () => { h.sent.push("window"); } }, field = h.field("");
  const pop = { tagName: "DIALOG", isConnected: true, dataset: { keep: "" }, matches: () => false, querySelector: (q) => (q === "form" ? form : null), querySelectorAll: () => [field] };
  field.closest = (q) => (q === "[data-keep]" ? pop : null); h.ctx.document.querySelectorAll = () => (pop.isConnected ? [pop] : []);
  h.type(h.name, "Oat milk"); h.type(field, "1,00"); await h.said(80); assert.deepEqual(h.sent, ["window"]);
  await h.said(70); assert.equal(h.ctx.questions.length, 1, "something was missing and the window is still open: not every ten seconds");
  pop.isConnected = false; await h.said(60); assert.equal(h.ctx.questions.length, 2); assert.deepEqual(h.sent, ["window", "saved"]);
  await h.said(50); assert.equal(h.ctx.questions.length, 2);
});
test("saved with two minutes left, then something new typed: that is asked about too (seen in the browser)", async () => {
  const h = ending(); h.type(h.name, "Oat milk"); await h.said(110); assert.deepEqual(h.sent, ["saved"]); h.box.isConnected = false;  // saved: its page is gone
  const next = ending(), view = h.ctx.$("view"), name = next.name; next.box.isConnected = true; view.querySelectorAll = () => [next.box]; next.box.requestSubmit = () => h.sent.push("second"); h.type(name, "Rye bread");
  await h.said(50); assert.equal(h.ctx.questions.length, 2); assert.deepEqual(h.sent, ["saved", "second"]);
});
test("Save that found something missing, then Later: also after an own save it is never asked again", async () => {
  const h = ending(); h.type(h.name, "Oat milk"); await h.said(590); await h.said(410); assert.equal(h.ctx.questions.length, 2, "still unsaved after 3 minutes");
  const g = ending(); g.type(g.name, "Oat milk"); await g.said(590); g.ctx.answer = false; await g.said(400); assert.equal(g.ctx.questions.length, 2); g.box.isConnected = false;  // saved by hand: its page is gone
  const next = ending(), view = g.ctx.$("view"); view.querySelectorAll = () => [next.box]; g.type(next.name, "Rye bread"); for (const s of [390, 200, 30]) await g.said(s); assert.equal(g.ctx.questions.length, 2);
});
test("a receipt drawn anew while it is put right is not asked about at every look, only a minute after the Save", async () => {
  const h = ending(); h.type(h.name, "Oat milk"); await h.said(500); h.box.isConnected = false;
  const next = ending(), view = h.ctx.$("view"); view.querySelectorAll = () => [next.box]; h.type(next.name, "Oat milk, 1.29"); for (const s of [490, 480, 450]) await h.said(s); assert.equal(h.ctx.questions.length, 1);
  await h.said(439); assert.equal(h.ctx.questions.length, 2);
});
test("two looks at once ask one question, and a page left meanwhile saves nothing", async () => {
  const h = ending(); h.type(h.name, "Oat milk"); let answer; h.ctx.sure = (...q) => { h.ctx.questions.push(q); return new Promise((ok) => { answer = ok; }); };
  const one = h.said(590), two = h.said(580); await two; assert.equal(h.ctx.questions.length, 1); h.box.isConnected = false; answer(true); await one; assert.deepEqual(h.sent, []);
});
test("every page whose unsaved boxes are no form says which button saves them", () => {
  for (const f of FILES) { const text = read(f), boxes = [...text.matchAll(/el\("div", \{[^}]*"data-keep": ""/g)].length; if (boxes) assert.match(text, /"data-saves": ""[^\n]*onclick|onclick[^\n]*"data-saves": ""/, `${f}: Save now would find no button`); }
  assert.equal([...read("pages/scan.js").matchAll(/"data-saves": ""/g)].length, 1);
});
