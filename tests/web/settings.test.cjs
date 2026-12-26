// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings in one place (package 1, 24 Dec 2026): every setting is in the list, once; a member and a child see no more than before;
// the search finds what stands inside a page, in every language. Runs the real settingsGroups() and findSettings() out of models.js.
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const { plain } = require("./sources.cjs");

const WEB = path.join(__dirname, "../../household/web"), read = (f) => plain(fs.readFileSync(path.join(WEB, f), "utf8"));
const models = read("pages/models.js"), core = read("core.js"), chrome = read("chrome.js");
const cut = (s, a, b) => { const i = s.indexOf(a), j = s.indexOf(b, i); assert.ok(i >= 0 && j > i, a); return s.slice(i, j); };
let books = {};
const book = (lang) => (books[lang] ||= Object.fromEntries([...fs.readFileSync(path.join(WEB, `i18n/${lang}.js`), "utf8").matchAll(/(?<![\w])([a-z]\w*):"((?:[^"\\]|\\.)*)"/g)].map((m) => [m[1], JSON.parse(`"${m[2]}"`)])));

function settings({ role = "admin", child = false, lang = "en", wide = false } = {}) {
  const opened = [];
  const views = Object.fromEntries([...models.matchAll(/settingRow\("\w+", "\w+", (?:"\w+"|null), (?:\(\) => )?(view\w+)/g)].map((m) => [m[1], () => opened.push(m[1])]));
  const ctx = vm.createContext({ ...views, viewSettings: "LIST", lang, person: { id: 1, name: "Lena" }, isAdmin: () => role === "admin", isChild: () => child, t: (k) => book(lang)[k] ?? `MISSING ${k}`, matchMedia: () => ({ matches: wide }), SIDE_MENU: "", nextPage: null, shownKey: null });
  vm.runInContext(cut(models, "const settingRow =", "let settingsSearch").replace(/export /g, "") + ";Object.assign(globalThis, { settingsGroups, findSettings, settingsParent, settingOf });", ctx);
  const keys = () => Array.from(ctx.settingsGroups()).flatMap((g) => Array.from(g.rows, (x) => x.key));
  return { ctx, keys, opened, find: (w) => Array.from(ctx.findSettings(w)).flatMap((g) => Array.from(g.rows, (x) => ({ key: x.key, found: x.found }))) };
}

test("an admin finds every setting, each of them once", () => {
  const { keys, ctx, opened } = settings();
  assert.deepEqual(keys(), ["profile", "look", "tabs", "reminders", "people", "household", "shopping_set", "deposit", "extras", "photos", "models", "online", "data", "phone", "about"]);
  for (const g of ctx.settingsGroups()) for (const x of g.rows) x.open();
  assert.equal(new Set(opened).size, 15, "fifteen rows, fifteen pages");
  assert.deepEqual(Array.from(ctx.settingsGroups(), (g) => g.title), [null, "settings_device", "household_title", "yusri_title"], "you, this device, the household, Yusri");
});

test("no setting was lost on the way: every card and page the old More led to is drawn exactly once", () => {
  const all = ["models", "settings", "online", "extras", "data", "photos"].map((f) => read(`pages/${f}.js`)).join("\n");
  const page = (name) => cut(all, `function ${name}(`, "\n}");
  const holds = { viewProfile: ["lookCard()", "iconCard()", "pinCard()", "devicesCard()"], viewLook: ["LANG_NAMES", "countryLine()", "appearanceCard()"], viewTabs: ["TAB_LABELS"], viewHousehold: ["countryCard()", "weekStartCard()"],
    viewNotifications: ["pushPart()", "/api/settings/warning-days"], viewPeople: ["trustCard(", "addPerson("], viewShoppingSettings: ["/api/settings/shopping"], viewDepositSettings: ["/api/settings/deposit"], viewOnline: ["/api/online"], viewExtras: ["/api/extras"],
    viewData: ["/api/backup", "backup-copy".replace("-c", "_c"), "moveCard(", "storageCard(", "purchases.csv", "contracts.csv", "routines.json", "routines.csv", "calendar.ics", "viewImports", "viewMarket", "viewTraining", "quality"], viewPhone: ["addressesCard("] };
  for (const [name, parts] of Object.entries(holds)) for (const part of parts) assert.ok(page(name).includes(part), `${name}: ${part}`);
  for (const card of ["lookCard()", "iconCard()", "devicesCard()", "appearanceCard()", "weekStartCard()", "moveCard(u)", "pushPart()"]) assert.equal(all.split(card).length - 1 - (all.includes(`function ${card}`) ? 1 : 0), 1, `${card} stands in one place`);
  assert.doesNotMatch(all, /viewAddons|viewReminderSettings/);
});

test("a grown-up who is no admin gets Notifications for their own device; a child does not, and nobody but an admin the household's", () => {
  for (const who of [{ role: "member" }, { role: "member", child: true }]) {
    const s = settings(who); assert.deepEqual(s.keys(), ["profile", "look", "tabs", ...(who.child ? [] : ["reminders"]), "about"]);
    for (const word of ["people", "backup", "server", "currency", "deposit", "expiry", "early", "model"]) assert.deepEqual(s.find(word), [], `${word} is not even found`);
  }
  assert.ok(settings({ role: "member" }).find("PIN").length === 1); assert.deepEqual(settings({ role: "member", child: true }).find("PIN"), [], "a child has no PIN of its own");
  assert.match(models, /!isAdmin\(\)&&countryLine\(\)/, "they still see the home's country");
});

test("the search finds a setting inside a page and names it, in every language", () => {
  const asked = { en: { PIN: "profile", week: "household", deposit: "deposit", backup: "data", currency: "household", certificate: "phone", push: "reminders" }, de: { pin: "profile", woche: "household", pfand: "deposit", sicherung: "data", "Währung": "household", Zertifikat: "phone" },
    fr: { PIN: "profile", semaine: "household", consigne: "deposit", sauvegarde: "data", devise: "household", telephone: "phone" }, es: { pin: "profile", semana: "household", deposito: "deposit", copia: "data", moneda: "household", certificado: "phone" }, ar: { PIN: "profile", "الأسبوع": "household", "عربون": "deposit", "احتياطي": "data", "العملة": "household", "الشهادة": "phone" } };
  for (const [lang, list] of Object.entries(asked)) for (const [word, key] of Object.entries(list)) {
    const hits = settings({ lang }).find(word); assert.ok(hits.some((h) => h.key === key), `${lang} ${word}: ${JSON.stringify(hits)}`);
  }
  assert.equal(settings({ lang: "de" }).find("woche")[0].found, "Woche beginnt am"); assert.equal(settings({ lang: "ar" }).find("مُشرف").length > 0, true, "vowel signs do not matter");
  assert.deepEqual(settings().find("zzz"), []); assert.equal(settings().find("  ").length, 15);
  for (const lang of ["en", "de", "fr", "es", "ar"]) for (const g of settings({ lang }).ctx.settingsGroups()) for (const x of g.rows) for (const k of [x.title, x.note, x.value, ...x.inside]) if (k) assert.ok(book(lang)[k], `${lang}: ${k}`);
});

test("back from a setting leads to the list on a phone; a page inside another setting belongs to it", () => {
  const { ctx } = settings(); for (const key of ["profile", "household", "models", "advanced", "market", "training"]) assert.equal(ctx.settingsParent(key), "LIST", key);
  for (const key of ["settings", "shop", "contracts", "home", null]) assert.equal(ctx.settingsParent(key), null, String(key));
  assert.equal(settings({ wide: true }).ctx.settingsParent("profile"), null, "on a wide screen the list stands beside it: back goes to More");
  assert.equal(settings({ role: "member" }).ctx.settingsParent("data"), null);
});

test("More: Settings first, then every page once under its topic", () => {
  const topics = vm.runInNewContext("(" + /TOPICS = (\{[^}]*\});/.exec(models)[1] + ")"), choices = vm.runInNewContext(/TAB_CHOICES = (\[[^\]]*\])/.exec(chrome)[1]);
  assert.deepEqual(Object.values(topics).flat().sort(), [...choices].sort());
  assert.match(cut(models, "export function viewMore()".replace("export ", ""), "\n}"), /Object\.entries\(TOPICS\)[\s\S]*pageRow\("settings", "settings_title", "menu_settings", viewSettings\)\), \.\.\.topics/);
});

