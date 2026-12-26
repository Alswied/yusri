// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The calendar page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { go, lives, page, loadFailed } from "../chrome.js";
import { $, counted, api, el, filterBar, home, icon, infoTip, lang, modal, navSeq, niceDate, person, post, problem, rememberSpot, rowMenu, show, store, sure, t, tab, titleRow, toast, localeTag, emptyState } from "../core.js";
import { dateSheet } from "../date-picker.js";
import { WIDE, asked } from "./home.js";
import { viewImports } from "./imports.js";
import { backTo, childMay, isChild, setBackTo } from "./models.js";
import { clock } from "./purchases.js";
import { allFilled, field, save } from "./scan.js";
import { viewFeeds } from "./settings.js";
import { calendarAccountFilters, calendarOverview, entryDetails, eventDetails, familyAvatar, familyAvatars, familyEntryTone, familyOverdue, familyOwners, familySelectedDay, familyTone, fitBoardLayout, nextUpCard, removeEvent, scheduleAdd, weekOwnerIcons } from "../schedule-ui.js";
import { timeField } from "../time-picker.js";
import { markChanged, pageChanged } from "../unsaved.js";

// ---- Calendar: one agenda, seen by day, week or month, for everyone or one person.
const COLOURS = ["#1f6f5c", "#b4531f", "#3f5fb0", "#9a3b8c", "#8a7a12", "#2a8aa0", "#b03a48", "#5a6b2f"];
export const colour = (id) => (id ? COLOURS[(id - 1) % COLOURS.length] : "#7c8a86");
export let calendarFullView = false;
export let people = [], calMode = "day", calDay = null, calPerson = null, calSearch = "", calSource = null;
export let calFindOpen = false;
export const isoDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const fromIso = (iso) => new Date(iso + "T12:00:00");
export const plusDays = (iso, n) => { const d = fromIso(iso); d.setDate(d.getDate() + n); return isoDay(d); };
// The family's first day of the week (More → Settings): 0 Sunday, 1 Monday … 6 Saturday.
export const firstDay = () => (home && Number.isInteger(home.week_start) ? home.week_start : 1);
const weekStart = (iso) => plusDays(iso, -((fromIso(iso).getDay() - firstDay() + 7) % 7));
export const locale = () => (localeTag());
export const dayName = (iso) => fromIso(iso).toLocaleDateString(locale(), { weekday: "long", day: "numeric", month: "long" });
export const nameOf = (id) => people.find((p) => p.id === id)?.name || t("everyone");
export const whoOf = (x) => (x.for_ids ? entryIds(x).map((id) => people.find((p) => p.id === id)?.name).filter(Boolean).join(", ") : nameOf(x.person_id));
export const put = (path, body) => api(path, { method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });

