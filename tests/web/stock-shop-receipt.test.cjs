// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Stock, Shop and checking a receipt, as in the iPhone app (package 3: FN-20, UX-04, 29, 32, 33, 34, 36). These run the real files.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const { WEB, node, load, drawn } = require("./drawn.cjs");
const tick = (n = 0) => new Promise((r) => setTimeout(r, n));
const box = () => node("div", {});

// ---- a receipt
function receipt(extra) {
  const said = [], ctx = load(["pages/scan.js"], { toast: (text, action) => said.push([text, action]), $: () => null, markChanged() {}, keepPrinted() {}, review: null, otherOf: () => "en", oneLanguage: () => false, home: { main_language: "de" },
    nameSlot: (l) => l, t: (k, v) => (v?.x ? `${k} ${v.x}` : k), ...extra });
  ctx.window.scrollTo = () => {}; ctx.$ = () => ({ querySelectorAll: () => [] });
  vm.runInContext("drawReview = () => { drawnTimes = (globalThis.drawnTimes || 0) + 1; }", ctx);
  return { ctx, said };
}
test("Undo puts a removed line back in its place with all that was typed (UX-36)", () => {
  const { ctx, said } = receipt(), lines = [{ name: "Milk" }, { name: "Butter", price_cents: 229, note: "x" }, { name: "Rice" }];
  ctx.review = { lines: [...lines] };
  vm.runInContext("removeLine(review.lines[1])", ctx);
  assert.deepEqual([...ctx.review.lines].map((l) => l.name), ["Milk", "Rice"]);
  assert.equal(said[0][0], "line_removed Butter");
  said[0][1].run();
  assert.equal(ctx.review.lines[1], lines[1]);
  said[0][1].run(); assert.equal(ctx.review.lines.length, 3, "pressed twice it comes back once");
  vm.runInContext("removeLine(review.lines[0])", ctx); const saved = ctx.review; ctx.review = { lines: [] };
  said[1][1].run(); assert.equal(ctx.review.lines.length, 0, "never into another receipt"); assert.equal(saved.lines.length, 2);
});

test("a name says that it is being translated, and that it could not be, with Try again (FN-20)", async () => {
  let answer; const { ctx } = receipt({ post: () => new Promise((ok, bad) => { answer = { ok, bad }; }) });
  const l = {}, put = []; let again = 0;
  const state = ctx.translateState(l, "en", () => { again += 1; });
  assert.equal(state.hidden, true);
  ctx.followName(l, "Milch", "en", () => false, (x) => put.push(x), 0); await tick(5);
  assert.match(state.words, /translating/); assert.equal(state.hidden, false);
  answer.bad(new Error("ai")); await tick(5);
  assert.match(state.words, /translate_failed/); state.one("button").press(); assert.equal(again, 1);
  assert.match(ctx.translateState(l, "en", () => {}).words, /translate_failed/, "drawn again it still says so");
  ctx.followName(l, "Milch", "en", () => false, (x) => put.push(x), 0); await tick(5); answer.ok({ name: "Milk" }); await tick(5);
  assert.deepEqual(put, ["Milk"]);
});

test("with the AI away the lines stop asking after two and all say so", async () => {
  let asked = 0; const { ctx } = receipt({ post: async () => { asked += 1; throw new Error("ai"); } });
  ctx.review = { lines: ["a", "b", "c", "d"].map((name) => ({ name, fillOther() {} })) };
  const seen = ctx.review.lines.map((l) => ctx.translateState(l, "en", () => {}));
  ctx.fillOtherNames(); assert.match(seen[3].words, /translating/);
  await tick(10); assert.equal(asked, 2); assert.ok(seen.every((x) => /translate_failed/.test(x.words)));
});

// ---- the shopping list
async function shop(items, extra = {}) {
  const said = [], calls = [];
  const ctx = load(["pages/shop.js"], { tab: "shop", shopEditing: null, shopTimer: 0, offlineSince: null, setShopEditing: (v) => { ctx.shopEditing = v; }, setShopTimer() {}, setInterval: () => 0, clearInterval() {},
    waitingTicks: () => [], emptyState: (n, text, action) => node("div", { class: "empty-state" }, text, action && node("button", { onclick: action[1] }, action[0])), filterBar: box, money: String, dotted: (x) => x.filter(Boolean).join(" · "), leftToRight: (x) => x,
    onAndroid: () => false, onIphone: () => false, navigator: {}, location: {}, writtenOther: () => "", decimalMark: () => ".", unitPicker: box, productField: (l, a, f) => [ctx.field(l, a, f)], fillNames() {}, sendTick() {}, fitToChosen() {},
    toast: (text, action) => said.push([text, action]), t: (k, v) => (v?.x ? `${k} ${v.x}` : k), post: async (p, b) => { calls.push(["POST", p, b]); return { id: 1 }; },
    api: async (p, o) => { if (o) { calls.push([o.method, p, o.body && JSON.parse(o.body)]); if (o.method === "DELETE") items = []; return {}; } return { items, markets: [], to_decide: [], days_to_trip: 1, next_trip: "2026-12-26", runs_out_before_trip: 0 }; }, ...extra });
  vm.runInContext("pickMarket = () => new Promise(() => {}); marketPicker = null;", ctx);
  await ctx.viewShop();
  const page = drawn(ctx), named = (name) => page.all("button").find((b) => b.attrs["aria-label"] === name || b.words === name);
  return { ctx, page, said, calls, named, menu: () => page.one("row-menu").menu };
}
const RICE = { id: 1, name: "Rice", quantity: 2, unit: null, note: "basmati", status: "open", product_id: null };
const MAY = { childMay: (p, what) => what !== "none", offlineSince: "1" };  // away: no market picker is drawn