test("a switch goes back when the question is answered with Cancel, and a row can be dragged to its place", async () => {
  const el = (tag, attrs, ...kids) => ({ tag, attrs: attrs || {}, kids });
  const ctx = vm.createContext({ el, icon: () => null, t: (k) => k }); vm.runInContext(cut(core, "function switchRow(", "function show(").replace(/export /g, "") + ";Object.assign(globalThis, { switchRow, dragHandle });", ctx);
  for (const [answer, stays] of [[false, false], [undefined, true]]) { const box = ctx.switchRow("x", false, async () => answer).kids[1], node = { checked: true, disabled: false }; await box.attrs.onchange({ currentTarget: node }); assert.equal(node.checked, stays); assert.equal(node.disabled, false); }
  { const box = ctx.switchRow("x", true, async () => { throw new Error("offline"); }).kids[1], node = { checked: false, disabled: false }; await assert.rejects(box.attrs.onchange({ currentTarget: node })); assert.equal(node.checked, true, "a change that failed is not shown as done"); assert.equal(node.disabled, false); }
  // Four rows of 50px; the third is dragged to the top, then one is dragged and the finger is taken away (cancel).
  const run = (from, ys, end) => {
    const box = { children: [] }, told = [], heard = {};
    const row = (n) => ({ n, parentElement: box, matches: () => true, classList: { add() {}, remove() {} }, getBoundingClientRect() { return { top: box.children.indexOf(this) * 50, height: 50 }; }, after(x) { move(x, box.children.indexOf(this) + 1); }, before(x) { move(x, box.children.indexOf(this)); } });
    const move = (x, to) => { const was = box.children.indexOf(x); box.children.splice(was, 1); box.children.splice(was < to ? to - 1 : to, 0, x); };
    box.insertBefore = (x, ref) => { box.children.splice(box.children.indexOf(x), 1); box.children.splice(ref ? box.children.indexOf(ref) : box.children.length, 0, x); };
    box.children.push(...[0, 1, 2, 3].map(row));
    const handle = { closest: () => box.children[from], addEventListener: (k, f) => { heard[k] = f; }, removeEventListener() {} };
    ctx.dragHandle("drag", (a, b) => told.push([a, b])).attrs.onpointerdown({ currentTarget: handle, preventDefault() {}, pointerId: 1 });
    for (const y of ys) heard.pointermove({ clientY: y }); heard[end]();
    return { told, order: box.children.map((x) => x.n) };
  };
  assert.deepEqual(run(2, [70, 20], "pointerup"), { told: [[2, 0]], order: [2, 0, 1, 3] }); assert.deepEqual(run(0, [80, 130, 180], "pointerup"), { told: [[0, 3]], order: [1, 2, 3, 0] });
  assert.deepEqual(run(2, [110], "pointerup"), { told: [], order: [0, 1, 2, 3] }); assert.deepEqual(run(1, [130, 180], "pointercancel"), { told: [], order: [0, 1, 2, 3] });
});

