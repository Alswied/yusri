// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The frame around every page: titles, the top bar, the ⓘ, the menu bar, go(), live updates and choosing who you are.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { $, api, backSpot, el, glide, home, homeLanguages, icon, infoTip, lang, LANG_NAMES, LEGENDS, loadCategories, loadCurrency, loadNames, modal, navSeq, offlineSince, openAfresh, person, personColour, personMark, post, problem, putJson, review, RTL_LANGS, setBackSpot, setLang, setNavSeq, setReview, setTab, shopTimer, show, shownKey, stillHere, stillMe, store, t, tab, titleRow, toast } from "./core.js";
import { calFindOpen, calMode, calSearch, calendarFullView, people, setCalFindOpen, setCalMode, setCalSearch, setCalendarFullView, viewCalendar } from "./pages/calendar.js";
import { viewContracts } from "./pages/contracts.js";
import { storagePlaces } from "./pages/data.js";
import { askAndShow, askDockOpen, askDraft, homeGlintOnEntry, pick, setAskDockOpen, setHomeGlintOnEntry, signOut, viewScan } from "./pages/home.js";
import { viewKids } from "./pages/kids.js";
import { viewMarketPick } from "./pages/market.js";
import { backTo, moreIsSettings, moreY, pageAllowed, placeOf, PLACES, setBackTo, setMoreY, settingOf, settingsParent, viewHousehold, viewMore } from "./pages/models.js";
import { viewPhotos } from "./pages/photos.js";
import { viewPurchases } from "./pages/purchases.js";
import { routineBackY, routineDay, routineMonth, setRoutineBackY, setRoutineDay, setRoutineMonth, stats, viewRoutines } from "./pages/routines.js";
import { save, savedCache, scan, setSavedCache } from "./pages/scan.js";
import { viewShop } from "./pages/shop.js";
import { viewStats } from "./pages/stats.js";
import { productsSearch, setProductsSearch, setStockPicked, setStockSearch, stay, stockPicked, stockSearch, viewProducts, viewStock } from "./pages/stock.js";
import { viewWaste } from "./pages/waste.js";
import { familyTone } from "./schedule-ui.js";
import { restoreBackup } from "./start.js";
import { signInEnds } from "./unsaved.js";
import { TEXT } from "./i18n/en.js";

// Each page's help topic in Yusri's written help (household/help.py), and a short line of its own when it has none yet.
const PAGE_TOPICS = { imports: "imports", home: "general", stock: "stock", shop: "shopping", calendar: "calendar", routines: "routines", kids: "kids", waste: "waste",
  market: "market", pricecheck: "market", about: "general", who: "setup", stats: "statistics", products: "stock", purchases: "receipts", names: "names", profile: "settings", settings: "settings", look: "settings", household: "settings", tabs: "settings", people: "settings",
  shopping_set: "shopping", contracts: "contracts", deposit: "receipts", reminders: "reminders", models: "ai", advanced: "ai", feeds: "settings", photos: "photos", data: "backup", training: "finetune", phone: "setup", online: "online", extras: "extras", more: "settings" };
export let nextPage = null;
// Which page is opening and which one stands on the screen: the page's key and, for a page about one thing (a child, a
// contract), which one. A failed load needs to know whether it was opening the page or only refreshing it (UX-02).
let nextWhich = null, shownWhich = null;
export const page = (key, which = "") => { nextPage = key; nextWhich = `${key}:${which}`; setNavSeq(navSeq + 1); };
export const pageDrawn = (key) => { shownWhich = key == null ? null : nextWhich; };
// Pages whose own content has no title get the tab's name.
export const PAGE_TITLES = { home: "home", calendar: "calendar", stock: "stock", shop: "shop", more: "more" };
// Each area of the app has its own colour (style.css): its top bar, its tab and its round icons.
const PAGE_AREAS = { imports: "calendar", home: "home", stock: "stock", products: "stock", names: "stock", shop: "shop", calendar: "calendar", routines: "routines",
  kids: "kids", waste: "bins", stats: "stats", market: "stats", purchases: "receipts", contracts: "contracts", pricecheck: "prices" };
