// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// A redraw replaces the children of a box, and with them goes the place a person was in: which field had the focus
// and where the caret stood. Measured on a demo at 375px on 9 December 2026, before this was fixed: typing in the
// Contracts search drew the whole page again every 250ms and left the focus on nothing, with the caret jumped to the
// end of what was typed; adding a bin in Waste settings did the same to the bin's name box; so did changing Sold as
// while standing in the amount box. core.js keeps the place now, and this runs the real helper and the real redraws
// out of the sources - not a retelling of them - in a small stand-in for a browser that models the one thing that
// matters here: taking a node out of the page takes its focus with it.
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const core = plain(fs.readFileSync(path.join(WEB, "core.js"), "utf8"));
const waste = plain(fs.readFileSync(path.join(WEB, "pages", "waste.js"), "utf8"));

/** The source of keepPlace and the two lines it needs, cut out of the real core.js. */
function helperSource() {
  const from = core.indexOf("const placeKey =");
  const to = core.indexOf("function show(...nodes)");
  assert.ok(from > 0 && to > from, "keepPlace moved in core.js");
  return core.slice(from, to);
}

// ---- a stand-in for the browser, no more of one than these tests need ----
const FOCUSABLE = ["INPUT", "SELECT", "TEXTAREA", "BUTTON"];
function makeDom() {
  const doc = { body: null, activeElement: null };
  const el = (tag, attrs = {}, ...kids) => {
    const n = {
      tagName: tag.toUpperCase(), parent: null, kids: [], attrs: { ...attrs },
      className: attrs.class || "", type: attrs.type || "", value: attrs.value ?? "",
      selectionStart: null, selectionEnd: null, focused: 0,
      getAttribute: (k) => (k in n.attrs ? String(n.attrs[k]) : null),
      hasAttribute: (k) => k in n.attrs,
      get isConnected() { let p = n; while (p.parent) p = p.parent; return p === doc.body; },
      contains(other) { let p = other; while (p) { if (p === n) return true; p = p.parent; } return false; },
      focus() { n.focused += 1; doc.activeElement = n; if (FOCUSABLE.includes(n.tagName) && n.selectionStart === null) { n.selectionStart = String(n.value).length; n.selectionEnd = n.selectionStart; } },
      setSelectionRange(a, b) { if (n.type === "date" || n.type === "color") throw new Error("no caret here"); n.selectionStart = a; n.selectionEnd = b; },
      replaceChildren(...next) {
        // What a browser does: a node taken out of the page loses the focus with it.
        for (const old of n.kids) { old.parent = null; if (doc.activeElement && !doc.activeElement.isConnected) doc.activeElement = doc.body; }
        n.kids = next.flat().filter((k) => k != null && k !== false && typeof k === "object");
        for (const k of n.kids) k.parent = n;
      },
      // Words are appended beside nodes all over the pages; only the nodes matter here.
      append(...next) { for (const k of next.flat().filter(Boolean)) { if (typeof k !== "object") continue; n.kids.push(k); k.parent = n; } },
      querySelectorAll(sel) {
        const wantTabindex = sel.includes("[tabindex]");
        const tags = sel.split(",").map((s) => s.trim().toUpperCase()).filter((s) => !s.startsWith("["));
        const found = [];
        const walk = (p) => { for (const k of p.kids) { if (tags.includes(k.tagName) || (wantTabindex && k.hasAttribute("tabindex"))) found.push(k); walk(k); } };
        walk(n);
        return found;
      },
      classList: { add: (c) => { n.className = `${n.className} ${c}`.trim(); }, remove: (c) => { n.className = n.className.split(" ").filter((x) => x !== c).join(" "); }, toggle: () => {} },
      setAttribute: (k, v) => { n.attrs[k] = v; }, removeAttribute: (k) => { delete n.attrs[k]; },
      splice: undefined, scrollIntoView() {},
    };
    n.append(...kids);
    return n;
  };
  doc.body = el("body");
  doc.activeElement = doc.body;
  return { doc, el };
}

