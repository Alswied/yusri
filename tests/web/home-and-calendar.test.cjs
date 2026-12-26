// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Home and Calendar work as in the iPhone app (package 2 of the plan: UX-16, 17, 19, 20, 22 to 28 and FN-18). These run the real files.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { WEB, node, load, drawn, type } = require("./drawn.cjs");
const { plain } = require("./sources.cjs");
const tick = () => new Promise((r) => setTimeout(r, 0));

// ⋯ and the counted words, out of core.js itself.
const core = plain(fs.readFileSync(path.join(WEB, "core.js"), "utf8"));
const piece = (name) => { const from = core.indexOf(`function ${name}(`); return from < 0 ? "" : core.slice(from, core.indexOf("\n}\n", from) + 3); };

const HOME = (extra) => load(["pages/home.js"], { rowMenu: (name, items) => node("button", { class: "row-menu", items: items.filter(Boolean) }), areaChip: (name) => node("span", { class: "area-chip", name }), ...extra });

test("a reminder shows one button, thrown away once it has expired; the other three stand behind ⋯ (UX-16)", async () => {
  for (const [days_left, first, rest] of [[2, "used", ["thrown", "later", "dismiss"]], [-1, "thrown", ["used", "later", "dismiss"]]]) {
    const sent = [];
    const ctx = HOME({ post: async (path, body) => sent.push([path, body]), viewScan() {} });
    vm.runInContext("viewScan = () => {}", ctx);
    const row = ctx.reminderCard({ product_id: 5, name: "Milk", quantity: 2, days_left, expires_on: "2026-12-27", category: "food" });
    const buttons = row.all("button");
    assert.deepEqual(buttons.map((b) => b.words), [first, ""]);
    const items = [...buttons[1].attrs.items];
    assert.deepEqual([...items].map((x) => x[1]), rest);
    await buttons[0].press(); for (const item of items) await item[2]();
    await tick();
    assert.deepEqual(sent.map(([, b]) => b.reason || b.action), [first, rest[0], "snooze", "dismiss"]);
  }
});

test("the three cards say one short thing each, with the word in its right number (UX-17)", () => {
  const ctx = HOME({ go() {}, nameKey: () => "name_en", t: (k) => (/_bins_/.test(k) ? "Bins · Tonight" : k) });
  const day = { overdue: [{}], today: { tasks: [] } };
  const cards = ctx.todayCards(day, { bins: { day: "2026-12-26", tonight: true, bins: [{ name_en: "Paper" }] }, on_list: 6, standing_out: 0 }, []);
  assert.deepEqual([...cards].map((c) => c.one("today-big").words), ["1 tasks", "Tonight", "6 items"]);
  assert.equal(cards[1].attrs["aria-label"], "Bins: Tonight, Paper");
  assert.match(cards[2].attrs["aria-label"], /^ui_home_summary_shopping: 6 items$/);
});

test("one, two, a few and many: every language has its own word (A3)", () => {
  const TEXT = {}, ctx = vm.createContext({ TEXT, Intl, home: {}, store: {}, discard: null, save: null, scan: null });
  for (const l of ["en", "de", "fr", "es", "ar"]) vm.runInContext(plain(fs.readFileSync(path.join(WEB, `i18n/${l}.js`), "utf8")).replace(/^const TEXT = /m, "globalThis.TEXT = "), ctx);
  vm.runInContext("lang = 'en'; const t = (k, v) => TEXT[lang][k].replace('{n}', v.n);\n" + piece("counted") + "globalThis.counted = counted;", ctx);
  const say = (l, w, n) => { ctx.lang = l; return ctx.counted(w, n); };
  assert.deepEqual([1, 6].map((n) => say("en", "items", n)), ["1 item", "6 items"]);
  assert.deepEqual([0, 1, 2].map((n) => say("fr", "tasks", n)), ["0 tâche", "1 tâche", "2 tâches"]);
  assert.deepEqual([1, 2, 3, 11, 100].map((n) => say("ar", "tasks", n)), ["مهمة واحدة", "مهمتان", "3 مهام", "11 مهمة", "100 مهمة"]);
  for (const l of Object.keys(TEXT)) for (const k of ["tonight", "on", "none", "unavailable"]) assert.equal(TEXT[l]["ui_home_summary_bins_" + k].split(" · ").length, 2, `${l} ${k}: what it is · what it says`);
  assert.equal(say("de", "lines", 1), "1 Zeile"); assert.equal(say("es", "entries", 1), "1 entrada");
});