// Everything under Settings has one colour (Hadi, 26 Dec 2026): an opened setting must not recolour the list beside it.
export function pageArea(key) {
  return settingOf(key) ? "home" : PAGE_AREAS[key] || "home";
}
export const TAB_AREAS = { scan: "home", stock: "stock", shop: "shop", calendar: "calendar", photos:"home", routines: "routines", kids: "kids", waste: "bins", statistics: "stats", products: "stock", purchases: "receipts", contracts: "contracts", pricecheck: "prices", more: "home" };
export const areaChip = (name, area) => el("span", { class: "area-chip", "data-area": area, "aria-hidden": "true" }, icon(name));
export const cardTitle = (name, area, text) => el("h3", { class: "with-chip" }, areaChip(name, area), text);
const HEADER_TAB_KEYS = { stats: "statistics" };
function headerTabKey(key) {
  return HEADER_TAB_KEYS[key] || key;
}
function listedUnderMore(key, currentTab, visibleTabs) {
  if (!key || key === "more" || key === "home" || key === "who") return false;  // Home and the sign-in page are never under More: no back arrow there
  if (settingOf(key) && moreIsSettings()) return false;  // More is this list itself
  // A tab of Products or Purchases, opened from its place's own tab on the menu bar: no way back to More.
  const place = placeOf(key);
  if (place && PLACES[place].includes(currentTab) && visibleTabs.includes(currentTab)) return false;
  const pageTab = headerTabKey(key);
  return Boolean(currentTab === "more" || !TAB_CHOICES.includes(pageTab) || !visibleTabs.includes(pageTab));
}
function showHeaderBack(key, currentTab, hasBack, returnsToMore, visibleTabs) {
  if (hasBack && !returnsToMore) return true;  // detail/edit pages keep their own parent link
  return listedUnderMore(key, currentTab, visibleTabs);
}
function refreshBackVisibility() {
  const back = $("back");
  const visibleTabs = barTabs(), key = back.dataset.pageKey, hasBack = back.dataset.baseBack === "true";
  const returnsToMore = back.dataset.returnsMore === "true";
  const showBack = showHeaderBack(key, tab, hasBack, returnsToMore, visibleTabs);
  const generated = showBack && !hasBack;
  if (generated) {
    back.onclick = settingsParent(key) || viewMore;
    back.tapped = back.onclick;
  } else if (back.dataset.generatedMore === "true") {
    back.onclick = null;
    back.tapped = null;
  }
  back.hidden = !showBack;
  back.dataset.generatedMore = String(generated);
  back.classList.toggle("menu-return", (returnsToMore || generated) && !listedUnderMore(key, tab, visibleTabs));
}
window.addEventListener("resize", refreshBackVisibility);
// A title too long for one line on a phone gets a little smaller; if that is not enough, two lines with room above them.
export function fitTitle() {
  const title = $("title"), range = document.createRange(), lines = () => { range.selectNodeContents(title); return Math.round(range.getBoundingClientRect().height / parseFloat(getComputedStyle(title).lineHeight)); };
  title.classList.remove("title-long", "title-two");
  if (matchMedia(SIDE_MENU).matches || lines() < 2) return;
  title.classList.add("title-long");
  if (lines() > 1) title.classList.add("title-two");
}
window.addEventListener("resize", () => { if (person) fitTitle(); });
export function topBar(title, back, key, returnsToMore = false) {
  const actions = document.querySelector("header .head-right");
  if (!actions.contains($("help"))) actions.append($("help"), $("who"));
  if (key) markPage(key);
  if (key) document.documentElement.dataset.area = pageArea(key);  // a form opened from a page keeps its colour
  if (!person) delete document.documentElement.dataset.area;
  $("title").parentElement.classList.remove("ui-family-header", "ui-family-home-header");
  $("title").parentElement.classList.add("ui-family-header");
  $("title").parentElement.classList.toggle("ui-login-header", key === "who");
  actions.querySelectorAll(".ui-schedule-add,.ui-calendar-account-filters,.ui-home-controls,.ui-home-add").forEach((button) => button.remove());
  if (person) $("who").textContent = person.name;
  $("title").textContent = title;
  $("back").hidden = !back;
  $("back").dataset.pageKey = key || "";
  $("back").dataset.baseBack = String(!!back);
  $("back").dataset.returnsMore = String(!!back && returnsToMore);
  $("back").dataset.generatedMore = "false";
  $("back").onclick = back || null;
  refreshBackVisibility();
  fitTitle();
  $("help").hidden = !key;
  $("help").onclick = key ? () => pageInfo(key) : null;
}
// A page whose ⓘ shows something read from the running app, such as where the data is on this computer (#8).
const INFO_MORE = { data: () => storagePlaces() };
// One sheet per page: what it's for, what its buttons mean when it has many, and Yusri's full help on it.
function pageInfo(key) {
  const topic = PAGE_TOPICS[key], q = t("askq_" + topic), legend = LEGENDS[key], more = el("div");
  if (INFO_MORE[key]) INFO_MORE[key]().then((part) => more.replaceChildren(part)).catch(() => {});  // filled when it arrives; nothing if it can't be read
  modal((finish) => [
    el("h3", { class: "row" }, icon("info"), t("info_title")),
    el("p", { class: "info-text" }, t("about_" + key)), more,
    legend && el("div", { class: "info-legend" + (legend.rows.every(([name]) => name.text) ? " words" : "") }, legend.rows.map(([name, text, title]) => el("div", { class: "legend-row" },
      el("span", { class: "legend-key" }, typeof name === "string" ? el("span", { class: "legend-icon" }, icon(name)) : name.idea ? el("span", { class: "legend-icon idea-icon" }, icon(name.idea))
        : el("span", { class: "legend-chip" }, t(name.text))), el("span", { class: "legend-name" }, t(title)), el("span", { class: "legend-text" }, t(text))))),
    legend?.foot && el("p", { class: "small info-foot" }, t(legend.foot)),
    legend?.tips && el("div", { class: "info-tips" }, el("h4", {}, t("tips_title")), el("ul", {}, ...legend.tips.map((k) => el("li", {}, t(k))))),
    person && el("button", { class: "primary wide", "data-leaves": "page", onclick: () => { finish(true); askHelp(topic, q); } }, icon("forward"), t("ask_more", { q })),  // Ask Yusri needs someone signed in
    el("button", { class: "secondary wide", onclick: () => finish(null) }, t("close"))]);
}
// The link opens Home and shows Yusri's help on that page at once, written text, no AI needed.
export async function askHelp(topic, question) {
  setAskDockOpen(true);
  await go("scan");
  const box = document.querySelector(".ask-form textarea");
  if (!box) return;
  box.value = question; box.dispatchEvent(new Event("input", { bubbles: true }));
  box.scrollIntoView({ block: "start", behavior: glide() });
  await askAndShow(question, topic);
}
// A screen that only shows things redraws when another phone saves a change, so both parents see the same.
// A form, an open dialog or a box being typed in is never redrawn.
export let live = null, nextLive = null, changesSeen = null;
// Set by api() whenever this device saves something: the next move of the change stamp is its own doing, so the
// screen takes note of it without drawing itself again (Hadi, 5 Dec 2026).
export let ownChange = false;
export const lives = (redraw) => { nextLive = redraw; };
async function checkChanges() {
  if (document.hidden || !person || nextPage) return;  // a page is still loading: redrawing the old one now would take its place
  let at, who, ends;
  try { ({ at, who, ends_in: ends } = await api("/api/changes")); } catch { return; }
  if (who !== undefined && !(await stillHere(who))) return;  // the session was ended from another device
  signInEnds(ends);
  if (changesSeen === null) { changesSeen = at; return; }  // the first look only records where things stand: the page was just drawn
  if (at === changesSeen) return;
  if (ownChange) { changesSeen = at; ownChange = false; return; }  // this device made it; it is already on screen
  if (inUse()) return;
  changesSeen = at;
  if (live) await stay(live);
}
// Something is open, being typed or being read on the page: not the moment to draw it again.
function inUse() {
  const a = document.activeElement;
  return !!live && !!(document.querySelector("dialog[open]") || $("view").querySelector(".ask-answer:not(:empty)") || ($("view").querySelector(".ask-form textarea") && askDraft.text.trim()) || (a && ["INPUT", "TEXTAREA", "SELECT"].includes(a.tagName) && $("view").contains(a)));
}
// An answer came late and says something else than what the page shows since: draw it again, as for another phone's change.
export let drawingNewer = false;
export async function newerAnswer(path, tries = 0) {
  if (path === "/api/status") return;  // no page is drawn from it
  if (nextPage && tries < 40) { setTimeout(() => newerAnswer(path, tries + 1), 250); return; }  // a page is still opening
  try { if (path === "/api/names") await loadNames(); if (path === "/api/categories") await loadCategories(); if (path === "/api/settings/currency") await loadCurrency(); } catch { return; }
  if (nextPage || !person || document.hidden || inUse()) { changesSeen = ""; return; }  // the next look at the changes draws it
  if (!live) return;
  drawingNewer = true;
  try { await stay(live); } finally { drawingNewer = false; }
}
setInterval(checkChanges, 10000);
// Where things stand when Yusri opens, so the first check redraws only for a real change (not the whole of Home again).
fetch("/api/changes").then((r) => (r.ok ? r.json() : null)).then((d) => { if (d && changesSeen === null) changesSeen = d.at; }).catch(() => {});
document.addEventListener("visibilitychange", checkChanges);
// Another tab signed out or signed somebody else in, or the browser brought back a page it had put away: never the last person's.
window.addEventListener("storage", (e) => { if (e.key === "person" && person && e.newValue !== String(person.id)) openAfresh(); });
window.addEventListener("pageshow", (e) => { if (e.persisted && person) { if (store.get("person") !== String(person.id)) openAfresh(); else checkChanges(); } });
// Home is always first and More always last, so settings stay reachable. What's between is each device's choice.
export const TAB_CHOICES = ["stock", "shop", "calendar", "routines", "kids", "waste", "contracts", "statistics", "products", "purchases", "pricecheck"], MOST_TABS = 4;
export const TAB_ICONS = { photos:"photo", kids: "child", waste: "bin", contracts: "file", routines: "repeat", statistics: "chart", products: "tag", purchases: "receipt", pricecheck: "euro" };
export const TAB_LABELS = { photos:"ui_photos", pricecheck: "pc_title" };
// One ordered list of pages. Those switched on sit on the bar, and the rest appear under More in the same order.
export function tabPlan() {
  const choices = TAB_CHOICES;
  let order = [], on = null;
  try {
    const saved = JSON.parse(store.get("tabs") || "null");
    if (saved?.order) {
      order = saved.order.filter((k) => choices.includes(k));
      on = saved.on.filter((k) => choices.includes(k));
      // Older Family menus offered a duplicate Tasks destination. Keep it reachable as Calendar after upgrade.
      if (saved.order.includes("tasks") && !order.includes("calendar")) order.push("calendar");
      if (saved.on.includes("tasks") && !on.includes("calendar")) on.push("calendar");
    }
  } catch { /* an unreadable choice falls back to the usual bar */ }
  const allowed = (k) => typeof pageAllowed !== "function" || pageAllowed(k);  // a child's bar leaves out money and Children (P1)
  const defaults = ["calendar", "shop"];
  if (on === null) order = defaults;
  return { order: [...order, ...choices.filter((k) => !order.includes(k))].filter(allowed), on: (on || defaults).filter(allowed) };
}
// On a computer the side menu (1000 px and wider) has room for more: after the ticked pages it shows the next pages in
// the same order, as many as fit the window's height (each row 48 px and a 4 px gap, below 72 px at the top and above
// 16 px at the bottom, with Home and More always there). The rest stay under More. A phone keeps up to MOST_TABS.
export const SIDE_MENU = "(min-width: 1000px)";
function updateFloatingPosition() {
  const root = document.documentElement, nav = $("tabs"), viewport = window.visualViewport;
  const active = document.activeElement;
  const typing = active && (active.matches?.("input,textarea,select,[contenteditable=true]") || active.isContentEditable);
  const viewportOcclusion = viewport ? Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop) : 0;
  // Browser chrome can shrink the visual viewport too. Only treat a substantial
  // occlusion while an editor is focused as the software keyboard.
  const keyboard = typing && viewportOcclusion > 120 ? viewportOcclusion : 0;
  const mobile = !matchMedia(SIDE_MENU).matches && person && nav && !nav.hidden;
  const navBox = mobile ? nav.getBoundingClientRect() : null;
  const navInset = navBox ? Math.max(navBox.height, window.innerHeight - navBox.top) : 0;
  const clearance = mobile ? Math.ceil(navInset) + 20 : 16;
  root.style.setProperty("--ui-keyboard-inset", `${Math.ceil(keyboard)}px`);
  root.style.setProperty("--ui-nav-clearance", `${clearance}px`);
  root.style.setProperty("--ui-floating-bottom", `${clearance + Math.ceil(keyboard)}px`);
}
window.addEventListener("resize", updateFloatingPosition);
window.visualViewport?.addEventListener("resize", updateFloatingPosition);
window.visualViewport?.addEventListener("scroll", updateFloatingPosition);
document.addEventListener("focusin", updateFloatingPosition);
document.addEventListener("focusout", () => {
  updateFloatingPosition();
  requestAnimationFrame(updateFloatingPosition);
  setTimeout(updateFloatingPosition, 250);
});
const tabsBar = document.getElementById("tabs");  // not $(): at load a file may use the browser, not another file
if ("ResizeObserver" in window && tabsBar) new ResizeObserver(() => { updateFloatingPosition(); placeRailArt(); }).observe(tabsBar);  // called later, once core.js is there
const sideRoom = () => {
  if (!window.matchMedia?.(SIDE_MENU).matches) return 0;
  // Family's rail has a 66px logo block and smaller top/bottom padding; budget for those
  // before listing the pages so they never appear only after another menu redraw.
  const reserved = 159, row = 53;
  return Math.max(0, Math.floor((window.innerHeight - reserved) / row) - 2); // Home and More are fixed
};
export function barTabs() {
  const { order, on } = tabPlan(), picked = order.filter((k) => on.includes(k)).slice(0, MOST_TABS);
  // The side menu's extra rows hold each place once (Purchases has two pages, its tabs reach the other).
  const fill = [], room = Math.max(0, sideRoom() - picked.length);
  for (const k of order) {
    if (fill.length >= room || picked.includes(k)) continue;
    if (placeOf(k) && [...picked, ...fill].some((x) => placeOf(x) === placeOf(k))) continue;
    fill.push(k);
  }
  return [...picked, ...fill];
}
// A wider, narrower or taller window changes what fits: draw the menu again, and More's list of pages with it.
let barShown = "";
window.addEventListener("resize", () => {
  const now = barTabs().join();
  if (!person || menuOff || now === barShown) return;
  barShown = now;
  drawChrome();
  if (tab === "more" && shownKey === "more" && !document.querySelector("dialog[open]")) { setMoreY(window.scrollY); viewMore(); }
});
// The sign-in page and "can't reach Yusri" have no menu (#11). One switch hides the bar and, on a computer, the room the
// side menu keeps on the left, so the page isn't pushed right; a resize or drawChrome() never brings the menu back there.
let menuOff = false;
function showMenu(on) {
  menuOff = !on;
  $("tabs").hidden = !on || !person;
  document.body.classList.toggle("no-menu", $("tabs").hidden);
  updateFloatingPosition();
}
export const backToMore = (name) => (tab === name ? null : el("button", { class: "link", onclick: viewMore }, icon("back"), t("more")));
// The side menu is only as wide as its longest word needs (Hadi, 4 Dec 2026): measured in the person's language, font
// and text size, so nothing is cut and no space is wasted. The CSS width stays as the fallback.
// The side bar's picture uses only what is free between the last menu entry and the ‹ arrow. Under 60% of its proper height it would
// look like a stamp, so it is left out until there is room (a taller window, fewer entries).
export function placeRailArt() {
  const nav = $("tabs"), list = nav?.querySelector(".ui-rail-pages"), fold = nav?.querySelector(".ui-rail-toggle");
  if (!list || !fold || !matchMedia(SIDE_MENU).matches) return;
  const box = nav.getBoundingClientRect(), look = getComputedStyle(nav), foot = fold.getBoundingClientRect().top;
  const free = foot - (list.getBoundingClientRect().top + list.scrollHeight) - 20;
  const proper = Math.min(parseFloat(look.getPropertyValue("--th-sidebar-h")) || 220, box.width * parseFloat(look.getPropertyValue("--th-sidebar-ratio")) || 0);
  nav.style.setProperty("--rail-art", `${free >= proper * .6 ? Math.floor(Math.min(free, proper)) : 0}px`);
  nav.style.setProperty("--rail-art-foot", `${Math.ceil(box.bottom - foot + 4)}px`);
}
export function fitRail() {
  requestAnimationFrame(placeRailArt);
  const nav = $("tabs");
  if (!nav || !matchMedia(SIDE_MENU).matches || nav.dataset.collapsed === "true" || !nav.querySelector(".ui-rail-brand")) return;
  const rail = nav.getBoundingClientRect().width + 13;  // --rail-width is the menu's width plus its outer gap
  const ink = document.createElement("canvas").getContext("2d");
  const need = (text, before) => {  // the room a word needs, plus everything beside it in the menu
    const box = text.getBoundingClientRect(), row = before.getBoundingClientRect(), pad = parseFloat(getComputedStyle(before).paddingRight) || 0;
    ink.font = getComputedStyle(text).font;
    return Math.ceil(ink.measureText(text.textContent).width) + (rail - (row.right - pad - box.left));
  };
  const words = [...nav.querySelectorAll("button[data-tab] .ui-tab-label")].filter((x) => x.getClientRects().length).map((x) => need(x, x.parentElement));
  const mark = nav.querySelector(".ui-rail-wordmark");
  if (mark?.getClientRects().length) words.push(need(mark, mark.parentElement));
  if (words.length) document.body.style.setProperty("--rail-fit", `${Math.max(140, ...words) + 2}px`);
}
// The snowy ledge keeps its full size (--th-top-w) and is centred in the free space of the top bar, between the
// page title and the buttons on the right, then kept inside the window and right of the side menu, so it is always
// whole (Hadi, 4 Dec 2026). Measured again whenever the bar, the window, the page or the look changes. Only a theme
// that sets --th-top-keep is measured: Snow and the five light themes; Lanterns keeps its CSS place (Hadi, 4 Dec 2026).
let topArtFrame = 0;
const topArtHome = new Map();
function placeTopArt() {
  cancelAnimationFrame(topArtFrame);
  topArtFrame = requestAnimationFrame(() => {
    const body = document.body, bar = document.querySelector("header");
    const clear = () => { body.style.removeProperty("--th-top-pos"); body.style.removeProperty("--th-top-size"); };
    if (!document.documentElement.dataset.uiTheme || !bar || !matchMedia(SIDE_MENU).matches) return clear();
    const keepSet = getComputedStyle(body).getPropertyValue("--th-top-keep").trim();
    if (!keepSet) return clear();
    const title = bar.querySelector("h1");
    const words = document.createRange();
    const rtl = document.documentElement.dir === "rtl";  // mirrored: the title is at the right, the controls at the left
    let left = bar.getBoundingClientRect().left, right = bar.getBoundingClientRect().right;
    const controls = [...bar.querySelectorAll("button, a, .ui-home-controls > *")].map((x) => x.getBoundingClientRect()).filter((r) => r.width);
    if (rtl) {
      if (title?.textContent.trim()) { words.selectNodeContents(title); right = words.getBoundingClientRect().left; }
      const before = controls.filter((r) => r.right < right).map((r) => r.right);
      if (before.length) left = Math.max(...before);
    } else {
      if (title?.textContent.trim()) { words.selectNodeContents(title); left = words.getBoundingClientRect().right; }
      const after = controls.filter((r) => r.left > left).map((r) => r.left);
      if (after.length) right = Math.min(...after);
    }
    const probe = el("div", { style: "position:absolute;visibility:hidden;width:var(--th-top-w,230px)" });
    body.append(probe); const width = probe.getBoundingClientRect().width; probe.remove();
    // --th-top-keep: the share at the picture's left that may pass behind the title (Snow's thin string of lights).
    const keep = Math.min(.8, Math.max(0, parseFloat(keepSet) || 0)), whole = width * (1 - keep);
    const navBox = document.querySelector("nav")?.getBoundingClientRect();
    const menu = rtl ? 0 : navBox?.right || 0, edge = rtl ? navBox?.left || innerWidth : innerWidth;  // the menu is at the right in Arabic
    // Home decides the place; every other page reuses it for the same window, menu, language and text size, so the
    // garland never jumps when switching pages (Hadi, 4 Dec 2026). Before Home was shown, the page measures itself.
    const root = getComputedStyle(document.documentElement);
    const look = [innerWidth, Math.round(menu), rtl, document.documentElement.lang, root.getPropertyValue("--ui-text-scale"), root.getPropertyValue("--ui-heading-font")].join("|");
    const isHome = $("back")?.dataset.pageKey === "home";
    let pos;
    if (!isHome && topArtHome.has(look)) pos = topArtHome.get(look);
    else {
      const centred = left + 12 + (right - left - 24 - whole) / 2 - width * keep;
      pos = Math.max(menu, Math.min(edge - width, centred));
      if (isHome) topArtHome.set(look, pos);
    }
    body.style.setProperty("--th-top-size", `${Math.round(width)}px`);
    body.style.setProperty("--th-top-pos", `${Math.round(pos)}px`);
  });
}
new MutationObserver(() => placeTopArt()).observe(document.documentElement, { attributes: true, attributeFilter: ["data-ui-theme", "style", "lang"] });
addEventListener("load", () => {
  const bar = document.querySelector("header");
  if (bar) new MutationObserver(() => placeTopArt()).observe(bar, { childList: true, subtree: true, characterData: true });
  // The Home roster slides in: measure again once a header animation ends, so Home keeps the settled place.
  for (const done of ["animationend", "transitionend"]) bar?.addEventListener(done, placeTopArt);
  placeTopArt();
});
addEventListener("resize", () => { fitRail(); placeTopArt(); });
document.fonts?.ready.then(() => fitRail());
// Which button of the bar is marked: the place of the page on the screen, whichever way it was opened (a link on Home, Back, Ask's Open). A page that has no
// button of its own lives under More. A form with no page of its own keeps the mark it was opened under.
let barMark = "scan";
const BAR_PLACES = { home: "scan", imports: "calendar", market: "statistics" };
function barPlace(key) {
  const own = BAR_PLACES[key] || HEADER_TAB_KEYS[key] || key, bar = barTabs(), place = placeOf(key);
  if (own === "scan" || own === "more" || bar.includes(own)) return own;
  return (place && PLACES[place].find((k) => bar.includes(k))) || "more";
}
function markPage(key) {
  if (key && key !== "who") barMark = barPlace(key);
  for (const button of $("tabs").querySelectorAll("[data-tab]")) {
    const here = button.dataset.tab === barMark;
    button.classList.toggle("on", here);
    if (here) button.setAttribute("aria-current", "page"); else button.removeAttribute("aria-current");
  }
}
export function drawChrome() {
  document.documentElement.lang = lang;
  document.documentElement.dir = RTL_LANGS.includes(lang) ? "rtl" : "ltr";  // Arabic reads right to left
  $("who").textContent = person ? person.name : "";
  $("who").onclick = () => choosePerson();
  barShown = barTabs().join();
  const tabs = $("tabs");
  tabs.onclick = null;
  tabs.replaceChildren(...["scan", ...barTabs(), "more"].map((k) => {
    const label = t(TAB_LABELS[k] || k);
    return el("button", {class:barMark === k ? "on" : "", "data-area":TAB_AREAS[k], "data-tab":k,
      "aria-current":barMark === k ? "page" : false, "aria-label":label, title:label, onclick: () => tapTab(k)},
      el("span", {class:"tab-icon"}, icon(TAB_ICONS[k] || k)),
      el("span", {class:"ui-tab-label"}, label));
  }));
  if (person) {
    const key = `sidebarCollapsed:${person.id}`;
    const update = (collapsed) => {
      tabs.dataset.collapsed = String(collapsed);
      const label = t(collapsed ? "ui_expand_sidebar" : "ui_collapse_sidebar");
      for (const control of [toggle, brand]) {
        control.title = label;
        control.setAttribute("aria-expanded", String(!collapsed));
      }
      toggle.setAttribute("aria-label", label);
      brand.setAttribute("aria-label", `Yusri · ${label}`);
      if (!collapsed) requestAnimationFrame(fitRail);
    };
    const toggleSidebar = () => {
      const collapsed = tabs.dataset.collapsed !== "true";
      store.set(key, String(collapsed));
      update(collapsed);
    };
    const toggle = el("button", {type:"button",class:"ui-rail-toggle",
      "aria-label":t("ui_collapse_sidebar"),onclick:toggleSidebar}, icon("railBack"));
    const brand = el("button", {type:"button",class:"ui-rail-brand",onclick:toggleSidebar},
      brandLogo(), el("span", {class:"ui-rail-wordmark"}, "Yusri"));
    update(store.get(key) === "true");
    const pages = el("div", {class:"ui-rail-pages"}, [...tabs.children]);
    tabs.replaceChildren(brand, pages, toggle);
    // Clicking the picture at the foot of the rail folds the bar, exactly as the ‹ button does (Hadi asked for
    // this, 10 December 2026). Only the themes have a picture there: the Family leaves went on 23 Dec 2026.
    // Only a click on the rail itself counts, never one on a menu word, and only where a picture is really drawn.
    tabs.onclick = (event) => {
      if (!matchMedia(SIDE_MENU).matches || (event.target !== tabs && event.target !== pages)) return;
      const art = getComputedStyle(tabs, "::after");
      if (art.backgroundImage === "none") return;          // no picture: the rail's empty foot does nothing
      const height = parseFloat(art.height), up = parseFloat(art.bottom);
      if (!(height > 0) || Number.isNaN(up)) return;
      const bottom = tabs.getBoundingClientRect().bottom - up;
      if (event.clientY >= bottom - height && event.clientY <= bottom) toggleSidebar();
    };
  }
  showMenu(!menuOff);
  fitRail();
  placeTopArt();
  updateFloatingPosition();
  $("help").replaceChildren(icon("info"));
  $("help").setAttribute("aria-label", t("info_title"));
  $("back").replaceChildren(icon("back"));
  $("back").setAttribute("aria-label", t("back"));
}
// Tapping the tab you're already on keeps its page as it is, with a question being typed or Yusri's answer, and only
// scrolls back to the top. From a page opened inside the tab (it has the back arrow), it returns to the tab's start.
function tapTab(name) {
  if (offlineSince && name !== "shop") { toast(t("away_only_shop")); return; }  // away from home only the kept list works (P3)
  if (name !== barMark || name !== tab || !$("back").hidden || review) return go(name);
  window.scrollTo({ top: 0, behavior: glide() });
}
export function go(name) {
  if (name === "tasks") name = "calendar";  // old menu links now open the one task destination
  // A routines card opened full screen is a dialog above every page: opening a page closes it, or the card stayed
  // over the page it led to (Hadi, 10 Dec 2026).
  document.querySelectorAll("dialog.ui-routine-full-dialog[open]").forEach((dialog) => dialog.close());
  if (name === "calendar" && tab !== "calendar") {
    setCalMode("day");
    setCalendarFullView(false);
  }
  if (name !== "scan") setAskDockOpen(false);
  setCalFindOpen(false);
  clearInterval(shopTimer);
  if (backSpot && backSpot.tab !== name) setBackSpot(null);  // another tab: its page starts at the top
  menuOff = false;  // every page a tab opens has the menu again
  barMark = barPlace(name); setTab(name); setReview(null); setBackTo(null); setStockPicked(null); setStockSearch(""); setProductsSearch(""); setCalSearch(""); setSavedCache(null); drawChrome();
  if (name === "more") setMoreY(0);  // the tab starts at the top; only going back from one of its pages returns to the place
  if (name === "routines") { setRoutineMonth(null); setRoutineDay(null); setRoutineBackY(null); }
  if (name === "scan" && shownKey !== "home") setHomeGlintOnEntry(true);
  else if (name !== "scan") setHomeGlintOnEntry(false);
  return ({ photos: viewPhotos, scan: viewScan, stock: viewStock, shop: viewShop, calendar: viewCalendar, more: viewMore, routines: viewRoutines, kids: viewKids, waste: viewWaste, statistics: viewStats, products: viewProducts, purchases: viewPurchases, contracts: viewContracts, pricecheck: () => viewMarketPick() })[name]();
}