// The chosen order is kept on this device and used wherever tasks and events are listed.
const orderChoice = () => store.get("order") || "date";
const whenOf = (x) => x.due_on || x.starts_on || "9999";
export const rank = (x) => ({ high: 0, normal: 1, low: 2 })[x.priority] ?? 1;
export function ordered(list) {
  const how = orderChoice(), both = (a, b, first, second) => first(a, b) || second(a, b);
  const byDate = (a, b) => whenOf(a).localeCompare(whenOf(b)), byRank = (a, b) => rank(a) - rank(b);
  const byPerson = (a, b) => (nameOf(a.person_id) || "").localeCompare(nameOf(b.person_id) || "", lang);
  return [...list].sort((a, b) => (how === "priority" ? both(a, b, byRank, byDate) : how === "person" ? both(a, b, byPerson, byDate) : both(a, b, byDate, byRank)));
}
export const entryRows = (list, back, late) => ordered(list).map((x) => (x.starts_on ? eventRow(x) : taskRow(x, back, late)));
const prioNote = (x) => (x.priority === "high" ? t("prio_high") : x.priority === "low" ? t("prio_low") : null);
const titleOf = (x) => el("div", { class: "bold" }, x.priority === "high" && el("span", { class: "flag" }, icon("flag")), x.title);
function orderSelect(redraw, cls) {
  return el("label", { class: cls || false }, t("order_by"), el("select", { "aria-label": t("order_by"), onchange: (e) => { store.set("order", e.target.value); redraw(); } },
    ["date", "priority", "person"].map((o) => el("option", { value: o, selected: o === orderChoice() }, t("order_" + o)))));
}
function prioritySelect(value, onchange) {
  return el("label", {}, t("priority"), el("select", { onchange: (e) => onchange(e.target.value) },
    ["high", "normal", "low"].map((p) => el("option", { value: p, selected: p === (value || "normal") }, t("prio_" + p)))));
}
export function eventRow(e, inCalendarColumn = false) {
  const open = () => eventDetails(e);
  const when = e.start_time ? e.start_time + (e.end_time ? "–" + e.end_time : "") : "";
  return el("button", {type:"button", class:"ui-family-event", onclick:open,
    style:`--who:${familyEntryTone(e)}`,
    "aria-label":[when || t("ui_all_day"), e.title, e.on && dayName(e.on), whoOf(e), e.location].filter(Boolean).join(" · ")},
    el("span", {class:"ui-family-event-time"}, (inCalendarColumn ? when || t("ui_all_day") : e.start_time || "—")),
    el("span", {class:"ui-family-event-copy"}, el("strong", {}, e.title),
      el("span", {class:"ui-family-owner"}, icon(entryIds(e).length === 1 ? "person" : "people"), whoOf(e))),
    familyAvatars(e));
}
export function taskDetailsView(task, day) {
  return modal((finish) => [el("section", {class:"ui-event-details ui-next-event-details"}, entryDetails(task, day, "calendar-task-title")),
    el("button", {type:"button",class:"secondary",onclick:()=>finish(null)}, t("close"))], "calendar-task-title");
}
export function taskRow(task, back, late, calendarColumn = null) {
  const inCalendarColumn = Boolean(calendarColumn);
  const act = async (fn) => { try { await fn(); await back(); } catch (e) { problem(e); } };
  const taskDetails = (labels, expired = false) => {
    const canEdit = childMay("calendar", "all");
    const canOpen = canEdit || inCalendarColumn;
    const members = familyOwners(task);
    const owners = el("span", {class:"ui-task-owners"}, calendarColumn === "week" ? weekOwnerIcons(task) : members.length ? members.map((member) =>
      el("span", {class:"ui-task-owner-badge", style:`--who:${familyTone(member.id)}`}, member.name)) :
      el("span", {class:"ui-task-owner-badge", style:`--who:${familyTone(null)}`}, whoOf(task)));
    const details = labels.filter(Boolean);
    return el(canOpen ? "button" : "div", {type:canOpen ? "button" : null,
      class:"grow ui-task-details ui-task-owned",
      ...(canOpen && {onclick:() => canEdit ? taskForm(task) : taskDetailsView(task,task.on)})}, titleOf(task),
      details.length > 0 && el("span", {class:"tag" + (expired ? " expired" : "")}, details.join(" · ")), owners);
  };
  const row = inCalendarColumn
    ? {class:"item plan ui-calendar-task", style:`--who:${familyEntryTone(task)}`}
    : {class:"item plan"};
  // A later date of a repeating task: shown so next week's is seen, ticked only once it is the current one.
  if (task.later) return el("div", row,
    el("span", { class: "tick-done later", style: `--who:${colour(task.person_id)}`, role: "img", "aria-label": t("task_later_hint"), title: t("task_later_hint") }, icon("repeat")),
    taskDetails([task.start_time || (inCalendarColumn && t("task_no_time")), prioNote(task), t("repeat_" + task.repeat)]));
  return el("div", row,
    childMay("calendar", "tick") && el("button", { class: "tick-done", style: `--who:${colour(task.person_id)}`, "aria-label": t("done"), title: t("done"),
      onclick: (e) => {
        const button = e.currentTarget;
        button.disabled = true;
        // Marked from the tap, not from the answer. The press alone used to show the circle, through :active, which
        // ends the moment the finger lifts - so the check appeared, vanished, and came back when the list redrew.
        // Hadi saw that flicker on 9 December 2026. `on` is the same circle in the same theme colour, so the press
        // runs straight into it and nothing blinks. Taken off again if the tick did not actually happen.
        let ticked = false;
        button.classList.add("on");
        button.setAttribute("aria-busy", "true");
        return act(async () => {
          await post(`/api/tasks/${task.id}/done`, { person_id: person?.id });
          ticked = true;
          toast(t("task_ticked_named", { t: task.title }), { label: t("task_undo"), run: async () => {
            try { await post(`/api/tasks/${task.id}/undo`, { person_id: person?.id }); toast(t("task_undone")); back(); } catch (e) { problem(e); }
          } });
        }).finally(() => {
          button.disabled = false;
          button.removeAttribute("aria-busy");
          if (!ticked) button.classList.remove("on");  // it is not done, so it must not look done
        });
      } }, icon("check")),
    taskDetails([task.start_time || (inCalendarColumn && t("task_no_time")), prioNote(task), late ? `${t("overdue")} ${niceDate(task.due_on)}` : !inCalendarColumn && task.on && niceDate(task.on)], late),
    !task.due_on && childMay("calendar", "tick") && el("button", {class:"secondary", onclick:() => bookedForm(task)}, t("booked")));
}
// A task ticked done stays on the day it was ticked, faded, so a tick by mistake is seen and taken back (the last one): a second
// tap on its circle opens it again, as on the iPhone (UX-28). Removing it for good stands behind ⋯.
function doneRow(x, back, showActorIcon = false) {
  const at = new Date(x.at).toLocaleTimeString(locale(), { hour: "2-digit", minute: "2-digit" });
  const actor = people.find((p) => p.id === x.done_by);
  const by = actor?.name;
  const undo = async (e) => {
    const button = e.currentTarget;
    button.disabled = true;
    try { await post(`/api/tasks/${x.id}/undo`, { person_id: person?.id }); toast(t("task_undone")); back(); } catch (err) { button.disabled = false; problem(err); }
  };
  const remove = async () => {
    if (!(await sure(t(x.repeat !== "none" ? "remove_series_q" : "remove_task_q"), { yes: t("remove"), danger: true }))) return;
    try { await api(`/api/tasks/${x.id}`, { method: "DELETE" }); back(); } catch (e) { problem(e); }
  };
  const actions = el("div", {class:"row gap ui-done-actions"},
    rowMenu(x.title, [childMay("calendar", "all") && ["trash", t("remove"), remove, true]]));
  const circle = {class:"tick-done on", style:`--who:${colour(x.person_id)}`};
  return el("div", {class:"item plan done-row"},
    x.can_undo && childMay("calendar", "tick")
      ? el("button", {...circle, type:"button", "aria-label":`${t("task_undo")}: ${x.title}`, title:t("task_undo"), onclick:undo}, icon("check"))
      : el("span", {...circle, "aria-hidden":"true"}, icon("check")),
    el("div", {class:"grow"}, el("div", {class:"bold"}, x.title),
      el("div", {class:"tag"}, x.on && niceDate(x.on) + " · ",
        by && !showActorIcon ? t("done_by", {t:at,n:by}) : t("done_at", {t:at}))),
    showActorIcon ? el("div", {class:"ui-done-footer"},
      actor && el("span", {class:"ui-week-owner-icons",title:by},
        familyAvatar(actor), el("span", {class:"ui-week-owner-name"}, by)), actions) : actions);
}
export const doneRows = (list, back, showActorIcon = false) => (list || []).map((x) => doneRow(x, back, showActorIcon));
// The phone's own alert for an entry, rung by the phone's calendar app through Yusri's calendar link, never by Yusri.
// Stored as minutes before the start; a whole day starts at midnight, so -480 is 08:00 that morning. Own time: days
// before and a clock time, worked out against the start when saving.
const ALERTS_TIMED = ["0", "15", "60", "1440"], ALERTS_DAY = ["-480", "360", "1800"];
const clockMin = (hhmm) => (hhmm ? +hhmm.slice(0, 2) * 60 + +hhmm.slice(3, 5) : 0);
const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
export function alertSelect(x, startOf) {
  const presets = () => (startOf() ? ALERTS_TIMED : ALERTS_DAY);
  const own = { days: 0, at: "07:00" };
  let choice = x.alert || "";
  if (choice && choice !== "none" && !presets().includes(choice)) {
    const back = clockMin(startOf()) - +choice;  // minutes after midnight of the start day, maybe a day or more before
    own.days = back >= 0 ? 0 : Math.ceil(-back / 1440);
    own.at = hhmm(back + own.days * 1440);
    choice = "own";
  }
  const days = el("select", { "aria-label": t("alert_days"), onchange: (ev) => { own.days = +ev.target.value; } },
    [0, 1, 2, 3, 4, 5, 6, 7].map((n) => el("option", { value: n, selected: n === own.days }, n === 0 ? t("alert_days_0") : n === 1 ? t("alert_days_1") : counted("alert_days_n", n))));
  const at = timeField(t("alert_at"), {value:own.at, oninput:(ev) => { own.at = ev.target.value; }});
  const ownRow = el("div", { class: "grid2 alert-own", hidden: choice !== "own" }, el("label", {}, t("alert_days"), days), at);
  const box = el("select", { onchange: (ev) => { choice = ev.target.value; ownRow.hidden = choice !== "own"; } });
  const draw = () => {
    if (choice && !["none", "own", ...presets()].includes(choice)) choice = "";
    box.replaceChildren(...["", "none", ...presets(), "own"].map((v) => el("option", { value: v, selected: v === choice },
      t(v === "" ? (startOf() ? "alert_standard_timed" : "alert_standard_day") : v === "none" ? "alert_none" : v === "own" ? "alert_own" : "alert_" + v.replace("-", "m")))));
  };
  draw();
  const why = () => ["alert_why_what", "alert_why_where", "alert_why_standard", "alert_why_own"].map((k) => el("p", { class: "small" }, t(k)));
  const value = () => (choice === "own" ? String(own.days * 1440 + clockMin(startOf()) - clockMin(own.at || "00:00")) : choice || null);
  return [el("div", { class: "field" }, titleRow("span", t("alert_field"), infoTip(t("alert_field"), why)), box, ownRow), draw, value];
}
// A reminder is kept as minutes before the start: a task counts from midnight, an event from its time. Switched from one to the other, it
// rings at the same moment as before.
export function movedAlert(value, from, to) { return value == null || value === "" || value === "none" ? value : String(+value - clockMin(from) + clockMin(to)); }
// Who an entry is for: everyone, or one or more people, such as both parents for a child's appointment (the child then
// doesn't see it). Chips: tap to choose or unchoose; none chosen is everyone.
export const entryIds = (x) => (x.for_ids ? x.for_ids.split(",").filter(Boolean).map(Number) : x.person_id ? [x.person_id] : []);
// One person or everyone, for a routine or a form Yusri fills in from Ask.
export function personSelectOne(value, onchange) {
  return el("label", {}, t("for_whom"), el("select", { onchange: (e) => onchange(e.target.value ? +e.target.value : null) },
    el("option", { value: "", selected: !value }, t("everyone")), people.map((p) => el("option", { value: p.id, selected: p.id === value }, p.name))));
}
export function personSelect(ids, onchange, label = "for_whom", hint = "for_whom_hint", family = people) {
  const chosen = new Set(ids || []);
  const row = el("div", { class: "row wrap who-chips" });
  const draw = () => row.replaceChildren(
    el("button", { type: "button", class: "chip" + (chosen.size ? "" : " on"), "aria-pressed": String(!chosen.size), onclick: () => { chosen.clear(); onchange([]); draw(); } }, t("everyone")),
    ...family.map((p) => el("button", { type: "button", class: "chip" + (chosen.has(p.id) ? " on" : ""), "aria-pressed": String(chosen.has(p.id)),
      onclick: () => { chosen.has(p.id) ? chosen.delete(p.id) : chosen.add(p.id); onchange([...chosen]); draw(); } }, p.name)));
  draw();
  return el("div", { class: "field" }, el("div", { class: "title-row" }, el("span", { class: "label grow" }, t(label)), infoTip(t(label), () => [el("p", {}, t(hint))])), row);
}
function repeatSelect(value, onchange) {
  return el("label", {}, t("repeats"), el("select", { onchange: (e) => onchange(e.target.value) },
    ["none", "daily", "weekly", "monthly", "yearly"].map((r) => el("option", { value: r, selected: r === value }, t("repeat_" + r)))));
}
export async function viewCalendar() {
  page("calendar");
  const defaultDay = !calDay;
  calDay = calDay || isoDay(new Date());
  lives(viewCalendar);
  try {
    let sources, clock, a, first, last;
    const requestSequence = navSeq;
    const agenda = () => {
      first = last = calDay;
      if (calMode === "week") { first = weekStart(calDay); last = plusDays(first, 6); }
      if (calMode === "month") { const d = fromIso(calDay); first = weekStart(isoDay(new Date(d.getFullYear(), d.getMonth(), 1))); last = plusDays(first, 41); }
      return `/api/agenda?first=${first}&last=${last}` + (calPerson ? "&person_id=" + calPerson : "") + (calSource ? "&source_id=" + calSource : "");
    };
    const guess = agenda();
    [people, sources, clock, a] = await Promise.all([api("/api/people"), api("/api/imports/sources"), person ? api("/api/next-up") : null, api(agenda())]);
    if (defaultDay && clock?.today) calDay = clock.today;
    if (calSource && !sources.some((x) => x.id === calSource)) calSource = null;
    if (agenda() !== guess) a = await api(agenda());  // the home's day is another one than this device's, or a plan is gone
    if (requestSequence !== navSeq) return;
    const move = (n) => { const d = fromIso(calDay); if (calMode === "month") { d.setDate(1); d.setMonth(d.getMonth() + n); calDay = isoDay(d); } else calDay = plusDays(calDay, n * (calMode === "week" ? 7 : 1)); viewCalendar(); };
    const today = clock?.today || isoDay(new Date());
    const weekTitle = (compact = false) => {
      const left = fromIso(first), right = fromIso(last);
      const options = {day:"numeric", month:"short"};
      if (!compact && left.getFullYear() !== right.getFullYear()) options.year = "numeric";
      const format = new Intl.DateTimeFormat(locale(), options);
      return [format.format(left), format.format(right)].join(compact ? "–" : " – ");
    };
    const title = calMode === "month" ? fromIso(calDay).toLocaleDateString(locale(), { month: "long", year: "numeric" })
      : calMode === "week" ? weekTitle() : dayName(calDay);
    const shortTitle = calMode === "week" ? weekTitle(true)
      : fromIso(calDay).toLocaleDateString(locale(), calMode === "month"
        ? {month:"short", year:"numeric"} : {weekday:"short", day:"numeric", month:"short"});
    const body = calendarOverview(a.days,calMode,today);
    // Search looks through every entry, past and future, on the server. While words are typed, the results take the
    // place of the agenda; clearing the box brings it back. The words stay until another tab opens.
    // Today is offered only while today is out of sight (UX-23): a phone leaves the button out, a wide screen greys it, so nothing jumps.
    const away = calMode === "week" ? weekStart(calDay) !== weekStart(today) : calDay !== today;
    // The title opens the date sheet, to go straight to a far day (UX-22).
    const jump = async () => {
      const day = await dateSheet(t("ui_calendar_jump"), calDay, {optional:false});
      if (day && day !== calDay) { calDay = day; viewCalendar(); }
    };
    const range = el("div",{class:"ui-calendar-nav"},
      el("button",{type:"button",class:"secondary ui-calendar-today",disabled:!away,
        onclick:()=>{calDay=today;viewCalendar();}},t("today")),
      el("button",{type:"button",class:"secondary","aria-label":t("ui_previous_period"),onclick:()=>move(-1)},icon("back")),
      el("strong",{role:"status"}, el("button",{type:"button",class:"ui-calendar-jump",title:t("ui_calendar_jump"),
        "aria-label":`${title}. ${t("ui_calendar_jump")}`,"aria-haspopup":"dialog",onclick:jump},
        el("span",{class:"ui-calendar-date-wide"},title), el("span",{class:"ui-calendar-date-short"},shortTitle))),
      el("button",{type:"button",class:"secondary",onclick:()=>move(1),"aria-label":t("ui_next_period")},icon("forward")));
    const agendaBox = el("div"), found = el("div");
    // What was found comes first: the next entry, the day's own buttons and the agenda step aside while a search stands (UX-24).
    const aside = (searching) => { for (const part of [nextCard, toolbar, agendaBox]) part.hidden = searching; };
    let asked = 0, wait;
    const find = async () => {
      if (!found.isConnected) return;
      const q = calSearch.trim(), mine = ++asked;
      aside(q.length >= 2);
      if (q.length < 2) { found.replaceChildren(); return; }
      try {
        const r = await api(`/api/agenda/search?${new URLSearchParams({ q, ...(calPerson ? { person_id: calPerson } : {}) })}`);
        if (mine !== asked || q !== calSearch.trim() || !found.isConnected) return;
        const rows = (list) => list.flatMap((x) => (x.done ? [doneRow(x, viewCalendar)] : entryRows([x], viewCalendar)));  // ticked done: faded, with its day
        const group = (head, list, cls) => list.length > 0 && el("div", { class: "card" }, el("h3", { class: cls || "" }, head), rows(list));
        found.replaceChildren(...[group(t("cal_coming"), r.upcoming), group(t("no_date"), r.undated), group(t("earlier"), r.past)].filter(Boolean));
        if (!found.children.length) found.append(emptyState("search", t("cal_none")));
      } catch (e) { if (mine === asked && q === calSearch.trim() && found.isConnected) problem(e); }
    };
    // Filled before show(): a redraw after a tick keeps its place only if the page is already as long as before.
    // The same Overdue card as on Home: its person icons, logic and look (Hadi, 4 Dec 2026).
    const overdue = a.overdue.length > 0 && el("section", {class:"card ui-family-overdue-card"}, ...familyOverdue(a.overdue, viewCalendar));
    const undated = a.undated.length > 0 && el("section", {class:"card"}, el("h3", {}, t("no_date")), entryRows(a.undated, viewCalendar));
    const viewport = el("div", {class:"ui-calendar-viewport"}, body);
    agendaBox.append(...[
      viewport,
      calMode === "month" && el("div", {class:"ui-calendar-month-selection"}, familySelectedDay(a.days.find((day) => day.date === calDay))),
      el("div", {class:"ui-calendar-card-grid"}, overdue, undated)].flat().filter(Boolean));
    const modeNames = ["day","week","month"];
    const changeMode = (mode) => {
      calMode = mode;
      if (mode === "day") calendarFullView = false;
      viewCalendar();
    };
    const modes = el("div", {class:"row cal-modes"}, modeNames.map((mode) =>
      el("button", {type:"button", class:"chip is-place" + (mode === calMode ? " on" : ""), "aria-pressed":String(mode === calMode),
        onclick:() => changeMode(mode)}, t(mode))));
    const modeSelect = el("select", {class:"ui-calendar-mode-select", "aria-label":t("ui_calendar_view"),
      onchange:(event) => changeMode(event.target.value)}, modeNames.map((mode) =>
      el("option", {value:mode,selected:mode === calMode}, t(mode))));
    const search = el("input", {type:"search", value:calSearch, placeholder:t("search_cal"), "aria-label":t("search_cal"),
      oninput:(e) => { calSearch = e.target.value; clearTimeout(wait); wait = setTimeout(find, 250); }});
    const filters = filterBar({
        search,
        groups: [
          { key: "order", title: t("order_by"), options: ["date", "priority", "person"].map((o) => [o, t("order_" + o)]), value: orderChoice(), start: "date" },
          ...(sources.length ? [{ key: "source", title: t("imp_from"), options: [[null, t("imp_all_entries")], ...sources.map((x) => [x.id, x.name])], value: calSource ?? null, start: null }] : [])],
        apply: (p) => { if (Object.hasOwn(p, "person")) calPerson = p.person ?? null; store.set("order", p.order); calSource = p.source ?? null; viewCalendar(); } });
    const panel = el("div", {id:"calendar-find-panel", class:"card ui-calendar-find", hidden:!calFindOpen}, filters);
    const toggleFind = (open) => {
      calFindOpen = open;
      panel.hidden = !open;
      launcher.setAttribute("aria-expanded", String(open));
      if (!open) launcher.focus({preventScroll:true});
    };
    const launcher = el("button", {type:"button", class:"ui-calendar-find-launcher", "aria-label":t("ui_calendar_find"),
      "aria-controls":panel.id, "aria-expanded":String(calFindOpen), onclick:() => toggleFind(!calFindOpen)}, icon("search"));
    const findDock = el("div", {class:"ui-calendar-find-dock", onkeydown:(event) => {
      if (event.key === "Escape" && calFindOpen) { event.preventDefault(); toggleFind(false); }
    }}, launcher, panel);
    const accountFilters = calendarAccountFilters();
    const calendarAdd = childMay("calendar", "add") && scheduleAdd(calDay, calPerson, {iconOnly:true});
    const calendarActions = calendarAdd && el("div", {class:"ui-home-header-actions"}, calendarAdd);
    const accountRow = el("div", {class:"ui-calendar-profiles-row ui-home-controls"}, accountFilters, calendarActions);
    const nextCard = nextUpCard(clock);
    const boardTop = el("div", {class:"ui-calendar-week-top"}, accountRow, nextCard);
    const fullDialog = el("dialog", {class:"ui-calendar-full-dialog", "aria-label":t("calendar")});
    const fullLabel = () => t(calendarFullView ? "ui_calendar_exit_full" : "ui_calendar_full");
    const fullButton = calMode !== "day" && el("button", {type:"button", class:"secondary ui-calendar-full-button",
      "aria-label":fullLabel(), title:fullLabel(), onclick:() => setFull(!calendarFullView)}, icon("fullscreen"));
    const toolbar = el("div", {class:"ui-calendar-toolbar"}, range,
      el("div", {class:"ui-calendar-view-controls"}, fullButton, modes, modeSelect));
    aside(calSearch.trim().length >= 2);
    const calendarBoard = el("section", {class:"ui-calendar-board"}, toolbar, found, agendaBox, findDock);
    const boardSlot = el("div", {class:"ui-calendar-board-slot"}, calendarBoard, fullDialog);
    const positionControls = () => {
      const full = calendarFullView && fullDialog.open;
      const rowHost = full ? calendarBoard : boardTop;
      const help = $("help"), header = help.parentNode;
      // Move the entire Home-style group as one unit. Splitting its children left stale + buttons
      // in the header across calendar redraws and reversed the user-icons-then-Add order.
      if (!full && WIDE.matches) {
        if (accountRow.parentNode !== header) help.before(accountRow);
      } else if (accountRow.parentNode !== rowHost) rowHost.prepend(accountRow);
      const rail = $("tabs").getBoundingClientRect();
      const bounds = viewport.getBoundingClientRect();
      const bottom = calendarFullView && fullDialog.open ? fullDialog.clientHeight - 12 : rail.bottom - 3;
      const available = bottom - bounds.top - (!calendarFullView ? window.scrollY : 0);
      if (WIDE.matches || calendarFullView) viewport.style.setProperty("--calendar-available", `${Math.max(120, available)}px`);
      else viewport.style.removeProperty("--calendar-available");
    };
    const setFull = (open) => {
      calendarFullView = open && Boolean(fullButton);
      if (calendarFullView) {
        fullDialog.append(calendarBoard);
        if (!fullDialog.open) fullDialog.showModal();
      } else {
        boardSlot.prepend(calendarBoard);
        if (fullDialog.open) fullDialog.close();
      }
      if (fullButton) {
        fullButton.setAttribute("aria-label", fullLabel());
        fullButton.title = fullLabel();
        fullButton.setAttribute("aria-pressed", String(calendarFullView));
      }
      positionControls();
      if (fullButton) fullButton.focus({preventScroll:true});
    };
    fullDialog.oncancel = (event) => { event.preventDefault(); setFull(false); };
    show(
      boardTop,
      boardSlot,
      el("div", {class:"row wrap ui-calendar-tools"},
        el("button", {class:"link", onclick:() => { setBackTo({go:() => go("calendar"), label:"calendar"}); viewFeeds(); }}, icon("phone"), t("feed_mine")),
        childMay("calendar", "add") && !isChild() && el("button", {class:"link", onclick:() => viewImports({back:() => go("calendar")})}, icon("file"), t("imp_button"))),
    );
    if (calendarFullView && fullButton) setFull(true);
    else calendarFullView = false;
    fitBoardLayout(agendaBox, positionControls);
    if (calSearch.trim()) find();
  } catch (e) { loadFailed(e, { title: t("calendar"), again: viewCalendar }); }
}
// + opens the form at once; whether it is an event or a task is said by the switch at its top, and changing it keeps what was typed
// (UX-19, as on the iPhone). `has` gives what the form holds, with the day under the other kind's name too.
const kindWord = (key) => t(key).replace(/^\+\s*/, "");
function kindSwitch(now, has) {
  const draw = (kind) => {
    if (kind === now) return;
    const typed = pageChanged(), x = has();
    if (kind === "event") eventForm(x); else taskForm(x);
    if (typed) markChanged();
    document.querySelector(".ui-entry-kind [aria-pressed=true]")?.focus({preventScroll:true});
  };
  return el("div", {class:"row cal-modes ui-entry-kind", role:"group", "aria-label":t("ui_add"), "data-keep":"off"}, [["event", "add_event"], ["task", "add_task"]].map(([kind, key]) =>
    el("button", {type:"button", class:"chip is-place" + (kind === now ? " on" : ""), "aria-pressed":String(kind === now), onclick:() => draw(kind)}, kindWord(key))));
}
// Times as minutes, never past the day's last one.
const lateAsCan = (m) => hhmm(Math.min(m, 23 * 60 + 59));
const nextHour = () => hhmm(Math.min(new Date().getHours() + 1, 23) * 60);
// The end follows the start by an hour, or by the entry's own length, until the person sets an end themselves (UX-25).
export function endFollows(start, end) {
  const length = start && end && clockMin(end) > clockMin(start) ? clockMin(end) - clockMin(start) : 60;
  const follows = !start || !!end;  // an entry saved with a start and no end stays so
  let own = !!(start && end && clockMin(end) < clockMin(start));  // past midnight (22:00 to 02:00), as an imported plan may say: never replaced
  return { own: () => { own = true; }, after: (now, was) => (own || !follows ? was : now ? lateAsCan(clockMin(now) + length) : "") };
}
// Saving or removing goes back to the page the entry was opened from: Home or the Calendar.
export function eventForm(event) {
  rememberSpot();
  const e = { ...event }, isNew = !e.id;
  let saving = false;
  const back = () => tab === "calendar" ? viewCalendar() : go(tab);
  const save = el("button",{type:"submit",class:"primary wide"},t("ui_save_event"));
  e.person_ids = event.person_ids || entryIds(e);
  const end = endFollows(e.start_time, e.end_time);
  const endField = field(t("end_time"), { type: "time", value: e.end_time || "", first: () => (e.start_time ? lateAsCan(clockMin(e.start_time) + 60) : nextHour()) }, (v) => { e.end_time = v; end.own(); });
  const setStart = (v) => { e.start_time = v; const box = endField.querySelector("input"); e.end_time = box.value = end.after(v, e.end_time) || ""; box.dispatchEvent(new Event("change", { bubbles: true })); alertDraw(); };
  // An end of the repeats only means something once it repeats.
  const untilField = field(t("until"), { type: "date", value: e.until || "" }, (v) => { e.until = v; });
  const untilShown = () => { untilField.hidden = (e.repeat || "none") === "none"; };
  untilShown();
  const [alertBox, alertDraw, alertValue] = alertSelect(e, () => e.start_time);
  const form = el("form", { class: "card", "data-keep": "", novalidate: true, onsubmit: async (ev) => {
    ev.preventDefault();
    if (saving || !allFilled()) return;
    saving = true; save.disabled = true; save.textContent = t("ui_saving_event");
    const body = { title: e.title, starts_on: e.starts_on, start_time: e.start_time || null, end_time: e.end_time || null, person_ids: e.person_ids, location: e.location || null, note: e.note || null, repeat: e.repeat, until: (e.repeat || "none") === "none" ? null : e.until || null, priority: e.priority || "normal", alert: alertValue(), created_by: person?.id };
    try { if (isNew) await post("/api/events", body); else await put(`/api/events/${e.id}`, body); calDay = e.starts_on; back(); } catch (err) { problem(err); }
    finally { saving = false; save.disabled = false; save.textContent = t("ui_save_event"); }
  } },
    isNew && kindSwitch("event", () => ({ ...e, due_on: e.starts_on, alert: movedAlert(alertValue(), e.start_time, null) })),
    field(t("title_field"), { value: e.title || "", maxlength: 200, required: true }, (v) => { e.title = v; }),
    field(t("location"), { value: e.location || "", maxlength: 200 }, (v) => { e.location = v; }),
    field(t("date"), { type: "date", value: e.starts_on || "", required: true }, (v) => { e.starts_on = v; }),
    el("div", { class: "grid2" }, field(t("start_time"), { type: "time", value: e.start_time || "", first: nextHour }, setStart), endField),
    personSelect(e.person_ids, (v) => { e.person_ids = v; }), prioritySelect(e.priority, (v) => { e.priority = v; }), alertBox,
    field(t("note"), { value: e.note || "", maxlength: 500 }, (v) => { e.note = v; }),
    el("div", { class: "grid2" }, repeatSelect(e.repeat || "none", (v) => { e.repeat = v; untilShown(); }), untilField),
    !isNew && e.repeat !== "none" && el("p", { class: "small" }, t("all_series")),
    save);
  show(el("button", { class: "link", onclick: back }, icon("back"), t("calendar")), el("h2", {}, t(isNew ? "ui_add" : "edit")), form,
    !isNew && childMay("calendar","all") && el("button",{type:"button",class:"danger wide",onclick:()=>removeEvent(e,back)},t("remove")),
    el("p", { class: "small" }, t("required_hint")));
}
export function taskForm(task) {
  rememberSpot();
  const x = { ...task }, isNew = !x.id;
  x.person_ids = task.person_ids || entryIds(x);
  const [alertBox, , alertValue] = alertSelect(x, () => null);
  // A repeating task counts on from its date, so the date becomes required once a repeat is chosen.
  const dueField = field(t("due"), { type: "date", value: x.due_on || "" }, (v) => { x.due_on = v; });
  const needDate = () => {
    const on = (x.repeat || "none") !== "none", input = dueField.querySelector("input");
    input.toggleAttribute("data-required", on);
    input.setAttribute("aria-required", on ? "true" : "false");
    dueField.firstChild.classList.toggle("required", on);
  };
  needDate();
  const form = el("form", { class: "card", "data-keep": "", novalidate: true, onsubmit: async (ev) => {
    ev.preventDefault();
    if (!allFilled()) return;
    const body = { title: x.title, person_ids: x.person_ids, due_on: x.due_on || null, start_time: x.start_time || null, note: x.note || null, repeat: x.repeat, priority: x.priority || "normal", alert: alertValue(), created_by: person?.id };
    try { if (isNew) await post("/api/tasks", body); else await put(`/api/tasks/${x.id}`, body); go(tab); } catch (err) { problem(err); }
  } },
    isNew && kindSwitch("task", () => ({ ...x, starts_on: x.due_on || calDay || isoDay(new Date()), alert: movedAlert(alertValue(), null, x.start_time) })),
    field(t("title_field"), { value: x.title || "", maxlength: 200, required: true }, (v) => { x.title = v; }),
    personSelect(x.person_ids, (v) => { x.person_ids = v; }), prioritySelect(x.priority, (v) => { x.priority = v; }),
    dueField,
    field(t("task_time"), { type:"time", value:x.start_time || "", first:nextHour }, (v) => { x.start_time = v; }),
    repeatSelect(x.repeat || "none", (v) => { x.repeat = v; needDate(); }), alertBox,
    field(t("note"), { value: x.note || "", maxlength: 500 }, (v) => { x.note = v; }),
    el("button", { class: "primary wide" }, t("save")));
  show(el("button", { class: "link", onclick: () => go(tab) }, icon("back"), t("calendar")), el("h2", {}, t(isNew ? "ui_add" : "edit")), form,
    !isNew && el("button", { class: "danger wide", onclick: async () => { if (!(await sure(t("remove_task_q"), { yes: t("remove"), danger: true }))) return; try { await api(`/api/tasks/${x.id}`, { method: "DELETE" }); go(tab); } catch (err) { problem(err); } } }, t("remove")),
    el("p", { class: "small" }, t("required_hint")));
}
function bookedForm(task) {
  rememberSpot();
  const b = { starts_on: "", start_time: "", location: "" };
  show(el("button", { class: "link", onclick: () => go(tab) }, icon("back"), t("calendar")), el("h2", {}, task.title), el("p", { class: "small" }, t("booked_hint")),
    el("form", { class: "card", "data-keep": "", novalidate: true, onsubmit: async (ev) => {
      ev.preventDefault();
      if (!allFilled()) return;
      try { await post(`/api/tasks/${task.id}/booked`, { person_id: person?.id, starts_on: b.starts_on, start_time: b.start_time || null, location: b.location || null }); calDay = b.starts_on; go(tab); } catch (err) { problem(err); }
    } },
      field(t("date"), { type: "date", required: true }, (v) => { b.starts_on = v; }),
      field(t("start_time"), { type: "time", first: nextHour }, (v) => { b.start_time = v; }),
      field(t("location"), { maxlength: 200 }, (v) => { b.location = v; }),
      el("button", { class: "primary wide" }, t("save"))));
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setCalDay = (v) => { calDay = v; };
export const setCalFindOpen = (v) => { calFindOpen = v; };
export const setCalMode = (v) => { calMode = v; };
export const setCalPerson = (v) => { calPerson = v; };
export const setCalSearch = (v) => { calSearch = v; };
export const setCalSource = (v) => { calSource = v; };
export const setCalendarFullView = (v) => { calendarFullView = v; };
export const setPeople = (v) => { people = v; };
