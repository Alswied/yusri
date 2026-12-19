// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The models page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { appearanceCard } from "../appearance.js";
import { MOST_TABS, TAB_AREAS, TAB_ICONS, TAB_LABELS, barTabs, countryCard, countryName, drawChrome, go, page, tabPlan } from "../chrome.js";
import { $, api, dec, el, home, icon, iconCard, infoTip, lang, oneLanguage, loadCurrency, lookCard, navSeq, person, post, problem, putJson, setLang, setTab, show, store, sure, t, tab, titleRow, toast, homeLanguages, LANG_NAMES } from "../core.js";
import { firstDay, locale } from "./calendar.js";
import { viewContracts } from "./contracts.js";
import { viewData, viewPhone } from "./data.js";
import { viewExtras } from "./extras.js";
import { signOut } from "./home.js";
import { viewKids } from "./kids.js";
import { viewNames } from "./names.js";
import { pcFromMore, setPcFromMore, viewMarketPick } from "./market.js";
import { viewOnline } from "./online.js";
import { viewPhotos } from "./photos.js";
import { modelsAt, placeCard, setModelsAt, viewPurchases } from "./purchases.js";
import { routineDay, routineMonth, setRoutineDay, setRoutineMonth, viewRoutines } from "./routines.js";
import { save, scan } from "./scan.js";
import { pinCard, viewAbout, viewDepositSettings, viewPeople, viewReminderSettings, viewShoppingSettings } from "./settings.js";
import { viewStats } from "./stats.js";
import { viewProducts } from "./stock.js";
import { viewWaste } from "./waste.js";