// The sign-in page: each phone picks who uses it (with that person's PIN, if they have one) and remembers them until they switch or sign out.
// What someone typed in the first sign-in page's two boxes. Changing the country or the second language redraws the whole
// page, so the words are kept here and put back (Hadi, 19 Dec 2026: they were lost every time).
const loginDraft = { name: "", nickname: "" };
export async function choosePerson() {
  page("who");
  showMenu(false);
  let people;
  let device = { locked: false, trusted: false };
  try { [people, device] = await Promise.all([api("/api/people"), api("/api/session")]); } catch (e) { return cantReach(e, choosePerson); }
  if (device.person !== undefined && !stillMe(device.person?.id ?? null)) return;  // no way back to a page whose session has ended
  // Once anyone has a PIN, a profile without one can only be chosen on a device a parent trusted (P1).
  const closed = (p) => device.locked && !p.has_pin && !device.trusted && person?.id !== p.id;
  const name = el("input", { required: true, maxlength: 40, autocomplete: "name", "aria-label": t("person_full_name") });
  const nickname = el("input", { required: true, maxlength: 8, autocomplete: "nickname", "aria-label": t("person_nickname") });
  const error = el("p", { class: "form-error", role: "alert", hidden: true });
  const say = (key) => { error.textContent = key ? t(key) : ""; error.hidden = !key; };
  name.value = loginDraft.name; nickname.value = loginDraft.nickname;
  name.oninput = () => { loginDraft.name = name.value; say(null); };
  nickname.oninput = () => { loginDraft.nickname = nickname.value; say(null); };
  const add = el("form", { class: "card login-add", hidden: people.length > 0, onsubmit: async (e) => {
    e.preventDefault();
    if (!name.value.trim()) return say("err_empty_name");
    if (!nickname.value.trim()) return say("err_nickname_length");
    try { const made = await post("/api/people", { name: name.value, nickname: nickname.value, language: homeLanguages().includes(lang) ? lang : home.main_language || lang });
      // This browser may remember looks and layouts from an earlier home, whose first person had the same number: a
      // new home starts from the default look (normal theme, burgundy, the device's light or dark) (Hadi, 19 Dec 2026).
      for (const k of ["appearance.v1", ...["appearance.v1.user.", "homeHidden:", "homeOrder:", "homeRoutineColumnsV2:"].map((p) => p + made.id)]) { try { localStorage.removeItem(k); } catch { /* private mode */ } }
      await loadCurrency();  // the home is fixed from this person on: the page must know, or the language box stays open (Hadi, 19 Dec 2026)
      await pick(made); loginDraft.name = loginDraft.nickname = ""; }
    catch (err) { say(LOGIN_ERRORS.includes(err.message) ? "err_" + err.message : "err_other"); }
  } }, el("label", {}, titleRow("span", t("person_full_name"), infoTip(t("person_full_name"), () => [el("p", { class: "small" }, t("person_identity_info"))])), name),
    el("label", {}, titleRow("span", t("person_nickname"), infoTip(t("person_nickname"), () => [el("p", { class: "small" }, t("person_identity_info"))])), nickname),
    error, el("button", { class: "primary wide" }, t("add_person")));
  // Once the family exists, an admin adds people on the People page, so nobody makes themselves a new profile here (P1).
  const open = el("button", { class: "link login-open", type: "button", hidden: true, onclick: () => { add.hidden = false; open.hidden = true; name.focus(); } }, icon("plus"), t("add_person"));
  // A band in the family's colour with Yusri's logo, then one row per person tinted in their calendar colour.
  show(person && el("button", { class: "link", onclick: () => go("scan") }, icon("back"), t("back")),
    el("div", { class: "login-band" }, logo(), el("p", { class: "login-name" }, "Yusri")),
    el("div", { class: "card login-card" }, el("p", { class: "login-big" }, t(people.length ? "login_hello" : "login_first")),
      !people.length && el("p", { class: "small login-first" }, t("login_first_hint")),
      people.map((p) => el("button", { class: "login-person" + (person && person.id === p.id ? " on" : ""), style: `--who:${typeof familyTone === "function" ? familyTone(p.id) : personColour(p)}`, disabled: closed(p), onclick: () => pick(p), "aria-current": person && person.id === p.id ? "true" : false },
        el("span", { class: "login-avatar" + (p.icon ? " login-icon" : "") }, personMark(p)),
        el("span", { class: "grow" }, p.name), (closed(p) || p.has_pin) && el("span", { class: "login-pin", "aria-label": t(closed(p) ? "trust_needed" : "role_pin") }, icon("lock")),
        p.child && el("span", { class: "login-child" }, t("login_child")), icon("forward"))),
      people.some(closed) && el("p", { class: "small login-trust" }, icon("lock"), " ", t("trust_needed")), open),  // said once for all of them (UX-49)
    !people.length && !home.fixed && countryCard("login-currency", choosePerson), add,
    !people.length && el("div", { class: "card login-restore" }, el("p", { class: "small" }, t("restore_hint")),
      el("label", { class: "secondary wide filebtn" }, t("restore_start"), el("input", { type: "file", accept: ".db,.yusribox,application/octet-stream", hidden: true, onchange: restoreBackup }))),
    person && el("button", { class: "secondary wide login-signout", onclick: signOut }, icon("lock"), t("sign_out")),  // #12: easy to find on a strange device
    el("p", { class: "small login-foot" }, t("login_foot")));
}
// Yusri's logo: a house roof over a Y, with a dot. Drawn in the page's own colour, so the chosen theme colour shows.
function logo() {
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 96 96"); svg.setAttribute("class", "logo"); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", "Yusri");
  const part = (tag, attrs) => { const n = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); svg.append(n); };
  part("rect", { width: 96, height: 96, rx: 26, class: "logo-tile" });
  part("path", { d: "M20 46 L48 22 L76 46 M34 44 L48 60 L62 44 M48 60 L48 76", class: "logo-mark" });
  part("circle", { cx: 70, cy: 70, r: 7, class: "logo-dot" });
  return svg;
}
export function brandLogo() {
  const mark = logo();
  mark.classList.add("ui-brand-logo");
  mark.setAttribute("aria-hidden", "true");
  return mark;
}
// What the sign-in page can say when adding a person fails. Anything else is "Something went wrong".
const LOGIN_ERRORS = ["disk_full", "empty_name", "person_taken", "nickname_taken", "nickname_length", "network"];
// Yusri's computer can't be reached: say so plainly, with one button to try again.
export function cantReach(e, again) {
  if (e.message !== "network") return problem(e);
  showMenu(false);
  show(el("div", { class: "card login-offline", role: "alert" }, el("p", { class: "bold" }, t("login_offline")), el("p", { class: "small" }, t("login_offline_hint")),
    el("button", { class: "primary wide", onclick: again }, t("try_again"))));
}
// What stands on the page when something could not be loaded: what went wrong, and Try again.
export const failedCard = (e, again) => el("div", { class: "card load-failed", role: "alert" }, icon("info"),
  el("p", { class: "bold" }, t(e.message === "network" ? "login_offline" : "load_failed")),
  el("p", { class: "small" }, e.message === "network" ? t("login_offline_hint") : TEXT[lang]["err_" + e.message] ? t("err_" + e.message) : t("err_other")),
  el("button", { class: "primary wide", type: "button", onclick: again }, t("try_again")));