test("whole sentences take the right form too: 1, 2, 3 to 10, 11 to 99 and hundreds in Arabic; one alone in the others", () => {
  const TEXT = {}, ctx = vm.createContext({ TEXT, Intl, home: {}, store: {}, discard: null, save: null, scan: null });
  for (const l of ["en", "de", "fr", "es", "ar"]) vm.runInContext(plain(fs.readFileSync(path.join(WEB, `i18n/${l}.js`), "utf8")).replace(/^const TEXT = /m, "globalThis.TEXT = "), ctx);
  vm.runInContext("lang = 'en'; const t = (k, v) => TEXT[lang][k].replace(/\\{(\\w+)\\}/g, (m, x) => v[x] ?? m);\n" + piece("counted") + "globalThis.counted = counted;", ctx);
  const say = (l, k, n, v) => { ctx.lang = l; return v ? ctx.counted(k, n, v) : ctx.counted(k, n); };
  assert.deepEqual([2, 3, 11, 100].map((n) => say("ar", "signed_out_n", n)).map((x) => x.replace("تم تسجيل الخروج على ", "")), ["جهازين.", "3 أجهزة.", "11 جهازاً.", "100 جهاز."]);
  assert.equal(say("ar", "routine_presets_saved", 2, { n: 2, name: "Mia" }), "تمت إضافة روتينين لـ Mia.");
  assert.equal(say("ar", "person_devices", 12, { n: "Lena", d: 12 }), "Lena مسجّل الدخول على 12 جهازاً.");
  assert.equal(say("en", "routine_bulk_failed", 1), "1 routine could not be updated."); assert.equal(say("de", "ticks_waiting", 1), "1 Haken wartet auf diesem Gerät.");
  assert.equal(say("fr", "waste_found", 0), "0 collectes trouvées", "French counts 0 as one, but this sentence would then say 1");
  // no page calls the plain sentence any more where it has forms: the number would be said wrongly again
  const forms = Object.keys(ctx.TEXT.ar).filter((k) => /_(two|many)$/.test(k) && !k.startsWith("n_")).map((k) => k.replace(/_(two|many)$/, ""));
  for (const f of [...fs.readdirSync(WEB), ...fs.readdirSync(path.join(WEB, "pages")).map((x) => "pages/" + x)].filter((x) => x.endsWith(".js"))) {
    const js = fs.readFileSync(path.join(WEB, f), "utf8"); for (const k of new Set(forms)) assert.ok(!js.includes(`t("${k}"`), `${f} ${k}`);
  }
});

test("the bin page has one name in the menu, its title, the rights and the Home cards; a device is not called a phone", () => {
  for (const l of ["en", "de", "fr", "es", "ar"]) {
    const js = fs.readFileSync(path.join(WEB, `i18n/${l}.js`), "utf8"), word = (k) => js.match(new RegExp(`(?:^|[ ,{])${k}: ?"([^"]*)"`, "m"))[1];
    assert.equal(word("waste"), word("may_page_bins"), l); assert.equal(word("waste"), word("home_card_bins"), l);
    assert.doesNotMatch(js, /this phone|This phone|diese[sm] Handy|[cC]e téléphone|[eE]ste teléfono|هذا الهاتف/, l);
  }
});