test("where every page is in the side menu, More is the settings and nothing leads round in a circle", () => {
  const more = cut(models, "function viewMore()", "\n}"), back = models.slice(models.indexOf("const backLink ="), models.indexOf("const via =")), listed = cut(chrome, "function listedUnderMore", "\n}");
  assert.ok(more.indexOf("if (moreIsSettings()) return viewSettings();") > 0); assert.match(back, /!backTo && moreIsSettings\(\) && settingOf\(nextPage \|\| shownKey\)\) return null/); assert.match(listed, /settingOf\(key\) && moreIsSettings\(\)\) return false/);
  const run = (wide, bar, allowed = () => true) => { const ctx = vm.createContext({ wideScreen: () => wide, barTabs: () => bar, pageAllowed: allowed });
    vm.runInContext([/PLACES = \{[^;]+\};/, /placeOf = [^;]+;/, /TOPICS = \{[^;]+\};/, /moreIsSettings = [^;]+;/].map((r) => "var " + r.exec(models)[0]).join("\n"), ctx); return ctx.moreIsSettings(); };
  const all = ["calendar", "routines", "kids", "waste", "stock", "shop", "products", "purchases", "contracts", "statistics"];
  assert.equal(run(true, all), true, "one page of each place on the bar is enough"); assert.equal(run(false, all), false, "never on a phone"); assert.equal(run(true, all.slice(1)), false, "the calendar would be lost");
  assert.equal(run(true, ["calendar"], (k) => k === "calendar"), true, "a child's pages, all in the menu");
});