test("one wrong tap never loses a line: Undo brings it back (UX-33)", async () => {
  const s = await shop([RICE], MAY);
  await s.menu().find((x) => x[1] === "remove")[2](); await tick();
  assert.deepEqual(s.calls[0].slice(0, 2), ["DELETE", "/api/shopping/1"]);
  assert.equal(s.said[0][0], "line_removed Rice");
  await s.said[0][1].run();
  assert.deepEqual(s.calls[1].slice(0, 2), ["POST", "/api/shopping/1/restore"]);
});

test("a line that is no known product is changed in a window over the list (UX-34)", async () => {
  const s = await shop([RICE], { childMay: MAY.childMay }), rows = s.page.all("shop").length;
  s.page.one("row-open").press(); await tick();
  const dialog = drawn(s.ctx); assert.equal(dialog.tag, "dialog"); assert.equal(s.page.all("shop").length, rows, "the list stays as it was");
  assert.equal(s.ctx.shopEditing, 1, "the list waits meanwhile");
  dialog.one("form").on.submit({ preventDefault() {} }); await tick(5);
  assert.deepEqual(s.calls[0], ["PATCH", "/api/shopping/1", { quantity: 2, unit: "", note: "basmati" }]); assert.equal(s.ctx.shopEditing, null);
});

test("Copy list is there only with something to copy, and one tap gives one result (UX-32)", async () => {
  assert.equal((await shop([], MAY)).named("copy_list").hidden, true);
  const shared = [], s = await shop([RICE], { ...MAY, navigator: { share: async (x) => shared.push(x) } });
  assert.equal(s.named("copy_list").hidden, false);
  await s.named("copy_list").press(); assert.equal(shared.length, 1); assert.equal(s.said.length, 0, "the share window is the answer");
  const doc = { body: { append() {} }, execCommand: () => true, activeElement: null, addEventListener() {} };
  const h = await shop([RICE], { ...MAY, document: doc }); h.page; vm.runInContext("copyText = () => true", h.ctx);
  await h.named("copy_list").press(); assert.deepEqual(h.said.map((x) => x[0]), ["note_paste"]);
});

// ---- the stock
test("whoever may only look sees no pencil, bin or stepper, and no product opens (UX-29)", async () => {
  const item = { id: 1, name: "Milk", quantity: 2, category: "food", lots: [] };
  const draw = async (view, may) => { const ctx = load(["pages/stock.js"], { CATEGORIES: ["food"], ownCategories: [], catName: String, countText: () => "2", packSize: () => "1 l", dotted: (x) => x.filter(Boolean).join(" · "), loadCategories: async () => {}, filterBar: box, emptyState: box, barcodeButton: box, firstReceipt: () => null,
    writtenOther: () => "", soon: (f) => f, placeBack: () => null, placeTabs: () => null, placeTitle: () => "", api: async () => [item], childMay: () => may, loadFailed(e) { throw e; } }); await ctx[view](); return drawn(ctx); };
  const all = await draw("viewStock", true); assert.equal(all.one("row-open").tag, "button"); assert.match(all.one("stock-meta").words, /food · 1 l/); assert.deepEqual(Array.from(all.one("row-menu").menu, (x) => x[1]), ["edit", "thrown"]); assert.equal(all.all("mini").length, 1);
  const look = await draw("viewStock", false); assert.equal(look.one("row-open").tag, "div"); assert.equal(look.one("row-menu"), undefined); assert.ok(look.all("step").every((b) => b.hidden));
  assert.equal((await draw("viewProducts", true)).one("item").attrs.role, "button"); assert.equal((await draw("viewProducts", false)).one("item").attrs.role, undefined);
});