test("⋯ opens a list of words, does the one that is tapped, and is not there when nothing may be done", async () => {
  const ctx = load([], {}); vm.runInContext(piece("rowMenu") + "async " + piece("openMenu"), ctx);
  const done = [];
  assert.equal(ctx.rowMenu("Milk", [false, null]), null);
  const menu = ctx.rowMenu("Milk", [["edit", "Edit", () => done.push("edit")], false, ["trash", "Remove", () => done.push("remove"), true]]);
  assert.match(menu.attrs["aria-label"], /Milk/);
  const open = menu.press(); drawn(ctx).all("row-menu-act")[1].press(); await open;
  assert.deepEqual(done, ["remove"]);
  assert.ok(drawn(ctx).all("row-menu-act")[1].names.has("bad"), "what takes something away is red");
  // + works the same way: nothing that may be added, no button
  vm.runInContext(piece("plusMenu"), ctx); assert.equal(ctx.plusMenu("add", [false, null]), false); assert.equal(ctx.plusMenu("add", [false, ["plus", "New", () => {}]]).attrs["aria-label"], "add");
  // a file entry is a real input under the finger, and needs the AI; the sheet closes once something was chosen
  ctx.rowMenu("Bins", [["file", "Read", (f) => done.push(f), false, "image/*"]]).press(); const entry = drawn(ctx).one("row-menu-act"), input = entry.one("input");
  assert.equal(entry.tag, "label"); assert.equal(input.attrs.accept, "image/*"); assert.ok("data-needs-ai" in entry.attrs);
  input.on.change({ target: { files: [] } }); input.on.change({ target: { files: ["photo"] } }); assert.deepEqual(done, ["remove", "photo"]);
});

const CALENDAR = (extra) => load(["pages/calendar.js"], { tab: "scan", WIDE: { matches: false }, alertSelect: null, clock: () => "", allFilled: () => true, markChanged() {}, pageChanged: () => false,
  infoTip: () => null, timeField: (l) => node("div", {}, l), go() {}, removeEvent() {}, loadFailed(e) { throw e; }, ...extra });

test("+ opens the form at once, with Event or Task as a switch that keeps what was typed (UX-19)", () => {
  const marked = []; let typed = false;
  const ctx = CALENDAR({ markChanged: () => marked.push(1), pageChanged: () => typed });
  ctx.eventForm({ starts_on: "2026-12-28", repeat: "none", person_id: 2 });
  let form = drawn(ctx).one("form");
  assert.deepEqual(form.one("ui-entry-kind").children.map((b) => [b.words, b.attrs["aria-pressed"]]), [["add_event", "true"], ["add_task", "false"]]);
  type(form, "title_field", "Swimming"); type(form, "location", "Pool"); typed = true;
  form.one("ui-entry-kind").children[1].press();
  form = drawn(ctx).one("form");
  assert.equal(form.one((n) => n.attrs.name === "title_field").value, "Swimming");
  assert.equal(form.one((n) => n.attrs.name === "due").value, "2026-12-28");
  assert.equal(marked.length, 1, "a typed form is still unsaved after the switch");
  form.one("ui-entry-kind").children[0].press();
  form = drawn(ctx).one("form");
  assert.equal(form.one((n) => n.attrs.name === "location").value, "Pool");
  // Choosing the kind alone is nothing to lose.
  typed = false; form.one("ui-entry-kind").children[1].press(); assert.equal(marked.length, 2);
  // An entry that exists stays what it is.
  ctx.eventForm({ id: 4, title: "X", starts_on: "2026-12-28", repeat: "none" }); assert.equal(drawn(ctx).one("ui-entry-kind"), undefined);
});

test("the + button asks nothing first", () => {
  const opened = [];
  const ctx = load(["schedule-ui.js"], { eventForm: (e) => opened.push(e), taskForm() {}, modal: () => assert.fail("a question before the form") });
  ctx.scheduleAdd("2026-12-28", 3, { iconOnly: true }).press();
  assert.equal(opened[0].starts_on, "2026-12-28"); assert.equal(opened[0].person_id, 3);
});

