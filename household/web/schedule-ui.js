// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
import { brandLogo, changesSeen, go, ownChange, setChangesSeen, setOwnChange } from "./chrome.js";
import { $, api, counted, el, icon, medalMark, modal, navSeq, person, problem, putJson, setStopBoardLayout, show, shown, shownKey, stopBoardLayout, sure, t, tab, toast } from "./core.js";
import { calDay, calMode, calPerson, calendarFullView, dayName, doneRows, entryIds, entryRows, eventForm, eventRow, fromIso, isoDay, locale, people, setCalDay, setCalMode, setCalPerson, setPeople, taskDetailsView, taskForm, taskRow, viewCalendar, whoOf } from "./pages/calendar.js";
import { WIDE, askBox, askDraft, asked, greeting, greetingPart, homeCardOn, homeItem, openPage, orderedHomeItems, viewScan } from "./pages/home.js";
import { childMay, isAdmin, isChild, viewProfile } from "./pages/models.js";
import { viewRoutines, viewStars } from "./pages/routines.js";
import { stay } from "./pages/stock.js";

// One family board for every account and style; permission checks remain in the API and shared controls.
let homeScheduleTimer = null;
const familyPalette = {
  rose:"#e67b9d", sage:"#bcc89a", apricot:"#ffb977", honey:"#f5d365",
  cranberry:"#dc6176", plum:"#ae82b7", pearl:"#f0e9e3", bronze:"#bf8759",
  moss:"#8ea456", coral:"#f7896c", pink:"#f6b8d7", sand:"#d8c09f",
  mint:"#9ee5bc", teal:"#51bdba", sky:"#a5dcf7", denim:"#749bd9", lavender:"#bbb0ef"
};
export function familyTone(id) {
  const members = [...people].sort((a,b) => a.id - b.id);
  const member = members.find((p) => p.id === id);
  if (!member) return familyPalette[people[0]?.everyone_board_color] || familyPalette.honey;
  if (Object.hasOwn(member, "board_color")) return familyPalette[member.board_color] || "#c7b9b7";
  return Object.values(familyPalette)[members.indexOf(member)] || "#c7b9b7";
}
export const familyEntryTone = (entry) => familyTone(entryIds(entry)[0]);
async function pickFamilyColor(memberId = person?.id) {
  if (!person || (memberId !== null && memberId !== person.id && !isAdmin()) || (memberId === null && !isAdmin())) return;
  try {
    if (memberId === null) {
      const current = (await api("/api/settings/board-color")).board_color;
      const members = await api("/api/people");
      const occupied = new Set(members.map((p) => p.board_color));
      const picked = await modal((finish) => [
        el("h3", {id:"board-color-title"}, t("ui_board_color_for", {name:t("everyone")})),
        el("div", {class:"ui-board-color-options"}, Object.entries(familyPalette).map(([key,color]) =>
          el("button", {type:"button", class:"secondary", disabled:occupied.has(key),
            "aria-pressed":String(key === current), onclick:() => finish(key)},
          el("span", {class:"ui-board-color-swatch", style:`--who:${color}`, "aria-hidden":"true"}),
          t("ui_board_color_" + key)))),
        el("button", {type:"button", class:"secondary wide", onclick:() => finish(null)}, t("cancel"))
      ], "board-color-title");
      if (!picked || picked === current) return;
      await putJson("/api/settings/board-color", {by:person.id, board_color:picked});
      people.forEach((member) => { member.everyone_board_color = picked; });
      toast(t("saved_auto"));
      if(shownKey === "profile") viewProfile(); else await viewScan();
      return;
    }
    const members = await api("/api/people"), member = members.find((p) => p.id === memberId);
    if (!member) return;
    const canSave = Object.hasOwn(member, "board_color");
    const current = member.board_color, occupied = new Set(members.filter((p) => p.id !== memberId).map((p) => p.board_color));
    occupied.add(members[0]?.everyone_board_color);
    const picked = await modal((finish) => [
      el("h3", {id:"board-color-title"}, t("ui_board_color_for", {name:member.name})),
      !canSave && el("p", {class:"notice"}, t("err_board_color_unavailable")),
      el("div", {class:"ui-board-color-options"}, Object.entries(familyPalette).map(([key,color]) =>
        el("button", {type:"button", class:"secondary", disabled:!canSave || occupied.has(key),
          "aria-pressed":String(key === current), onclick:() => finish(key)},
        el("span", {class:"ui-board-color-swatch", style:`--who:${color}`, "aria-hidden":"true"}),
        t("ui_board_color_" + key)))),
      el("button", {type:"button", class:"secondary wide", onclick:() => finish(null)}, t("cancel"))
    ], "board-color-title");
    if (!picked || picked === current) return;
    const saved = await putJson(`/api/people/${memberId}/look`, {by:person.id, board_color:picked});
    if (saved.board_color !== picked) throw new Error("board_color_unavailable");
    if (person.id === memberId) person.board_color = picked;
    toast(t("saved_auto"));
    setPeople(members.map((profile)=>profile.id===memberId?{...profile,board_color:picked}:profile));
    if (shownKey === "home") await viewScan(); else if (shownKey === "profile") viewProfile();
  } catch (error) { problem(error); }
}
export const familyAvatar = (member, mark = null) => el("span", {class:"ui-family-avatar", "aria-hidden":"true",
  style:`--who:${familyTone(member.id)}`}, mark || member.name.trim().slice(0,1).toLocaleUpperCase(locale()));