test("an empty home and a search without a match say different things; the second offers Clear filters (UX-04)", async () => {
  const said = [], ctx = (rows) => load(["pages/stock.js"], { CATEGORIES: ["food"], ownCategories: [], catName: String, loadCategories: async () => {}, filterBar: box, writtenOther: () => "", soon: (f) => f, placeBack: () => null, placeTabs: () => null, placeTitle: () => "",
    emptyState: (n, text, action) => { said.push([text, action]); return box(); }, api: async () => rows, loadFailed(e) { throw e; } });
  await ctx([]).viewProducts(); assert.equal(said.at(-1)[0], "products_none");
  const c = ctx([{ id: 1, name: "Milk", quantity: 1, category: "food", lots: [] }]); vm.runInContext("productsSearch = 'zzz'", c); await c.viewProducts();
  assert.equal(said.at(-1)[0], "filter_none"); assert.equal(said.at(-1)[1][0], "filter_clear");
  said.at(-1)[1][1](); await tick(); assert.equal(vm.runInContext("productsSearch", c), ""); assert.ok(drawn(c).one("item"));
});

test("a window that could not save stays open with what was typed, and saves on the next try (full disk)", async () => {
  let full = true; const said = [], sent = [];
  const ctx = load(["pages/shop.js"], { suggestions: () => node("div", {}), problem: (e) => said.push(e.message), oneSeparator() {}, productField: (label, a, set) => node("label", {}, node("input", { name: label, value: a.value, oninput: (e) => set(e.target.value) })) });
  vm.runInContext("globalThis.addPopup = addPopup;", ctx);
  let closed = null; const save = async (item) => { sent.push(item); if (full) throw new Error("disk_full"); };
  const done = ctx.addPopup(save).then((v) => { closed = v; }); const box = drawn(ctx), input = box.one("input"); input.value = "Kerzen";
  await box.one("form").on.submit({ preventDefault() {} }); await tick(1);
  assert.deepEqual(said, ["disk_full"]); assert.equal(closed, null, "still open"); assert.equal(input.value, "Kerzen");
  full = false; await box.one("form").on.submit({ preventDefault() {} }); await done; assert.equal(closed, true); assert.equal(sent.length, 2);
});

test("no window closes first and saves afterwards where something was typed", () => {
  const read = (f) => fs.readFileSync(path.join(WEB, "pages", f), "utf8");
  for (const [f, wrong] of [["shop.js", /const got = await addPopup|m = await modal|change\(\(\) => patchItem\(i\.id, body\)\)/], ["kids.js", /note = await modal/], ["photos.js", /const name = await inputName/]]) assert.doesNotMatch(read(f), wrong, f);
});

test("a short message lies above an open window", () => {
  const core = fs.readFileSync(path.join(WEB, "core.js"), "utf8"), at = core.indexOf("export function toast"), code = core.slice(at, core.indexOf("\n}\n", at) + 3).replace("export ", "");
  const shown = []; let open = null;
  const ctx = vm.createContext({ readingTime: () => 1, setTimeout() {}, el: (tag) => ({ tag, style: {}, remove() {}, showPopover() { shown.push(this.popover); } }), document: { querySelectorAll: () => [], querySelector: (q) => (q === "dialog[open]" ? open : null), body: { append() {} } } });
  vm.runInContext(code + ";globalThis.toast = toast;", ctx);
  ctx.toast("a"); assert.deepEqual(shown, []); open = {}; ctx.toast("b"); assert.deepEqual(shown, ["manual"]);
});

test("in Shop the circle ticks and the name opens; with no connection, or where nothing may be changed, the name ticks (UX-06)", async () => {
  let s = await shop([RICE], { childMay: MAY.childMay }); const row = s.page.one("shop");
  assert.equal(row.one("row-open").tag, "button"); assert.equal(row.one("label").words, "", "the circle's label holds no name"); assert.equal(row.one("input").attrs["aria-label"], "Rice"); assert.deepEqual(Array.from(s.menu(), (x) => x[1]), ["edit", "remove"]);
  s = await shop([RICE], MAY); assert.equal(s.page.one("row-open"), undefined); assert.match(s.page.one("label").words, /Rice/); assert.deepEqual(Array.from(s.menu(), (x) => x[1]), ["remove"]);
  s = await shop([RICE], { childMay: (p, what) => what === "tick" }); assert.match(s.page.one("label").words, /Rice/); assert.equal(s.page.one("row-menu"), undefined);
});

test("no row has more than one icon button beside its stepper or tick (UX-06)", () => {
  const read = (f) => fs.readFileSync(path.join(WEB, "pages", f), "utf8");
  for (const [f, gone] of [["stock.js", /class: "mini row-(bin|edit)"/], ["shop.js", /onclick: \(\) => removeItem\(i\) \}/], ["waste.js", /title: t\("waste_edit"\)/], ["kids.js", /class: "mini", "aria-label": t\("kid_line_(edit|remove)"\)/], ["routines.js", /class: ?"mini danger"/]]) {
    assert.doesNotMatch(read(f), gone, f); assert.match(read(f), /rowMenu\(/, f);
  }
});

