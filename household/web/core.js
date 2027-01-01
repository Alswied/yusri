// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The basics every page uses: categories, icons, the ⓘ legends, dialogs, the look, t(), el(), api() and show().
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { applyAppearance } from "./appearance.js";
import { stopRoutineCelebration } from "./celebration.js";
import { PAGE_TITLES, choosePerson, drawChrome, drawingNewer, fitRail, go, live, newerAnswer, nextLive, nextPage, ownChange, pageDrawn, setLive, setNextLive, setNextPage, setOwnChange, topBar } from "./chrome.js";
import { TEXT } from "./i18n/en.js";
import { colour, people } from "./pages/calendar.js";
import { homeHidden, homeOrder, pick } from "./pages/home.js";
import { besideSettings, isAdmin, viewMore } from "./pages/models.js";
import { clock } from "./pages/purchases.js";
import { stats } from "./pages/routines.js";
import { field, savedCache, scan, setSavedCache } from "./pages/scan.js";
import { stay } from "./pages/stock.js";
import { photoSaverStop } from "./screensaver.js";
import { changedIn, leaveSure, letBack } from "./unsaved.js";

// The version of these page files, the one this phone runs. The server says its own in /api/about; when they differ,
// a newer Yusri waits (About offers Update now). Bumped with household/__init__.py for every update (a test checks).
export const APP_VERSION = "1.5.1";
// Opened from the home screen of an iPhone or iPad: Safari sets navigator.standalone only there, so the rules under
// html[data-app=ios-home] never touch a browser tab or another system (Hadi, 4 Dec 2026).
if (navigator.standalone === true) document.documentElement.dataset.app = "ios-home";
export const CATEGORIES = ["food", "drinks", "household", "medicine", "hygiene", "other"];
export let ownCategories = [];
export let catWords = new Map();  // a family-made category's stored word (lower case) to its English and German side
// A built-in category is a key the texts translate. One of the family's own reads in the person's language once the AI
// or a person has translated it (household/categories.py), and as it was typed until then.
export const catName = (c) => TEXT[lang]["cat_" + c] || catWords.get(String(c ?? "").toLowerCase())?.[lang] || c;
// Typing a built-in name means the built-in category, in either language.
const builtIn = (typed) => [...CATEGORIES, "deposit"].find((c) => [TEXT.en["cat_" + c], TEXT.de["cat_" + c], c].some((n) => n.toLowerCase() === typed.trim().toLowerCase()));
export async function loadCategories() {
  try {
    const rows = await api("/api/categories");
    ownCategories = rows.map((r) => r.name);
    catWords = new Map(rows.map((r) => [r.name.toLowerCase(), r]));
    return rows;
  } catch { return []; }  // the built-in list still works
}
// The list, with "Other" last. Choosing Other offers a box to name a new category.
export function categoryPicker(item, onchange, extra = []) {
  const listed = [...CATEGORIES.slice(0, -1), ...extra, ...ownCategories];
  if (!listed.includes(item.category) && item.category !== "other") listed.push(item.category);
  const box = el("label", { class: "own-category" }, t("category_name"), el("input", { maxlength: 40, placeholder: t("category_hint"), "aria-label": t("category_name"),
    oninput: (e) => { const typed = e.target.value.trim(); item.category = typed ? builtIn(typed) || typed : "other"; onchange(); },
    onchange: (e) => {  // a new name joins every list on the screen at once, not only after saving
      const typed = e.target.value.trim();
      if (!typed || builtIn(typed)) return;
      if (!ownCategories.some((c) => c.toLowerCase() === typed.toLowerCase())) ownCategories.push(typed);
      document.querySelectorAll("select[data-category]").forEach((list) => { if (![...list.options].some((o) => o.value === typed)) list.insertBefore(el("option", { value: typed }, typed), list.lastChild); });
      choice.value = typed; box.hidden = true; e.target.value = "";
    } }));
  box.hidden = item.category !== "other";
  const choice = el("select", { "data-category": "1", onchange: (e) => { item.category = e.target.value; box.hidden = item.category !== "other"; box.querySelector("input").value = ""; onchange(); } },
    [...listed, "other"].map((c) => el("option", { value: c, selected: c === item.category }, catName(c))));
  return el("div", {}, el("label", {}, el("span", { class: "required" }, t("category")), choice), box);
}
export const $ = (id) => document.getElementById(id);
// Drawn icons, so they look the same on every phone and take the theme's colour. Nothing is loaded from outside.
const ICONS = {
  sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M12 2v3 M12 19v3 M4.93 4.93l2.12 2.12 M16.95 16.95l2.12 2.12 M2 12h3 M19 12h3 M4.93 19.07l2.12-2.12 M16.95 7.05l2.12-2.12",
  top: "M4 5h16 M12 20V9 M7 14l5-5 5 5",
  bottom: "M4 19h16 M12 4v11 M7 10l5 5 5-5",
  person: "M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21v-1a8 8 0 0 1 16 0v1",
  book: "M12 5c-3-2-6-2-9-1v15c3-1 6-1 9 1 3-2 6-2 9-1V4c-3-1-6-1-9 1z M12 5v15",
  pin: "M20 10c0 6-8 11-8 11s-8-5-8-11a8 8 0 1 1 16 0z M12 7a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
  medal: "M12 2a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M8 15l-2 7 5-2 1-4 M16 15l2 7-5-2-1-4",
  checkbox: "M20 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h10 M7 11l4 4L21 5",
  photo: "M4 4h16a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z M7 9h.01 M3 17l5-5 4 4 4-6 5 5",
 star: "M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z", euro: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M15.5 9a4 4 0 1 0 0 6 M7.5 11h5.5 M7.5 13h5.5", clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 7v5l3 2", lock: "M6 11h12a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1z M8 11V8a4 4 0 0 1 8 0v3", eye: "M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z", spark: "M12 3l1.8 4.7a2 2 0 0 0 1.2 1.2l4.7 1.8-4.7 1.8a2 2 0 0 0-1.2 1.2L12 18.4l-1.8-4.7a2 2 0 0 0-1.2-1.2l-4.7-1.8L9 8.9a2 2 0 0 0 1.2-1.2z M19 16v4 M17 18h4", camera: "M4 8.5A1.5 1.5 0 0 1 5.5 7h1.6a1.5 1.5 0 0 0 1.25-.67l.8-1.2a1.5 1.5 0 0 1 1.25-.63h3.2a1.5 1.5 0 0 1 1.25.67l.8 1.2A1.5 1.5 0 0 0 16.9 7h1.6A1.5 1.5 0 0 1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5z M12 16a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4z",
  file: "M7.5 3h6.2a1.5 1.5 0 0 1 1.06.44l3.3 3.3a1.5 1.5 0 0 1 .44 1.06v11.7A1.5 1.5 0 0 1 17 21H7.5A1.5 1.5 0 0 1 6 19.5v-15A1.5 1.5 0 0 1 7.5 3z M14 3.2V7a1 1 0 0 0 1 1h3.3", barcode: "M4 6v12 M7.5 6v12 M11 6v12 M13.5 6v12 M17 6v12 M20 6v12", cart: "M3 4h1.6a1 1 0 0 1 .98.8l2.2 10.4a1 1 0 0 0 .98.8h8.9a1 1 0 0 0 .97-.76L20.4 8H6.3 M9.5 21a1 1 0 1 0 0-2 1 1 0 0 0 0 2z M17 21a1 1 0 1 0 0-2 1 1 0 0 0 0 2z",
  copy: "M10 8h8.5A1.5 1.5 0 0 1 20 9.5v9a1.5 1.5 0 0 1-1.5 1.5H10a1.5 1.5 0 0 1-1.5-1.5v-9A1.5 1.5 0 0 1 10 8z M15.5 8V5.5A1.5 1.5 0 0 0 14 4H5.5A1.5 1.5 0 0 0 4 5.5V14a1.5 1.5 0 0 0 1.5 1.5h3", edit: "M4 20l1-4.2L16.2 4.6a1.6 1.6 0 0 1 2.26 0l.94.94a1.6 1.6 0 0 1 0 2.26L8.2 19z M14.5 6.3l3.2 3.2", x: "M6 6l12 12 M18 6L6 18", plus: "M12 5v14 M5 12h14", minus: "M5 12h14", down: "M12 5v14 M6 13l6 6 6-6", up: "M12 19V5 M6 11l6-6 6 6",
  trash: "M4.5 7h15 M9.5 7V5a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v2 M6.5 7l.8 11.6A1.5 1.5 0 0 0 8.8 20h6.4a1.5 1.5 0 0 0 1.5-1.4L17.5 7 M10 11v5 M14 11v5", back: "M15 5l-7 7 7 7", forward: "M9 5l7 7-7 7", scan: "M4 10.6a1.5 1.5 0 0 1 .56-1.17l6.5-5.2a1.5 1.5 0 0 1 1.88 0l6.5 5.2A1.5 1.5 0 0 1 20 10.6v7.9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18.5z M9.5 20v-5.5a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1V20",
  stock: "M12 3.3l7.2 4.1a1 1 0 0 1 .5.87v7.46a1 1 0 0 1-.5.87L12 20.7l-7.2-4.1a1 1 0 0 1-.5-.87V8.27a1 1 0 0 1 .5-.87z M4.6 7.9L12 12.1l7.4-4.2 M12 12.1v8.4", shop: "M3 4h1.6a1 1 0 0 1 .98.8l2.2 10.4a1 1 0 0 0 .98.8h8.9a1 1 0 0 0 .97-.76L20.4 8H6.3 M9.5 21a1 1 0 1 0 0-2 1 1 0 0 0 0 2z M17 21a1 1 0 1 0 0-2 1 1 0 0 0 0 2z", calendar: "M5.5 5.5h13A1.5 1.5 0 0 1 20 7v11.5a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18.5V7a1.5 1.5 0 0 1 1.5-1.5z M4 10h16 M8 3.5v4 M16 3.5v4", more: "M5 7h14 M5 12h14 M5 17h9", info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 11v5 M12 8h.01", flag: "M6 21V4 M6 5h11l-2 4 2 4H6", filter: "M4 7h16 M7 12h10 M10 17h4",
  chart: "M4 20h16 M7 20v-7 M12 20V5 M17 20V10", receipt: "M6.5 3.5h11a.5.5 0 0 1 .5.5v16.5l-3-1.8-3 1.8-3-1.8-3 1.8V4a.5.5 0 0 1 .5-.5z M9 8.5h6 M9 12.5h6", names: "M4 6h16 M4 12h10 M4 18h7 M16 16l3 3 3-6",
  palette: "M12 3a9 9 0 1 0 0 18c1.5 0 2-1 2-2s-1-1.5-1-2.5 1-1.5 2-1.5h2a4 4 0 0 0 4-4c0-4.5-4-7.5-9-7.5z M7.5 12h.01 M9.5 8h.01 M14.5 8h.01",
  railBack: "M16 5l-8 7 8 7",
  fullscreen: "M9 3H3v6m12-6h6v6M3 15v6h6m12-6v6h-6",
  people: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M2 21v-1a7 7 0 0 1 14 0v1 M16 3.5a4 4 0 0 1 0 7 M18 14a7 7 0 0 1 4 6v1", bell: "M6 16.5v-5a6 6 0 1 1 12 0v5l1.6 1.8a.4.4 0 0 1-.3.7H4.7a.4.4 0 0 1-.3-.7z M10 21.5h4",
  cpu: "M8.5 7h7A1.5 1.5 0 0 1 17 8.5v7a1.5 1.5 0 0 1-1.5 1.5h-7A1.5 1.5 0 0 1 7 15.5v-7A1.5 1.5 0 0 1 8.5 7z M10 3.5V7 M14 3.5V7 M10 17v3.5 M14 17v3.5 M3.5 10H7 M3.5 14H7 M17 10h3.5 M17 14h3.5", data: "M4 6c0-2 16-2 16 0v12c0 2-16 2-16 0z M4 6c0 2 16 2 16 0 M4 12c0 2 16 2 16 0",
  server: "M5 4h14a1 1 0 0 1 1 1v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z M5 13h14a1 1 0 0 1 1 1v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1v-5a1 1 0 0 1 1-1z M8 7.5h.01 M8 16.5h.01",
  settings: "M4 7h9 M17 7h3 M4 17h3 M11 17h9 M15 9.2a2.2 2.2 0 1 0 0-4.4 2.2 2.2 0 0 0 0 4.4z M9 19.2a2.2 2.2 0 1 0 0-4.4 2.2 2.2 0 0 0 0 4.4z",
  wifi: "M4 9.5a12 12 0 0 1 16 0 M7 13a7.5 7.5 0 0 1 10 0 M10 16.4a3 3 0 0 1 4 0 M12 19.5h.01",
  follow: "M5 5v5a4 4 0 0 0 4 4h10 M15 10l4 4-4 4",
  unfold: "M6 9.5l6 6 6-6", fold: "M6 14.5l6-6 6 6",  // a row that opens in its place; the arrows with a shaft are a direction
  dots: "M6 12h.01 M12 12h.01 M18 12h.01",
  bellOff: "M6 16.5v-5a6 6 0 0 1 9.5-4.9 M18 10.5v6l1.6 1.8a.4.4 0 0 1-.3.7H7.5 M10 21.5h4 M4 4l16 16",
  grip: "M9 6h.01 M15 6h.01 M9 12h.01 M15 12h.01 M9 18h.01 M15 18h.01",
  globe: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M3.5 12h17 M12 3c2.4 2.5 3.5 5.5 3.5 9s-1.1 6.5-3.5 9 M12 3c-2.4 2.5-3.5 5.5-3.5 9s1.1 6.5 3.5 9",
  phone: "M8 3h8a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z M12 18h.01",
  check: "M4 12l5 5L20 6", search: "M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13z M15.3 15.3L20 20", translate: "M3 5h9 M7.5 3v2 M5 9c1.5 2.5 3.5 4.5 6 5.5 M10.5 5c-1 4-3.5 7.5-7 9.5 M12 21l4.5-10 4.5 10 M13.5 17.5h6", bin: "M4.5 7h15 M9.5 7V5a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v2 M6.5 7l.8 11.6A1.5 1.5 0 0 0 8.8 20h6.4a1.5 1.5 0 0 0 1.5-1.4L17.5 7 M10 11v5 M14 11v5", child: "M12 8a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M6 12l6-2 6 2 M12 10v6 M8 22l4-6 4 6", repeat: "M17 2l4 4-4 4 M3 11V9a3 3 0 0 1 3-3h15 M7 22l-4-4 4-4 M21 13v2a3 3 0 0 1-3 3H3", tag: "M3.5 11.6V5A1.5 1.5 0 0 1 5 3.5h6.6a1.5 1.5 0 0 1 1.06.44l7.4 7.4a1.5 1.5 0 0 1 0 2.12l-6.6 6.6a1.5 1.5 0 0 1-2.12 0l-7.4-7.4a1.5 1.5 0 0 1-.44-1.06z M8 8h.01" };
