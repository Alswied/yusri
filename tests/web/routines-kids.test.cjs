// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Routines and Children, as in the iPhone app (package 4: UX-38, 40, 41, 42). These run the real files.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const { node, load, drawn } = require("./drawn.cjs");
const box = () => node("div", {});

const own = (id, person_id, name = "Piano") => ({ id, person_id, name, slots: [{ name: "a", done: false }], total: 1, done_count: 0, days: "0", weeks: "all", progress: {} });
const yusris = (id, person_id) => own(id, person_id, "routine_preset_wake_up");
const PEOPLE = [{ id: 1, name: "Emil" }, { id: 2, name: "Lena" }, { id: 3, name: "Mia" }];
async function routines(list, me = 2) {
  const ctx = load(["pages/routines.js"], { TEXT: { en: {} }, REWARD_EFFECTS: [], people: PEOPLE, setPeople() {}, person: { id: me, name: "Lena", role: "admin" }, isoDay: () => "2026-12-25", fromIso: (d) => new Date(d + "T12:00:00"), locale: () => "en-GB", dayName: (d) => d, plusDays: (d) => d,
    familyAvatar: box, familyTone: () => "", personMark: () => "", infoTip: () => null, backToMore: () => null, emptyState: box, rank: () => 1, openPage() {}, loadFailed(e) { throw e; }, uiTheme: () => null, themedArt: () => null, nameOf: String,
    api: async (p) => (p === "/api/people" ? PEOPLE : p === "/api/stars" ? [] : list) });
  vm.runInContext("routineDayRow = (r) => el('div', { class: 'day-row' }, r.name); rhythmText = () => ''; progressText = () => ''; routineFold = () => null; routineTileIcon = () => null; routineDayOrder = (l) => l;", ctx);
  await ctx.viewRoutines();
  return { ctx, page: () => drawn(ctx), chosen: () => drawn(ctx).all((n) => n.names.has("is-selected") && n.attrs["aria-pressed"] === "true").map((n) => n.attrs["aria-label"]) };
}

test("Routines opens on whoever is signed in, else on the first person with something to show (UX-38)", async () => {
  assert.deepEqual((await routines([own(1, 1), own(2, 2)])).chosen(), ["Lena"]);
  assert.deepEqual((await routines([yusris(1, 1), yusris(2, 2), own(3, 3)])).chosen(), ["Mia"], "a page with only hidden routines looks empty");
  assert.deepEqual((await routines([yusris(1, 1), yusris(3, 3)])).chosen(), ["Emil"]);
});

test("a day that is empty only because Yusri's routines are hidden says so, with the button that shows them (UX-40)", async () => {
  const r = await routines([yusris(1, 2)]);
  const note = r.page().one("ui-routines-hidden"); assert.ok(note); assert.match(note.words, /routines_hidden/); assert.equal(r.page().all("day-row").length, 0);
  note.one("button").press(); await new Promise((ok) => setTimeout(ok, 5));
  assert.equal(r.page().all("day-row").length, 1); assert.equal(r.page().one("ui-routines-hidden"), undefined);
});

test("Home's card says it too", async () => {
  const { ctx } = await routines([]);
  const card = ctx.routineColumnsCard([yusris(1, 2)], PEOPLE, () => {});
  assert.match(card.one("ui-home-routine-empty").words, /routines_hidden/);
  card.one("ui-routines-hidden").one("button").press(); assert.equal(card.all("ui-home-routine-item").length, 1);
  assert.match(ctx.routineColumnsCard([], PEOPLE, () => {}).one("ui-home-routine-empty").words, /routine_columns_empty/, "with none at all it stays as it was");
});

async function kids(view, answer, extra = {}) {
  const calls = [], ctx = load(["pages/kids.js"], { TEXT: { en: {} }, setTab() {}, drawChrome() {}, putJson() {}, nameKey: () => "name_en", emptyState: box, infoTip: box, stay: (f) => f(), loadFailed(e) { throw e; }, sure: async () => true, slotOf: () => "en", viewMore() {},
    rowMenu: (name, items) => node("button", { class: "row-menu", items: items.filter(Boolean) }), api: async (p, o) => { if (o) calls.push([o.method, p]); return answer(p); }, ...extra });
  await vm.runInContext(view, ctx); return { page: drawn(ctx), calls, ctx };
}
test("the reminder setting shows only once there is a child (UX-41)", async () => {
  const view = (list) => kids("viewKids()", (p) => (p.startsWith("/api/kids") ? list : p === "/api/people" ? [] : { lead_days: 90 }));
  assert.equal((await view([])).page.all("input").length, 0);
  assert.equal((await view([{ id: 1, name: "Mia", born_on: "2020-12-16" }])).page.all("input").length, 1);
});

test("no red button on a child's page: Change, Remove and Delete stand behind ⋯ (UX-42)", async () => {
  const child = () => ({ id: 4, name: "Mia", born_on: "2020-12-16", items: [], removed: [] });
  const admin = await kids("viewKid(4)", child);
  assert.deepEqual(admin.page.all((n) => n.names.has("danger")), []);
  const items = [...admin.page.one("row-menu").attrs.items];
  assert.deepEqual(items.map((x) => [x[1], !!x[3]]), [["kid_edit", false], ["kid_remove", true], ["kid_erase", true]]);
  await items[1][2](); assert.deepEqual(admin.calls, [["DELETE", "/api/kids/4"]]);
  const member = await kids("viewKid(4)", child, { isAdmin: () => false });
  assert.deepEqual([...member.page.one("row-menu").attrs.items].map((x) => x[1]), ["kid_edit", "kid_remove"], "deleting for good is an admin's");
});