test("Arabic: a path or command that begins with a sign keeps its direction", () => {
  for (const [k, v] of Object.entries(book("ar"))) assert.doesNotMatch(v, /(^|[\s«])(\/\w|\.\/|--\w|\.[a-z]{2,5}\b)/, k);
  assert.match(read("appearance.css"), /\[dir="rtl"\] :is\(\.place-path, \.addr, pre, code, \.mono, input\.ltr-field:not\(:placeholder-shown\)\) \{ direction:ltr; unicode-bidi:isolate/);
});

test("nothing on a page lies over the menu bar, except what is meant to", () => {
  const layers = ["style.css", "appearance.css"].flatMap((f) => [...read(f).replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{}]+)\{([^{}]*?z-index:\s*(-?\d+)[^{}]*)\}/g)].map((m) => [m[1].trim(), +m[3]]));
  const bar = layers.find(([name]) => name === "nav")?.[1]; assert.equal(bar, 4);
  assert.deepEqual(layers.filter(([, z]) => z >= bar).map(([name]) => name).sort(), [".photo-menu-items", ".photo-screensaver", ".routine-celebration", ".toast", ":is(.ui-ask-dock,.ui-calendar-find-dock)", "header", "nav"].sort());
});

test("People names every person's own language, not only German and English", () => {
  const people = read("pages/settings.js"), at = people.indexOf("async function viewPeople()"), page = people.slice(at, people.indexOf("const addPerson", at));
  assert.match(page, /p\.has_pin && t\("role_pin"\), LANG_NAMES\[p\.language\]\]/);
  for (const f of ["pages/settings.js", "pages/home.js", "chrome.js", "start.js"]) assert.doesNotMatch(read(f), /"Deutsch" : "English"/, f);
});

test("choosing a setting leaves the list where it was scrolled; one opened from elsewhere is brought into sight", () => {
  const side = { scrollTop: 0, getBoundingClientRect: () => ({ bottom: 600 }), querySelector: () => ({ getBoundingClientRect: () => ({ bottom: 900 }) }) };
  const ctx = vm.createContext({ Math, document: { querySelector: () => side } });
  vm.runInContext(cut(core, "function keepList(", "// Whole numbers") + ";globalThis.keepList = keepList;", ctx);
  ctx.keepList(456); assert.equal(side.scrollTop, 456, "the place it had");
  ctx.keepList(0); assert.equal(side.scrollTop, 0, "the top is a place too");
  ctx.keepList(undefined); assert.equal(side.scrollTop, 312, "a new list shows its lit row");
  const show = cut(core, "function show(", "\n}");
  assert.ok(show.indexOf('".settings-side")?.scrollTop') < show.indexOf("replaceChildren(...shown)"), "read before the old list is gone");
  assert.match(show, /replaceChildren\(\.\.\.shown\);[^\n]*keepList\(listY\)/, "put back right after the new one stands");
});

test("everything under Settings has one colour: no row brings its own, and an opened page does not recolour the list (1.4.1 H)", () => {
  const { ctx } = settings({}); for (const g of ctx.settingsGroups()) for (const x of g.rows) assert.equal(x.area, undefined, x.key);
  const read = (f) => fs.readFileSync(path.join(__dirname, "../../household/web", f), "utf8"), models = read("pages/models.js"), chrome = read("chrome.js");
  assert.match(models, /el\("span", \{ class: "menu-icon", "data-area": "home" \}, icon\(x\.sign\)\)/, "each icon names the one colour itself"); assert.match(models, /"data-area": "home" \}, icon\(TAB_ICONS\[k\]/, "the Menu bar page too");
  const areaOf = new Function("PAGE_AREAS", "settingOf", chrome.match(/export (function pageArea\(key\) \{[\s\S]*?\n\})/)[1] + "; return pageArea;")({ stock: "stock", market: "stats", deposit: "receipts" }, (k) => (["deposit", "market", "photos"].includes(k) ? k : null));
  assert.deepEqual(["stock", "market", "deposit", "photos", "nothing"].map(areaOf), ["stock", "home", "home", "home", "home"]); assert.match(chrome, /dataset\.area = pageArea\(key\)/);
});