export function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("class", "ico ico-" + name); svg.setAttribute("aria-hidden", "true");
  path.setAttribute("d", ICONS[name]); svg.append(path);
  return svg;
}
// A star beside a number, drawn like every other sign, and said aloud (VD-29).
export const starMark = () => el("span", { class: "star-mark", role: "img", "aria-label": t("ui_reward_effect_stars") }, icon("star"));
// The medal beside "Little wins": gold in every theme, as all that a child earned.
export const medalMark = () => el("span", { class: "medal-mark", "aria-hidden": "true" }, icon("medal"));
// What each button does, for the screens with the most of them. Icons match the buttons on that screen.
export const LEGENDS = {
  data: { rows: [["copy", "leg_data_backup", "download_backup"], ["data", "leg_data_storage", "legn_data_storage"]] },
  photos: { rows: [["file", "leg_photo_upload", "photo_upload"], ["check", "leg_photo_select", "photo_select_all"], ["plus", "leg_photo_albums", "photo_new_album"], ["filter", "leg_photo_sort", "photo_sort"], ["eye", "leg_photo_saver", "photo_preview"], ["more", "leg_photo_manage", "photo_delete_all"]] },
  home: { rows: [["plus", "leg_schedule_add", "ui_add"], ["camera", "leg_home_photo", "ui_scan_receipt"], ["spark", "leg_home_ask", "ask_send"], ["dots", "leg_home_more", "con_more"]] },
  stats: { rows: [[{ text: "stat_section" }, "leg_stats_section", "stat_section"], ["filter", "leg_stats_filter", "filter"], ["forward", "leg_stats_tap", "legn_stats_tap"]] },
  pricecheck: { rows: [[{ text: "purchases" }, "leg_tab_purchases", "purchases"], ["filter", "leg_pc_filter", "filter"], ["forward", "leg_pc_tap", "legn_pc_tap"], [{ text: "mk_same" }, "leg_mk_same", "mk_same"]] },
  products: { rows: [[{ text: "names_tab" }, "leg_tab_names", "names_tab"], ["filter", "leg_prod_filter", "filter"], ["edit", "leg_prod_edit", "edit"]] },
  market: { rows: [["file", "leg_mk_file", "mk_choose"], ["copy", "leg_mk_get", "phone_copy"], [{ text: "mk_undo" }, "leg_mk_undo", "mk_undo"], [{ text: "mk_remove" }, "leg_mk_remove", "mk_remove"], ["chart", "leg_mk_compare", "mk_compare"],
    [{ text: "mk_same" }, "leg_mk_same", "mk_same"], ["filter", "leg_mk_filter", "filter"], ["edit", "leg_mk_edit", "mk_edit"]] },
  purchases: { rows: [[{ text: "pc_tab" }, "leg_tab_pc", "pc_tab"], ["filter", "leg_buy_filter", "filter"], ["receipt", "leg_buy_receipts", "buy_receipts"], ["edit", "leg_buy_correct", "correct_receipt"],
    ["clock", "leg_buy_warranty", "con_warranty_add"]] },
  kids: { rows: [["camera", "leg_kid_photo", "kid_photo_btn"], ["plus", "leg_kid_own", "kid_own_btn"], ["file", "leg_kid_import", "imp_kid_btn"], ["dots", "leg_kid_more", "con_more"]] },
  routines: { rows: [["plus", "leg_rt_add", "add_routine"], ["back", "leg_rt_days", "earlier"], ["check", "leg_rt_tick", "done"], ["grip", "leg_rt_drag", "drag_hint"], ["dots", "leg_rt_more", "con_more"]] },
  waste: { rows: [["settings", "leg_waste_bins", "waste_settings"], ["plus", "leg_waste_add", "add"], ["dots", "leg_waste_more", "con_more"], ["spark", "leg_waste_check", "waste_check"],
    ["check", "leg_waste_save", "waste_save"]] },
  contracts: { rows: [["filter", "leg_con_filter", "filter"], ["plus", "leg_con_add", "add"], ["edit", "leg_con_edit", "edit"], [{ text: "con_price" }, "leg_con_price", "con_price"],
    [{ text: "con_cancelled" }, "leg_con_cancelled", "con_cancelled"], [{ text: "con_more" }, "leg_con_more", "con_more"], ["chart", "leg_con_year", "con_year"]], foot: "leg_con_foot" },
  calendar: { rows: [["plus", "leg_schedule_add", "ui_add"], ["check", "leg_cal_tick", "done"], ["repeat", "leg_cal_later", "repeats"], ["phone", "leg_cal_feed", "feed_mine"]] },
  imports: { rows: [["file", "leg_imp_file", "legn_imp_file"], [{ text: "imp_c_both" }, "leg_imp_both", "imp_c_both"], [{ text: "imp_c_reminder" }, "leg_imp_reminder", "imp_c_reminder"],
    [{ text: "imp_c_skip" }, "leg_imp_skip", "imp_c_skip"], [{ text: "imp_save" }, "leg_imp_save", "imp_save"]], foot: "leg_imp_foot" },
  stock: { rows: [["barcode", "leg_scan", "legn_scan"], ["file", "leg_photo", "legn_photo"], ["plus", "leg_add", "legn_add"], ["dots", "leg_stock_more", "con_more"], ["minus", "leg_down", "legn_less"], ["plus", "leg_up", "legn_more"]], foot: "leg_stock_foot",
    tips: ["tip_stock_name", "tip_stock_one", "tip_stock_split", "tip_stock_link"] },
  names: { rows: [[{ text: "products" }, "leg_tab_products", "products"], [{ text: "names_f_all" }, "leg_names_all", "names_f_all"], [{ text: "names_f_same" }, "leg_names_same", "names_f_same"], [{ text: "names_f_unused" }, "leg_names_unused", "names_f_unused"], ["info", "leg_names_printed", "on_receipt"], ["translate", "leg_names_suggest", "legn_translate"],
    [{ idea: "check" }, "leg_names_take", "legn_take"], [{ idea: "x" }, "leg_names_turn_down", "legn_turn_down"], ["trash", "leg_names_remove", "legn_remove_tr"]] },
  models: { rows: [[{ text: "install" }, "leg_m_install", "install"], [{ text: "use_model" }, "leg_m_use", "use_model"], [{ text: "free_memory" }, "leg_m_free", "free_memory"],
    [{ text: "remove_model" }, "leg_m_remove", "remove_model"], [{ text: "ai_check" }, "leg_m_check", "ai_check"], [{ text: "ai_find" }, "leg_m_find", "ai_find"],
    [{ text: "ai3_test" }, "leg_m_test", "ai3_test"]] },
  online: { rows: [[{ text: "needs_internet" }, "leg_online_net", "needs_internet"], [{ text: "switch_name" }, "leg_online_on", "switch_name"], [{ text: "online_check" }, "leg_online_check", "online_check"]] },
  reminders: { rows: [[{ text: "push_phone_btn" }, "leg_push_phone", "push_phone_btn"], [{ text: "push_test" }, "leg_push_test", "push_test"], [{ text: "push_phone_off" }, "leg_push_off", "push_phone_off"]] },
  training: { rows: [[{ text: "extra_on_btn" }, "leg_training_on", "extra_on_btn"], ["trash", "leg_training_delete", "training_delete"]] },
  extras: { rows: [[{ text: "switch_name" }, "leg_extra_on", "switch_name"],
    ["copy", "leg_ha_copy", "setup_copy"], [{ text: "ha_new_token" }, "leg_ha_token", "ha_new_token"]] },
  shop: { rows: [["cart", "leg_make", "legn_fill"], ["copy", "leg_copy", "legn_copy"], ["minus", "leg_less", "legn_less"], ["plus", "leg_more", "legn_more"], ["dots", "leg_remove", "con_more"], ["plus", "leg_shop_add", "legn_add_item"]], foot: "leg_shop_foot" },
};
// Every popup dismisses on an outside tap or Escape. Dismissal resolves as Cancel (null). Once something in it was
// changed, it asks first (UX-01, unsaved.js).
// Consume the wake/dismiss click; dragging from inside a dialog onto its backdrop is not an outside tap.
let modalTitles = 0;  // so two boxes open at once never share an id
export function modal(build, labelId = null) {
  return new Promise((done) => {
    const box = el("dialog", { class: "legend-box", "aria-labelledby": labelId, "data-keep": "" });
    let settled = false, startedOutside = null, asking = false;
    const finish = (value) => {
      if (settled) return;
      settled = true;
      box.close(); box.remove(); letBack(); done(value);
    };
    const dismiss = () => {
      if (settled || asking) return;
      if (!changedIn(box)) return finish(null);
      asking = true;
      leaveSure().then((ok) => { asking = false; if (ok) finish(null); });
    };
    const isOutside = (e) => {
      if (e.target !== box) return false;
      const r = box.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    box.addEventListener("cancel", (e) => { e.preventDefault(); dismiss(); });
    // A browser may close a box on a second Escape whatever the page says: with something typed in it, it opens again.
    // It may close the question over it in the same breath. A box opened again lies on top, so a question still open
    // would be stuck under it: it goes, which means Keep editing.
    box.addEventListener("close", () => {
      if (settled || !changedIn(box)) return dismiss();
      box.showModal();
      if (!asking) return dismiss();
      for (const over of document.querySelectorAll("dialog[open]")) if (box.compareDocumentPosition(over) & 4) over.close();
    });
    box.addEventListener("pointerdown", (e) => { startedOutside = isOutside(e); });
    box.addEventListener("pointercancel", () => { startedOutside = false; });
    box.addEventListener("click", (e) => {
      if (startedOutside !== false && isOutside(e)) {
        e.preventDefault(); e.stopPropagation(); dismiss();
      }
      startedOutside = null;
    });
    box.append(...build(finish).filter(Boolean));
    // A box with no name is announced as "dialog" and nothing else. Nearly every box here opens with its own
    // heading, so that heading becomes the name unless the caller gave one: the box says what it is without
    // 35 call sites having to remember. A box with no heading (a plain question) is named by its own words.
    if (!labelId) {
      const head = box.querySelector("h1, h2, h3, h4");
      if (head) { head.id ||= "modal-title-" + (modalTitles += 1); box.setAttribute("aria-labelledby", head.id); }
      else {
        // The words of the box itself, not of its buttons: a screen reader reads those as buttons straight after,
        // and "Remove this from the calendar? Cancel Yes" as a name is worse than no name at all. The buttons are
        // taken out of a copy, so the box the family sees and taps is untouched.
        const copy = box.cloneNode(true);
        copy.querySelectorAll("button, a").forEach((b) => b.remove());
        const said = copy.textContent.trim().replace(/\s+/g, " ");
        if (said) box.setAttribute("aria-label", said.slice(0, 120));
      }
    }
    document.body.append(box);
    box.showModal();
  });
}
// One filter bar for every list (#1): the list's own search box and one Filter button whose sheet holds every choice,
// group by group, so the page itself stays calm. A choice that differs from the start shows as a chip with ✕ to undo it,
// and the button counts them. Nothing changes until Done; Reset puts every group back to its start; a tap beside the
// sheet closes it without changing anything.
//   groups: [{ key, title, options: [[value, label]], value, start }]      apply(picks): the page saves the picks and draws itself again.
//   after: buttons that sit on the search row after Filter (Shop's +); extra: a link under it (Stock's Select).
export function filterBar({ search = null, groups = [], apply, extra = null, after = null }) {
  const label = (g, v) => (g.options.find(([x]) => x === v) || [v, v])[1];
  const changed = groups.filter((g) => g.value !== g.start);
  const now = () => Object.fromEntries(groups.map((g) => [g.key, g.value]));
  const sheet = () => modal((finish) => {
    const picks = now(), body = el("div", { "data-keep": "off" });  // choices, not typing: a tap beside the sheet just closes it
    const draw = () => body.replaceChildren(...groups.map((g) => el("div", { class: "sheet-group" }, el("div", { class: "small bold" }, g.title),
      el("div", { class: "row wrap filter-chips" }, g.options.map(([v, text]) => el("button", { type: "button", class: "chip is-place" + (picks[g.key] === v ? " on" : ""),
        "aria-pressed": String(picks[g.key] === v), onclick: () => { picks[g.key] = v; draw(); } }, text))))));
    draw();
    return [el("h3", {}, t("filter")), body, el("div", { class: "row gap" },
      el("button", { class: "secondary grow", type: "button", onclick: () => { for (const g of groups) picks[g.key] = g.start; draw(); } }, t("filter_reset")),
      el("button", { class: "primary grow", type: "button", onclick: () => { finish(true); apply(picks); } }, t("filter_done")))];
  });
  const button = groups.length > 0 && el("button", { class: "secondary filter-btn" + (changed.length ? " on" : ""), type: "button", onclick: sheet },
    icon("filter"), t("filter") + (changed.length ? ` · ${changed.length}` : ""));
  return el("div", { class: "filter-bar" },
    el("div", { class: "row filter-top" + (search ? "" : " alone") }, search, button, after),
    (changed.length > 0 || extra) && el("div", { class: "row wrap filter-chips" },
      ...changed.map((g) => el("button", { type: "button", class: "chip is-place on", "aria-label": `${t("remove")}: ${label(g, g.value)}`, onclick: () => apply({ ...now(), [g.key]: g.start }) }, label(g, g.value), icon("x"))),
      extra));
}
// Which kind of device this is, for steps that differ: a text never speaks of an iPhone to somebody who holds another device (Hadi, 25 Dec 2026).
export const onIphone = () => /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
export const onAndroid = () => /Android/.test(navigator.userAgent);
export const deviceKind = () => (onIphone() ? "iphone" : onAndroid() ? "android" : "computer");
// A small ⓘ beside a heading: the long explanation opens in a sheet, so the page itself stays short and calm.
export const infoTip = (title, body) => el("button", { class: "mini info-tip", type: "button", "aria-label": `${t("info_title")}: ${title}`,
  onclick: () => modal((finish) => [el("h3", { class: "row" }, icon("info"), title), ...body().flat().filter(Boolean), el("button", { class: "secondary wide", onclick: () => finish(null) }, t("close"))]) }, icon("info"));
export const titleRow = (tag, title, ...after) => el("div", { class: "title-row" }, el(tag, { class: tag === "h3" ? "grow" : "bold grow" }, title, ...after.slice(0, -1)), after[after.length - 1]);
// A list with nothing in it (UX-03): a picture, one sentence and, when there is something the person may do about it,
// one button. action: [words, what the tap does], a button of its own, or false for someone who may only look.
export const emptyState = (name, text, action = null) => el("div", { class: "empty-state" }, el("span", { class: "empty-icon", "aria-hidden": "true" }, icon(name)),
  el("p", {}, text), Array.isArray(action) ? el("button", { class: "primary", type: "button", onclick: action[1] }, action[0]) : action);
// The words of a row, which open it for changing on a tap (UX-06); for whoever may only look they are plain words. What stands in it are spans.
// A row opens or closes in its place: it stays where the finger is. Closed from its far end, it comes back into sight below the top bar,
// which may itself have scrolled away with the page.
export function holdPlace(row, change) {
  const top = row.getBoundingClientRect().top;
  change();
  const under = Math.max(0, $("title")?.closest("header")?.getBoundingClientRect().bottom || 0);
  window.scrollBy(0, row.getBoundingClientRect().top - Math.max(top, under + 8));
}
export const rowOpen = (cls, open, ...words) => (open ? el("button", { class: `row-open ${cls}`, type: "button", onclick: open }, ...words) : el("div", { class: `row-open ${cls}` }, ...words));
// One ⋯ on a row for what is done to it now and then, so a row shows one button and not four (UX-06, UX-16, UX-28).
// items: [picture, words, what it does, true when something goes away]; false ones are left out. Nothing left: no button.
export function rowMenu(name, items) {
  const list = items.filter(Boolean);
  if (!list.length) return null;
  return el("button", { class: "mini row-menu", type: "button", "aria-label": `${t("con_more")}: ${name}`, title: t("con_more"), "aria-haspopup": "dialog",
    onclick: async (e) => {
      e.stopPropagation();  // a row that opens on a tap stays shut
      await openMenu(name, list);
    } }, icon("dots"));
}
// The sheet behind ⋯ and behind +. A fifth entry, the kinds of file, makes it a photo or file for the AI to read: a real input under the finger, because a
// click made by a script left the choice shut on some phones. With the AI off the tap says so instead.
async function openMenu(name, list) {
  const at = await modal((finish) => [el("h3", {}, name), el("div", { class: "row-menu-list" }, list.map(([picture, words, , danger, files], i) => files
    ? el("label", { class: "row-menu-act filebtn-wrap", "data-needs-ai": "" }, icon(picture), el("span", { class: "grow" }, words),
      el("input", { type: "file", accept: files, "aria-label": words, onchange: (e) => { const file = e.target.files[0]; if (file) { finish(null); list[i][2](file); } } }))
    : el("button", { type: "button", class: "row-menu-act" + (danger ? " bad" : ""), onclick: () => finish(i) }, icon(picture), el("span", { class: "grow" }, words)))),
  el("button", { class: "secondary wide", type: "button", onclick: () => finish(null) }, t("close"))]);
  if (Number.isInteger(at)) list[at][2]();
}
// The + of a page (UX-39, UX-43, UX-44): one button, and what can be added stands behind it, with items as in rowMenu.
export function plusMenu(key, items) {
  const list = items.filter(Boolean);
  return list.length > 0 && el("button", { class: "primary add-btn", type: "button", "aria-label": t(key), title: t(key), "aria-haspopup": "dialog", onclick: () => openMenu(t(key), list) }, icon("plus"));
}
// Putting a row in another place without dragging it: the four moves, for its ⋯ (UX-37). move(to) puts it at that place.
export const orderMoves = (at, count, move) => [at > 0 && ["top", t("order_top"), () => move(0)], at > 0 && ["up", t("order_up"), () => move(at - 1)],
  at < count - 1 && ["down", t("order_down"), () => move(at + 1)], at < count - 1 && ["bottom", t("order_bottom"), () => move(count - 1)]];
// A question before something happens (UX-05): the question itself is the title, what follows from it stands below, and
// the button says what it does ("Delete"), never "Yes"; red when something goes away. The text is one sentence or
// more: the question is found in it, so no text needs a second key.
export function questionParts(text) {
  const first = /^(.*?[?\u061f])\s+(\S.*)$/s.exec(text);
  if (first) return [first[1], first[2]];
  const last = /^(.*[.!])\s+(\S[^.!]*[?\u061f])$/s.exec(text);
  return last ? [last[2], last[1]] : [text, ""];
}
export const sure = (text, { yes, no = t("cancel"), danger = false }) => modal((finish) => {
  const [title, more] = questionParts(text);
  return [el("h3", {}, title), more && el("p", {}, more), el("div", { class: "row gap sure-acts" }, el("button", { class: "secondary grow", type: "button", onclick: () => finish(false) }, no),
    el("button", { class: (danger ? "danger" : "primary") + " grow", type: "button", onclick: () => finish(true) }, yes))];
});
export const askAmount = (text, most) => modal((finish) => {
  const input = el("input", { value: "1", inputmode: "decimal", "aria-label": text, oninput: (e) => oneSeparator(e.target) });
  const go_on = () => { const n = parseFloat(input.value.replace(",", ".")); if (n > 0) finish(Math.min(n, most)); };
  return [el("label", {}, text, input), el("div", { class: "row gap" }, el("button", { class: "secondary grow", "data-leaves": "", onclick: () => finish(null) }, t("cancel")), el("button", { class: "primary grow", onclick: go_on }, t("save_item")))];
});
// A PIN box with an eye to show what was typed: personal PINs (P1) are typed rarely, so seeing them avoids mistakes.
export function pinBox(label, attrs = {}, show = "pin_show") {
  const input = el("input", { type: "password", inputmode: "numeric", pattern: "[0-9]*", maxlength: 8, autocomplete: "off", "aria-label": label, ...attrs });
  const eye = el("button", { type: "button", class: "mini pin-eye", "aria-label": t(show), "aria-pressed": "false",
    onclick: () => { const shown = input.type === "password"; input.type = shown ? "text" : "password"; eye.setAttribute("aria-pressed", String(shown)); } }, icon("eye"));
  return { input, field: el("label", {}, label, el("span", { class: "pin-field" }, input, eye)) };
}
// Choosing a person who has a PIN (P1): asked once per device, then it stays signed in for 30 days. Resolves true once in.
export const askPersonPin = (p) => modal((finish) => {
  const { input, field } = pinBox(t("pin"));
  const note = el("p", { class: "small", role: "status" }, t("pin_ask_hint", { n: p.name }));
  const stay = el("input", { type: "checkbox", checked: true, "data-keep": "off" });
  const enter = async () => {
    let res;
    try { res = await fetch("/api/session", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ person_id: p.id, pin: input.value, stay: stay.checked, endpoint: (await pushHere())?.endpoint }) }); }
    catch { note.textContent = t("err_network"); return; }
    if (res.ok) return finish(true);
    let code = "other"; try { code = (await res.json()).detail; } catch { /* keep other */ }
    const wait = /^pin_wait_(\d+)$/.exec(code);
    note.textContent = wait ? (+wait[1] >= 120 ? counted("pin_wait_min", Math.ceil(wait[1] / 60)) : counted("pin_wait", +wait[1])) : t(code === "wrong_pin" ? "pin_wrong" : code === "disk_full" ? "err_disk_full" : "err_other");
    input.value = ""; input.focus();
  };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") enter(); });
  setTimeout(() => input.focus(), 50);
  return [el("h3", { class: "row" }, icon("lock"), t("pin_for", { n: p.name })), field,
    el("label", { class: "tick mk-opt" }, stay, el("span", {}, t("pin_stay"), el("span", { class: "tag block" }, t("pin_stay_hint")))), note,
    el("div", { class: "row gap" }, el("button", { class: "secondary grow", onclick: () => finish(false) }, t("cancel")), el("button", { class: "primary grow", onclick: enter }, t("pin_unlock")))];
});
// An AI job (Q3): the AI reads one thing at a time, so a second phone's job waits. The page sends a ticket with the
// job and, while it waits, asks where it is in the line: "Reading…" or "Waiting for another job…".
export function aiJob({ quiet = false, text = t("reading"), id = Math.random().toString(36).slice(2, 12) + Date.now().toString(36) } = {}) {  // quiet: say nothing while reading, only while waiting; text: what is read
  const line = el("div", { class: quiet ? "small" : "bold" }, quiet ? "" : text);
  const look = async () => {
    if (!line.isConnected) return;
    try {
      const r = await (await fetch(`/api/scan/status?job=${id}`)).json();
      line.textContent = r.ahead > 0 ? (r.ahead === 1 ? t("waiting_job") : counted("waiting_jobs", r.ahead)) : quiet ? "" : text;
    } catch { /* keep the last word */ }
    setTimeout(look, 2000);
  };
  setTimeout(look, 300);
  return { id, line, headers: { "x-yusri-job": id } };
}
// A download of the family's data: only admins get one (P1), signed in by this device's cookie like any other request.
export function pinLink(href, cls, text) {
  return isAdmin() ? el("a", { href, download: true }, el("button", { class: cls }, text)) : null;
}
// How a page moves to a place by itself: it glides, or jumps with less motion, whether the device or Yusri's own setting says so. A style sheet
// cannot stop a glide a script asks for.
export const glide = () => (document.documentElement.dataset.uiMotion === "reduced" || matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth");
const THEMES = { green: "#1f6f5c", blue: "#1d5fa8", purple: "#6b3fa0", rose: "#a8325a", orange: "#a84f12", burgundy: "#7b1e3a", slate: "#475569", teal: "#0e6b78", navy: "#1e3a8a", indigo: "#4a3fc4", magenta: "#962a88", red: "#b42318", brown: "#7a4a24", olive: "#55661a", gold: "#805a00", forest: "#2b6a2f", graphite: "#2e3238" };
// Burgundy until someone picks another colour. The logo in the browser tab, and the icon a phone puts on its home
// screen when Yusri is added there, take the chosen colour (an icon already on a home screen keeps the colour it was
// added with: phones don't redraw it).
const DEFAULT_THEME = "burgundy";
const lookTheme = () => (THEMES[store.get("theme")] ? store.get("theme") : DEFAULT_THEME);
export const logoSvg = (fill) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"><rect width="96" height="96" rx="26" fill="${fill}"/><path d="M20 46 L48 22 L76 46 M34 44 L48 60 L62 44 M48 60 L48 76" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/><circle cx="70" cy="70" r="7" fill="#f2a33a"/></svg>`;
export function applyLook() {  // kept on this device, so each phone can have its own
  const theme = lookTheme(), mode = store.get("mode") || "auto", root = document.documentElement;
  root.dataset.theme = theme;
  if (mode === "auto") delete root.dataset.mode; else root.dataset.mode = mode;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", THEMES[theme]);
  document.querySelector('link[rel="icon"]')?.setAttribute("href", "data:image/svg+xml," + encodeURIComponent(logoSvg(THEMES[theme])));
  document.querySelector('link[rel="apple-touch-icon"]')?.setAttribute("href", `icons/${theme}/180.png`);
  document.querySelector('link[rel="manifest"]')?.setAttribute("href", `manifest/${theme}.webmanifest`);
  if (typeof applyAppearance === "function") applyAppearance();
  if (typeof fitRail === "function") requestAnimationFrame(fitRail);  // a new font or text size needs another width
}
// The icons a person may show on the sign-in page instead of their first letter, in groups for the picker. Flat, it is
// the same list as routes/pin.py ICONS (a test checks).
const PERSON_ICON_GROUPS = [
  ["faces", ["👶", "🧒", "👧", "👦", "😊", "😎", "🤓", "🥳", "😺", "🤠", "🤖", "👻", "🦸"]],
  ["animals", ["🦁", "🐱", "🐶", "🦊", "🐼", "🐸", "🐵", "🦄", "🐢", "🐰", "🐻", "🐨", "🐯", "🐮", "🐷", "🐴", "🦒", "🐘", "🦔", "🐿️", "🐭", "🐹", "🐺", "🐑", "🐐", "🦓", "🦘", "🦥", "🦦", "🦖", "🦕", "🐊", "🦭", "🐙", "🐬", "🐳", "🦈", "🐠", "🦀", "🐌", "🐝", "🦋", "🐞"]],
  ["birds", ["🐤", "🐥", "🐣", "🐦", "🦜", "🦆", "🦢", "🦩", "🐓", "🐧", "🦉"]],
  ["travel", ["🚗", "🚕", "🚙", "🚌", "🚓", "🚑", "🚒", "🏎️", "🚜", "🚂", "🚁", "✈️", "🚀", "🛸", "⛵", "🚲", "🛵", "🏍️"]],
  ["nature", ["🌸", "🌻", "🌵", "🌴", "🍀", "🍄", "🌊", "🔥", "❄️", "☀️", "🌈", "🌙", "⭐", "🌟", "☁️", "🌍", "🪐"]],
  ["food", ["🍎", "🍓", "🍉", "🍌", "🍒", "🍋", "🥑", "🍕", "🍔", "🥨", "🍿", "🍦", "🍩", "🧁", "🍪"]],
  ["fun", ["⚽", "🏀", "⚾", "🎾", "🏐", "🏈", "⛸️", "🎨", "🎵", "🎸", "🎹", "🥁", "🎤", "📷", "🎮", "🎲", "🧩", "🎯", "📚", "🏆", "🎈"]],
  ["symbols", ["❤️", "💙", "💚", "💎", "⚡", "👑", "🏰"]]];
const PERSON_ICONS = PERSON_ICON_GROUPS.flatMap(([, icons]) => icons);
// A person on the sign-in page: their icon or first letter, in the colour they chose under Look (else their calendar colour).
export const personColour = (p) => THEMES[p.theme] || colour(p.id);
export const personMark = (p) => p.icon || p.name.trim().charAt(0).toUpperCase();
// The colour and icon follow the person to every phone: saved on their profile, not only on this device.
async function saveLook(change) {
  if (!person) return;
  try { const r = await putJson(`/api/people/${person.id}/look`, { by: person.id, icon: person.icon ?? null, ...change }); Object.assign(person, r); } catch (e) { problem(e); }
}
// A choice that folds away (#10): the card shows what is chosen now, and the arrow opens every option. Picking one
// saves it and folds the card again, so My profile stays short and the PIN card sits close to the top.
function foldPicker(current, label, options) {
  const box = el("div", { class: "fold-options", hidden: true });
  const head = el("button", { type: "button", class: "fold-head", "aria-expanded": "false", onclick: () => {
    box.hidden = !box.hidden; head.setAttribute("aria-expanded", String(!box.hidden));
    if (!box.hidden) box.replaceChildren(...options(() => { box.hidden = true; head.setAttribute("aria-expanded", "false"); }));
  } }, current, el("span", { class: "grow" }, label), icon("unfold"));
  return [head, box];
}
export function iconCard() {
  if (!person) return null;
  const card = el("div", { class: "card profile-setting-card" });
  const draw = () => {
    const mark = (icon) => icon || person.name.trim().charAt(0).toUpperCase();
    const choice = (icon, done) => el("button", { type: "button", class: "chip icon-choice", "aria-pressed": String((person.icon || null) === icon), "aria-label": icon || t("icon_letter"),
      onclick: async () => { await saveLook({ icon }); done(); draw(); } }, mark(icon));
    card.replaceChildren(titleRow("h3",t("icon_title"),infoTip(t("icon_title"),()=>[el("p",{class:"small"},t("profile_icon_info"))])),
      ...foldPicker(el("span", { class: "fold-now icon-now" + (person.icon ? "" : " letter"), style: `--who:${personColour(person)}` }, mark(person.icon)), t(person.icon ? "icon_change" : "icon_letter_now"),
        (done) => [el("div", { class: "icon-choices" }, choice(null, done)),
          ...PERSON_ICON_GROUPS.map(([group, icons]) => el("div", { class: "icon-group" }, el("h4", {}, t("icon_group_" + group)), el("div", { class: "icon-choices" }, ...icons.map((i) => choice(i, done)))))]));
  };
  draw();
  return card;
}
export function lookCard() {
  const card = el("div", { class: "card profile-setting-card", "data-personal-look": "1" });
  const draw = () => {
    const now = lookTheme();
    card.replaceChildren(titleRow("h3",t("ui_personal_colour"),infoTip(t("ui_personal_colour"),()=>[el("p",{class:"small"},t("profile_identity_color_info"))])),
      ...foldPicker(el("span", { class: "swatch fold-now", style: `background:${THEMES[now]}` }), t("theme_" + now),
        (done) => [el("div", { class: "swatches" }, ...Object.entries(THEMES).map(([name, colour]) => el("button", { class: "swatch", type: "button", style: `background:${colour}`, "aria-label": t("theme_" + name), title: t("theme_" + name),
          "aria-pressed": String(now === name), onclick: () => { store.set("theme", name); applyLook(); saveLook({ theme: name }); done(); draw(); } })))]));
  };
  draw();
  return card;
}
export const store = { get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } keepPersonPref(k, v); } };
// Settings that belong to the signed-in person, not to this phone (Q8): each change also goes to the server, and signing
// in on any device brings them back, so every device shows the same. Kept here under the device's own key names; the
// server stores them by name (PREF_NAMES in household/routes/pin.py). Who is signed in, the photo screensaver, the side
// menu, unsent ticks and half-done scans stay with the device.
const PERSON_PREF_KEYS = { appearance: "appearance.v1.user.", homeHidden: "homeHidden:", homeOrder: "homeOrder:", homeRoutineColumnsV2: "homeRoutineColumnsV2:" };
const SHARED_PREF_KEYS = ["tabs", "order", "stockSort", "shopMarket"];
const ROUTINE_DAY_PREF = /^routine-order:\d{4}-\d{2}-\d{2}$/;
const prefName = (key) => {
  if (!person) return null;
  for (const [name, start] of Object.entries(PERSON_PREF_KEYS)) if (key === start + person.id) return name;
  return SHARED_PREF_KEYS.includes(key) || ROUTINE_DAY_PREF.test(key) ? key : null;
};
const prefKey = (name) => (PERSON_PREF_KEYS[name] ? PERSON_PREF_KEYS[name] + person.id : name);
export let prefsWaiting = {}, prefsTimer = null, prefsLoading = false;
function keepPersonPref(key, value) {
  const name = prefsLoading ? null : prefName(key);
  if (!name) return;
  prefsWaiting[name] = value; clearTimeout(prefsTimer);
  prefsTimer = setTimeout(sendPersonPrefs, 400);
}
export async function sendPersonPrefs() {
  if (!person || !Object.keys(prefsWaiting).length) return;
  const values = prefsWaiting; prefsWaiting = {};
  try { await putJson(`/api/people/${person.id}/prefs`, { values }); }
  catch (e) { prefsWaiting = { ...values, ...prefsWaiting }; if (e.message === "disk_full") problem(e); }  // no connection: sent with the next change
}
// On sign-in: the person's saved settings replace this device's copy. The first time, this device's own become theirs.
export async function loadPersonPrefs() {
  if (!person) return false;
  const who = person.id;
  let saved; try { saved = await api(`/api/people/${who}/prefs`); } catch { return false; }
  if (person?.id !== who || !saved || typeof saved !== "object") return false;
  if (!Object.keys(saved).length) {
    const mine = {};
    for (const name of [...Object.keys(PERSON_PREF_KEYS), ...SHARED_PREF_KEYS]) { const v = store.get(prefKey(name)); if (v !== null) mine[name] = v; }
    try { for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (ROUTINE_DAY_PREF.test(k)) mine[k] = localStorage.getItem(k); } } catch { /* private mode */ }
    if (Object.keys(mine).length) { prefsWaiting = { ...mine, ...prefsWaiting }; sendPersonPrefs(); }
    return false;
  }
  // What this device wrote before the person's own settings arrived (its defaults, as the page started) must not
  // overwrite them: the saved ones win, and only names the person has never saved are still sent.
  clearTimeout(prefsTimer);
  for (const name of Object.keys(saved)) delete prefsWaiting[name];
  if (Object.keys(prefsWaiting).length) prefsTimer = setTimeout(sendPersonPrefs, 400);
  let changed = false;
  prefsLoading = true;
  try { for (const [name, value] of Object.entries(saved)) if (typeof value === "string" && store.get(prefKey(name)) !== value) { store.set(prefKey(name), value); changed = true; } }
  finally { prefsLoading = false; }
  return changed;
}
export let home = { code: "EUR", symbol: "€", before: false, fixed: false, choices: [] }, namesEn = new Map(), namesDe = new Map();
// The two stored slots of a name (`en` and `de`) and what each language needs besides its words: its locale and its
// decimal sign. `de` is the slot of the home's local language, whichever it is (Hadi, 13 Dec 2026).
const LOCALES = { en: "en-GB", de: "de-DE", fr: "fr-FR", es: "es-ES", ar: "ar-u-nu-latn-ca-gregory" }, COMMA_LANGS = ["de", "fr", "es"];
// Languages written right to left: the page sets dir=rtl for them, and the style sheet uses start/end, not left/right.
export const RTL_LANGS = ["ar"];
export const LANG_NAMES = { en: "English", de: "Deutsch", fr: "Français", es: "Español", ar: "العربية" };
// The two languages of this home: its main one (the country's) and the second one names are translated into, both fixed
// when the home is created. otherLang is the one this person isn't reading now.
// A home that chose "None" has one language: no second box, no translation, no Names page.
export const oneLanguage = () => !!home.one_language;
export const homeLanguages = () => (home.main_language ? (home.one_language ? [home.main_language] : [home.main_language, home.second_language]) : ["en", "de"]);
export const otherLang = () => (oneLanguage() || lang === homeLanguages()[1] ? homeLanguages()[0] : homeLanguages()[1]);
// Fixed texts such as bin names keep two slots: English and "the other language".
export const slotOf = (l) => (l === "en" ? "en" : "de");
// A stored name has two slots too, and the home says which language each holds: with English in the home it keeps `en`.
export const nameSlot = (l) => (home.slot_languages?.en === l ? "en" : home.slot_languages?.de === l ? "de" : slotOf(l));
// The home's other language: the second for the main one, else the main one.
export const otherOf = (l) => (oneLanguage() ? l : l === homeLanguages()[0] ? homeLanguages()[1] : homeLanguages()[0]);
const otherSlot = (l) => (nameSlot(l) === "de" ? "en" : "de");
export const nameKey = () => "name_" + slotOf(lang);
export const localeTag = () => LOCALES[lang] || "en-GB";
export const decimalMark = () => (COMMA_LANGS.includes(lang) ? "," : ".");
export let shopEditing = null, shopTimer = null, person = null, lang = store.get("lang") || ["de", "fr", "es"].find((c) => navigator.language.startsWith(c)) || "en", tab = "scan", review = null, photoUrl = null;