const familyMembers = () => isChild() ? people.filter((member) => member.id === person.id) : [...people].sort((a,b) => a.id - b.id);
export function familyOwners(entry) {
  const ids = entry.owners ? entry.owners.map((owner) => owner.id) : entryIds(entry);
  return ids.length ? familyMembers().filter((member) => ids.includes(member.id)) : [];
}
export function familyAvatars(entry) {
  const members = familyOwners(entry);
  return members.length > 0 && el("span", {class:"ui-family-avatars"}, members.map((member) => familyAvatar(member)));
}
export function weekOwnerIcons(entry) {
  const name = whoOf(entry);
  return el("span", {class:"ui-week-owner-icons",title:name},
    familyAvatars(entry) || icon("people"), el("span", {class:"ui-week-owner-name"}, name));
}
function familyNextUp(info, event, owners) {
  return el("section", {class:"card ui-next-up ui-family-hero", "aria-label":t("ui_next_up")},
    el("button", {type:"button", class:"ui-family-hero-button", onclick:() => eventDetails(event, true)},
      el("span", {class:"ui-family-hero-icon"}, icon("calendar")),
      el("span", {class:"ui-family-hero-copy"},
        el("span", {class:"ui-next-label"}, t("ui_next_up")),
        el("span", {class:"ui-family-hero-title-row"},
          el("strong", {class:"ui-family-hero-title"}, event.start_time, " ", event.title),
          el("span", {class:"ui-family-hero-assignee"}, familyAvatars(event) || icon("people"), owners))),
      el("span", {class:"ui-family-hero-meta"},
        event.location && el("span", {}, icon("pin"), event.location),
        event.on !== info.today && el("span", {}, dayName(event.on)))));
}
// With nothing coming up the card keeps the same frame, icon and theme picture: a child often has no timed
// appointment, and a bare box there looked broken (Hadi, 11 Dec 2026). Nothing to open, so no button.
function familyNextQuiet(message) {
  return el("section", {class:"card ui-next-up ui-family-hero ui-next-quiet", "aria-label":t("ui_next_up")},
    el("div", {class:"ui-family-hero-button"},
      el("span", {class:"ui-family-hero-icon"}, icon("calendar")),
      el("span", {class:"ui-family-hero-copy"},
        el("span", {class:"ui-next-label"}, t("ui_next_up")),
        el("span", {class:"ui-next-quiet-text"}, message))));
}
export function nextUpCard(info) {
  if (!info) return familyNextQuiet(t("ui_schedule_unavailable"));
  const event = info.event;
  if (!event) return familyNextQuiet(t("ui_next_empty"));
  const owners = event.everyone ? t("everyone") : event.owners.map((p) => p.name).join(", ") || whoOf(event);
  return familyNextUp(info, event, owners);
}
export function scheduleAdd(day, personId, {iconOnly = false, labelVisible = true} = {}) {
  const label = t("ui_add");
  return el("button", {type:"button", class:iconOnly ? "mini ui-home-add" : "primary ui-schedule-add" + (labelVisible ? "" : " ui-calendar-add"),
    "aria-label":label, ...(iconOnly || !labelVisible ? {title:label} : {}),
    onclick:() => eventForm({starts_on:day, repeat:"none", person_id:personId})}, iconOnly ? el("span", {class:"ui-home-action-icon"}, icon("plus")) : icon("plus"),
  labelVisible && (iconOnly ? el("span", {class:"ui-home-action-label"}, label) : label));
}
function familyTaskTotals(days, memberId = null) {
  const applies = (task) => !memberId || entryIds(task).includes(memberId);
  const items = days.flatMap((day) => day.tasks.filter((task) => !task.later));
  const done = days.flatMap((day) => day.done || []);
  const completed = done.filter(applies).length;
  return {completed, total:completed + items.filter(applies).length};
}
function familyProgressMeter({completed, total}, label) {
  return el("progress", {value:completed, max:total || 1, "aria-label":label});
}
export function calendarAccountFilters(members = familyMembers(), selected = calPerson,
    choose = (id) => { setCalPerson(id); viewCalendar(); }) {
  const button = (id, name, mark) => el("button", {type:"button",
    "aria-pressed":String(id === selected), "aria-label":name, title:name,
    onclick:(event) => {
      const current = event.currentTarget;
      for (const control of current.parentNode.children) control.setAttribute("aria-pressed", String(control === current));
      choose(id);
    }}, mark);
  return el("div", {class:"ui-calendar-account-filters", role:"group", "aria-label":t("family_people")},
    button(null, t("everyone"), el("span", {class:"ui-everyone-avatar", style:`--who:${familyTone(null)}`, "aria-hidden":"true"}, icon("people"))),
    ...members.map((member) => button(member.id, member.name, familyAvatar(member))));
}
export function familyStarMembers(members, routines, stars, today) {
  return members.flatMap((member) => {
    if (!member.child || member.role === "admin") return [];
    const eligible = (routines || []).filter((routine) => routine.person_id === member.id && routine.stars >= 1 &&
      (!routine.starts_on || routine.starts_on <= today) && (!routine.ends_on || routine.ends_on >= today));
    if (!eligible.length) return [];
    return [{member, eligible, balance:(stars || []).find((card) => card.person_id === member.id)}];
  });
}
function familyRewardMilestones(card) {
  const rewards = [...(card.rewards || (card.next ? [card.next] : []))].sort((a,b) => a.stars - b.stars || a.id - b.id);
  const ahead = rewards.filter((reward) => reward.stars > card.stars).slice(0,2);
  const reached = rewards.filter((reward) => reward.stars <= card.stars);
  return [...reached.slice(reached.length - Math.max(0, 2 - ahead.length)), ...ahead];
}
function familyStarCount(count) {
  return el("span", {class:"nowrap"}, String(count), el("span", {class:"ui-wins-gold star-mark", "aria-hidden":"true"}, icon("star")));
}
function familyRewardBar(card) {
  const milestones = familyRewardMilestones(card);
  if (!milestones.length) return el("div", {class:"ui-reward-scale ui-reward-empty"},
    el("div", {class:"ui-reward-labels"}, t("ui_reward_add_first")),
    el("div", {class:"ui-reward-track"}, el("progress", {value:0, max:1, "aria-label":t("ui_reward_add_first")})));
  const goal = milestones.at(-1).stars, next = milestones.find((reward) => reward.stars > card.stars);
  return el("div", {class:"ui-reward-scale"},
    el("div", {class:"ui-reward-labels"}, milestones.map((reward) =>
      el("span", {class:reward.stars <= card.stars ? "is-reached" : ""},
        reward.name, " · ", familyStarCount(reward.stars)))),
    el("div", {class:"ui-reward-track"},
      el("progress", {value:Math.max(0, Math.min(card.stars, goal)), max:goal,
        "aria-label":t("ui_reward_progress", {name:card.name, stars:card.stars, goal:next?.stars || goal})}),
      // The bar's end is the last reward itself, so it gets no marker: every bar looks alike, only fuller or emptier
      // (Hadi, 4 Dec 2026: one bar showed a ring the others didn't). Rewards on the way keep theirs.
      milestones.filter((reward) => reward.stars < goal).map((reward) => el("span", {class:"ui-reward-marker" + (reward.stars <= card.stars ? " is-reached" : ""),
        style:`--position:${reward.stars * 100 / goal}%`, "aria-hidden":"true"}))));
}
export function familyLittleWins(accounts) {
  if (!accounts.length) return null;
  const countDigits = Math.max(3, ...accounts.map(({balance}) => String(balance?.stars ?? 0).length));
  return el("section", {class:"card ui-little-wins"},
    el("div", {class:"ui-wins-head"}, el("h2", {class:"ui-section-title"},
      el("a", {href:"#routines", onclick:(event) => {event.preventDefault(); openPage("routines", viewRoutines);}}, medalMark(), t("ui_little_wins"))),
      el("span", {class:"ui-wins-star", "aria-hidden":"true"}, icon("star"))),
    el("ul", {class:"ui-wins-accounts", style:`--wins-count-digits:${countDigits}`}, accounts.map(({member, balance}) =>
      el("li", {style:`--who:${familyTone(member.id)}`},
        el("span", {class:"ui-wins-avatar", title:member.name}, familyAvatar(member)),
        balance && el("button", {class:"link ui-star-balance", type:"button",
          "aria-label":t("stars_title", {n:member.name}) + " · " + counted("stars", balance.stars),
          onclick:() => viewStars(member.id, viewScan, "home")},
          familyStarCount(balance.stars)),
        balance && familyRewardBar(balance)))));
}
export function familySectionTitle(symbol, label, extra) {
  return el("h2", {class:"ui-section-title"}, icon(symbol), t(label), extra);
}
export function fitBoardLayout(root, positionControls = () => {}) {
  const grids = [...root.querySelectorAll(".ui-family-board-grid,.ui-calendar-card-grid")];
  const fit = () => {
    positionControls();
    for (const grid of grids) {
      const pack = grid.children.length > 1 && getComputedStyle(grid).gridTemplateColumns.split(" ").length > 1;
      // While the cards are measured the grid is nearly empty, and the browser would pull a scrolled page up to the top (Hadi, 25 Dec 2026:
      // a tick on Home). So it keeps its height until the cards have their new places.
      grid.style.minHeight = `${grid.offsetHeight}px`;
      grid.classList.toggle("pack-cards", pack);
      for (const card of grid.children) card.style.gridRowEnd = pack ? `span ${Math.ceil(card.getBoundingClientRect().height + 12)}` : "";
      grid.style.minHeight = "";
    }
  };
  let frame = 0;
  const observer = new ResizeObserver(() => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(fit);
  });
  observer.observe(root);
  observer.observe($("view"));
  for (const grid of grids) for (const card of grid.children) observer.observe(card);
  window.addEventListener("resize", fit);
  fit();
  const stopThis = () => {
    observer.disconnect();
    cancelAnimationFrame(frame);
    window.removeEventListener("resize", fit);
  };
  setStopBoardLayout(stopThis);
}
// Overdue on Home, with the Routines card's person filter (Hadi, 4 Dec 2026): an avatar only for someone who has
// something overdue. Tapping one hides or shows theirs; an item for everyone shows while anyone is shown.
let homeOverdueHidden = new Set();
export function familyOverdue(overdue, back = viewScan) {
  const owners = (people || []).filter((member) => overdue.some((item) => entryIds(item).includes(member.id)));
  const filters = el("div", {class:"ui-home-routine-filters", role:"group", "aria-label":t("overdue_filter_people")});
  const list = el("div", {class:"ui-family-list ui-family-tasks"});
  const shown = (id) => !homeOverdueHidden.has(String(id));
  const draw = () => {
    filters.replaceChildren(...owners.map((member) => {
      const id = String(member.id), on = shown(id);
      return el("button", {type:"button", class:"ui-home-routine-filter" + (on ? " is-selected" : ""), "aria-label":member.name, title:member.name,
        "aria-pressed":String(on), onclick:() => { on ? homeOverdueHidden.add(id) : homeOverdueHidden.delete(id); draw(); }}, familyAvatar(member));
    }));
    const anyone = !owners.length || owners.some((member) => shown(member.id));
    const items = overdue.filter((item) => { const ids = entryIds(item); return ids.length ? ids.some(shown) : anyone; });
    list.replaceChildren(...(items.length ? entryRows(items, back, true) : [el("p", {class:"small ui-empty"}, t("overdue_none_shown"))]));
  };
  draw();
  return [el("div", {class:"ui-home-routine-head ui-overdue-head"}, familySectionTitle("flag", "overdue"), owners.length > 0 && filters), list];
}
export function familyToday(day, overdue, accounts) {
  const events = [...day.events].sort((a,b) => (a.start_time || "").localeCompare(b.start_time || ""));
  const timings = (timed) => events.filter((event) => Boolean(event.start_time) === timed)
    .map((event) => eventRow({...event, on:day.date}));
  const allDay = timings(false);
  const canSeeCalendar = childMay("calendar", "see");
  const agenda = canSeeCalendar && homeCardOn("agenda") && el("section", {class:"ui-family-agenda"},
    familySectionTitle("calendar", "today", el("button", {type:"button", class:"mini ui-agenda-more", "aria-label":t("calendar"),
      onclick:() => go("calendar")}, icon("forward"))),
    el("div", {class:"ui-family-list"}, timings(true),
      allDay.length > 0 && el("h3", {class:"ui-all-day-label"}, t("ui_all_day")), allDay,
      !events.length && el("p", {class:"small ui-empty"}, t("nothing_planned"))));
  const taskRows = [...entryRows(day.tasks, viewScan), ...doneRows(day.done, viewScan)];
  const tasks = canSeeCalendar && homeCardOn("task_list") && el("section", {class:"card ui-family-task-card"},
    familySectionTitle("checkbox", "ui_tasks"), el("div", {class:"ui-family-list ui-family-tasks"},
      taskRows.length ? taskRows : el("p", {class:"small ui-empty"}, t("nothing_planned"))));
  const overdueCard = canSeeCalendar && homeCardOn("overdue") && overdue.length > 0 && el("section", {class:"card ui-family-overdue-card"},
    ...familyOverdue(overdue));
  return [homeItem("agenda", agenda), homeItem("wins", homeCardOn("wins") && familyLittleWins(accounts)),
    homeItem("task_list", tasks), homeItem("overdue", overdueCard)];
}
export function scheduleHome(cards, start, rest, info, kid, familyItems, choose, firstSteps = null) {
  // The same layout for every account, a child's included (Hadi, 4 Dec 2026).
  const ask = childMay("ask","on") && askBox(true);
  const add = person && childMay("calendar", "add") &&
    scheduleAdd(info?.today || isoDay(new Date()), null, {iconOnly:true});
  const heading = greeting(choose, info, add, true);
  const next = homeCardOn("next_up") && childMay("calendar","see") && nextUpCard(info);
  const roster = el("div", {class:"ui-family-roster"}, [
    isAdmin() && el("button", {type:"button", class:"ui-everyone-color", style:`--who:${familyTone(null)}`,
      "aria-label":t("ui_board_color_for", {name:t("everyone")}), onclick:() => pickFamilyColor(null)},
      el("span", {class:"ui-family-avatar ui-everyone-avatar", "aria-hidden":"true"}, icon("people")),
      el("span", {class:"ui-family-roster-label"}, t("everyone"))),
    ...familyMembers().map((member) => {
    const editable = person && (member.id === person.id || isAdmin());
    return el(editable ? "button" : "span", editable ? {type:"button",
      "aria-label":t("ui_board_color_for", {name:member.name}), onclick:() => pickFamilyColor(member.id)} : {},
    familyAvatar(member), el("span", {class:"ui-family-roster-label"}, member.name));
  })].filter(Boolean));
  const homeControls = el("div", {class:"ui-home-controls"}, roster, heading.querySelector(".ui-home-header-actions"));
  heading.append(homeControls);
  const summaries = orderedHomeItems("summary", cards);
  const today = orderedHomeItems("today", [...familyItems, ...rest]);
  const more = orderedHomeItems("more", [...cards, ...rest]);
  const home = el("div", {class:"ui-family-home"}, heading, next, start,
    summaries.length > 0 && el("div", {class:"today-cards ui-home-summaries"}, summaries),
    firstSteps, today.length + more.length > 0 && el("div", {class:"ui-family-board-grid"}, [...today, ...more]), ask);
  show(home);
  const greetHi = heading.querySelector(".greet-hi");
  const date = heading.querySelector(".greet-date");
  const dateFormats = [...date.children];
  const actions = homeControls.querySelector(".ui-home-header-actions");
  fitBoardLayout(home, () => {
    const wide = WIDE.matches;
    if (wide && homeControls.parentNode === heading) $("help").before(homeControls);
    else if (!wide && homeControls.parentNode !== heading) heading.append(homeControls);
    setHomeScheduleHeader(greetHi.dataset.greetingFull);
    const pageTitle = $("title").querySelector(".ui-home-page-title");
    const visibleGreeting = getComputedStyle(greetHi).display === "none" ? pageTitle : greetHi;
    visibleGreeting.textContent = greetHi.dataset.greetingFull;
    const compactGreeting = visibleGreeting.scrollWidth > visibleGreeting.clientWidth + 1;
    const chosenGreeting = compactGreeting ? greetHi.dataset.greetingShort : greetHi.dataset.greetingFull;
    visibleGreeting.textContent = chosenGreeting;
    visibleGreeting.title = greetHi.dataset.greetingFull;
    visibleGreeting.setAttribute("aria-label", greetHi.dataset.greetingFull);
    if (visibleGreeting !== greetHi) {
      greetHi.textContent = chosenGreeting;
      greetHi.title = greetHi.dataset.greetingFull;
      greetHi.setAttribute("aria-label", greetHi.dataset.greetingFull);
    }
    const available = heading.clientWidth - roster.scrollWidth - actions.offsetWidth -
      parseFloat(getComputedStyle(heading).columnGap) - parseFloat(getComputedStyle(homeControls).columnGap);
    const preferred = matchMedia("(min-width:768px)").matches ? 1 : 2;
    const fitting = dateFormats.slice(preferred).find((format) => format.offsetWidth <= available);
    date.dataset.visibleDate = wide ? "full" : fitting?.dataset.dateFormat || "minimal";
  });
  clearTimeout(homeScheduleTimer);
  const seq = navSeq;
  // Home looks again every minute, but only draws itself again when something really changed: another device saved
  // something (the same /api/changes stamp that chrome.js watches), the day turned over, or the greeting moved from
  // morning to afternoon or evening. Redrawing every minute whatever happened made Home blink (Hadi, 4 Dec 2026).
  const drawnDay = isoDay(new Date()), drawnPart = greetingPart();
  const refresh = async () => {
    if (seq !== navSeq || shownKey !== "home" || !person) return;
    if (document.hidden || document.querySelector("dialog[open], input:focus, textarea:focus, select:focus") || askDraft.text.trim() || asked?.waiting) {
      homeScheduleTimer = setTimeout(refresh,30000); return;
    }
    let at = changesSeen;
    try { at = (await api("/api/changes")).at; } catch { /* no answer: nothing known to have changed */ }
    if (seq !== navSeq || shownKey !== "home" || !person) return;
    const theirs = at !== changesSeen && !ownChange;  // a change of this device's own is already on screen
    if (at !== changesSeen && ownChange) setOwnChange(false);
    setChangesSeen(at);
    if (!theirs && isoDay(new Date()) === drawnDay && greetingPart() === drawnPart) {
      homeScheduleTimer = setTimeout(refresh,60000); return;
    }
    stay(viewScan);
  };
  homeScheduleTimer = setTimeout(refresh,60000);
}
function setHomeScheduleHeader(greetingTitle) {
  const title = $("title");
  title.parentElement.classList.add("ui-family-home-header");
  title.replaceChildren(el("span", {class:"ui-home-brand"}, brandLogo(), "Yusri"),
    el("span", {class:"ui-home-page-title"}, greetingTitle));
}
// What and when together, then one named row for each thing more; the buttons last (UX-27, as on the iPhone).
export function entryDetails(entry, day, titleId) {
  const task = !entry.starts_on, until = entry.start_time && entry.end_time ? "–" + entry.end_time : "";
  const row = (name, value) => value && el("div", {class:"ui-detail-row"}, el("dt", {}, t(name)), el("dd", {}, value));
  return [el("h3", {id:titleId}, entry.title),
    el("p", {class:"ui-detail-when"}, el("span", {class:"block"}, dayName(day)), el("span", {class:"block"}, entry.start_time ? entry.start_time + until : t(task ? "task_no_time" : "ui_all_day"))),
    el("dl", {class:"ui-detail-rows"}, row("for_whom", whoOf(entry)), row("location", entry.location),
      row("repeats", (entry.repeat || "none") !== "none" && t("repeat_" + entry.repeat)), row("note", entry.note))];
}
export function eventDetails(event, compact = false) {
  const trigger = document.activeElement, may = childMay("calendar","all");
  return modal((finish) => [el("section", {class:"ui-event-details" + (compact ? " ui-next-event-details" : "")},
    entryDetails(event, event.on || event.starts_on, "ui-event-title"),
    may && event.repeat !== "none" && el("p", {class:"small"}, t("all_series")),
    el("div", {class:"photo-actions"}, may && el("button",{type:"button",class:"primary",onclick:()=>{finish(null);eventForm(event);}},t("edit")),
      may && el("button",{type:"button",class:"danger",onclick:()=>{finish(null);removeEvent(event,()=>go(tab));}},t("remove")),
      el("button",{type:"button",class:"secondary",onclick:()=>finish(null)},t("close"))))], "ui-event-title").then(() => {
    if (trigger?.isConnected && !document.querySelector("dialog[open]")) trigger.focus({preventScroll:true});
  });
}
export async function removeEvent(event, back) {
  if (!(await sure(t(event.repeat !== "none" ? "remove_series_q" : "remove_event_q"), { yes: t("remove"), danger: true }))) return;
  try { await api(`/api/events/${event.id}`,{method:"DELETE"}); back(); } catch (e) { problem(e); }
}
export function familySelectedDay(day) {
  if (!day) return null;
  const peopleForColumns = familyMembers().filter((member) => !calPerson || member.id === calPerson);
  const shared = (entry) => entryIds(entry).length === 0;
  const columns = peopleForColumns.map((member) => {
    const applies = (entry) => shared(entry) || entryIds(entry).includes(member.id);
    const events = day.events.filter(applies).map((event) => ({...event, on:day.date, kind:"event"}));
    const tasks = day.tasks.filter(applies).map((task) => ({...task, on:day.date, kind:"task"}));
    const entries = [...events, ...tasks].sort((a,b) => Number(!a.start_time)-Number(!b.start_time) ||
      (a.start_time || "").localeCompare(b.start_time || "") || a.title.localeCompare(b.title));
    return el("section", {class:"card ui-day-person-column", style:`--who:${familyTone(member.id)}`},
      el("h3", {class:"day-heading"}, familyAvatar(member), member.name),
      el("div", {class:"ui-calendar-column-entries", tabindex:0, "aria-label":member.name},
        entries.length ? entries.map((entry) => entry.kind === "event" ? eventRow(entry, true) : taskRow(entry, viewCalendar, false, "day")) :
          el("p", {class:"small ui-empty"}, t("nothing_planned"))));
  });
  const done = (day.done || []).length ? el("section", {class:"card ui-day-done"}, el("h3", {}, t("done")), doneRows(day.done, viewCalendar)) : null;
  return el("section", {class:"ui-calendar-columns", tabindex:0, "aria-label":dayName(day.date)},
    el("div", {class:"ui-selected-day-grid", style:`--day-columns:${Math.max(1, columns.length)}`}, columns, done));
}
export function calendarOverview(days, mode, today) {
  const select = (day, openDay=false) => { setCalDay(day); if(openDay)setCalMode("day"); viewCalendar(); };
  if (mode === "day") return familySelectedDay(days.find((day) => day.date === calDay));
  if (mode === "month") return el("div",{class:"card ui-month"},
    ...days.slice(0,7).map((d)=>el("div",{class:"wday"},fromIso(d.date).toLocaleDateString(locale(),{weekday:"short"}))),
    ...days.map((d,index)=>{
      const list = [...d.events.map((entry) => ({...entry,kind:"event"})), ...d.tasks.map((entry) => ({...entry,kind:"task"}))]
        .sort((a,b) => (a.start_time || "").localeCompare(b.start_time || ""));
      const start = index - index % 7;
      const empty = days.slice(start,start+7).every((day) => !day.events.length && !day.tasks.length && !day.done?.length);
      const selected = String(d.date === calDay);
      const selectedCell = (event) => {
        if (event.target !== event.currentTarget) return;
        select(d.date,calendarFullView);
      };
      const selectCellKey = (event) => {
        if (event.target !== event.currentTarget || !["Enter"," "].includes(event.key)) return;
        event.preventDefault(); select(d.date,calendarFullView);
      };
      return el("div", {class:"ui-month-cell"+(empty?" ui-month-empty-week":"")+(d.date===today?" now":"")+(fromIso(d.date).getMonth()===fromIso(calDay).getMonth()?"":" dim"),
        "data-selected":selected, tabindex:0, "aria-label":dayName(d.date), onclick:selectedCell, onkeydown:selectCellKey},
        el("button", {type:"button", class:"ui-month-date", "aria-pressed":selected,
          "aria-label":dayName(d.date)+" · "+counted("entries",list.length), onclick:()=>select(d.date,calendarFullView)},
          String(fromIso(d.date).getDate()), list.length > 0 && el("span", {class:"ui-month-phone-count"}, String(list.length))),
        ...list.slice(0,3).map((entry) => el("button", {type:"button", class:"ui-month-entry",
          style:`--who:${familyEntryTone(entry)}`, onclick:() => entry.kind === "event"
            ? eventDetails({...entry,on:d.date}) : childMay("calendar","all") ? taskForm(entry) : taskDetailsView(entry,d.date)},
          [entry.start_time,entry.title].filter(Boolean).join(" "))),
        list.length>3&&el("button", {type:"button",class:"ui-month-more",onclick:()=>select(d.date,true)},t("ui_more_events",{n:list.length-3})));
    }));
  const tile = (event, day) => event.kind === "task" ? taskRow(event, viewCalendar) : el("button", {type:"button", class:"ui-week-event",
    style:`--who:${familyEntryTone(event)}`,
    onclick:() => eventDetails({...event, on:day}),
    "aria-label":[event.start_time || t("ui_all_day"), event.title, dayName(day), whoOf(event)].join(" · ")},
    el("span", {class:"ui-week-event-name"}, el("span", {}, event.title)),
    el("span", {class:"ui-week-event-time"}, [event.start_time, event.end_time].filter(Boolean).join("–") || t("ui_all_day")),
    weekOwnerIcons(event));
  const dayColumn = (day) => {
    const entries = [...day.events.map((event) => ({...event, kind:"event"})), ...day.tasks.map((task) => ({...task, kind:"task"}))]
      .sort((a,b) => Number(!a.start_time)-Number(!b.start_time) || (a.start_time || "").localeCompare(b.start_time || "") || a.title.localeCompare(b.title));
    return el("section", {class:"ui-week-day-column"},
      el("button", {type:"button", class:"ui-week-date" + (day.date === today ? " now" : ""), "aria-pressed":String(day.date === calDay), onclick:() => select(day.date, true)},
        fromIso(day.date).toLocaleDateString(locale(), {weekday:"short", day:"numeric"})),
      el("div", {class:"ui-calendar-column-entries", tabindex:0, "aria-label":dayName(day.date)},
        entries.length ? entries.map((entry) => entry.kind === "task" ? taskRow({...entry,on:day.date}, viewCalendar, false, "week") : tile({...entry, on:day.date}, day.date)) :
          !day.done?.length && el("p", {class:"small ui-empty"}, t("nothing_planned")),
        ...doneRows(day.done, viewCalendar, true)));
  };
  const orderedWeek = [...days].sort((a,b) =>
    (fromIso(a.date).getDay() + 6) % 7 - (fromIso(b.date).getDay() + 6) % 7);
  return el("section", {class:"ui-calendar-columns", tabindex:0, "aria-label":t("week")},
    el("div", {class:"ui-board-week"},
      el("div", {class:"ui-week-board-row"}, orderedWeek.slice(0,4).map(dayColumn)),
      el("div", {class:"ui-week-board-row"}, orderedWeek.slice(4).map(dayColumn))));
}