// A page that could not be loaded (UX-02). Opened fresh, it says so itself, under its own title; only refreshed, the
// page on the screen stays as it is with a short message, so nothing the family was reading goes away.
// fresh: a page that never calls page() because it has no ⓘ of its own, such as one receipt.
export function loadFailed(e, { title, again, back = null, fresh = false }) {
  if (e.message === "stale") return;  // another page is on its way
  const opening = nextPage === null ? fresh : shownWhich !== nextWhich;
  if (!opening) { nextPage = null; nextLive = null; problem(e); return; }
  show(back, el("h2", {}, title), failedCard(e, again));
}
// The home's country sets the receipt language and the currency. Every country the server knows is offered (Hadi,
// 11 December 2026, after trying them: the page offered Germany alone from 0.1.127 while the server always answered
// with all of them). A country whose currency differs from one already in use is refused by the server with
// currency_fixed, which is what the fixed line below says.
// On the sign-in page it takes the page's narrower width, so it lines up with the cards above it.
// The sentence ends in the info button ("... To start over, tap (i)"): the last word and the button never part, so the
// button doesn't fall to a row of its own (Hadi, 19 Dec 2026).
function fixedSentence(text, button) {
  const at = text.lastIndexOf(" ") + 1;
  return [text.slice(0, at), el("span", { class: "nobreak" }, text.slice(at), " ", button)];
}
export function countryCard(extra = "", redraw = viewHousehold) {
  // Once a price is saved the currency is fixed, so only countries that keep it are offered: the server would refuse
  // the others with currency_fixed, and both user guides promise this. The home's own country stays on the list.
  const all = home.countries || [];
  const keepsLanguage = (x) => !home.language_fixed || x.language === home.main_language;
  const offered = (home.fixed ? all.filter((x) => x.currency === home.code || x.code === home.country) : all).filter((x) => keepsLanguage(x) || x.code === home.country);
  const chosen = offered.find((x) => x.code === home.country);
  const sign = chosen?.currency ? (home.choices || []).find((x) => x.code === chosen.currency)?.symbol || home.symbol : home.symbol;
  const isOther = home.country === "other";
  // The sentences around the menus depend on the choice, so the card is drawn again; the menu just used is found again
  // and keeps the focus, so it no longer seems to vanish and come back (Hadi, 19 Dec 2026).
  const save = async (body, followCountry = false, control = "") => { try { await putJson("/api/settings/country", body); await loadCurrency();
    // While the home is new, the page speaks the language of the country just chosen (Hadi, 19 Dec 2026).
    if (followCountry && !home.language_fixed && home.main_language) { setLang(home.main_language); store.set("lang", home.main_language); drawChrome(); }
    toast(t("days_saved")); await redraw();
    if (control) document.querySelector(`[data-country-control="${control}"]`)?.focus({ preventScroll: true }); } catch (err) { problem(err); } };
  const country = el("select", { "data-country-control": "country", onchange: (e) => save({ code: e.target.value }, true, "country") },
    ...offered.map((x) => el("option", { value: x.code, selected: x.code === home.country }, countryName(x))),
    ...(!home.language_fixed || home.main_language === "en" || isOther ? [el("option", { value: "other", selected: isOther }, t("country_other"))] : []));
  // "Another country": English is the main language, receipts are read as printed, and the money is the person's choice.
  const money = isOther && el("label", {}, t("currency"), el("select", { disabled: home.fixed, "data-country-control": "money", onchange: (e) => save({ code: "other", currency: e.target.value }, false, "money") },
    ...(home.choices || []).map((x) => el("option", { value: x.code, selected: x.code === home.code }, currencyLabel(x)))));
  // The country sets the main language; the second one is chosen here, from the other four, and is fixed from the moment
  // the home is created (Hadi, 19 Dec 2026): changing it again and again is what broke stored names.
  const main = home.main_language || "en";
  const second = el("label", {}, t("second_language"), el("select", { disabled: !!home.language_fixed, "data-country-control": "second", onchange: (e) => save({ code: home.country, currency: isOther ? home.code : undefined, second_language: e.target.value }, false, "second") },
    ...(home.languages || []).filter((l) => l !== main).map((l) => el("option", { value: l, selected: l === home.second_language }, LANG_NAMES[l] || l)),
    el("option", { value: "none", selected: !!home.one_language }, t("second_none"))));
  return el("div", { class: ("card " + extra).trim() }, el("label", {}, t("country"), country), money,
    el("p", { class: "small" }, isOther ? t("country_other_hint", { s: sign }) : t("country_hint", { l: t("receipt_lang_" + (chosen?.language || main)), s: sign }), " ", t("main_language_is", { l: t("receipt_lang_" + main) })),
    second,
    el("p", { class: "small" }, home.language_fixed
      ? fixedSentence(home.one_language ? t("one_language_fixed", { m: t("receipt_lang_" + main) })
          : t("second_language_fixed", { m: t("receipt_lang_" + main), s: t("receipt_lang_" + home.second_language) }),
          infoTip(t("start_over_title"), () => [el("p", { class: "small" }, t("start_over_info")), el("p", { class: "small" }, el("code", {}, "mv data data-old"))]))
      : t("second_language_hint", { m: t("receipt_lang_" + main) })),
    home.fixed && el("p", { class: "small" }, t("country_fixed", { s: sign })));
}
// A currency as a person reads it: its code, its symbol when it has one, and its name in the page's language.
const currencyLabel = (x) => {
  let name = "";
  try { name = new Intl.DisplayNames([lang], { type: "currency" }).of(x.code) || ""; } catch { /* no names: the code alone */ }
  return [x.code, x.symbol !== x.code ? x.symbol : "", name && name !== x.code ? name : ""].filter(Boolean).join(" ");
};
export const countryName = (x) => {
  if (lang === "de" || lang === "en") return x[lang];
  try { return new Intl.DisplayNames([lang], { type: "region" }).of(x.code) || x.en; } catch { return x.en; }
};
// What the home's country does, in one line: the receipts' language and the money.
function countryHint() {
  const x = (home.countries || []).find((k) => k.code === home.country);
  return x ? t("country_hint", { l: t("receipt_lang_" + x.language), s: home.symbol }) : t("country_other_hint", { s: home.symbol });
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setChangesSeen = (v) => { changesSeen = v; };
export const setLive = (v) => { live = v; };
export const setNextLive = (v) => { nextLive = v; };
export const setNextPage = (v) => { nextPage = v; };
export const setOwnChange = (v) => { ownChange = v; };