// Yusri's own small models (ML1, ML2), learned from the family's receipts with no AI. The test on the family's own
// history runs on a tap; an admin switches each on, best only when it beats today's matching.
function learnCard() {
  const body = el("div", {});
  const draw = (r) => {
    const tested = r.test.enough;
    const toggle = (key) => el("label", { class: "tick mk-opt" }, el("input", { type: "checkbox", checked: r.on[key], disabled: !isAdmin(), onchange: async (e) => {
      try { r.on = (await putJson("/api/learn", { by: person.id, ...r.on, [key]: e.target.checked })).on; toast(t("saved")); } catch (err) { problem(err); }
    } }), el("span", {}, t("learn_" + key), el("span", { class: "tag block" }, t("learn_" + key + "_hint"))));
    body.replaceChildren(...[
      // Not tested: say which of the two reasons it was, never a score. Three zeros would read as a fair loss.
      !tested ? el("p", { class: "small" }, r.test.reason === "no_shared_products"
        ? t("learn_no_shared", { n: r.test.tested }) : t("learn_too_few", { n: r.test.lines })) : el("div", {},
        el("p", { class: "small" }, t("learn_tested", { n: r.test.tested })),
        el("div", { class: "item" }, t("learn_matcher"), el("span", { class: "bold" }, t("learn_score", { a: r.test.matcher.right, b: r.test.matcher.wrong_while_sure }))),
        el("div", { class: "item" }, t("learn_today"), el("span", { class: "bold" }, t("learn_score", { a: r.test.today.right, b: r.test.today.wrong_while_sure }))),
        el("div", { class: "item" }, t("learn_categories"), el("span", { class: "bold" }, t("learn_score", { a: r.test.category.right, b: r.test.category.wrong_while_sure }))),
        el("p", { class: r.test.matcher_wins ? "notice good" : "notice" }, t(r.test.matcher_wins ? "learn_wins" : "learn_not_yet"))),
      toggle("matcher"), toggle("categories")]);
  };
  body.append(el("button", { class: "secondary wide", onclick: async () => { try { draw(await api("/api/learn")); } catch (e) { problem(e); } } }, t("learn_check")));
  const why = () => ["learn_why_what", "learn_why_check", "learn_why_score", "learn_why_on", "learn_why_private"].map((k) => el("p", { class: "small" }, t(k)));
  return el("div", { class: "card" }, titleRow("h3", t("learn_title"), infoTip(t("learn_title"), why)), el("p", { class: "small" }, t("learn_hint")), body);
}
// ML5: how a receipt photo is prepared before the AI reads it. Each step stays off until the benchmark shows it helps.
function readingCard() {
  const body = el("div", {});
  api("/api/reading").then((r) => {
    const save = async () => { try { Object.assign(r, await putJson("/api/reading", { by: person.id, steps: r.steps, reread: r.reread, bigger: r.bigger || null })); toast(t("saved")); } catch (e) { problem(e); } };
    const box = (checked, label, hint, onchange) => el("label", { class: "tick mk-opt" }, el("input", { type: "checkbox", checked, disabled: !isAdmin(), onchange }),
      el("span", {}, label, el("span", { class: "tag block" }, hint)));
    body.replaceChildren(...r.choices.map((s) => box(r.steps.includes(s), t("prep_" + s), t("prep_" + s + "_hint"), (e) => {
      r.steps = e.target.checked ? [...r.steps, s] : r.steps.filter((x) => x !== s); save();
    })), box(r.reread, t("prep_reread"), t("prep_reread_hint"), (e) => { r.reread = e.target.checked; save(); }),
      // ML6: a reading that still doesn't add up goes, alone, to a bigger model
      el("label", {}, t("prep_bigger"), el("input", { value: r.bigger || "", placeholder: "qwen3.5:9b", maxlength: 80, disabled: !isAdmin(), spellcheck: false, autocapitalize: "off",
        onchange: (e) => { r.bigger = e.target.value.trim() || null; save(); } })), el("p", { class: "small" }, t("prep_bigger_hint")));
  }).catch(() => { /* only settings: the page works without them */ });
  const why = () => ["prep_why_what", "prep_why_cost", "prep_why_decide", "prep_why_reread", "prep_why_bigger", "prep_why_admin"].map((k) => el("p", { class: "small" }, t(k)));
  return el("div", { class: "card" }, titleRow("h3", t("prep_title"), infoTip(t("prep_title"), why)), el("p", { class: "small" }, t("prep_hint")), body);
}
// Advanced settings (ML1, ML2, ML5, ML6): their own page under AI model, all off until someone switches one on.
export function viewAdvanced() {
  page("advanced");
  show(el("button", { class: "link", onclick: viewModels }, icon("back"), t("ai_model")), el("h2", {}, t("ai_advanced")),
    el("p", { class: "small" }, t("ai_advanced_hint")), learnCard(), readingCard());
}
export async function viewModels() {
  page("models");
  const seq = navSeq;  // a later look again only if nobody opened another page meanwhile
  try {
    const pl = await api("/api/ai-place");
    if (pl.where !== "other") setModelsAt("here");
    const v = await api("/api/models" + (modelsAt === "other" ? "?where=other" : "")), hw = v.hardware, there = modelsAt === "other";
    const at = (body) => ({ ...body, where: modelsAt });
    const act = async (fn) => { try { await fn(); viewModels(); } catch (e) { problem(e); } };
    const away = there && !v.runtime;  // the AI server doesn't answer: nothing about its models is known right now
    const testing = v.test && !v.test.done ? v.test : null;
    const tested = (r) => r.ok ? t("ai3_tested", { r: r.lines_right, n: r.lines, s: Math.round(r.seconds) }) : t("ai3_failed", { why: t("ai3_why_" + (r.error === "too_few_right" ? "few" : "error")) });
    const card = (m) => {
      const pulling = m.pull && !m.pull.done, mine = testing && testing.key === `${modelsAt}:${m.id}`;

      return el("div", { class: "card" },
        el("div", { class: "row between wrap" }, el("h3", {}, m.id), el("span", { class: "small" }, m.custom ? t("ai3_not_listed") : m.family)),
        el("p", {},
          m.active && el("span", { class: "badge on" }, t("in_use")),
          m.loaded && el("span", { class: "badge" }, t("in_memory")),
          m.installed && !m.active && el("span", { class: "badge" }, t("installed")),
          m.recommended && el("span", { class: "badge" }, t("recommended")),
          (m.size_gb || !m.custom) && el("span", { class: "badge " + (m.fit === "good" ? "good" : m.fit === "tight" || m.fit === "unknown" ? "warn" : "bad") }, t("fit_" + m.fit))),
        el("p", { class: "small" }, m.size_gb ? `${t("needs", { n: m.memory_gb })} · ${t("download", { n: m.size_gb })}` : t("ai3_size_unknown"), el("br"),
          m.scored ? t("test_score", { s: m.scored }) : m.custom ? null : t("not_tested"),
          m.tested && !m.custom && el("br"), m.tested && tested(m.tested),
          m.speed && el("br"), m.speed && `${t("ai_per_receipt", { s: m.speed.seconds })} (${m.speed.measured ? t("ai_measured_on", { m: m.speed.on }) : t("ai_estimate")})`,
          m.used?.accuracy != null && el("br"), m.used?.accuracy != null && t("your_score", { a: Math.round(m.used.accuracy * 100), n: m.used.reads })),
        pulling && el("div", {}, el("progress", { max: 100, value: m.pull.percent }), el("div", { class: "small" }, t("installing", { p: m.pull.percent }))),
        m.pull?.error && el("div", { class: "notice bad" }, m.pull.error === "no_vision" ? t("err_no_vision") : m.pull.error),
        mine && el("div", {}, el("progress", { max: testing.of, value: testing.read }), el("div", { class: "small" }, t("ai3_testing", { n: testing.read, of: testing.of }))),
        el("div", { class: "row wrap ui-model-actions" },
          !m.installed && !pulling && el("button", { class: "primary grow", disabled: m.fit === "too_big" && !there, onclick: async () => { if (await sure(t("install_q", { m: m.id, n: m.size_gb }))) act(() => post("/api/models/install", at({ id: m.id }))); } }, t("install")),
          m.installed && !m.active && el("button", { class: "primary grow", onclick: () => act(async () => { await post("/api/models/use", at({ id: m.id })); toast(t("model_changed")); }) }, t("use_model")),
          m.installed && !m.pull?.error && el("button", { class: "secondary grow", disabled: !!testing, onclick: () => act(() => post("/api/models/test", at({ id: m.id }))) }, t("ai3_test")),
          m.installed && el("button", { class: "secondary grow", disabled: !m.loaded, title: m.loaded ? false : t("err_not_loaded"), onclick: () => act(() => post("/api/models/free", at({ id: m.id }))) }, t("free_memory")),
          m.installed && el("button", { class: "secondary grow", onclick: async () => { if (await sure(t(m.active ? "remove_active_q" : "remove_q", { m: m.id }))) act(() => api(`/api/models/${encodeURIComponent(m.id)}?where=${modelsAt}${m.active ? "&force=true" : ""}`, { method: "DELETE" })); } }, t("remove_model"))));
    };
    const st = v.settings || {}, sug = v.suggested, better = v.suggest;
    // AI3: any model from ollama.com, typed in, downloaded with its progress, then tested on made-up receipts
    const typed = el("div", { class: "card" }, el("h3", {}, t("ai3_other_model")),
      el("form", { class: "row wrap", onsubmit: async (e) => { e.preventDefault(); const id = e.target.elements.id.value.trim();
        if (id && await sure(t("ai3_install_q", { m: id }))) act(() => post("/api/models/install", at({ id }))); } },
        el("input", { name: "id", class: "grow", placeholder: "llava:13b", maxlength: 80, spellcheck: false, autocapitalize: "off", "aria-label": t("ai3_other_model") }),
        el("button", { class: "primary" }, t("install"))),
      el("p", { class: "small" }, t("ai3_other_hint")));
    const vs = v.models.find((m) => m.id === v.active)?.tested;
    const suggestCard = better ? el("div", { class: "notice" }, t(better.more_right <= 0 ? "ai3_suggest_speed" : better.faster_s > 0 ? "ai3_suggest" : "ai3_suggest_lines", { m: better.model, n: better.more_right, s: better.faster_s }), " ",
      el("button", { class: "primary", onclick: () => act(async () => { await post("/api/models/use", at({ id: better.model })); toast(t("model_changed")); }) }, t("use_model")))
      : !vs && v.models.some((m) => m.tested && !m.active) ? el("div", { class: "notice" }, t("ai3_test_current", { m: v.active })) : null;
    const here = !there && v.models.find((m) => m.id === v.active), slow = here?.speed && here.speed.seconds > v.slow_seconds ? here.speed.seconds : 0;
    const choose = (label, value, options, key) => el("label", {}, label,
      el("select", { onchange: async (e) => { try { await putJson("/api/models/settings", { [key]: Number(e.target.value) }); toast(t("ai_saved")); } catch (err) { problem(err); } } },  // saved in place: the page stays as it is
        ...options.map(([n, text]) => el("option", { value: n, selected: n === value }, text))));
    const reserves = [...new Set([1, 1.5, 2, 3, 4, st.reserve_gb ?? 2])].sort((a, b) => a - b);
    show(el("button", { class: "link", onclick: viewMore }, icon("back"), t("more")), el("h2", {}, t("ai_model")), 
      placeCard(pl, act),
      pl.where === "other" && el("div", { class: "row wrap models-on" }, el("span", { class: "small" }, t("ai_models_on")), ...["here", "other"].map((w) => el("button", { type: "button", class: "chip" + (w === modelsAt ? " on" : ""),
        "aria-pressed": w === modelsAt ? "true" : "false", onclick: () => { setModelsAt(w); viewModels(); } }, w === "here" ? t("ai_here") : pl.other.replace(/^http:\/\//, "")))),
      !v.runtime && !there && el("div", { class: "notice bad" }, t(v.container ? "runtime_off_docker" : "runtime_off"),
        v.container ? el("pre", { class: "small" }, "docker compose -f compose.yaml -f compose.host.yaml up -d") : null),
      !there && el("div", { class: "card" },
        el("h3", {}, t("ai_suggested"), ": ", sug.id),
        el("p", { class: "small" }, v.picked && sug.id === v.active ? t("ai_picked_start") + " " : "", t("ai_why_" + sug.reason, { n: sug.budget_gb })),
        slow > 0 && pl.where !== "other" ? el("div", { class: "notice" }, t("ai_slow_here", { n: Math.round(slow / 60) })) : null),
      !there && el("div", { class: "card" },
        el("div", { class: "item" }, t("this_device"), el("span", { class: "bold right" }, `${hw.chip || ""} · ${dec(hw.memory_gb)} GB`)),
        el("div", { class: "item" }, t("memory_for_ai"), el("span", { class: "bold" }, `≈ ${dec(hw.budget_gb)} GB`)),
        el("div", { class: "item" }, t("in_memory_now"), el("span", { class: "bold" }, `${dec(v.in_memory_gb)} GB`)),
        el("div", { class: "item" }, t("disk_free"), el("span", { class: "bold" }, `${dec(hw.disk_free_gb)} GB`))),
      !there && el("div", { class: "card" },
        el("h3", {}, t("ai_room")),
        el("div", { class: "item" }, t("ai_free_now"), el("span", { class: "bold" }, `${dec(hw.free_gb)} GB`)),
        choose(t("ai_reserve"), st.reserve_gb, reserves.map((n) => [n, `${dec(n)} GB`]), "reserve_gb"),
        choose(t("ai_keep"), st.keep_alive, st.keep_alive_choices.map((n) => [n, t("ai_minutes", { n })]), "keep_alive")),
      away ? el("div", { class: "card" }, el("div", { class: "notice" }, t("ai_away_models")), v.active && el("p", { class: "small" }, t("ai_chosen_there", { m: v.active })))
        : [suggestCard, typed, ...v.models.map(card)].filter(Boolean));
    // while a model downloads or is tested, look again, unless someone is typing on the page
    if (testing || v.models.some((m) => m.pull && !m.pull.done)) setTimeout(() => { if (navSeq === seq && document.activeElement?.tagName !== "INPUT") viewModels(); }, 1500);
  } catch (e) { problem(e); }
}

// More is a menu: each row opens its own page, and nothing is set on the menu itself.
// A page under a hub (Household, Add-ons, Products, Data and backup) goes back to that hub; any other back to More.
export let backTo = null;
export const backLink = () => el("button", { class: "link", onclick: backTo ? backTo.go : viewMore }, icon("back"), t(backTo ? backTo.label : "more"));
export const via = (go, label, open) => () => { backTo = { go, label }; open(); };
export const subPage = (title, ...cards) => show(backLink(), el("h2", {}, t(title)), ...cards);
export let moreY = 0;  // where the More list was when a row was opened, so going back returns there
export function menuRow(name, title, hint, open, area) {
  return el("button", { class: "menu-row", onclick: () => { moreY = window.scrollY; open(); } }, el("span", { class: "menu-icon", "data-area": area }, icon(name)),
    el("span", { class: "grow" }, el("span", { class: "bold block" }, t(title)), el("span", { class: "tag block" }, t(hint))), icon("forward"));
}
// Two places for products and prices (Hadi, 11 Dec 2026, option B): Products (Products, Names) and Purchases
// (Purchases, Price check). Each is one page with its tabs at the top; every tab keeps its own search, Filter and ⓘ.
// The menu-bar choices stay products, purchases and pricecheck, so a bar someone pinned keeps working.
export const PLACES = { have: ["products", "names"], paid: ["purchases", "pricecheck"] };
const PLACE_TABS = { products: "products", names: "names_tab", purchases: "purchases", pricecheck: "pc_tab" };
export const placeOf = (key) => Object.keys(PLACES).find((p) => PLACES[p].includes(key));
export const placeKeys = (place) => PLACES[place].filter((k) => pageAllowed(k));
export function openTab(key) {
  return ({ products: viewProducts, names: viewNames, purchases: viewPurchases, pricecheck: () => { setPcFromMore(true); viewMarketPick(); } })[key]();
}
// The page's title: the place's name when it shows its tabs, else the page's own (a child who may see only one).
export const placeTitle = (key, own) => t(placeKeys(placeOf(key)).length > 1 ? "place_" + placeOf(key) : own);
// The tabs at the top, in the same segmented look as the Calendar's Day, Week and Month.
export function placeTabs(key) {
  const keys = placeKeys(placeOf(key));
  if (keys.length < 2) return null;
  return el("div", { class: "row place-tabs", role: "tablist", "aria-label": t("place_" + placeOf(key)) }, keys.map((k) =>
    el("button", { type: "button", role: "tab", class: "chip" + (k === key ? " on" : ""), "aria-selected": String(k === key), "data-place-tab": k,
      onclick: () => { if (k !== key) openTab(k); } }, t(PLACE_TABS[k]))));
}
// Back goes to More, unless the place was opened from its own tab on the menu bar.
export const placeBack = (key) => (PLACES[placeOf(key)].some((k) => k === tab && barTabs().includes(k)) ? null
  : el("button", { class: "link", onclick: viewMore }, icon("back"), t("more")));
// More's row for a place: shown when one of its pages may be seen and none is on the menu bar (from there its tabs
// reach the others).
function placeRow(place, onBar) {
  const keys = placeKeys(place);
  if (!keys.length || keys.some((k) => onBar.includes(k))) return null;
  const hint = keys.length > 1 ? "menu_" + place : "menu_" + keys[0];
  return menuRow(place === "have" ? "tag" : "receipt", "place_" + place, hint, () => openTab(keys[0]), place === "have" ? "stock" : "receipts");
}
export function viewMore() {
  page("more");
  setTab("more"); backTo = null; drawChrome();
  const { order } = tabPlan(), onBar = barTabs();
  const pages = { stock: ["stock", "menu_stock"], shop: ["shop", "menu_shop"], calendar: ["calendar", "menu_calendar"], routines: ["repeat", "menu_routines"], kids: ["child", "menu_kids"], waste: ["bin", "menu_waste"], contracts: ["file", "menu_contracts"], statistics: ["chart", "menu_stats"] };
  const group = (title, rows) => rows.some(Boolean) && [el("h3", { class: "group" }, t(title)), el("div", { class: "card tight" }, ...rows)];
  // Products, Purchases and Price check are no rows of their own: each place stands once, where its first page is.
  const seen = new Set();
  const row = (k) => {
    const place = placeOf(k);
    if (place) { if (seen.has(place)) return null; seen.add(place); return placeRow(place, onBar); }
    if (onBar.includes(k) || !pageAllowed(k)) return null;
    return menuRow(pages[k][0], TAB_LABELS[k] || k, pages[k][1], () => { if (k === "routines") { setRoutineMonth(null); setRoutineDay(null); } ({ stock: () => go("stock"), shop: () => go("shop"), calendar: () => go("calendar"), routines: viewRoutines, kids: viewKids, waste: viewWaste, contracts: viewContracts, statistics: viewStats })[k](); }, TAB_AREAS[k]);
  };
  // Four groups by who they're for: the pages everyone uses, my own settings, the family's (admins) and the system (admins).
  show(el("h2", {}, t("more")),
    ...(group("group_pages", order.map(row)) || []),
    ...group("group_me", [menuRow("palette", "profile_title", "menu_profile", viewProfile), menuRow("more", "set_tabs", "menu_tabs", viewTabs)]),
    ...(isAdmin() ? group("group_family", [menuRow("people", "family_people", "menu_people", viewPeople), menuRow("cart", "household_title", "menu_household", viewHousehold)]) : []),
    ...(isAdmin() ? group("group_system", [menuRow("cpu", "ai_model", "menu_ai", viewModels), menuRow("data", "set_data", "menu_data", viewData), menuRow("camera", "photo_title", "photo_menu", viewPhotos), menuRow("phone", "open_on", "menu_phone", viewPhone),
      menuRow("spark", "addons_title", "menu_addons", viewAddons)]) : []),
    el("div", { class: "card tight more-about" }, menuRow("info", "about_title", "menu_about", viewAbout)));
  window.scrollTo(0, moreY);
}
// My profile: everything about me in one place: language, look, my icon, my PIN, signing out.
export function viewProfile() {
  page("profile");
  const heading = (id, title) => el("div",{class:"profile-section-heading"},el("h2",{id},t(title)));
  const language = el("div",{class:"card profile-setting-card"},
    titleRow("h3",t("language"),infoTip(t("language"),()=>[el("p",{class:"small"},t("profile_language_info"))])),
    el("select",{"aria-label":t("language"),onchange:async(e)=>{setLang(e.target.value);store.set("lang",lang);if(person){person.language=lang;await api(`/api/people/${person.id}`,{method:"PATCH",headers:{"content-type":"application/json"},body:JSON.stringify(person)});}drawChrome();viewProfile();}},
      ...[...new Set([...homeLanguages(),lang])].map((l)=>el("option",{value:l,selected:lang===l},LANG_NAMES[l]||l))));
  subPage("profile_title",
    el("section",{class:"profile-section","aria-labelledby":"profile-preferences"},heading("profile-preferences","profile_preferences","profile_preferences_info"),
      el("div",{class:"profile-section-grid"},language,countryLine())),
    el("section",{class:"profile-section","aria-label":t("ui_appearance")},appearanceCard()),
    el("section",{class:"profile-section","aria-labelledby":"profile-account"},heading("profile-account","profile_account"),
      el("div",{class:"profile-section-grid"},lookCard(),iconCard(),!isChild()&&pinCard(),devicesCard())));
}
// The home's country, for everyone to see: it sets how receipts are read and the money. Only an admin changes it.
function countryLine() {
  const x = (home.countries || []).find((k) => k.code === home.country);
  return el("div", { class: "card profile-setting-card" }, titleRow("h3",t("country"),infoTip(t("country"),()=>[el("p",{class:"small"},t("profile_country_info"))])), el("div", { class: "row between" }, el("span", {}, x ? countryName(x) : t("country_other")),
    el("span", { class: "bold" }, home.symbol)));
}
// Your devices (#12): sign out here, or everywhere else, such as a phone you used at a friend's. The number comes
// from the server once the card is shown; without it the card still offers signing out here.
function devicesCard() {
  const note = el("p", { class: "small" }), elsewhere = el("button", { class: "secondary wide", hidden: true, onclick: async () => {
    if (!(await sure(t(n === 1 ? "sign_out_elsewhere_q_one" : "sign_out_elsewhere_q", { n })))) return;
    try { const r = await post("/api/session/elsewhere", {}); toast(t(r.ended === 1 ? "signed_out_one" : "signed_out_n", { n: r.ended })); viewProfile(); } catch (e) { problem(e); }
  } }, icon("lock"), t("sign_out_elsewhere"));
  let n = 0;
  api("/api/session").then((s) => {
    n = s.elsewhere || 0;
    note.textContent = t(n === 0 ? "signed_here_only" : n === 1 ? "signed_elsewhere_one" : "signed_elsewhere", { n });
    elsewhere.hidden = n === 0;
  }).catch(() => {});
  return el("div", { class: "card profile-setting-card" }, titleRow("h3",t("devices_title"),infoTip(t("devices_title"),()=>[el("p",{class:"small"},t("profile_devices_info"))])), note, elsewhere,
    el("button", { class: "secondary wide", onclick: signOut }, icon("lock"), t("sign_out")));
}
// Household (admins): the family's small settings, one row each, and the country (currency and receipts' language).
export function viewHousehold() {
  page("household");
  backTo = null;
  const back = (open) => via(viewHousehold, "household_title", open);
  subPage("household_title",
    el("div", { class: "card tight" }, menuRow("cart", "set_shopping", "menu_shopping", back(viewShoppingSettings)), menuRow("receipt", "set_deposit", "menu_deposit", back(viewDepositSettings)),
      menuRow("bell", "reminders", "menu_reminders", back(viewReminderSettings))),
    countryCard(), weekStartCard());
}
// The first day of the week, for the calendar's week and month for everyone.
function weekStartCard() {
  const save = async (e) => { try { await putJson("/api/settings/week-start", { day: +e.target.value }); await loadCurrency(); toast(t("saved")); } catch (err) { problem(err); } };
  return el("div", { class: "card" }, el("label", {}, t("week_start"), el("select", { onchange: save },
    [1, 2, 3, 4, 5, 6, 0].map((n) => el("option", { value: n, selected: n === firstDay() }, new Date(2026, 0, 4 + n).toLocaleDateString(locale(), { weekday: "long" }))))),
    el("p", { class: "small" }, t("week_start_hint")));
}
// Add-ons (admins): what a family may switch on, with or without the internet.
function viewAddons() {
  page("addons");
  backTo = null;
  subPage("addons_title", el("p", { class: "small" }, t("addons_hint")),
    el("div", { class: "card tight" }, menuRow("globe", "online_title", "menu_online", via(viewAddons, "addons_title", viewOnline)), menuRow("spark", "extras_title", "menu_extras", via(viewAddons, "addons_title", viewExtras))));
}
function viewTabs() {
  page("tabs");
  const { order, on } = tabPlan(), save = () => { store.set("tabs", JSON.stringify({ order, on })); drawChrome(); viewTabs(); };
  const move = (k, by) => { const i = order.indexOf(k); order.splice(i + by, 0, order.splice(i, 1)[0]); save(); };
  const row = (k, i) => el("div", { class: "tab-row" }, el("label", { class: "tick grow" }, el("input", { type: "checkbox", checked: on.includes(k), "aria-label": t(TAB_LABELS[k] || k), onchange: (e) => {
    if (e.target.checked && on.length >= MOST_TABS) { e.target.checked = false; toast(t("tabs_full", { n: MOST_TABS })); return; }
    if (e.target.checked) on.push(k); else on.splice(on.indexOf(k), 1);
    save();
  } }), el("span", { class: "menu-icon", "data-area": TAB_AREAS[k] }, icon(TAB_ICONS[k] || k)), el("span", { class: "grow" }, t(TAB_LABELS[k] || k))),
    el("button", { class: "mini", "aria-label": t("earlier"), disabled: i === 0, onclick: () => move(k, -1) }, icon("up")),
    el("button", { class: "mini", "aria-label": t("later_month"), disabled: i === order.length - 1, onclick: () => move(k, 1) }, icon("down")));
  subPage("set_tabs", el("p", { class: "small" }, t("tabs_hint", { n: MOST_TABS })), el("div", { class: "card tight" }, order.map(row)));
}
// People: everyone sees the family. Only an admin changes it: names, who else is an admin, who is a child, removing a profile.
// There are no passwords, so this stops a wrong tap, not a person who signs in as the admin.
export const isAdmin = () => person?.role === "admin";
// A child (P1): signed in, a parent decides what they may change; money, the Children pages and settings stay hidden.
export const isChild = () => !!person?.child && person?.role !== "admin";  // /api/people says child, never the birth date, unless you are an admin
// What a child may do (P1): one level per page, chosen by a parent (the same lists as household/pin.py LEVELS).
export const MAY_LEVELS = { calendar: ["hidden", "see", "tick", "add", "all"], routines: ["hidden", "see", "tick", "all"], shopping: ["hidden", "see", "tick", "add", "all"],
  stock: ["hidden", "see", "change"], bins: ["hidden", "see", "change"], products: ["hidden", "see", "change"], names: ["hidden", "see", "change"], ask: ["off", "on"], scan: ["off", "on"],
  contracts: ["hidden", "see", "all"], statistics: ["hidden", "see"], pricecheck: ["hidden", "see"] };
// The grown-up pages a child never reaches, whatever is set: they are not offered for a child's profile at all.
export const GROWN_UP_PAGES = ["contracts", "statistics", "pricecheck"];
// Price check belonged to an admin alone until now and stays so until an admin opens it (the same as pin.ADULT_DEFAULT).
export const MAY_ADULT_DEFAULT = { pricecheck: "hidden" };
export const childMay = (page, level) => {
  const steps = MAY_LEVELS[page];
  return !person || isAdmin() || steps.indexOf(person.may?.[page] ?? (isChild() ? steps[0] : MAY_ADULT_DEFAULT[page] ?? steps.at(-1))) >= steps.indexOf(level);
};
// The pages behind each menu key; a page a child may not even see is left out of the bar and More. Money and Children never show.
const CHILD_PAGES = { stock: "stock", shop: "shopping", calendar: "calendar", routines: "routines", waste: "bins", products: "products", names: "names",
  contracts: "contracts", statistics: "statistics", pricecheck: "pricecheck" };
export const pageAllowed = (k) => {
  if (k === "photos") return isAdmin();
  if (k === "names" && oneLanguage()) return false;  // nothing is translated in a one-language home
  if (isChild() && ["kids", "statistics", "purchases", "contracts", "pricecheck"].includes(k)) return false;
  return !CHILD_PAGES[k] || childMay(CHILD_PAGES[k], "see");
};

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setBackTo = (v) => { backTo = v; };
export const setMoreY = (v) => { moreY = v; };