// A number with decimals in a text reads as the person's language writes it: 1,5 in German, 1.5 in English (#4).
export const dec = (n) => (typeof n === "number" && !Number.isInteger(n) ? n.toLocaleString(localeTag(), { maximumFractionDigits: 2 }) : n);
export function t(key, vars = {}) { return (TEXT[lang]?.[key] || TEXT.en[key] || key).replace(/\{(\w+)\}/g, (_, k) => (k === "c" ? home.symbol : dec(vars[k]))); }
// "1 item", "6 items": the word follows the number, as each language has it; Arabic has a form of its own for one, two, a few and many.
// A whole sentence works the same way: its own form (`signed_out_n_two`) where a language has one, else the sentence itself.
export function counted(word, n, vars = { n }) {
  const form = new Intl.PluralRules(lang).select(n), has = (key) => key in (TEXT[lang] ?? {});
  if (!has(word)) return t(has(`n_${word}_${form}`) ? `n_${word}_${form}` : `n_${word}_other`, vars);
  const own = `${word}_${n !== 1 && form === "one" ? "other" : form}`;  // French says "one" for 0 too, and that sentence has a 1 in it
  return t(has(own) ? own : word, vars);
}
// Each person sees a name in their language. It's a change of display only: what's stored stays as typed or printed.
export function shown(name) {
  const key = String(name ?? "").toLowerCase(), side = nameSlot(lang), mine = side === "de" ? namesDe : namesEn, other = side === "de" ? namesEn : namesDe;
  return mine.get(key)?.[side] ?? other.get(key)?.[side] ?? name;
}
// How a name is written in one language: a receipt's names stay in the receipt's language, whatever the reader's.
export function inLanguage(name, language) {
  const key = String(name ?? "").toLowerCase(), row = namesDe.get(key) || namesEn.get(key);
  return row?.[nameSlot(language)] ?? name;
}
// The saved spelling in one language, or nothing while the name has no translation yet.
export function writtenIn(name, language) {
  const key = String(name ?? "").toLowerCase(), row = namesDe.get(key) || namesEn.get(key);
  return row ? row[nameSlot(language)] : "";
}
// How a name is written in the language this person isn't using.
export function writtenOther(name) {
  const key = String(name ?? "").toLowerCase(), row = (nameSlot(lang) === "de" ? namesDe : namesEn).get(key) || (nameSlot(lang) === "de" ? namesEn : namesDe).get(key);
  return row ? row[otherSlot(lang)] : "";
}
export async function loadNames() {
  const rows = await api("/api/names");
  namesEn = new Map(); namesDe = new Map();
  for (const r of rows) {
    if (!namesEn.has(r.en.toLowerCase())) namesEn.set(r.en.toLowerCase(), r);
    if (!namesDe.has(r.de.toLowerCase())) namesDe.set(r.de.toLowerCase(), r);
  }
  return rows;
}
export async function loadCurrency() {
  const c = await api("/api/settings/currency");
  home = { ...c, ...c.choices.find((x) => x.code === c.code) };
  // A language this home doesn't use: English if it has it, else its main one. A new home that isn't fixed yet has no
  // history to keep, so it takes its main language: a browser that remembered Arabic from an earlier home no longer
  // shows a German and Spanish home in Arabic (Hadi, 19 Dec 2026).
  if (!homeLanguages().includes(lang)) lang = home.language_fixed && homeLanguages().includes("en") ? "en" : homeLanguages()[0];
}
export const putJson = (path, body) => api(path, { method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
const NAMED = /^\/api\/(shopping$|additions$|ask\/confirm$|drafts\/)/;
export async function fillNames() {
  setSavedCache(null);
  try {
    // The family's own categories are filled in the same breath, so a new one reads in both languages too.
    const [r, c] = await Promise.all([api("/api/names/fill", { method: "POST" }),
      api("/api/categories/fill", { method: "POST" }).catch(() => ({ filled: 0 }))]);
    if (c.filled) await loadCategories();
    if (r.filled) await loadNames();
    if (!r.filled && !c.filled) return;
    if (["shop", "stock"].includes(tab) && !review && shopEditing === null && !document.activeElement?.matches("input, select, textarea")) go(tab);
  } catch { /* the names stay as they are until the next try */ }
}
export function el(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) { node.addEventListener(k.slice(2), v); if (k === "onclick") node.tapped = v; if (k === "onkeydown") node.ownKeys = true; }  // the top bar reuses a page's back link
    else if (k === "class") node.className = v;
    else if (v === true) node.setAttribute(k, "");
    else if (v !== false && v != null) { if (k === "value") node.value = v; else node.setAttribute(k, v); }
  }
  // Pictures load when they come near the screen and are decoded without holding up the page (Hadi, 4 Dec 2026).
  if (tag === "img") { if (!("loading" in attrs)) node.loading = "lazy"; if (!("decoding" in attrs)) node.decoding = "async"; }
  node.append(...kids.flat().filter((x) => x != null && x !== false));
  return node;
}
// A row given role="button" is reached by Tab and shows the ring, but the browser does not press it: unlike a real
// <button>, Enter and Space do nothing. Pressed here for all of them, so no page has to remember and no new list is
// built without it. Measured 9 December 2026: Products, Purchases, a receipt row and a Market entry all showed the
// ring and did nothing on Enter, while a mouse opened them. A row with its own onkeydown is left to it.
document.addEventListener("keydown", (e) => {
  const row = e.target;
  if ((e.key !== "Enter" && e.key !== " ") || row.ownKeys) return;
  if (row.getAttribute?.("role") !== "button" || !row.hasAttribute?.("tabindex")) return;
  e.preventDefault();  // Space would scroll the page instead
  // A real click event, dispatched: calling the node's own click method is banned here, because a scripted one
  // leaves a file picker shut on a phone. This way the handler also gets an event whose target is the row, as a tap does.
  row.dispatchEvent(new MouseEvent("click", { bubbles: true }));
});