test("the shopping list keeps its height while it is drawn again, the last card's margin with it, so the page never moves near its end", () => {
  const js = fs.readFileSync(path.join(WEB, "pages/shop.js"), "utf8"), css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");
  const held = js.indexOf("list.style.minHeight = `${list.offsetHeight}px`"), drawn = js.indexOf("list.replaceChildren(...[childMay"); assert.ok(held > 0 && held < drawn);
  assert.match(js, /setTimeout\(\(\) => \{ list\.style\.minHeight = ""; \}\)/); assert.match(js, /const list = el\("div", \{ class: "shop-list" \}\)/); assert.match(css, /\.shop-list \{ display:flow-root; \}/);
});

test("in Shop the area that ticks is at least 44 by 44 and reaches the card's edge; the circle does not move", () => {
  const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8"), rule = css.match(/\.item\.shop \.tick\.only \{([^}]*)\}/)[1], px = (name) => parseFloat(new RegExp(`(?:^|[; ])${name}:(-?[\\d.]+)px`).exec(rule)[1]);
  assert.ok(px("min-width") >= 44 && px("min-height") >= 44, rule);
  const card = parseFloat([...css.matchAll(/^\.card \{[^}]*?padding:(\d+)px/gm)].at(-1)[1]), item = parseFloat([...css.matchAll(/^\.item \{ padding:(\d+)px 0/gm)].at(-1)[1]);
  assert.equal(px("margin-inline-start"), -card, "out to the card's edge"); assert.equal(px("padding-inline-start"), card, "and the circle stays where it was");
  assert.match(rule, new RegExp(`margin:-${item}px 0 0;.*padding:${item}px 0 0;`), "up to the row's own line");
  const whole = css.match(/\.item\.shop \.tick:not\(\.only\) \{([^}]*)\}/)[1]; assert.match(whole, /min-height:46px;/, "also where the name ticks"); assert.match(whole, /margin-inline-start:-16px;/);
});

test("in Shop a product opens only for whoever may see products and change stock; for others the name ticks (review 6)", async () => {
  const MILK = { ...RICE, id: 2, name: "Milk", product_id: 9 };
  for (const [rights, opens] of [[{ products: "see", stock: "change" }, true], [{ products: "hidden", stock: "change" }, false], [{ products: "see", stock: "see" }, false], [{ products: "change", stock: "hidden" }, false]]) {
    const steps = ["hidden", "see", "change"], may = (page, level) => page === "shopping" || steps.indexOf(rights[page]) >= steps.indexOf(level), said = JSON.stringify(rights);
    const s = await shop([MILK], { childMay: may }), row = s.page.one("shop"), offered = Array.from(s.menu(), (x) => x[1]);
    assert.equal(!!row.one("row-open"), opens, said); assert.deepEqual(offered, opens ? ["edit", "remove"] : ["remove"], said);
    if (!opens) assert.match(row.one("tick").words, /Milk/, "the name is part of what ticks");
    const own = await shop([RICE], { childMay: may }); assert.ok(own.page.one("row-open"), "a line that is no product is still changed in its own window");
  }
});

test("Stock: Add is the round + beside search and filter, as in Shop, also while nothing is there yet (1.4.1 F)", async () => {
  const item = { id: 1, name: "Milk", quantity: 2, category: "food", lots: [] };
  const draw = async (rows, may) => { let bar = null; const ctx = load(["pages/stock.js"], { CATEGORIES: ["food"], ownCategories: [], catName: String, countText: () => "2", packSize: () => "", dotted: (x) => x.filter(Boolean).join(" · "), loadCategories: async () => {}, filterBar: (o) => { bar = o; return node("div", {}, o.after); }, emptyState: box, firstReceipt: () => null, barcodeButton: (c, w) => node("button", { class: c }, w),
    writtenOther: () => "", soon: (f) => f, api: async () => rows, childMay: () => may, loadFailed(e) { throw e; } }); await ctx.viewStock(); return { page: drawn(ctx), bar }; };
  for (const rows of [[item], []]) { const { page, bar } = await draw(rows, true), plus = bar.after; assert.ok(plus.names.has("add-btn") && plus.names.has("primary")); assert.equal(plus.attrs["aria-label"], "add"); assert.equal(plus.words, "", "a sign without words");
    assert.deepEqual(page.one("quick").all("button").map((b) => b.words), ["quick_scan", "quick_photo"]); assert.ok(page.one("quick").names.has("two")); }
  const look = await draw([item], false); assert.ok(!look.bar.after); assert.equal(look.page.one("quick"), undefined); assert.equal((await draw([], false)).bar, null, "nothing to search and nothing to add");
});