function helperIn(extra = {}) {
  const { doc, el } = makeDom();
  const ctx = { document: doc, console, ...extra };
  vm.createContext(ctx);
  vm.runInContext(helperSource() + "\nglobalThis.keepPlace = keepPlace;", ctx);
  return { ctx, doc, el, keepPlace: ctx.keepPlace };
}

test("the box that had the focus gets it back, with the caret where it was", () => {
  const { doc, el, keepPlace } = helperIn();
  const list = el("div");
  doc.body.append(list);
  const fresh = () => el("input", { type: "search", class: "find", "aria-label": "Search" });
  let box = fresh(); box.value = "milk";
  list.append(box);
  box.focus(); box.setSelectionRange(2, 2);
  const next = fresh(); next.value = "milk";
  keepPlace(list, () => list.replaceChildren(next));
  assert.equal(box.isConnected, false, "the old box was meant to be thrown away by the redraw");
  assert.equal(doc.activeElement, next, "the focus was not given back to the new box");
  assert.deepEqual([next.selectionStart, next.selectionEnd], [2, 2], "the caret did not come back to where it was");
});

test("the caret cannot land past the end of a shorter text", () => {
  const { doc, el, keepPlace } = helperIn();
  const list = el("div"); doc.body.append(list);
  const box = el("input", { class: "find" }); box.value = "milkshake"; list.append(box);
  box.focus(); box.setSelectionRange(9, 9);
  const next = el("input", { class: "find" }); next.value = "mil";
  keepPlace(list, () => list.replaceChildren(next));
  assert.equal(doc.activeElement, next);
  assert.deepEqual([next.selectionStart, next.selectionEnd], [3, 3]);
});

test("the right box of several alike: the second stays the second", () => {
  const { doc, el, keepPlace } = helperIn();
  const list = el("div"); doc.body.append(list);
  const bin = (name) => el("input", { class: "bin", "aria-label": "Bin name", value: name });
  const [a, b, c] = [bin("Paper"), bin("Organic"), bin("General")];
  list.append(a, b, c);
  b.focus(); b.setSelectionRange(3, 3);
  const again = [bin("Paper"), bin("Organic"), bin("General"), bin("New bin")];  // a bin added at the end
  keepPlace(list, () => list.replaceChildren(...again));
  assert.equal(doc.activeElement, again[1], "the focus went to another bin's box");
  assert.equal(again[1].selectionStart, 3);
});

test("a box the redraw only moved gets its own focus back", () => {
  const { doc, el, keepPlace } = helperIn();
  const list = el("div"); doc.body.append(list);
  const box = el("input", { class: "find" }); box.value = "milk"; list.append(box);
  box.focus(); box.setSelectionRange(2, 2);
  // The Shop list does this: it keeps its search box and drops it into a freshly built filter row. A browser blurs a
  // box it moves, the same as one it replaces, so the box has to be given its own focus back.
  keepPlace(list, () => list.replaceChildren(el("span", {}, box)));
  assert.equal(doc.activeElement, box, "a box the page only moved was left without the focus");
  assert.deepEqual([box.selectionStart, box.selectionEnd], [2, 2]);
});

test("nothing is taken from a dialog, or from whatever took the focus meanwhile", () => {
  const { doc, el, keepPlace } = helperIn();
  const list = el("div"); doc.body.append(list);
  const box = el("input", { class: "find" }); list.append(box);
  box.focus();
  const dialogBox = el("input", { class: "dialog" }); doc.body.append(dialogBox);
  const next = el("input", { class: "find" });
  keepPlace(list, () => { list.replaceChildren(next); dialogBox.focus(); });
  assert.equal(doc.activeElement, dialogBox, "the focus was pulled out of the dialog that opened");
  assert.equal(next.focused, 0);
});

test("no box like the one that is gone: the focus is not guessed onto another", () => {
  const { doc, el, keepPlace } = helperIn();
  const list = el("div"); doc.body.append(list);
  const tick = el("button", { class: "tick-done on", "aria-label": "Done", tabindex: 0 });
  const other = el("button", { class: "tick-done", "aria-label": "Done", tabindex: 0 });
  list.append(tick, other);
  tick.focus();
  const left = el("button", { class: "tick-done", "aria-label": "Done", tabindex: 0 });
  keepPlace(list, () => list.replaceChildren(left));  // the ticked task has left the list
  assert.equal(doc.activeElement, doc.body, "the focus was moved to another task's tick, which nobody asked for");
  assert.equal(left.focused, 0);
});