// Typing in a search box redraws a long list once the typing pauses, not on every letter.
export function soon(fn, ms = 150) {
  let timer = 0;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
}
// What an amount is counted in: pieces (no unit) or a standard unit, picked from a list. A unit read from an older
// receipt that isn't in the list stays as its own choice, so nothing saved is lost.
const UNITS = ["", "g", "kg", "ml", "cl", "l"];
export function unitPicker(label, value, onvalue) {
  const have = plainUnit(value);
  const list = UNITS.includes(have) ? UNITS : [...UNITS, have];
  return el("label", {}, label, el("select", { "aria-label": label, onchange: (e) => onvalue(e.target.value) },
    list.map((u) => el("option", { value: u, selected: u === have }, u || t("unit_piece")))));
}
// Number boxes (prices, amounts) take one decimal sign, the one of the app's language: German a comma, English a point.
// The other one turns into it as it's typed, and a second one is dropped, so 1,2 and 1.2 can't be mixed up.
export function oneSeparator(input) {
  const sign = decimalMark();
  let v = input.value.replaceAll(sign === "," ? "." : ",", sign);
  const at = v.indexOf(sign);
  if (at >= 0) v = v.slice(0, at + 1) + v.slice(at + 1).replaceAll(sign, "");
  if (v === input.value) return;
  const pos = input.selectionStart;
  input.value = v;
  try { input.setSelectionRange(pos, pos); } catch { /* not every box has a caret */ }
}
// How the shop sells an item, in everyday words: single pieces, packs with several inside (a bag of 5 flatbreads),
// by weight or by volume. It fills the same values as before (quantity, unit, pack_amount, pack_unit), so nothing
// saved changes meaning. A unit read from an older receipt that fits none of these stays as it is ("other").
// Piece words typed by hand or read from receipts (Stück, Stk., pcs, x…) mean pieces, the same as no unit.
const PIECE_WORDS = /^(st(ü|ue|u)?c?k\.?|stk\.?|st\.?|pieces?|pcs\.?|pc\.?|x|mal|anzahl|count|einheit|unit)$/i;
export const plainUnit = (u) => { const w = String(u || "").trim(); return !w || PIECE_WORDS.test(w) ? "" : ["g", "kg", "ml", "cl", "l"].includes(w.toLowerCase()) ? w.toLowerCase() : w; };
export const soldMode = (o) => ["g", "kg"].includes(plainUnit(o.unit)) ? "weight" : ["ml", "cl", "l"].includes(plainUnit(o.unit)) ? "volume"
  : plainUnit(o.unit) ? "other" : o.pack_unit ? "pack" : "piece";