test("the end follows the start by an hour until the person sets it (UX-25)", () => {
  const start = (event, ...values) => { const ctx = CALENDAR(); ctx.eventForm({ starts_on: "2026-12-28", repeat: "none", ...event }); const form = drawn(ctx).one("form");
    for (const v of values) type(form, ...(Array.isArray(v) ? v : ["start_time", v])); return form.one((n) => n.attrs.name === "end_time").value; };
  assert.equal(start({}, "15:00"), "16:00");
  assert.equal(start({}, "15:00", "17:30"), "18:30");
  assert.equal(start({}, "23:30"), "23:59");
  assert.equal(start({}, "15:00", ["end_time", "15:20"], "14:00"), "15:20");
  assert.equal(start({}, "15:00", ["end_time", ""], "14:00"), "", "an end taken out stays out");
  assert.equal(start({}, "15:00", ""), "");
  assert.equal(start({ id: 1, start_time: "09:00", end_time: "09:30" }, "11:00"), "11:30", "an entry keeps its length");
  assert.equal(start({ id: 1, start_time: "09:00" }, "11:00"), "", "one saved without an end gets none");
  assert.equal(start({ id: 1, start_time: "22:00", end_time: "02:00" }, "21:00"), "02:00", "an end past midnight stays as it was set");
  assert.equal(start({}, "23:59"), "23:59");
});

test("Until shows only once it repeats, and is not sent without a repeat; the place stands under the title (UX-26)", async () => {
  const sent = [], ctx = CALENDAR({ post: async (p, b) => sent.push(b) });
  ctx.eventForm({ starts_on: "2026-12-28", repeat: "none", title: "X", until: "2027-01-30" });
  const form = drawn(ctx).one("form"), names = form.all("input").map((n) => n.attrs.name);
  assert.deepEqual(names.slice(0, 3), ["title_field", "location", "date"]);
  const until = form.all("field-box").find((n) => n.words === "until");
  assert.equal(until.hidden, true);
  await form.on.submit({ preventDefault() {} });
  assert.equal(sent[0].until, null);
  const repeat = form.all("select").find((s) => s.children.some((o) => o.value === "weekly"));
  repeat.on.change({ target: { value: "weekly" } });
  assert.equal(until.hidden, false);
  await form.on.submit({ preventDefault() {} });
  assert.equal(sent[1].until, "2027-01-30");
  repeat.on.change({ target: { value: "none" } });  // changed back to never
  assert.equal(until.hidden, true);
  await form.on.submit({ preventDefault() {} });
  assert.equal(sent[2].until, null);
});

test("an event opens as named rows with Edit and Remove; removing is a tap and the question (UX-27)", async () => {
  const asked = [], calls = [];
  const open = (extra) => { const ctx = load(["schedule-ui.js"], { entryIds: () => [], dayName: (d) => d, eventForm() {}, whoOf: () => "Everyone", sure: async (q) => { asked.push(q); return true; }, api: async (p, o) => calls.push([p, o.method]), go() {}, ...extra });
    ctx.eventDetails({ id: 7, title: "Dentist", starts_on: "2026-12-28", start_time: "15:00", end_time: "16:00", location: "Main street", repeat: "weekly", note: "Bring the card" }); return drawn(ctx); };
  const box = open();
  assert.deepEqual(box.all("ui-detail-row").map((r) => r.children.map((c) => c.words)), [["for_whom", "Everyone"], ["location", "Main street"], ["repeats", "repeat_weekly"], ["note", "Bring the card"]]);
  assert.deepEqual(box.all("button").map((b) => b.words), ["edit", "remove", "close"]);
  box.all("button")[1].press(); await tick(); await tick();
  assert.deepEqual([...asked, ...calls.map(String)], ["remove_series_q", "/api/events/7,DELETE"]);
  assert.deepEqual(open({ childMay: () => false }).all("button").map((b) => b.words), ["close"]);
});

