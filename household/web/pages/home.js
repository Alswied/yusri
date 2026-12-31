// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The home page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { activateUserAppearance } from "../appearance.js";
import { areaChip, barTabs, cardTitle, choosePerson, drawChrome, go, lives, nextPage, page, setNextPage, loadFailed } from "../chrome.js";
import { $, aiOff, amount, api, applyLook, askPersonPin, categoryPicker, checkAi, counted, dragHandle, el, forgetKeptData, home, icon, lang, loadCategories, loadPersonPrefs, localeTag, modal, nameKey, navSeq, niceDate, openAfresh, person, personGone, post, prefsTimer, prefsWaiting, problem, pushBack, pushHere, rowMenu, sendPersonPrefs, sendWaiting, setAiOff, setLang, setPerson, setPrefsWaiting, shown, shownKey, soon, store, t, titleRow, unreachable, waitingTicks } from "../core.js";
import { dateLocale } from "../date-picker.js";
import { eventForm, fromIso, locale, people, personSelectOne, setPeople } from "./calendar.js";
import { contractPage, viewContracts } from "./contracts.js";
import { viewData, viewPhone } from "./data.js";
import { digestCard, stickersCard, useFirstCard } from "./extras.js";
import { binDot, viewKids } from "./kids.js";
import { pcFromMore, setPcFromMore, viewMarketPick } from "./market.js";
import { childMay, isAdmin, isChild, pageAllowed, viewModels } from "./models.js";
import { viewPhotos } from "./photos.js";
import { viewPurchases } from "./purchases.js";
import { routineColumnsCard, routineDay, routineMonth, setRoutineDay, setRoutineMonth, viewRoutines } from "./routines.js";
import { field, fileButton, openReview, pendingScan, productField, save, scan, scanWait } from "./scan.js";
import { viewPeople } from "./settings.js";
import { buys, viewStats } from "./stats.js";
import { checkRow } from "./training.js";
import { viewWaste } from "./waste.js";
import { familyLittleWins, familyStarMembers, familyToday, scheduleHome } from "../schedule-ui.js";

export let homeGlintOnEntry = false;
// Choosing who you are signs this device in as that person (P1), with their PIN if they have one.
export async function pick(p) {
  if (person?.id === p.id) return go("scan");  // already you on this device: back in, with no PIN
  const takesOver = person !== null;
  const previousPersonId = store.get("person");
  clearTimeout(prefsTimer); await sendPersonPrefs(); setPrefsWaiting({});  // the last change belongs to whoever made it, never the next person
  try { await post("/api/session", { person_id: p.id, endpoint: (await pushHere())?.endpoint }); }
  catch (e) {
    if (e.message !== "pin_needed") return problem(e);
    if (!(await askPersonPin(p))) return;
  }
  if (typeof activateUserAppearance === "function") activateUserAppearance(p.id, previousPersonId);
  if (takesOver) {  // nothing the last person typed, asked, searched or had open is left for the next one (T19)
    store.set("person", String(p.id)); store.set("lastPerson", String(p.id));
    if (p.theme) store.set("theme", p.theme);
    return openAfresh();
  }
  forgetKeptData();  // this is somebody else now: the last person's kept answers are not theirs to be given
  setPerson(p); setLang(p.language); store.set("person", String(p.id)); store.set("lastPerson", String(p.id)); store.set("lang", lang);
  if (typeof applyLook === "function") applyLook();
  if (p.theme) { store.set("theme", p.theme); applyLook(); }  // their own colour on any phone they sign in on
  if (await loadPersonPrefs()) applyLook();  // their look, tabs and Home cards from any device they used (Q8)
  drawChrome(); go("scan"); pushBack();
}
// Sign out on this device: the next person chooses themselves, and a person with a PIN types it again. Their reminders stop on
// this phone too, until they sign in here again (pushBack): the browser keeps its address, Yusri forgets it.
export async function signOut() {
  clearTimeout(prefsTimer); await sendPersonPrefs(); setPrefsWaiting({});
  if (waitingTicks().length) await sendWaiting();
  const sub = await pushHere();
  if (sub) { try { await post("/api/push/unsubscribe", { endpoint: sub.endpoint }); } catch { await sub.unsubscribe().catch(() => null); } }  // not told: then the browser gives the address up
  try { await api("/api/session", { method: "DELETE" }); } catch (e) { return problem(e); }
  personGone();
}