export const shortUnit = (u) => !plainUnit(u) || u === "piece" ? t("unit_piece") : plainUnit(u);
// The amount as the Stock list shows it: 3 Stk., 1 Pkg., 1,25 kg.
export const countText = (i) => (soldMode(i) === "pack" ? `${amount(i.quantity)} ${t("unit_pack")}` : sized(i.quantity, i.unit));
// "500 g" in one piece, also in an Arabic line; an Arabic word for a piece simply follows its number.
const sized = (n, unit) => { const text = `${amount(n)} ${shortUnit(unit)}`; return !plainUnit(unit) || unit === "piece" ? text : leftToRight(text); };
export const packSize = (i) => (soldMode(i) === "pack" && i.pack_amount ? sized(i.pack_amount, i.pack_unit) : "");
export const typedNumber = (v) => { const n = parseFloat(String(v).replace(",", ".")); return n > 0 ? n : null; };
export const shownNumber = (n) => n == null ? "" : String(Math.round(n * 1000) / 1000).replace(".", decimalMark());
export function soldAs(o, changed = () => {}) {
  o.unit = plainUnit(o.unit);
  let mode = soldMode(o);
  const box = el("div");
  const count = (label) => field(label, { value: shownNumber(o.quantity), inputmode: "decimal", required: true, "data-part": "quantity" }, (v) => { o.quantity = typedNumber(v); changed(); });
  const units = (list, key) => el("label", {}, t("unit"), el("select", { onchange: (e) => { o[key] = e.target.value; changed(); } },
    list.map((u) => el("option", { value: u, selected: u === o[key] }, shortUnit(u)))));
  const draw = () => keepPlace(box, () => box.replaceChildren(...{
    piece: [count(t("sold_how_many"))],
    pack: [el("div", { class: "grid3" }, count(t("sold_packs")),
      field(t("sold_inside"), { value: shownNumber(o.pack_amount), inputmode: "decimal", required: true, "data-part": "pack" }, (v) => { o.pack_amount = typedNumber(v); changed(); }),
      units(["piece", "g", "kg", "ml", "cl", "l"], "pack_unit"))],
    weight: [el("div", { class: "grid2" }, count(t("sold_how_much")), units(["kg", "g"], "unit"))],
    volume: [el("div", { class: "grid2" }, count(t("sold_how_much")), units(["l", "ml", "cl"], "unit"))],
    other: [count(`${t("sold_how_much")} (${o.unit})`)],
  }[mode]));
  const start = { piece: { unit: "", pack_amount: null, pack_unit: null }, pack: { unit: "" }, weight: { unit: "kg", pack_amount: null, pack_unit: null }, volume: { unit: "l", pack_amount: null, pack_unit: null } };
  const pick = el("select", { "aria-label": t("sold_as"), onchange: (e) => {
    mode = e.target.value;
    Object.assign(o, start[mode], mode === "pack" ? { pack_unit: o.pack_unit || "piece" } : {});
    draw(); changed();
  } }, ["piece", "pack", "weight", "volume", ...(mode === "other" ? ["other"] : [])].map((m) => el("option", { value: m, selected: m === mode }, t("sold_" + m, { u: o.unit }))));
  draw();
  return el("div", { class: "sold" }, el("label", {}, el("span", { class: "required" }, t("sold_as")), pick), box);
}
// A pack needs what's inside it: true when that's missing.
export const packMissing = (o) => soldMode(o) === "pack" && !(o.pack_amount > 0);
// The price of one, or per kilo or litre, as the receipt prints it, while quantity, unit and price are as they were read and it
// fits the total within a cent. Worked out from the total it can be a cent off: 1,68 for 0,842 kg gives 2,00, printed is 1,99 (D10).
// o.printed is kept by keepPrinted() before anyone types.
export const keepPrinted = (o) => { if (o.each_cents != null && !o.printed) o.printed = { each: o.each_cents, quantity: o.quantity, unit: plainUnit(o.unit), price: o.price_cents }; };
export function printedEach(o) {
  const was = o.printed;
  if (!was || soldMode(o) === "pack" || o.quantity !== was.quantity || plainUnit(o.unit) !== was.unit || o.price_cents !== was.price) return null;
  return Math.abs(Math.round(was.quantity * was.each) - was.price) <= 1 ? was.each : null;
}
// Two price boxes that fill each other: the price of one (piece, pack, kg or litre) and the total. Whichever was typed
// last counts; a changed amount works the other one out again. o.price_cents is always the total.
export function pricePair(o, required = false, changed = () => {}) {
  let from = "total";
  const per = () => { const m = soldMode(o), q = o.quantity || 0;  // per kg and per litre, also when counted in g or ml
    const f = { g: 1000, ml: 1000, cl: 100 }[o.unit] || 1;
    return { q: q / f, u: m === "pack" ? t("unit_pack") : m === "piece" ? t("unit_piece") : { g: "kg", ml: "l", cl: "l" }[o.unit] || o.unit }; };
  const each = () => (o.price_cents == null || !(per().q > 0) ? "" : euros(printedEach(o) ?? Math.round(o.price_cents / per().q)));
  const one = field(t("price_per", { u: per().u }), { value: each(), inputmode: "decimal" }, () => { from = "one"; sync(); });
  const all = field(t("price_total"), { value: euros(o.price_cents), inputmode: "decimal", required, "data-part": "price" }, () => { from = "total"; sync(); });
  const [a, b] = [one.querySelector("input"), all.querySelector("input")];
  function sync() {
    const { q, u } = per();
    one.querySelector("span").textContent = t("price_per", { u });
    if (from === "one") { const c = a.value.trim() ? toCents(a.value) : null; o.price_cents = c == null || !q ? null : Math.round(c * q); b.value = o.price_cents == null ? "" : euros(o.price_cents); b.classList.remove("missing"); }
    else { o.price_cents = b.value.trim() ? toCents(b.value) : null; a.value = each(); }
    changed();
  }
  // A price a person tapped (a market price hint): into Price per …, and the total follows.
  const use = (cents) => { a.value = euros(cents); a.classList.remove("missing"); from = "one"; sync(); };
  const useTotal = (cents) => { b.value = euros(cents); b.classList.remove("missing"); from = "total"; sync(); };
  return { box: el("div", { class: "grid2" }, one, all), sync, use, useTotal };
}
export const amount = (n) => n == null ? "" : (Math.round(n * 100) / 100).toLocaleString(localeTag(), { maximumFractionDigits: 2 });
// Money is whole smallest units of the home currency: its exponent says how many decimals that is (0 yen, 2 euro, 3 dinar).
export const exponent = () => (Number.isInteger(home.exponent) ? home.exponent : 2);
export const euros = (cents) => cents == null ? "" : (cents / 10 ** exponent()).toFixed(exponent()).replace(".", decimalMark());
// In a line written right to left, "1,49 €", "500 g" or "Lidl 1,49 €" would be taken apart and its pieces change places ("€ Lidl
// 1,49", T16). leftToRight keeps an amount in its own order; onItsOwn does so for a part of a line, whichever way its words run;
// dotted joins such parts with a dot between them. In other languages nothing is added.
const rightToLeft = () => RTL_LANGS.includes(lang);
export const leftToRight = (text) => (rightToLeft() && text ? `\u2066${text}\u2069` : text);
export const onItsOwn = (text) => (rightToLeft() && text ? `\u2068${text}\u2069` : text);
export const dotted = (parts, between = " · ") => parts.filter(Boolean).map(onItsOwn).join(between);
export const money = (c) => c == null ? "" : leftToRight(home.before ? `${home.symbol}${euros(c)}` : `${euros(c)} ${home.symbol}`);
// Typed money to whole smallest units. With no decimals (yen) a point or comma is only a thousands sign: 1.234 is 1234.
export const toCents = (text) => {
  const plain = String(text).replace(/[^\d,.-]/g, ""), n = parseFloat(exponent() === 0 ? plain.replace(/[.,](?=\d{3}(?!\d))/g, "") : plain.replace(",", "."));
  return Number.isFinite(n) ? Math.round(n * 10 ** exponent()) : null;
};
export const niceWhen = (iso) => iso ? new Date(iso).toLocaleString(localeTag(), { dateStyle: "medium", timeStyle: "short" }) : "";
export const niceDate = (iso) => iso ? new Date(iso + "T12:00:00").toLocaleDateString(localeTag()) : "";
// Long enough to read: 3.5 seconds for a word or two, up to 10 for the longest (about 60 ms a letter).
export const readingTime = (text) => Math.min(10000, Math.max(3500, 1000 + String(text).length * 60));
// A short note at the bottom. With an action (such as Undo after a tick) it has a button and stays a little longer. They stand in the
// same place, so a new one takes the older ones away. Only an Undo stays until its time is up: a plain note stands above it, and
// the next Undo takes its place.
export function toast(message, action, ms) {
  document.querySelectorAll(action ? ".toast" : ".toast:not(.has-action)").forEach((old) => old.remove());
  const undo = document.querySelector(".toast.has-action");
  const n = el("div", { class: "toast" + (action ? " has-action" : ""), role: "status" }, el("span", { class: "grow" }, message),
    action && el("button", { class: "toast-act", type: "button", onclick: () => { n.remove(); action.run(); } }, action.label));
  if (undo) n.style.marginBottom = `${undo.offsetHeight + 8}px`;
  document.body.append(n);
  // Over an open window, which lies on the browser's top layer: behind it the message would be dimmed or hidden.
  if (document.querySelector("dialog[open]") && n.showPopover) { n.popover = "manual"; n.showPopover(); }
  setTimeout(() => n.remove(), ms || Math.max(action ? 7000 : 0, readingTime(message)));
  return n;
}