test("a second tap on the tick opens a task again; removing it stands behind ⋯ (UX-28)", async () => {
  const sent = []; let back = 0;
  const row = (task, extra) => { const ctx = CALENDAR({ rowMenu: (name, items) => (items.some(Boolean) ? node("button", { class: "row-menu", items: items.filter(Boolean) }) : null), post: async (p) => sent.push(p), ...extra });
    return ctx.doneRow({ id: 9, title: "Bins out", at: "2026-12-25T10:00:00", repeat: "none", ...task }, () => { back += 1; }); };
  const mine = row({ can_undo: true });
  assert.deepEqual(mine.all("button").map((b) => [...b.names][0]), ["tick-done", "row-menu"]);
  await mine.one("tick-done").press();
  assert.deepEqual(sent, ["/api/tasks/9/undo"]); assert.equal(back, 1);
  assert.deepEqual([...mine.one("row-menu").attrs.items].map((x) => x[1]), ["remove"]);
  assert.equal(row({ can_undo: false }).one("tick-done").tag, "span", "an older date of a series cannot be opened again");
  assert.deepEqual(row({ can_undo: true }, { childMay: (page, what) => what === "tick" }).all("button").length, 1);
});

async function calendar({ day = null, mode = "day", search = "" } = {}) {
  const box = () => node("div", {});
  const ctx = CALENDAR({ $: () => node("button", {}), api: async (p) => (p === "/api/next-up" ? { today: "2026-12-25" } : p.startsWith("/api/agenda/search") ? { upcoming: [], undated: [], past: [] } : p.startsWith("/api/agenda?") ? { days: [], overdue: [], undated: [] } : []), calendarOverview: box, familySelectedDay: box, calendarAccountFilters: box,
    nextUpCard: () => node("section", { class: "next-card" }), scheduleAdd: box, filterBar: box, emptyState: box, fitBoardLayout() {}, setTimeout: () => 0, picked: [], dateSheet: async (title, now) => { ctx.picked.push([title, now]); return "2027-06-01"; } });
  Object.assign(ctx, { day, mode, search });
  vm.runInContext("calDay = day; calMode = mode; calSearch = search;", ctx);
  await ctx.viewCalendar();
  return { ctx, page: () => drawn(ctx) };
}

test("Today is offered only while today is out of sight (UX-23)", async () => {
  const today = async (at) => (await calendar(at)).page().one("ui-calendar-today").disabled;
  assert.equal(await today({}), true);
  assert.equal(await today({ day: "2026-12-26" }), false);
  assert.equal(await today({ day: "2026-12-22", mode: "week" }), true, "this week is on the screen");
  assert.equal(await today({ day: "2026-12-14", mode: "week" }), false);
  const css = fs.readFileSync(path.join(WEB, "appearance.css"), "utf8"), phone = css.slice(css.indexOf("@media (max-width:999px) {\n  .ui-calendar-toolbar"));
  assert.match(phone.slice(0, phone.indexOf("\n}\n")), /html\[data-ui-style\] \.ui-calendar-toolbar \.ui-calendar-nav > button\.ui-calendar-today:disabled \{ display:none; \}/);
});

test("the title opens the date sheet and goes to the day chosen there (UX-22)", async () => {
  const { ctx, page } = await calendar({});
  await page().one("ui-calendar-jump").press(); await tick();
  assert.deepEqual(ctx.picked, [["ui_calendar_jump", "2026-12-25"]]);
  assert.equal(vm.runInContext("calDay", ctx), "2027-06-01");
});

test("while a search stands, the next entry and the day's buttons step aside (UX-24)", async () => {
  const hidden = (page) => ["next-card", "ui-calendar-toolbar"].map((c) => page.one(c).hidden);
  assert.deepEqual(hidden((await calendar({ search: "dentist" })).page()), [true, true]);
  assert.deepEqual(hidden((await calendar({ search: "d" })).page()), [false, false]);
});