export function reminderText(r) {
  if (r.days_left < -1) return counted("rem_expired", -r.days_left);
  if (r.days_left === -1) return t("rem_expired_one");
  if (r.days_left === 0) return t("rem_today");
  if (r.days_left === 1) return t("rem_tomorrow");
  return counted("rem_soon", r.days_left);
}
// What has run out is thrown away, what has not is used: that is the button. The other three stand behind ⋯ (UX-16).
function reminderCard(r) {
  const act = async (fn) => { try { await fn(); viewScan(); } catch (e) { problem(e); } };
  const consume = (reason) => act(() => post(`/api/stock/${r.product_id}`, { person_id: person?.id, change: -r.quantity, reason }));
  const respond = (action) => act(() => post("/api/reminders", { person_id: person?.id, product_id: r.product_id, expires_on: r.expires_on, action, days: 3 }));
  const late = r.days_left < 0, name = shown(r.name);
  const [first, second] = late ? ["thrown", "used"] : ["used", "thrown"];
  return el("div", { class: "item" },
    el("div", { class: "grow" }, el("div", { class: "bold" }, name),
      el("div", { class: "tag " + (late ? "expired" : "soon") }, `${reminderText(r)} · ${t("rem_left", { q: `${amount(r.quantity)}${r.unit ? " " + r.unit : ""}` })}`),
      r.category === "medicine" && late && el("div", { class: "tag" }, t("rem_medicine"))),
    el("button", { class: "secondary", type: "button", "aria-label": `${t(first)}: ${name}`, onclick: () => consume(first) }, t(first)),
    rowMenu(name, [[second === "thrown" ? "trash" : "check", t(second), () => consume(second)], ["clock", t("later"), () => respond("snooze")],
      ["bellOff", t("dismiss"), () => respond("dismiss")]]));
}
// Each request stands alone, except a short follow-up that leans on the one before (Q4); nothing changes until someone confirms.
// iOS pauses Yusri the moment you switch apps and drops a question still waiting for the AI. The question has an id:
// back in Yusri it's asked again with the same id, and the server hands over the answer it made meanwhile (P3).
const newAskId = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`);
async function askOnce(body, ask_id = newAskId()) {
  for (let tries = 0; ; tries++) {
    try { return await post("/api/ask", { ...body, ask_id }); } catch (e) {
      if (!unreachable(e) || tries >= 3) throw e;
      if (document.hidden) await new Promise((back) => document.addEventListener("visibilitychange", function once() {
        if (!document.hidden) { document.removeEventListener("visibilitychange", once); back(); } }));
      else await new Promise((wait) => setTimeout(wait, 1500));
    }
  }
}
// The last question and its answer stay on Home until you clear them with ✕ or ask the next one, so you can follow a
// guide's steps on other pages and come back. Asked and left at once: Home shows Yusri still thinking, then the answer.
// A short follow-up ("and tomorrow?") leans on the question shown here: its id goes along as `follows` (Q4). ✕ forgets it.
export let asked = null;  // { text, waiting, r, open, id }
// A question being typed survives Home drawing itself again (new data from another phone, coming back to the page):
// the words stay, and the cursor comes back to where it was if it was in the box.
export const askDraft = { text: "", focused: false, at: 0 };
export let askDockOpen = false;
export function askBox(floating = false) {
  // A box that grows with the question. On a computer Enter asks and Shift+Enter starts a new line. A phone's keyboard
  // has no Shift+Enter, so there Return starts a new line and the Ask button asks: Return used to send half a question.
  const touch = matchMedia("(pointer: coarse)").matches;
  const answer = el("div", { class: "ask-answer" });
  const fit = () => {  // as tall as the text, its border included, so no scrollbar shows until it can't grow more
    input.style.height = "auto";
    input.style.height = `${input.scrollHeight + input.offsetHeight - input.clientHeight}px`;
    input.classList.toggle("full", input.scrollHeight > input.clientHeight + 1);
  };
  const input = el("textarea", { class: "grow", maxlength: 300, rows: 1, placeholder: t("ask_hint"), "aria-label": t("ask"), enterkeyhint: touch ? "enter" : "send",
    oninput: () => { askDraft.text = input.value; askDraft.at = input.selectionStart; fit(); },
    onfocus: () => { askDraft.focused = true; }, onblur: () => { askDraft.at = input.selectionStart; setTimeout(() => { if (input.isConnected) askDraft.focused = false; }); },  // a box taken away by a redraw keeps it
    onkeydown: (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !touch) { e.preventDefault(); input.form.requestSubmit(); } } });
  // Ask opens and sends with the AI off too (Hadi, 23 Dec 2026): code answers what it can, and only a question that needs
  // the AI brings the pop-up, from problem(), with the question kept in the box (askAndShow).
  const button = el("button", { class: "primary", type:"submit" }, t(floating ? "ask" : "ask_send"));
  const send = (e) => { e.preventDefault(); const text = input.value.trim(); if (text) { askDraft.text = ""; askAndShow(text); } };
  const card = el("div", { class:"card ask-card" + (floating ? " ui-ask-floating" : "") },
    !floating && cardTitle("spark", "home", t("ask")), el("form", { class: "row ask-form", onsubmit: send }, input, button), answer);
  if (askDraft.text) {  // typed and not asked yet: it wins over the last question shown
    input.value = askDraft.text;
    const back = askDraft.focused;
    setTimeout(() => { fit(); if (back && input.isConnected && (!floating || askDockOpen)) { input.focus({ preventScroll: true }); input.setSelectionRange(askDraft.at, askDraft.at); } });
  } else if (asked) { input.value = asked.text; setTimeout(fit); }
  paintAsk(answer, button);
  if (!floating) return card;
  card.id = "home-ask-panel";
  card.hidden = !askDockOpen;
  const toggle = (open) => {
    askDockOpen = open;
    card.hidden = !open;
    launcher.setAttribute("aria-expanded", String(open));
    if (open) {
      fit();
    } else launcher.focus({preventScroll:true});
  };
  const launcher = el("button", {type:"button", class:"ui-ask-launcher",
    "aria-label":t("ask"), "aria-expanded":String(askDockOpen), "aria-controls":card.id,
    onclick:() => toggle(!askDockOpen)}, icon("spark"));
  return el("div", {class:"ui-ask-dock", onkeydown:(event) => {
    if (event.key === "Escape" && askDockOpen) { event.preventDefault(); toggle(false); }
  }}, launcher, card);
}
// Somebody may be in danger while the AI still thinks, and on a small computer that takes long. So the server says at once, without the AI,
// whether the line to call the emergency number belongs to the sentence, and it shows if no answer has come after 5 seconds. It goes with
// the answer, which says it itself where it is needed. No connection or a refusal: nothing here, the question itself tells the person.
// Behind a call for help (`stays`) it does not wait: the call stood there a moment ago.
const LINE_AFTER = 5000;
async function lineMeanwhile(mine, follows) {
  const since = Date.now();
  let line = null, stays = false;
  try {
    const r = await fetch("/api/ask/line", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text: mine.text, language: lang, person_id: person?.id, ...(follows ? { follows } : {}) }) });
    if (r.ok) ({ line, stays } = await r.json());
  } catch { /* the question itself says what is wrong */ }
  if (line) setTimeout(() => { if (asked === mine && mine.waiting) { mine.line = line; paintAsk(); } }, stays ? 0 : Math.max(0, LINE_AFTER - (Date.now() - since)));
}
// Asks and keeps the question with its answer. A newer question replaces it; an answer for an older one is dropped.
export async function askAndShow(text, topic = null) {
  const before = asked, follows = !topic && asked && !asked.waiting && asked.r ? asked.id : null;
  const mine = { text, waiting: true, open: true, id: newAskId() };
  asked = mine;
  paintAsk();
  if (!topic) lineMeanwhile(mine, follows);
  try {
    const r = await askOnce({ text, language: lang, person_id: person?.id, ...(topic ? { topic } : {}), ...(follows ? { follows } : {}) }, mine.id);
    const offers = (r.parts || [r]).flatMap((part) => part.proposals);
    if (offers.some((p) => p.fields.includes("category"))) await loadCategories();
    if (offers.some((p) => p.fields.includes("person_id"))) setPeople(await api("/api/people"));
    if (asked === mine) Object.assign(mine, { waiting: false, r });
  } catch (err) {
    if (asked === mine) {
      asked = before?.r?.call || before?.r?.after_call ? before : null;  // a call for help is not lost with the connection
      if (!topic && !askDraft.text) askDraft.text = text;  // not answered: the words stay in the box, on a redraw too
    }
    problem(err);
  }
  paintAsk();
}
// Draws the kept question into Home's Ask card, wherever Home is drawn now (nothing happens on another page).
export function paintAsk(answer = document.querySelector(".ask-card .ask-answer"), button = document.querySelector(".ask-card .ask-form .primary")) {
  if (!answer) return;
  if (button) button.disabled = !!asked?.waiting;
  if (!asked) return answer.replaceChildren();
  if (asked.waiting) return answer.replaceChildren(el("div", { class: "ask-head row", role: "status" }, el("span", { class: "spin small-spin" }), el("span", { class: "grow small" }, t("ask_wait"))),
    asked.line ? el("p", { class: "notice bad ask-line", role: "alert" }, asked.line) : "");
  const fold = el("button", { class: "mini", type: "button", "aria-expanded": String(asked.open), "aria-label": t(asked.open ? "ask_fold" : "ask_unfold"), title: t(asked.open ? "ask_fold" : "ask_unfold"),
    onclick: () => { asked.open = !asked.open; paintAsk(); } }, icon(asked.open ? "fold" : "unfold"));
  const clear = el("button", { class: "mini", type: "button", "aria-label": t("ask_clear"), title: t("ask_clear"), onclick: () => {
    asked = null; askDraft.text = ""; const box = document.querySelector(".ask-form textarea"); if (box) { box.value = ""; box.dispatchEvent(new Event("input", { bubbles: true })); } paintAsk(); } }, icon("x"));
  const head = el("div", { class: "ask-head row" }, el("span", { class: "grow small ask-q" }, asked.open ? t("ask_answer") : asked.r.text || t("ask_answer")), fold, clear);
  const body = el("div");
  if (asked.open) drawAnswer(body, asked.r);
  answer.replaceChildren(head, body);
}
function drawAnswer(answer, r) {
  answer.replaceChildren(...(r.parts ? [el("p", { class: "gap" }, r.text), ...r.parts.map((part) => { const box = el("div"); box.append(...askReply(part, box)); return box; })] : askReply(r, answer)));
}
function askReply(r, answer) {
  const follows = r.follows && el("p", { class: "small ask-follows" }, icon("follow"), " ", t("ask_follows", { q: r.follows }));
  const openIt = r.open && el("button", { class: "link", type: "button", onclick: () => { if (r.open === "stats") { go("more"); viewStats(); } else if (r.open === "routines") { go("more"); setRoutineMonth(null); setRoutineDay(null); viewRoutines(); } else if (r.open === "kids") { go("more"); viewKids(); } else if (r.open === "waste") { go("more"); viewWaste(); } else if (r.open === "contracts") openPage("contracts", viewContracts); else if (r.open === "pricecheck") openPage("pricecheck", () => { setPcFromMore(true); viewMarketPick(); }); else if (r.open === "photos") { go("more"); viewPhotos(); } else if (r.open === "data") { go("more"); viewData(); } else if (r.open === "models") { go("more"); viewModels(); } else if (r.open === "phone") { go("more"); viewPhone(); } else go(r.open); } }, icon("forward"), t(r.open === "shop" ? "shop" : r.open === "calendar" ? "calendar" : r.open === "routines" ? "routines" : r.open === "kids" ? "kids" : r.open === "waste" ? "waste" : r.open === "contracts" ? "contracts" : r.open === "pricecheck" ? "pricecheck" : r.open === "photos" ? "photo_title" : r.open === "data" ? "set_data" : r.open === "models" ? "ai_model" : r.open === "phone" ? "open_on" : "statistics"));
  return [follows, ...(r.text || "").split("\n\n").map((part) => part && el("p", { class: "gap" }, part)),
    // An answer worded from the guide: the guide's own paragraphs fold away under it, to check it on a phone too
    ...(r.sources ? [el("details", { class: "ask-sources" }, el("summary", {}, r.rows[0].text), ...r.rows.slice(1).map((row) => el("p", { class: "small" }, row.text)))]
      : r.rows.map((row) => el("div", { class: "item" }, el("div", { class: "grow" }, row.text, row.sub && el("div", { class: "tag" }, row.sub))))),
    // A form saved or cancelled stays that way when Home is drawn again, so nothing is saved twice.
    ...r.proposals.map((p) => (p.saved ? el("p", { class: "gap" }, icon("check"), " ", t("ask_saved")) : p.cancelled ? null : proposalCard(p, r, answer))), openIt,
    checkRow(r)].filter(Boolean);  // ✓ / ✗ for training data, only when an admin switched it on (ML8)
}
function proposalCard(p, r, answer) {
  const d = { ...p.data }, input = (label, key, attrs = {}) => field(label, { value: d[key] ?? "", ...attrs }, (v) => { d[key] = v; });
  const parts = { name: () => productField(t("name"), { value: d.name ?? "", maxlength: 200, required: true }, (v) => { d.name = v; }), quantity: () => input(t("quantity"), "quantity", { inputmode: "decimal", required: true }),
    category: () => categoryPicker(d, () => {}), expires_on: () => input(t("expires"), "expires_on", { type: "date" }), note: () => input(t("note"), "note", { maxlength: 500 }),
    title: () => input(t("title_field"), "title", { maxlength: 200, required: true }), person_id: () => personSelectOne(d.person_id, (v) => { d.person_id = v; }),
    due_on: () => input(t("due"), "due_on", { type: "date" }), starts_on: () => input(t("date"), "starts_on", { type: "date", required: true }), start_time: () => input(t("start_time"), "start_time", { type: "time" }) };
  const save = async (e) => {
    e.preventDefault();
    try { await post("/api/ask/confirm", { request_id: r.request_id, action: p.action, data: d, person_id: person?.id }); p.saved = true; paintAsk(); }
    catch (err) { problem(err); }
  };
  return el("form", { class: "line", "data-keep": "", onsubmit: save }, el("div", { class: "bold" }, p.title), p.note && el("div", { class: "tag" }, p.note), ...p.fields.map((k) => parts[k]()),
    el("div", { class: "row gap" }, el("button", { class: "secondary", type: "button", onclick: () => { p.cancelled = true; paintAsk(); } }, t("cancel")), el("button", { class: "primary grow" }, t("ask_confirm"))));
}
// Home opens with a greeting and up to three cards for today. Every count comes from code; a tap opens the page behind it.
// Which greeting the hour asks for. Home's minute look uses it too, to see whether the greeting is still the right one.
export const greetingPart = (hour = new Date().getHours()) => (hour >= 5 && hour < 12 ? "morning" : hour >= 12 && hour < 18 ? "day" : "evening");
export function greeting(choose = null, clock = null, add = null) {
  const part = greetingPart(clock?.now ? Number(clock.now.slice(11,13)) : new Date().getHours());
  const edit = choose && el("button", { class: "mini greet-edit", type: "button", "aria-label": t("home_cards"), title: t("home_cards"), onclick: choose },
    el("span", {class:"ui-home-action-icon"}, icon("edit")), el("span", {class:"ui-home-action-label"}, t("edit")));
  const date = clock?.today ? fromIso(clock.today) : new Date();
  const dateLocale = localeTag();
  const fullDate = date.toLocaleDateString(dateLocale, {weekday:"long",day:"numeric",month:"long"});
  const fullGreeting = t("greet_" + part, { name: person?.name || "" });
  const shortGreeting = t("greet_short", { name: person?.name || "" });
  return el("div", { class: "greet row" }, el("div", { class: "grow" }, el("h2", {
    class: "greet-hi", "data-greeting-full":fullGreeting, "data-greeting-short":shortGreeting, "aria-label":fullGreeting, title:fullGreeting
  }, fullGreeting),
    el("div", {class:"greet-date", title:fullDate, "data-visible-date":"full"},
      el("span", {"data-date-format":"full"}, fullDate),
      [
        ["medium", {weekday:"long",day:"numeric",month:"short"}],
        ["short", {weekday:"short",day:"numeric",month:"short"}],
        ["minimal", {day:"numeric",month:"short"}]
      ].map(([format, options]) =>
        el("span", {"data-date-format":format}, date.toLocaleDateString(dateLocale, options))))),
    el("div", {class:"ui-home-header-actions"}, add, edit));
}
// A profile can arrange Home on this device. Existing device choices are its starting point.
const HOME_SECTIONS = {
  summary:["tasks", "bins", "running"],
  today:["agenda", "wins", "stickers", "task_list", "overdue", "routine_columns"],
  more:["standing_out", "contracts", "weekly_summary", "use_first", "attention", "pending_receipts"]
};
const homeCardKey = () => person ? `homeHidden:${person.id}` : "homeHidden";
const homeRoutineMigrationKey = () => person ? `homeRoutineColumnsV2:${person.id}` : "homeRoutineColumnsV2";
const homeOrderKey = () => person ? `homeOrder:${person.id}` : "homeOrder";
export const homeHidden = () => {
  try {
    const saved = JSON.parse(store.get(homeCardKey()) ?? store.get("homeHidden") ?? "[]");
    const hidden = Array.isArray(saved) ? saved : [];
    if (!store.get(homeRoutineMigrationKey())) {
      const migrated = hidden.filter((key) => !["routines_today", "routine_columns"].includes(key));
      if (migrated.length !== hidden.length) store.set(homeCardKey(), JSON.stringify(migrated));
      store.set(homeRoutineMigrationKey(), "1");
      return migrated;
    }
    return hidden.filter((key) => key !== "routines_today");
  } catch { return []; }
};
export const homeCardOn = (key) => !homeHidden().includes(key);
function homeSectionOrder(section, preferences) {
  const keys = HOME_SECTIONS[section], saved = preferences?.[section];
  return [...new Set([...(Array.isArray(saved) ? saved.filter((key) => keys.includes(key)) : []), ...keys])];
}
export function homeOrder() {
  try { return JSON.parse(store.get(homeOrderKey()) || "{}") || {}; } catch { return {}; }
}
export function homeItem(key, node) {
  if (!node) return null;
  node.dataset.homeCard = key;
  return node;
}
export function orderedHomeItems(section, nodes) {
  const order = homeSectionOrder(section, homeOrder());
  return nodes.filter((node) => node && order.includes(node.dataset.homeCard))
    .sort((a,b) => order.indexOf(a.dataset.homeCard) - order.indexOf(b.dataset.homeCard));
}
function chooseHomeCards(available) {
  const hidden = new Set(homeHidden()), order = {...homeOrder()};
  const body = el("div", {class:"ui-home-card-options", "data-keep":"off"});
  const draw = (focusKey = null) => {
    const row = (key, section, index, list) => {
      const label = t(key === "running" ? "ui_home_summary_shopping" : "home_card_" + key);
      const fixed = section === "summary";
      const put = (from, to) => {
        list.splice(to, 0, list.splice(from, 1)[0]);
        const moved = new Set(list), reordered = list.values();
        order[section] = homeSectionOrder(section, order).map((id) => moved.has(id) ? reordered.next().value : id);
        store.set(homeOrderKey(), JSON.stringify(order));
        draw(key);
      };
      const move = (offset, direction) => el("button", {type:"button", class:"mini", disabled:index + offset < 0 || index + offset >= list.length,
        "aria-label":t(direction, {name:label}), "data-order-focus":`${key}:${offset}`, onclick:() => put(index, index + offset)}, icon(offset < 0 ? "up" : "down"));
      return el("div", {class:"ui-home-option-row", "data-drag-row":section ? key : null},
        section && list.length > 1 && dragHandle(t("drag_hint"), put),
        fixed ? el("span", {class:"grow"}, label) : el("label", {class:"tick mk-opt grow"},
          el("input", {type:"checkbox", checked:!hidden.has(key), "data-home-card":key, onchange:(event) => {
            if (event.target.checked) hidden.delete(key); else hidden.add(key);
            store.set(homeCardKey(), JSON.stringify([...hidden]));
          }}), label),
        section && move(-1, "ui_home_move_up"), section && move(1, "ui_home_move_down"));
    };
    const visible = (key) => available[key] !== false;
    body.replaceChildren(...[
      visible("receipt") ? row("receipt") : null,
      visible("next_up") ? row("next_up") : null,
      ...Object.keys(HOME_SECTIONS).map((section) => {
        const list = homeSectionOrder(section, order).filter(visible);
        return list.length ? el("section", {}, el("h4", {}, t("ui_home_section_" + section)),
          el("div", {}, list.map((key,index) => row(key,section,index,list)))) : null;
      })
    ].filter(Boolean));
    if (focusKey) body.querySelector(`[data-order-focus^="${focusKey}:"]:not(:disabled)`)?.focus({preventScroll:true});
  };
  draw();
  return modal((finish) => [
    el("h3", {id:"home-card-settings-title"}, t("home_cards")),
    el("p", {class:"small"}, t("ui_home_order_hint")),
    body, el("button", {class:"primary wide", type:"button", onclick:() => finish(true)}, t("filter_done"))
  ], "home-card-settings-title").then(() => viewScan());
}
export const openPage = (name, view) => (barTabs().includes(name) ? go(name) : (go("more"), view()));
// "Bins · Tonight" is what a card is and what it says. On the card stands the second half: the picture says the first (UX-17), and a
// screen reader hears both.
function summaryCard(name, area, what, value, sub, open, beside = null) {
  const card = todayCard(name, area, value, sub, open, beside);
  card.setAttribute("aria-label", `${what}: ${[value, sub].filter(Boolean).join(", ")}`);
  return card;
}
const halves = (said) => said.split(" · ");
// The bins of a day as dots in the family's own colours, so the card stays as low as its neighbours however long their names are (Hadi, 26 Dec
// 2026). A dot alone must tell them apart: without a colour, or with one that another bin has too, the bin's first letter stands in it.
const binDots = (bins) => el("span", { class: "bin-dots", "aria-hidden": "true" }, bins.map((b) => {
  const same = (x) => (x.color || "").toLowerCase() === (b.color || "").toLowerCase();
  return b.color && bins.filter(same).length === 1 ? binDot(b.color) : el("span", { class: "bin-dot bin-letter" }, [...String(b[nameKey()] || "?")][0]);
}));
function todayCard(name, area, big, sub, open, beside = null) {
  const words = el("span", { class: "today-big block" }, big);
  return el("button", { class: "today-card" + (beside ? " one-line" : ""), "data-area": area, onclick: open }, areaChip(name, area), el("span", { class: "grow" }, beside ? el("span", { class: "big-row" }, words, beside) : words, sub && el("span", { class: "today-sub block" }, sub)), icon("forward"));
}
// The number and its word stay on one line (Hadi, 25 Dec 2026): where the full word has no room, a language with a short form shows that ("8 Aufg."). A
// language without one says "{full}" in its table and keeps its own wrapping. Looked at anew when the card gets another width.
export function shortWhereTight(card, full, short) {
  const words = card.querySelector(".today-big");
  if (short === full || typeof ResizeObserver === "undefined") return;
  const fit = () => {
    const range = document.createRange();
    words.style.whiteSpace = "nowrap"; words.textContent = full; range.selectNodeContents(words);
    if (range.getBoundingClientRect().width > words.clientWidth + .5) words.textContent = short;
  };
  new ResizeObserver(fit).observe(card);
}
function todayCards(day, summary, deals) {
  const tasks = day.overdue.length + day.today.tasks.length, late = day.overdue.length, hide = new Set(homeHidden());
  const list = [];
  const add = (key, card) => list.push(homeItem(key, card));
  if (childMay("calendar", "see")) {
    const full = counted("tasks", tasks), sub = late ? t("card_late", { n: late }) : "", card = todayCard("checkbox", "calendar", full, sub, () => go("tasks"));
    card.setAttribute("aria-label", [full, sub].filter(Boolean).join(", "));  // heard in full, whatever stands on the card
    shortWhereTight(card, full, t("tasks_short", { n: tasks, full }));
    add("tasks", card);
  }
  const b = summary?.bins;
  if (b && pageAllowed("waste")) {
    const when = new Date(b.day + "T12:00:00"), soon = (when - new Date()) / 864e5 < 6;
    const named = b.bins.map((x) => (x[nameKey()])).join(", ");
    const dayLabel = when.toLocaleDateString(localeTag(), soon ? { weekday: "short" } : { day: "numeric", month: "short" });  // "29 Dec": the whole date broke in the middle
    add("bins", summaryCard("bin", "bins",
      ...halves(b.tonight ? t("ui_home_summary_bins_tonight") : t("ui_home_summary_bins_on", {d:dayLabel})), named, () => openPage("waste", viewWaste), binDots(b.bins)));
  }
  if (!b && pageAllowed("waste")) add("bins", summaryCard("bin", "bins",
    ...halves(t(summary ? "ui_home_summary_bins_none" : "ui_home_summary_bins_unavailable")), "", () => openPage("waste", viewWaste)));
  if (pageAllowed("shop")) add("running", summaryCard("shop", "shop", t("ui_home_summary_shopping"),
    Number.isInteger(summary?.on_list) ? counted("items", summary.on_list) : "—", "", () => go("shop")));
  if (summary) {
    const out = summary.standing_out;  // What stands out (ML7): only when something is new
    if (out && !hide.has("standing_out")) add("standing_out", todayCard("chart", "stats", counted("card_out", out), t("card_out_sub"), () => openPage("statistics", viewStats)));
  }
  // Contracts (C1, C6, C7): only while a last day to cancel or an expiry is coming up. Never for a child (the route refuses).
  const first = deals?.[0];
  if (first && !hide.has("contracts")) {
    const d = fromIso(first.day).toLocaleDateString(locale(), { weekday: "short", day: "2-digit", month: "2-digit" });
    add("contracts", todayCard("file", "contracts", t(first.kind === "contract" ? "card_con_cancel" : "card_con_expires", { n: first.name, d }),
      deals.length > 1 ? t("card_con_more", { n: deals.length - 1 }) : t(first.kind === "contract" ? "card_con_sub" : "card_con_sub_paper"),
      () => (deals.length > 1 ? openPage("contracts", viewContracts) : (openPage("contracts", viewContracts), contractPage(first.id)))));
  }
  return list;
}
// What a new home can do first, on a Home that has nothing to show yet (FN-18, as on the iPhone). It leaves by itself once there is
// something, or when it is closed. For an admin: the first person of a home is one.
export function isNewHome({ family, day, due, deals, drafts, upcoming }) {
  return family.length === 1 && !day.today.events.length && !day.today.tasks.length && !(day.today.done || []).length && !day.overdue.length
    && !due.length && !deals?.length && !drafts?.length && !upcoming?.event;
}
const firstStepsKey = () => `firstStepsClosed:${person.id}`;
function firstStepsCard(today) {
  if (!person || !isAdmin() || store.get(firstStepsKey())) return null;
  const step = (picture, words, open) => el("button", { type: "button", class: "menu-row", onclick: open }, icon(picture), el("span", { class: "grow" }, words), icon("forward"));
  const card = el("section", { class: "card first-steps", "aria-label": t("first_steps") },
    titleRow("h3", t("first_steps"), el("button", { class: "mini", type: "button", "aria-label": `${t("close")}: ${t("first_steps")}`, title: t("close"),
      onclick: () => { store.set(firstStepsKey(), "1"); card.remove(); } }, icon("x"))),
    step("people", t("first_people"), () => { go("more"); viewPeople(); }),
    childMay("calendar", "add") && step("calendar", t("first_calendar"), () => eventForm({ starts_on: today, repeat: "none", person_id: null })),
    pageAllowed("waste") && step("bin", t("first_waste"), () => openPage("waste", viewWaste)));
  return card;
}
export const WIDE = matchMedia("(min-width: 1000px)");  // the family board moves its controls into the top bar on a computer
export async function viewScan() {
  const enteringHome = homeGlintOnEntry || shownKey !== "home";
  homeGlintOnEntry = false;
  page("home");
  const requestSequence = navSeq;
  // No loading card: it was put here on 4 Dec 2026 to cover the wait, but it only announced the wait without
  // shortening it, and Home still took longer than every other tab (Hadi, 5 Dec 2026). The page the family was on
  // stays until Home has its answers and draws once.
  if (!nextPage) setNextPage("home");
  const reading = pendingScan();  // a scan still reading when the screen went off or the page closed
  // Home waits for its data and draws once, like every other tab; drawing an empty page first made it flicker twice.
  const draw = (cards, rest = [], familyItems = [], eligibleWins = false) => {
    lives(viewScan);
    // Every account has the same layout; a child only has less access (Hadi, 4 Dec 2026). The kids' view (H5) adds
    // the sticker card and keeps upload away, nothing about money, medicine or receipts; it never changes the layout.
    const receiptCardOn = homeCardOn("receipt");
    const capture = childMay("scan", "on") && receiptCardOn &&
      fileButton("primary wide", t("ui_scan_receipt"),
        {look:"camera", accept:"image/*", capture:"environment", onfile:scan, needsAi:true, displayText:t("ui_receipt_capture_short")});
    const upload = !kid?.on && childMay("scan", "on") && receiptCardOn &&
      fileButton("secondary wide", t("ui_upload_receipt"),
        {look:"file", accept:"image/*,application/pdf", onfile:scan, needsAi:true, displayText:t("ui_receipt_upload_short")});
    if (capture && enteringHome) capture.classList.add("ui-receipt-glint");
    const canSeeCalendar = childMay("calendar", "see"), canScan = childMay("scan", "on");
    const available = {next_up:canSeeCalendar, agenda:canSeeCalendar, tasks:canSeeCalendar,
      task_list:canSeeCalendar, overdue:canSeeCalendar, wins:eligibleWins,
      bins:pageAllowed("waste"), running:pageAllowed("shop"), standing_out:pageAllowed("statistics"),
      contracts:pageAllowed("contracts"), routine_columns:pageAllowed("routines") && family.length > 0,
      stickers:Boolean(kid?.on), receipt:canScan, weekly_summary:Boolean(week), use_first:Boolean(useFirst)};
    const choose = () => chooseHomeCards(available);
    const pending = canScan && drafts?.length > 0;
    const start = (capture || upload) && el("section", {class:"card ui-receipt-card"},
      el("div", {class:"ui-receipt-heading"}, el("h2", {class:"ui-section-title"},
        el("button", {type:"button", class:"ui-receipt-title-button", "aria-label":t("ui_receipts_title"), title:t("ui_receipts_title"),
          onclick:() => {
            Object.assign(buys, {search:"", month:"", range:null, store:"", category:"", person:"", source:"receipt", view:"receipts"});
            viewPurchases();
          }}, el("span", {class:"ui-receipt-title-icon", "aria-hidden":"true"}, icon("receipt")), t("ui_receipts_title"))),
        el("div", {class:"ui-receipt-action-group"}, capture, upload)),
      pending && el("div", {class:"ui-receipt-status"},
        el("span", {role:"status"}, t(drafts.length === 1 ? "ui_receipt_ready_one" : "ui_receipt_ready_many", {n:drafts.length})),
        el("button", {type:"button",class:"link",onclick:() => openReview(drafts[0])}, t("check"))));
    scheduleHome(cards, start, rest.flat().filter(Boolean), upcoming, kid, familyItems, choose, isNewHome({family, day, due, deals, drafts, upcoming}) && firstStepsCard(day.today.date));
    if (reading) scanWait(reading);
  };
  let status, drafts, due, day, family, doing, allDoing, summary, useFirst, week, kid, deals, starred, upcoming, awardRoutines;
  const showWins = pageAllowed("routines");
  try {
    // One request, not fourteen. A phone opens at most six connections to one server, so Home's fourteen queued in
    // waves and it appeared later than every other tab, which ask for two or three. /api/home-start asks for all of
    // them inside the server, each still behind its own permission, and sends one answer (Hadi, 5 Dec 2026).
    const all = await api(`/api/home-start?language=${lang}${person ? "&person_id=" + person.id : ""}${person && isChild() ? "&child=true" : ""}`);
    ({status, drafts, people:family, today:day, doing, all_doing:allDoing, home:summary, use_first:useFirst,
      digest:week, kids_view:kid, contracts_coming:deals, stars:starred, next_up:upcoming} = all);
    due = all.reminders;
    awardRoutines = showWins ? (all.award_routines || []) : [];
    setAiOff(status.model === false); if (aiOff) checkAi();  // the AI buttons say so when tapped
  } catch (e) { return loadFailed(e, { title: t("home"), again: viewScan }); }  // never an empty Home that reads as a free day (UX-21)
  const sequence = requestSequence;
  if (sequence !== navSeq) return;
  let accounts = familyStarMembers(
    isChild() ? family.filter((member) => member.id === person.id) : family, awardRoutines, starred, day.today.date);
  // No second round of requests before Home can draw: /api/stars already brings each child's rewards with their
  // card, so Little wins has its milestones from the first batch. Asking /api/stars/<id> per child here cost a whole
  // extra round trip on a phone, after the other fourteen answers were already in (Hadi, 5 Dec 2026).
  let winsRefresh = 0;
  const refreshWins = async (routine) => {
    if (!homeCardOn("wins") || !accounts.some(({member,balance}) => member.id === routine.person_id && balance)) return;
    const revision = ++winsRefresh;
    // One answer for every child, not one each: the cards carry their rewards.
    let fresh;
    try { fresh = await api("/api/stars"); } catch { return; }
    if (sequence !== navSeq || revision !== winsRefresh) return;
    accounts = accounts.map((account) =>
      ({...account, balance:fresh.find((card) => card.person_id === account.member.id) || account.balance}));
    const card = document.querySelector(".ui-family-home .ui-little-wins");
    if (card && accounts.length) card.replaceChildren(...familyLittleWins(accounts).childNodes);
  };
  if (sequence !== navSeq) return;
  setPeople(family);
  const rest = [
    homeItem("stickers", kid?.on && homeCardOn("stickers") && stickersCard(kid, viewScan)),
    homeItem("routine_columns", homeCardOn("routine_columns") && routineColumnsCard(allDoing, family, refreshWins)),
    homeItem("weekly_summary", homeCardOn("weekly_summary") && digestCard(week)),
    homeItem("use_first", homeCardOn("use_first") && useFirstCard(useFirst)),
    homeItem("attention", homeCardOn("attention") && due.length > 0 &&
      el("div", {class:"card"}, cardTitle("bell", "stock", t("needs_attention")), due.map(reminderCard))),
    homeItem("pending_receipts", homeCardOn("pending_receipts") && drafts.length > 0 &&
      el("div", {class:"card"}, cardTitle("receipt", "receipts", t("waiting")), drafts.map((d) =>
        el("div", {class:"item"}, el("div", {class:"grow"}, d.store || "?", el("div", {class:"tag"}, niceDate(d.date) + " · " + counted("lines", d.lines.length))),
          el("button", {class:"secondary", onclick:() => openReview(d)}, t("check"))))))
  ];
  draw(todayCards(day, summary, deals), rest, familyToday(day.today, day.overdue, accounts), accounts.length > 0);
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setAskDockOpen = (v) => { askDockOpen = v; };
export const setHomeGlintOnEntry = (v) => { homeGlintOnEntry = v; };