// Each page that opens gets the next number (page() counts). An answer that was asked for by an earlier page comes back
// as "stale", so a slow page can never draw itself over the one the person moved on to. Saving is never dropped.
export let navSeq = 0;
// The same plain read asked for twice at once (Home, the AI check and the moved notice all ask for /api/status as Yusri
// opens) goes to the computer once; both get the answer. Each caller still checks for itself whether its page is current.
const readsInFlight = new Map();
function readOnce(path) {
  if (!readsInFlight.has(path)) {
    const ask = () => fetch(path).then(async (r) => ({ ok: r.ok, status: r.status, offline: r.headers.get("x-yusri-offline"), text: await r.text() }));
    // One read lost on the way is asked for once more before anybody hears of it (Hadi, 26 Dec 2026). A change never is.
    readsInFlight.set(path, ask().catch(() => new Promise((next) => setTimeout(next, 300)).then(ask))
      .finally(() => readsInFlight.delete(path)));
  }
  return readsInFlight.get(path);
}
// Tells the service worker that a change has ended: a list it kept while the change was on its way is from before it.
const changeDone = () => { try { navigator.serviceWorker?.controller?.postMessage({ changed: true }); } catch { /* no service worker here */ } };
// What this person has read since Yusri opened. On a slow line a page opened again shows it after a moment and is drawn
// anew when the answer says something else (Hadi, 26 Dec 2026: the page seemed to hang). Only pages that can draw
// themselves again are here. Everything known is forgotten with this device's own next change, so none ever seems undone.
const KNOWN = /^\/api\/(home-start|people|names|categories|stock|products|agenda|next-up|imports\/sources|routines|stars|waste|contracts|kids|settings\/(currency|kids))(?=$|[/?])/, SLOW = 700;
let knownReads = new Map();
// An answer that differs only in the home's clock says nothing new. Compared with it, Home drew itself again without end on a slow line.
const withoutClock = (text) => text.replace(/"now":"[^"]*"/g, "");
const forgetKnown = () => { knownReads = new Map(); };
async function readKnown(path) {
  const net = readOnce(path);
  if (!KNOWN.test(path)) return net;
  const mine = knownReads, had = mine.get(path), forNewer = drawingNewer;  // a redraw for a newer answer never asks for another
  net.then((res) => { if (res.ok && !res.offline) { if (mine.size > 60) mine.clear(); mine.set(path, res.text); } }, () => {});
  if (had === undefined) return net;
  const res = await Promise.race([net, new Promise((late) => setTimeout(() => late(null), SLOW))]);
  if (res || mine !== knownReads) return net;
  net.then((now) => { if (!forNewer && now.ok && withoutClock(now.text) !== withoutClock(had) && mine === knownReads) newerAnswer(path); }, () => {});
  return { ok: true, status: 200, offline: offlineSince, text: had };
}
// This device is no longer this person's (T19, 23 Dec 2026): their session was ended from another device, they signed out, or
// somebody else signed in, here or in another tab. Everything of theirs goes at once: the page, an open pop-up, what was typed,
// asked or searched, and the copies kept for a journey. Yusri then opens afresh, because only a new page surely remembers nothing.
let signedHere = false;  // the server has said at least once that this device is signed in as this person
export function forgetKeptData() {
  try { navigator.serviceWorker?.controller?.postMessage({ forget: true }); } catch { /* no service worker here */ }
  store.set("yusri-scan", ""); store.set("yusri-booklet", "");  // a receipt or a page still being read was theirs
}
export function openAfresh() {
  person = null; clearTimeout(prefsTimer); prefsWaiting = {};
  forgetKeptData();
  document.querySelectorAll("dialog, .toast").forEach((n) => n.remove());
  $("view").replaceChildren();
  location.replace("/");
}
// `now` is who is signed in here instead, if anyone. Their name is kept, never wiped: another tab of theirs would take that for a sign-out.
export function personGone(now = null) { person = null; store.set("person", now == null ? "" : String(now)); openAfresh(); }
// The server refused a request because its session has ended. That may be an answer to a question from before somebody signed in
// here (T30), so the server is asked once who is in now, however many answers come back like this. No answer in 3 seconds: nobody.
let whoAsked = null;
const whoIsIn = () => (whoAsked ||= Promise.race([fetch("/api/session").then(async (r) => (r.ok ? (await r.json()).person?.id ?? null : null)).catch(() => null),
  new Promise((done) => setTimeout(() => done(null), 3000))]).finally(() => { whoAsked = null; }));