test("the Today card goes to the calendar with an arrow; dots stand only where a menu opens (UX-20)", () => {
  const ctx = load(["schedule-ui.js"], { homeCardOn: (k) => k === "agenda", homeItem: (k, n) => n, entryRows: () => [], doneRows: () => [], viewScan() {}, go() {} });
  const card = [...ctx.familyToday({ date: "2026-12-25", events: [], tasks: [] }, [], [])].find(Boolean);
  assert.equal(card.one("ui-agenda-more").one("svg").attrs.name, "forward");
});

test("a new home gets its first steps, an admin only, until they are closed (FN-18)", () => {
  const empty = { family: [{ id: 1 }], day: { today: { date: "2026-12-25", events: [], tasks: [] }, overdue: [] }, due: [], deals: null, drafts: [], upcoming: { event: null } };
  const ctx = HOME({ openPage() {}, viewPeople() {}, viewWaste() {}, eventForm() {} });
  assert.equal(ctx.isNewHome(empty), true);
  assert.equal(ctx.isNewHome({ ...empty, family: [{ id: 1 }, { id: 2 }] }), false);
  assert.equal(ctx.isNewHome({ ...empty, upcoming: { event: { id: 3 } } }), false);
  const card = ctx.firstStepsCard("2026-12-25");
  assert.deepEqual(card.all("menu-row").map((b) => b.words), ["first_people", "first_calendar", "first_waste"]);
  card.one("title-row").one("button").press();
  assert.equal(ctx.firstStepsCard("2026-12-25"), null, "closed stays closed");
  assert.equal(HOME({ isAdmin: () => false }).firstStepsCard("2026-12-25"), null);
});

test("the \u24d8 keeps room between icon and words in both reading directions", () => {
  assert.match(fs.readFileSync(path.join(WEB, "style.css"), "utf8"), /\.legend-key \{[^}]*padding-inline:0 12px;/);
});

test("long explanations in the event and task forms stand behind the info button", () => {
  for (const [open, entry] of [["eventForm", { starts_on: "2026-12-28", repeat: "none" }], ["taskForm", { due_on: "2026-12-28", repeat: "none" }]]) {
    const ctx = CALENDAR({ infoTip: (title, body) => node("button", { class: "info-tip", title, body }) });
    ctx[open](entry); const form = drawn(ctx).one("form");
    assert.doesNotMatch(form.words, /for_whom_hint|alert_hint|alert_why/);
    const tip = form.all("info-tip").find((n) => n.attrs.title === "for_whom"); assert.match(tip.attrs.body()[0].words, /for_whom_hint/);
  }
});

test("on a phone the date in its light bar never takes the colour meant for the dark board behind it (Lanterns)", () => {
  const css = fs.readFileSync(path.join(__dirname, "../../household/web/appearance.css"), "utf8");
  const rules = css.split("\n").filter((l) => l.includes(".ui-calendar-nav > strong") && l.includes("--ui-on-board"));
  assert.equal(rules.length, 1); assert.match(rules[0], /^@media \(min-width:1000px\)/);
});

test("the Tasks card says the short word only where the full one has no room, and a screen reader always hears the full one", () => {
  const ctx = HOME({}), room = { now: 0 }, seen = [];
  ctx.ResizeObserver = class { constructor(run) { this.run = run; } observe() { seen.push(this.run); } };
  ctx.document.createRange = () => ({ selectNodeContents(n) { this.n = n; }, getBoundingClientRect() { return { width: this.n.textContent.length * 7 }; } });
  const words = node("span", { class: "today-big" }); Object.defineProperty(words, "clientWidth", { get: () => room.now }); const card = node("button", {}, words);
  ctx.shortWhereTight(card, "8 Aufgaben", "8 Aufg.");
  room.now = 60; seen[0](); assert.equal(words.textContent, "8 Aufg."); room.now = 71; seen[0](); assert.equal(words.textContent, "8 Aufgaben", "the full word comes back with the room");
  assert.equal(words.style.whiteSpace, "nowrap", "number and word never part");
  ctx.shortWhereTight(card, "8 tasks", "8 tasks"); assert.equal(seen.length, 1, "a language without a short form is left as it is");
  for (const l of ["en", "de", "fr", "es", "ar"]) { const said = fs.readFileSync(path.join(WEB, `i18n/${l}.js`), "utf8").match(/tasks_short:"([^"]*)"/)[1]; assert.equal(said, l === "de" ? "{n} Aufg." : "{full}", l); }
});