test("nothing was focused inside the box: the redraw changes nothing about the focus", () => {
  const { doc, el, keepPlace } = helperIn();
  const list = el("div"); doc.body.append(list);
  const outside = el("input", { class: "elsewhere" }); doc.body.append(outside);
  outside.focus();
  const next = el("input", { class: "find" });
  keepPlace(list, () => list.replaceChildren(next));
  assert.equal(doc.activeElement, outside);
  assert.equal(next.focused, 0);
});

test("a date box has no caret, and that does not stop the focus coming back", () => {
  const { doc, el, keepPlace } = helperIn();
  const list = el("div"); doc.body.append(list);
  const day = el("input", { type: "date", class: "day", "aria-label": "Day" }); list.append(day);
  day.focus();
  const next = el("input", { type: "date", class: "day", "aria-label": "Day" });
  keepPlace(list, () => list.replaceChildren(next));
  assert.equal(doc.activeElement, next, "a box without a caret lost the focus instead");
});

// ---- the real redraws, run out of the real sources ----

test("show() gives the place back when it draws the same page again", () => {
  const { doc, el, keepPlace } = helperIn();
  const view = el("div"), back = el("button", { hidden: true });
  doc.body.append(view, back);
  doc.querySelector = () => null;  // no list of settings stands beside this page
  const from = core.indexOf("function show(...nodes) {");
  const to = core.indexOf("// Whole numbers on a page that arrives count up");
  assert.ok(from > 0 && to > from, "show() moved in core.js");
  const ctx = {
    document: doc, keepPlace, console,
    $: (id) => (id === "view" ? view : back),
    window: { scrollY: 40, scrollTo: () => {}, matchMedia: () => ({ matches: true }) },
    stopBoardLayout: () => {}, photoSaverStop: null, stopReturn: () => {}, topBar: () => {},
    stopRoutineCelebration: () => {}, countUp: () => {}, returnTo: () => {}, t: (k) => k,
    ICONS: { back: "M0" }, PAGE_TITLES: {}, viewMore: () => {}, quietShow: false, ARRIVING: [],
    shownKey: "contracts", nextPage: "contracts", live: null, nextLive: null, backSpot: null, tab: "more",
  };
  // the setters the other files own, writing into this same context
  ctx.setNextPage = (v) => { ctx.nextPage = v; };
  ctx.pageDrawn = () => {}; ctx.letBack = () => {};
  ctx.setLive = (v) => { ctx.live = v; };
  ctx.setNextLive = (v) => { ctx.nextLive = v; };
  ctx.setBackSpot = (v) => { ctx.backSpot = v; };
  ctx.setShownKey = (v) => { ctx.shownKey = v; };
  ctx.setQuietShow = (v) => { ctx.quietShow = v; };
  ctx.setOwnChange = (v) => { ctx.ownChange = v; };
  ctx.window.scrollTo = () => {};
  vm.createContext(ctx);
  vm.runInContext(core.slice(from, to) + "\nglobalThis.show = show;", ctx);
  // The Contracts search: the box is inside the page, so drawing the page again throws it away.
  const search = el("input", { type: "search", class: "", "aria-label": "Search contracts" });
  search.value = "mil"; view.append(search);
  search.focus(); search.setSelectionRange(1, 1);
  const next = el("input", { type: "search", class: "", "aria-label": "Search contracts" });
  next.value = "mil";
  ctx.show([next]);
  assert.equal(search.isConnected, false);
  assert.equal(doc.activeElement, next, "the search box did not get the focus back after the page was drawn again");
  assert.deepEqual([next.selectionStart, next.selectionEnd], [1, 1], "the caret jumped instead of staying where it was");
});