// `id` is who the server says this device is, or null for nobody. A browser that keeps no cookies is never signed in, so
// nobody counts as "ended" only after the server has known this person here.
export function stillMe(id) {
  if (!person) return true;
  if (id === person.id) { signedHere = true; return true; }
  if (id == null && !signedHere) return true;
  personGone(id);
  return false;
}
// The ten-second look says nobody is in. It may have been asked with the cookie from just before a new PIN, so the server is asked
// once more, never again for the same look. Whoever is not in by that answer, or without one, is out.
export async function stillHere(id) {
  if (id != null || !person || !signedHere) return stillMe(id);
  const me = person.id, now = await whoIsIn();
  return person?.id === me && stillMe(now);
}
// The reminders a phone gets while Yusri is closed belong to a person too.
export async function pushHere() {
  try { return await (await navigator.serviceWorker?.getRegistration())?.pushManager?.getSubscription() || null; } catch { return null; }
}
// On a shared device only the person who is in gets reminders (24 Dec 2026, as on the iPhone). The server stops the last person's when
// somebody signs in or out. That they had them on, and which kinds, stays on this device under their number, so theirs come back
// when they sign in again, with no question. Never for somebody who stopped them, after an admin switched the feature off (`since`
// then differs), or once the browser no longer allows notifications: then the note is wiped.
const pushKey = (id) => "push:" + id;
export const rememberPush = (kinds, since) => { if (person) store.set(pushKey(person.id), JSON.stringify({ kinds, since })); };
export const forgetPush = () => { if (person) store.set(pushKey(person.id), ""); };
export const keyBytes = (b64) => Uint8Array.from(atob(b64.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (b64.length % 4)) % 4)), (ch) => ch.charCodeAt(0));
export async function pushBack() {
  if (!person || offlineSince) return;
  const me = person.id, sub = await pushHere();
  let had = null; try { had = JSON.parse(store.get(pushKey(me)) || "null"); } catch { /* unreadable: as if never on */ }
  if (!sub && !had) return;
  try {
    const s = await api(`/api/push?person_id=${me}` + (sub ? `&endpoint=${encodeURIComponent(sub.endpoint)}` : ""));
    if (person?.id !== me) return;
    if (s.this_phone) return rememberPush(s.kinds, s.since);  // on already; also how a phone from before this learns to remember it
    if (!had) return;
    if (!s.on || had.since !== s.since || window.Notification?.permission !== "granted") return forgetPush();
    const made = (sub || await (await navigator.serviceWorker.ready).pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(s.key) })).toJSON();
    if (person?.id === me) await post("/api/push/subscribe", { person_id: me, endpoint: made.endpoint, p256dh: made.keys.p256dh, auth: made.keys.auth, kinds: had.kinds });
  } catch { /* not now: the note stays, and the next opening tries again */ }
}
export async function api(path, options = {}, again = false) {
  const asked = navSeq, reads = !options.method || options.method === "GET";
  if (!reads) forgetKnown();
  let res;
  try {
    res = reads && !Object.keys(options).length ? await readKnown(path)
      : await fetch(path, options).then(async (r) => ({ ok: r.ok, status: r.status, offline: r.headers.get("x-yusri-offline"), text: await r.text() }));
  } catch { throw new Error("network"); } finally { if (!reads) { forgetKnown(); changeDone(); } }
  if (res.status === 503 && res.offline) setAway(offlineSince || res.offline);  // the service worker asked twice: home isn't there
  if (!res.ok) {
    let code = "other"; try {
      const d = JSON.parse(res.text).detail;
      if (typeof d === "string") code = d;
      else if (Array.isArray(d) && /^Value error, \w+$/.test(d[0]?.msg || "")) code = d[0].msg.slice(13);  // a form check's own reason, e.g. repeat_needs_date
    } catch { /* keep other */ }
    if (code === "who_needed") {  // signed out, or a PIN came in (P1)
      const was = person, id = await whoIsIn();
      if (was && !person) throw new Error("stale");  // another answer like this has closed the page already
      if (person && id === person.id) { if (!again) return api(path, options, true); }  // still me, with a newer sign-in: once more
      else if (person) personGone(id);
      else if (id != null) openAfresh();  // somebody is signed in here: their page, not the list of names
      else { store.set("person", ""); drawChrome(); choosePerson(); }
      throw new Error("stale");
    }
    const failed = new Error(code);
    failed.status = res.status;  // a tick that waits needs to know a passing trouble from a final no
    throw failed;
  }
  const data = JSON.parse(res.text);
  if (reads) setAway(res.offline);  // the service worker's kept copy (P3): no connection
  // A change this device just saved moves the same stamp the pages watch for another phone's changes. Without this
  // they also redrew for their own tick, and Home came back at the top while somebody was scrolled down it
  // (Hadi, 5 Dec 2026). The page already shows its own change; only somebody else's is worth a redraw.
  else setOwnChange(true);
  if (!reads) document.querySelectorAll?.(".toast.failed").forEach((n) => n.remove());  // saved now: "nothing was written" must not stand there any more
  if (data && data.ai && data.ai.fell_back) toast(t("ai_fell_back"));  // the AI server didn't answer (AI2)
  if (reads && asked !== navSeq) throw new Error("stale");
  return data;
}
export const post = async (path, body) => {
  const result = await api(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (NAMED.test(path)) fillNames();
  return result;
};
// The installable app (P3): with no connection the service worker answers from its last copy, and a tick made in the
// shop waits on this phone with its own id, sent once the phone is home again. The server counts each id once.
export let offlineSince = null;
export const setAway = (since) => { offlineSince = since; document.body.classList.toggle("away", !!since); };
const newOp = () => (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2, 10));
// A tick carries who made it: it waits for that person and is never shown to, or sent as, somebody else on this phone (T19).
// One kept by an older version names nobody and goes with whoever is signed in, as before.
const allTicks = () => { try { return JSON.parse(store.get("ticks") || "[]"); } catch { return []; } };
const myTick = (q) => !!person && (q.who == null || q.who === person.id);
export const waitingTicks = () => allTicks().filter(myTick);
const keepTicks = (mine) => store.set("ticks", JSON.stringify([...allTicks().filter((q) => !myTick(q)), ...mine]));
// A tick that gets no answer in a few seconds waits on the phone like one with no connection: away from home the home
// address may neither answer nor fail. If it did arrive after all, the server counts its id only once.
const patchTick = async (q) => {
  const stop = new AbortController(), timer = setTimeout(() => stop.abort(), 5000);
  try { return await api(`/api/shopping/${q.id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify({ ticked: q.ticked, op: q.op }), signal: stop.signal }); }
  finally { clearTimeout(timer); }
};
export async function sendTick(id, ticked, name) {
  // The thing's name travels with the tick. Without it, a tick Yusri later refuses could only be counted, and a
  // count tells nobody what to go and look at. A tick kept by an older version has no name and is named by its line.
  const q = { id, ticked, op: newOp(), name, who: person?.id };
  if (offlineSince) { keepTicks([...waitingTicks().filter((x) => x.id !== id), q]); sendWaiting(); return; }  // showing the kept copy: home isn't reachable, don't wait
  if (waitingTicks().length) { keepTicks([...waitingTicks().filter((x) => x.id !== id), q]); return sendWaiting(); }  // keep the order
  try { await patchTick(q); }
  catch (e) { if (!unreachable(e)) throw e; keepTicks([...waitingTicks().filter((x) => x.id !== id), q]); toast(t("tick_waits")); }
}
let sendingTicks = null;
export const unreachable = (e) => e.message === "network" || e.message === "away";  // no connection, or the service worker knows home isn't answering
// A tick made in the shop is the person's work, so it is thrown away only when Yusri itself has finally said no.
// Everything that passes keeps it waiting: no connection, a sign-in that ran out while the phone was away (the tick
// goes on once they are back in), and any trouble at Yusri's end. Measured 9 December 2026: before this, a sign-in
// that had run out and a server error each dropped the tick without a word, and the shop list came home wrong.
const passing = (e) => unreachable(e) || e.message === "stale" || e.status >= 500 || e.status === 429;
export const sendWaiting = () => sendingTicks || (sendingTicks = (async () => {
  let sent = 0;
  const gone = [], refused = [];               // two different things, and they used to be told as one
  for (const q of waitingTicks()) {
    try { await patchTick(q); sent += 1; }
    catch (e) {
      if (passing(e)) break;                  // try again later, in the order they were made
      // One message said "those items are no longer on the list" whatever had happened. A child whose right to tick
      // had been taken away while they were out was told their shopping had vanished, which was untrue: it was still
      // there. Measured 9 December 2026. Yusri answers 403 when the person may not tick it and 404 when the line has
      // gone, so each is now said separately, and each names the things, which no count could.
      (e.status === 403 ? refused : gone).push(q.name || "#" + q.id);
    }
    keepTicks(waitingTicks().filter((x) => x.op !== q.op));
  }
  if (sent) toast(counted("ticks_sent", sent));
  // Three names and then how many more. The message sits in a box the width of the phone and nothing limits its
  // height, so a whole shop's worth of names would have covered the screen. Brackets and a number need no
  // translating, which is why the count goes here rather than into a word of its own.
  const named = (list) => (list.length > 3 ? `${list.slice(0, 3).join(", ")} (+${list.length - 3})` : list.join(", "));
  if (gone.length) toast(t("ticks_gone", { items: named(gone) }));          // never silently: the list would
  if (refused.length) toast(t("ticks_refused", { items: named(refused) })); // come home wrong
})().finally(() => { sendingTicks = null; }));
export const problem = (e) => {
  if (e.message === "stale") return;
  if (e.message === "model_unavailable") { aiOff = true; aiOffNotice(); return; }  // any AI feature, marked or not
  toast(TEXT[lang]["err_" + e.message] ? t("err_" + e.message) : t("err_other"))?.classList.add("failed");
};
// When the AI model is off (Hadi, 4 Dec 2026): a button that needs it says so in a pop-up when tapped, instead of a
// notice on the page. Ask Yusri is not one of them (Hadi, 23 Dec 2026): it opens, and only a question the AI must read
// brings the pop-up, when the server says so (problem). Buttons and photo inputs that need the AI carry data-needs-ai; the state is checked at start,
// on Home, and again every minute while it is off, so the buttons work again as soon as the model runs.
export let aiOff = false, aiTimer = null;
export async function checkAi() {
  try { const s = JSON.parse((await readOnce("/api/status")).text); aiOff = s.model === false; }
  catch { /* no answer: unknown, so the button tries and the server says */ }
  clearInterval(aiTimer); if (aiOff) aiTimer = setInterval(checkAi, 60000);
  return !aiOff;
}
export const aiOffNotice = () => modal((finish) => [el("h3", { class: "row" }, icon("spark"), t("model_off_title")), el("p", {}, t("model_off")),
  el("button", { class: "primary wide", type: "button", onclick: () => finish(null) }, t("close"))]);
document.addEventListener("click", (e) => {
  if (!aiOff || !e.target.closest?.("[data-needs-ai]")) return;
  e.preventDefault(); e.stopPropagation(); aiOffNotice(); checkAi();
}, true);

// A redraw replaces the children of a box, and the browser throws away with them the place a person was in: which
// field had focus and where the caret stood in it. Measured 9 December 2026 on a demo at 375px: ticking a task off
// the Calendar left the focus on nothing (document.body), so a keyboard or switch user had to tab from the top of
// the page again; typing in the Contracts search moved the caret to the end of what was typed every 250ms; adding a
// bin in Waste settings, and changing Sold as while in the amount box, both dropped the focus the same way.
// What the typed text itself is, every page already keeps in a variable of its own, so only the place is given back.
// A new list has new nodes with no identity, so the box is recognised by what the page itself says about it - its
// tag, kind, class and label - and by which of its like it is. Nothing is restored if the box survived the redraw,
// if something else (a dialog, a page that focuses its own first field) took the focus meanwhile, or if no box
// matches: a wrong guess would move someone somewhere they never were.
const placeKey = (n) => [n.tagName, n.type || "", n.className || "", n.getAttribute?.("aria-label") || ""].join("|");
const placeLike = (root, key) => [...root.querySelectorAll("input, select, textarea, button, [tabindex]")].filter((n) => placeKey(n) === key);
export function keepPlace(root, redraw) {
  const was = document.activeElement, inside = was && was !== document.body && root.contains(was);
  const key = inside ? placeKey(was) : null;
  const nth = inside ? placeLike(root, key).indexOf(was) : -1;
  let caret = null;
  if (inside) try { caret = was.selectionStart == null ? null : [was.selectionStart, was.selectionEnd]; } catch { /* a date or colour box has no caret */ }
  redraw();
  if (!inside || document.activeElement === was) return;  // nothing was focused, or the box still holds the focus
  if (document.activeElement && document.activeElement !== document.body) return;  // something else holds the focus now
  // A box the page built again is recognised among its like; one the page only moved into a new row (the Shop search)
  // is itself again, and a browser drops the focus of a moved box just as it does of a replaced one.
  const now = was.isConnected ? was : placeLike(root, key)[nth];
  if (!now) return;
  now.focus({ preventScroll: true });  // the page decides where it scrolls to; this only gives the focus back
  if (caret) try { const end = (now.value ?? "").length; now.setSelectionRange(Math.min(caret[0], end), Math.min(caret[1], end)); } catch { /* not every box has a caret */ }
}

// One switch for everything that is on or off (UX-48): what it is on the left, the switch on the right, as on the iPhone. `change`
// answers false when nothing was changed (the question was answered with Cancel), and the switch goes back.
export function switchRow(label, on, change, { disabled = false, hint = "" } = {}) {
  return el("label", { class: "switch-row" }, el("span", { class: "grow" }, el("span", { class: "bold block" }, label), hint && el("span", { class: "tag block" }, hint)),
    el("input", { type: "checkbox", role: "switch", checked: on, disabled, "aria-label": label, title: t("switch_name"), onchange: async (e) => {
      const box = e.currentTarget, wanted = box.checked;
      let kept = false;
      box.disabled = true;
      try { kept = (await change(wanted)) !== false; } finally { if (!kept) box.checked = !wanted; box.disabled = false; }
    } }));
}
// Rows put in order by dragging their handle, with finger or mouse (UX-15); the arrows beside it do the same by keyboard. The rows
// move while you drag; `dropped(from, to)` is told once, when the finger is lifted.
export function dragHandle(label, dropped) {
  const down = (e) => {
    const handle = e.currentTarget, row = handle.closest("[data-drag-row]"), box = row.parentElement, rows = () => [...box.children].filter((x) => x.matches("[data-drag-row]"));
    const from = rows().indexOf(row);
    e.preventDefault(); handle.setPointerCapture?.(e.pointerId); row.classList.add("is-dragged");
    const move = (m) => {
      const list = rows(), at = list.indexOf(row), before = list[at - 1]?.getBoundingClientRect(), after = list[at + 1]?.getBoundingClientRect();
      if (before && m.clientY < before.top + before.height / 2) row.after(list[at - 1]);
      else if (after && m.clientY > after.top + after.height / 2) row.before(list[at + 1]);
    };
    const end = (done) => {
      handle.removeEventListener("pointermove", move); handle.removeEventListener("pointerup", up); handle.removeEventListener("pointercancel", stop);
      row.classList.remove("is-dragged");
      const to = rows().indexOf(row);
      if (done && to !== from) dropped(from, to); else if (to !== from) { const list = rows().filter((x) => x !== row); box.insertBefore(row, list[from] || null); }
    };
    const up = () => end(true), stop = () => end(false);
    handle.addEventListener("pointermove", move); handle.addEventListener("pointerup", up); handle.addEventListener("pointercancel", stop);
  };
  return el("span", { class: "drag-handle", title: label, "aria-hidden": "true", onpointerdown: down }, icon("grip"));
}
export function show(...nodes) {
  stopBoardLayout();
  stopBoardLayout = () => {};
  if (typeof photoSaverStop === "function") photoSaverStop();  // a rendered page ends any idle display
  stopReturn();  // a page opened meanwhile: never jump on it to a place meant for another
  const fromStart = shownKey != null && $("back").hidden, startY = window.scrollY;  // leaving a tab's own page?
  const shown = nodes.flat().filter(Boolean), key = nextPage;
  // Leaving a page ends what is playing; the same page drawn again after a quick second tick does not (D9).
  if (key !== "home" && (key === null || key !== shownKey)) stopRoutineCelebration();
  pageDrawn(key);
  setNextPage(null);
  // Every page's title and back arrow live in the top bar, with one i for the page. So every page looks the same.
  const isBack = (n) => n?.tagName === "BUTTON" && n.firstChild?.firstChild?.getAttribute?.("d") === ICONS.back;
  const at = shown.findIndex((n) => n.tagName === "H2");
  const title = at >= 0 && at <= 2 ? shown.splice(at, 1)[0].textContent : null;
  const backAt = shown.findIndex((n, i) => i <= 1 && isBack(n));
  const back = backAt >= 0 ? shown.splice(backAt, 1)[0] : null;
  // On a wide screen the list of settings stands beside the chosen one (UX-14).
  if (typeof besideSettings === "function") shown.splice(0, shown.length, ...besideSettings(key, [...shown]));
  topBar(title || (key && PAGE_TITLES[key] ? t(PAGE_TITLES[key]) : "Yusri"), back && back.tapped, key, back?.tapped === viewMore);
  // style.css: only More rises in, and only when you open it. Every other page, and every redraw
  // (a new week, a tick, + or −), shows at once.
  // The same page drawn again after a change (a setting, a tick, + or −) stays where it was; a page that opens starts at the top.
  const again = key != null && key === shownKey, arrives = !quietShow && ARRIVING.includes(key) && !again, y = window.scrollY;
  const first = shownKey === null;  // the page Yusri opens with: nobody asked for it, so nothing is taken over
  shownKey = key;
  $("view").classList.toggle("enter", arrives);
  // The list of settings beside a page is drawn anew with it, but stays where somebody had scrolled it (Hadi, 25 Dec 2026).
  const listY = document.querySelector(".settings-side")?.scrollTop;
  const paint = () => { $("view").replaceChildren(...shown); window.scrollTo(0, again ? y : 0); keepList(listY); };
  if (again) keepPlace($("view"), paint); else paint();  // the same page drawn again keeps the place someone was in
  letBack();
  // A page you opened is where you are. Its title takes the focus, so a screen reader says which page this is, and
  // the next Tab goes into the page instead of back through the bars. Measured before this: opening More by keyboard
  // left the focus on <body>, and reaching the page took seven Tabs through the tab bar and the top row, every time.
  // A page drawn again (a tick, a filter, +) keeps the focus where it was: that is keepPlace, just above (T-7).
  if (!again && !first) $("title").focus({ preventScroll: true });
  setLive(nextLive); setNextLive(null);
  // Anything opened from a tab's own page (a task, a reminder, a product, a card) remembers where that page was, and
  // coming back, by the back arrow or by saving, opens it there again instead of at the top.
  if (back && fromStart) backSpot = { tab, y: startY };
  if (backSpot && backSpot.tab === tab && !back) { returnTo(backSpot.y); backSpot = null; }
  if (arrives) countUp($("view"));
}
// A list that was not there before (a setting opened from Ask or another page) shows the row that is lit.
function keepList(y) {
  const side = document.querySelector(".settings-side"), row = side?.querySelector(".setting-row.on");
  if (!side) return;
  if (y != null) side.scrollTop = y;
  else if (row) side.scrollTop = Math.max(0, row.getBoundingClientRect().bottom - side.getBoundingClientRect().bottom + 12);
}
// Whole numbers on a page that arrives count up to their value.
export let quietShow = false, shownKey = null, backSpot = null;
export let stopBoardLayout = () => {};
// Some pages (the Calendar) fill in their list a moment after they appear: scroll back once the page is tall enough,
// or after 2 seconds at the latest. Opening another page first cancels it.
let stopReturn = () => {};
export function returnTo(y) {
  stopReturn();
  const fits = () => document.documentElement.scrollHeight >= y + window.innerHeight;
  if (fits()) { window.scrollTo(0, y); return; }
  const watch = new MutationObserver(() => { if (fits()) { stopReturn(); window.scrollTo(0, y); } });
  const late = setTimeout(() => { stopReturn(); window.scrollTo(0, y); }, 2000);
  stopReturn = () => { watch.disconnect(); clearTimeout(late); stopReturn = () => {}; };
  watch.observe($("view"), { childList: true, subtree: true });
}
export const rememberSpot = () => { if ($("back").hidden) backSpot = { tab, y: window.scrollY }; };  // only from a tab's own page
const ARRIVING = ["more"];
function countUp(root) {
  if (document.documentElement.dataset.uiStyle) return;  // new presets show real values immediately
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
  for (const node of root.querySelectorAll(".hero, .today-big")) {
    const text = node.firstChild?.nodeType === 3 && node.childNodes.length === 1 ? node.textContent : "", m = text.match(/^(\d{1,3}(?:[.,]\d{3})*|\d+)(?![\d.,])(.*)$/s);
    if (!m) continue;
    const sep = m[1].match(/[.,]/)?.[0] || "", end = Number(m[1].replace(/[.,]/g, "")), start = performance.now();
    if (!end) continue;
    const step = (now) => {
      if (!node.isConnected) return;
      const p = Math.min((now - start) / 800, 1), value = String(Math.round(end * (1 - (1 - p) ** 3)));
      node.textContent = p < 1 ? value.replace(/\B(?=(\d{3})+$)/g, sep) + m[2] : text;
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setAiOff = (v) => { aiOff = v; };
export const setBackSpot = (v) => { backSpot = v; };
export const setLang = (v) => { lang = v; };
export const setNavSeq = (v) => { navSeq = v; };
export const setPerson = (v) => { person = v; };
export const setPhotoUrl = (v) => { photoUrl = v; };
export const setPrefsWaiting = (v) => { prefsWaiting = v; };
export const setQuietShow = (v) => { quietShow = v; };
export const setReview = (v) => { review = v; };
export const setShopEditing = (v) => { shopEditing = v; };
export const setShopTimer = (v) => { shopTimer = v; };
export const setStopBoardLayout = (v) => { stopBoardLayout = v; };
export const setTab = (v) => { tab = v; };