test("a reminder chosen before Event or Task was switched rings at the same moment after it (review 8)", () => {
  const ctx = CALENDAR({}), at = (value, start) => { const [box] = ctx.alertSelect({ alert: value }, () => start); return box; };
  for (const [value, from, to, moved] of [["15", "17:00", null, "-1005"], ["-480", null, "17:00", "540"], ["2040", "17:00", null, "1020"], ["none", "17:00", null, "none"], [null, "17:00", null, null], ["360", null, null, "360"]]) assert.equal(ctx.movedAlert(value, from, to), moved, `${value} ${from} ${to}`);
  assert.equal(ctx.movedAlert(ctx.movedAlert("15", "17:00", null), null, "17:00"), "15", "there and back");
  // the form shows it as an own time, never as nothing
  const [, , value] = ctx.alertSelect({ alert: "-1005" }, () => null); assert.equal(value(), "-1005"); const [, , timed] = ctx.alertSelect({ alert: "360" }, () => "17:00"); assert.equal(timed(), "360"); assert.ok(at("15", "17:00"));
  let typed = null; const form = CALENDAR({}); form.eventForm({ starts_on: "2026-12-28", start_time: "17:00", alert: "15", repeat: "none", person_id: 2 });
  form.post = async (p, b) => { typed = [p, b.alert]; }; drawn(form).one("form").one("ui-entry-kind").children[1].press(); drawn(form).one("form").on.submit({ preventDefault() {} }); assert.deepEqual(typed, ["/api/tasks", "-1005"]);
});

test("the bin card never grows: dots in the family's colours beside the day, the names on one line, and all of it for a screen reader (1.4.1 A)", () => {
  const ctx = HOME({ go() {}, nameKey: () => "name_en", t: (k) => (/_bins_/.test(k) ? "Bins · Tonight" : k), binDot: (c) => node("span", { class: "bin-dot", style: "background:" + c }) });
  const card = (bins) => ctx.todayCards({ overdue: [], today: { tasks: [] } }, { bins: { day: "2026-12-26", tonight: true, bins }, on_list: 1, standing_out: 0 }, [])[1];
  const two = card([{ name_en: "Organic waste", color: "#3a9b35" }, { name_en: "Yellow bin (packaging)", color: "#ffcc00" }]);
  assert.ok(two.names.has("one-line")); assert.deepEqual(two.all("bin-dot").map((n) => n.attrs.style), ["background:#3a9b35", "background:#ffcc00"]); assert.equal(two.one("bin-dots").attrs["aria-hidden"], "true");
  assert.equal(two.one("big-row").kids[0].words, "Tonight"); assert.equal(two.one("today-sub").words, "Organic waste, Yellow bin (packaging)"); assert.equal(two.attrs["aria-label"], "Bins: Tonight, Organic waste, Yellow bin (packaging)");
  // a dot is never the only sign: without a colour, or with the same one twice, the bin's first letter stands there
  const letters = (bins) => card(bins).all("bin-letter").map((n) => n.words); assert.deepEqual(letters([{ name_en: "Paper", color: null }, { name_en: "Glass", color: null }]), ["P", "G"]);
  assert.deepEqual(letters([{ name_en: "Paper", color: "#00F" }, { name_en: "Glass", color: "#00f" }, { name_en: "Bio", color: "#0f0" }]), ["P", "G"]); assert.deepEqual(letters([{ name_en: "Paper", color: "#00f" }]), []);
  const css = fs.readFileSync(path.join(WEB, "appearance.css"), "utf8"); assert.match(css, /\.one-line \.today-sub \{[^}]*overflow:hidden; text-overflow:ellipsis; white-space:nowrap;/);
});