test("the real Waste bins redraw keeps the focus and the caret in the bin's name", () => {
  const { doc, el: node, keepPlace } = helperIn();
  const list = node("div");
  doc.body.append(list);
  const from = waste.indexOf("const drawBins = ()");
  const to = waste.indexOf("const provider = async (e)");
  assert.ok(from > 0 && to > from, "drawBins moved in waste.js");
  const bins = [{ key: "a", name_en: "Paper", name_de: "Papier", color: "#111111", on: true },
    { key: "b", name_en: "Organic", name_de: "Bio", color: "#222222", on: true }];
  const ctx = {
    document: doc, keepPlace, console, list, lang: "en",
    s: { bins }, t: (k) => k, icon: (n) => node("span", { class: "ico-" + n }), binName: (b) => b.name_en,
    el: (tag, attrs = {}, ...kids) => node(tag, attrs || {}, ...kids),
  };
  vm.createContext(ctx);
  vm.runInContext(waste.slice(from, to) + "\nglobalThis.drawBins = drawBins;", ctx);
  ctx.drawBins();
  const nameBox = () => list.querySelectorAll("input").filter((n) => n.getAttribute("maxlength") === "40");
  const first = nameBox()[0];
  assert.ok(first, "the bin name box is not there any more");
  first.focus(); first.setSelectionRange(3, 3);
  bins.push({ key: "c", name_en: "New bin", name_de: "Neue Tonne", color: "#888888", on: true });  // Add a bin
  ctx.drawBins();
  const after = nameBox()[0];
  assert.notEqual(after, first, "the redraw was meant to build new boxes");
  assert.equal(doc.activeElement, after, "adding a bin threw the person out of the name they were typing");
  assert.deepEqual([after.selectionStart, after.selectionEnd], [3, 3], "the caret jumped to the end of the name");
  assert.equal(after.value, "Paper", "the typed name was lost");
});

test("the real Sold as redraw keeps the focus and the caret in the amount", () => {
  const { doc, el: node, keepPlace } = helperIn();
  const from = core.indexOf("function soldAs(o, changed");
  const to = core.indexOf("// A pack needs what's inside it");
  assert.ok(from > 0 && to > from, "soldAs moved in core.js");
  const ctx = {
    document: doc, keepPlace, console, t: (k) => k,
    el: (tag, attrs = {}, ...kids) => node(tag, attrs || {}, ...kids),
    // Like the real field() in scan.js: the words go in a <span> beside the box, so the box itself carries no label
    // of its own. That is what lets the amount box be found again after Sold as has rebuilt it under another heading.
    field: (label, attrs, onvalue) => { const box = node("input", { ...attrs }); box.onvalue = onvalue; return node("label", {}, node("span", {}, label), box); },
    plainUnit: (u) => String(u || ""), shortUnit: (u) => String(u || "piece"),
    soldMode: (o) => (o.unit === "kg" ? "weight" : o.pack_unit ? "pack" : "piece"),
    shownNumber: (n) => (n == null ? "" : String(n)), typedNumber: (v) => parseFloat(v) || null,
  };
  vm.createContext(ctx);
  vm.runInContext(core.slice(from, to) + "\nglobalThis.soldAs = soldAs;", ctx);
  const item = { quantity: 8, unit: "", pack_amount: 1, pack_unit: "piece" };
  const sold = ctx.soldAs(item);
  doc.body.append(sold);
  const amountBox = () => sold.querySelectorAll("input")[0];
  const typed = amountBox();
  typed.focus(); typed.value = "12"; typed.setSelectionRange(1, 1);  // two figures, so a caret at 1 is not the end
  item.quantity = 12;  // what the box's own handler does
  const pick = sold.querySelectorAll("select").find((s) => s.getAttribute("aria-label") === "sold_as");
  assert.ok(pick, "the Sold as picker is not there any more");
  pick.value = "weight";
  pick.attrs.onchange({ target: pick });
  const now = amountBox();
  assert.notEqual(now, typed, "changing Sold as was meant to build the amount box again");
  assert.equal(doc.activeElement, now, "changing Sold as threw the person out of the amount they were typing");
  assert.deepEqual([now.selectionStart, now.selectionEnd], [1, 1], "the caret jumped to the end of the amount");
  assert.equal(now.value, "12", "the typed amount was lost");
});