// UX-39 and UX-37: the day first, one +, and a handle and three dots in the place of four arrows.
const DAY = () => [own(1, 2, "Piano"), own(2, 2, "Sport"), own(3, 2, "Judo")];
const placed = (words, ...names) => names.map((n) => words.indexOf(n));
async function ordered(list = DAY()) {
  const r = await routines(list); vm.runInContext("routineFold = (key) => el('div', { class: 'fold' }, 'fold-' + key); routineDayOrder = (rows, day) => { const at = JSON.parse(store.get('routine-order:' + day) || '[]'); return at.length ? at.map((id) => rows.find((x) => String(x.id) === id)) : rows; };", r.ctx);
  await r.ctx.viewRoutines(); return { ...r, names: () => r.page().all("day-row").map((n) => n.words), rows: () => r.page().all("ui-routine-day-order-row"), again: () => new Promise((ok) => setTimeout(ok, 5)) };
}
test("the day comes first, then the month, and the people at the bottom (UX-39)", async () => {
  const at = placed((await ordered()).page().words, "routine_planned_day", "routine_progress_month", "fold-people");
  assert.ok(at.every((n) => n >= 0) && at[0] < at[1] && at[1] < at[2], String(at));
});
test("everything that can be added stands behind one +", async () => {
  const plus = (await ordered()).page().all("add-btn"); assert.equal(plus.length, 1);
  assert.deepEqual(Array.from(plus[0].menu, (x) => x[1]), ["routine_own_new", "routine_presets", "family_routines"]);
});
test("a routine moves by its handle and by the moves behind its dots, and only those that lead somewhere are offered (UX-37)", async () => {
  const r = await ordered(), menu = (i) => r.rows()[i].one("row-menu").menu;
  assert.deepEqual([0, 1, 2].map((i) => Array.from(menu(i), (x) => x[1])), [["order_down", "order_bottom"], ["order_top", "order_up", "order_down", "order_bottom"], ["order_top", "order_up"]]);
  r.rows()[2].one("drag-handle").dropped(2, 0); await r.again(); assert.deepEqual(r.names(), ["Judo", "Piano", "Sport"]);
  menu(0).find((x) => x[1] === "order_down")[2](); await r.again(); assert.deepEqual(r.names(), ["Piano", "Judo", "Sport"]);
  assert.equal(r.page().all("button").filter((b) => /order_|routine_move/.test(b.attrs["aria-label"] || "")).length, 0, "no arrow buttons in the rows");
  assert.equal((await ordered([own(1, 2)])).page().all("drag-handle").length, 0, "one routine alone has no order");
});
test("on a person's page a move counts the rows on the screen, never a hidden one", async () => {
  const sent = [], list = [own(1, 2, "Piano"), yusris(2, 2), own(3, 2, "Judo")]; list.forEach((x, i) => { x.position = i; });
  const { ctx } = await routines(list); ctx.post = async (p, b) => { sent.push(b.ids); }; ctx.isAdmin = () => true;
  await ctx.viewPersonRoutines(2); const rows = () => drawn(ctx).all("ui-routine-person-item"), names = () => rows().map((n) => n.one("strong").words);
  // Piano goes down past a routine nobody sees: one step down is one row down
  assert.deepEqual(names(), ["Piano", "Judo"]); rows()[0].one("row-menu").menu.find((x) => x[1] === "order_down")[2](); assert.deepEqual(names(), ["Judo", "Piano"]); assert.deepEqual([...sent.shift()], [2, 3, 1]);
  rows()[1].one("row-menu").menu.find((x) => x[1] === "order_up")[2](); sent.length = 0; assert.deepEqual(names(), ["Piano", "Judo"]); rows()[1].one("row-menu").menu.find((x) => x[1] === "order_up")[2]();
  assert.deepEqual(names(), ["Judo", "Piano"], "one step up is one row up"); assert.deepEqual([...sent[0]], [2, 3, 1]);
  rows()[0].one("drag-handle").dropped(0, 1); assert.deepEqual(names(), ["Piano", "Judo"]);
});

test("the folding rows of the Routines page have the chevron used everywhere, not the browser's triangle", () => {
  const web = (f) => require("node:fs").readFileSync(require("node:path").join(__dirname, "../../household/web", f), "utf8"), css = web("appearance.css");
  assert.match(web("pages/routines.js"), /class:"ui-routine-people-details"[^\n]*el\("summary", \{\}, el\("span", \{class:"grow"\}, title\), icon\("unfold"\)\)/);
  assert.match(css, /:is\(\.move-way,\.ui-routine-people-details\) > summary::-webkit-details-marker \{ display:none; \}/); assert.match(css, /\.ui-routine-people-details > summary \{ list-style:none; display:flex;/);
  assert.match(css, /:is\(\.move-way,\.ui-routine-people-details\)\[open\] > summary > \.ico \{ rotate:180deg; \}/);
});
