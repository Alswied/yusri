// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The routines page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { themedArt, uiTheme } from "../appearance.js";
import { REWARD_EFFECTS, celebrateRoutine } from "../celebration.js";
import { backToMore, lives, page, loadFailed } from "../chrome.js";
import { $, api, el, icon, infoTip, modal, niceDate, person, personMark, post, problem, putJson, show, store, sure, t, titleRow, toast, emptyState } from "../core.js";
import { TEXT } from "../i18n/en.js";
import { dayName, fromIso, isoDay, locale, nameOf, people, personSelectOne, plusDays, rank, setPeople } from "./calendar.js";
import { openPage } from "./home.js";
import { childMay, isAdmin, isChild } from "./models.js";
import { allFilled, field, save } from "./scan.js";
import { familyAvatar, familyTone } from "../schedule-ui.js";
import { timeField } from "../time-picker.js";
import { startsHere } from "../unsaved.js";

// Routines: what someone does regularly and how often they really did. The server does all the counting.
// Two letters of the day name. In Arabic the first two letters are always the article "ال", so they would look the same on every
// day: the name without the article is shown whole instead (Hadi, 13 Dec 2026).
export const shortDay = (n) => { const name = t("day_" + n); return /^ال/.test(name) ? name.slice(2) : name.slice(0, 2); };
export let routineMonth = null;
const monthOf = (iso) => iso.slice(0, 7);
const thisMonth = () => monthOf(isoDay(new Date()));
const moveMonth = (month, by) => { const d = fromIso(month + "-15"); d.setMonth(d.getMonth() + by); return monthOf(isoDay(d)); };
export const hours = (minutes) => (minutes >= 60 ? `${Math.round(minutes / 6) / 10} ${t("hours_short")}` : `${minutes} ${t("minutes_short")}`);
function rhythmText(r) {
  const named = r.slots ? JSON.parse(r.slots) : [];
  const weeks = r.weeks === "all" ? null : r.weeks === "other" ? t("weeks_other") : t("weeks_of_month", { w: r.weeks.split(",").join(", ") });
  return [r.days.split(",").map(shortDay).join(" "), weeks, named.length ? t("times_a_day", { n: named.length }) : r.start_time, r.duration_minutes && `${r.duration_minutes} ${t("minutes_short")}`].filter(Boolean).join(" · ");
}
const LABEL_LANGS = ["en", "de", "fr", "es", "ar"];
// A preset's name is the same name with or without accents, Arabic vowel marks, hamza or tatweel, and either apostrophe.
const foldName = (name) => name.toLocaleLowerCase().normalize("NFD").replace(/[\p{Mn}\u0640]/gu, "").replace(/’/g, "'").replace(/\s+/g, " ").trim();
const sameName = (key, name) => LABEL_LANGS.some((code) => foldName(TEXT[code]?.[`routine_preset_${key}`] || "") === name);
function routinePresetForName(name) {
  if (typeof name !== "string") return null;
  const legacyKey=name.trim().match(/^routine_preset_([a-z_]+)$/i)?.[1], folded=foldName(name);
  return ROUTINE_PRESETS.find((preset)=>preset.key===legacyKey||sameName(preset.key, folded))||null;
}
// Names that older lists offered ("Tidy room", "Read" at bedtime) have no preset of their own: in any language they
// take the picture their English name has.
function olderPresetArt(name) {
  const folded = foldName(name);
  const key = Object.keys(TEXT.en).find((k) => k.startsWith("routine_preset_") && sameName(k.slice("routine_preset_".length), folded));
  return key ? routineIconKey(TEXT.en[key]) : null;
}
function routineLabel(name) {
  const preset=routinePresetForName(name);
  if(preset)return t("routine_preset_"+preset.key);
  return /^routine_preset_[a-z_]+$/.test(name)?t(name):name;
}
const routineName = (r) => `${routineLabel(r.name)} · ${r.person_id ? nameOf(r.person_id) : t("everyone")}`;
async function removeRoutine(r) {
  if (!(await sure(t("routine_remove_q"), { yes: t("remove"), danger: true }))) return;
  try { await api(`/api/routines/${r.id}`, {method:"DELETE"}); viewRoutines(); } catch (error) { problem(error); }
}
export function progressText(p) {
  if (!p.planned_so_far && !p.extra) return t("routine_none_yet");
  return t(p.times_a_day > 1 ? "routine_times_of" : "routine_done_of", { a: p.done, b: p.planned_so_far }) + (p.percent != null ? ` · ${p.percent} %` : "") + (p.extra ? ` · ${t("routine_extra", { n: p.extra })}` : "");
}
export const progressBar = (p) => el("div", { class: "bar-track" }, el("div", { class: "bar-fill", style: `width:${Math.max(p.percent || 0, 1)}%` }));
export let routineDay = null;
let routinePersonFilter = null, routineShowEveryday = false, routineSearchText = "";
// One routine on one date. Ticking changes only this row, so a person can tick several times without the page jumping.
export function routineDayRow(r, day, redraw) {
  const today = isoDay(new Date()), locked = day > today || !childMay("routines", "tick"), status = el("span", { class: "tag block" });
  const say = () => { status.textContent = r.total > 1 ? t("routine_status", { a: r.done_count, b: r.total }) : [r.slots[0].time, r.duration_minutes && `${r.duration_minutes} ${t("minutes_short")}`].filter(Boolean).join(" · "); };
  const box = (slot, label, sub) => el("label", { class: "item routine-tick" }, el("input", { type: "checkbox", checked: slot.done, disabled: locked, "aria-label": `${r.name} ${slot.name}`.trim(), onchange: async (e) => {
    const input = e.target, on = input.checked;
    input.disabled = true;
    try {
      const saved = await putJson(`/api/routines/${r.id}/days/${day}`, { person_id: person?.id, done: on, slot: slot.name });
      slot.done = on; r.done_count += on ? 1 : -1; say(); redraw?.(r);
      if (on) celebrateRoutine(saved.celebration);
    } catch (err) { input.checked = slot.done; problem(err); }
    finally { input.disabled = locked; } } }), label, sub);
  say();
  const gives = r.stars > 0 && isChildId(r.person_id) && el("span", { class: "star-plus", title: t("stars_per_tick_n", { n: r.stars }) }, `⭐ +${r.stars}`);
  const label = el("span", {class:"bold row routine-name"}, routineName(r));
  if (r.total === 1) return box(r.slots[0], el("span", { class: "grow" }, label, status), gives);
  return el("div", { class: "line" }, el("div", { class: "row between" }, label, el("span", {}, status, gives || "")),
    r.slots.map((slot) => box(slot, el("span", { class: "grow" }, slot.name), slot.time && el("span", { class: "tag" }, slot.time))));
}
// The order a phone kept before the family's order was saved with the routines (0.1.149); read once to bring it over.
function personRoutineRanks(pid) {
  let saved=[];
  try { saved=JSON.parse(store.get(`routine-person-order:${pid}`) || "[]"); } catch { saved=[]; }
  return new Map(saved.map((id,index)=>[String(id),index]));
}
// A person's routines in the order set on their Routines page: one order for the family, the same on every device.
const routinePlace=(routine,rank)=>routine.position ?? (rank.has(String(routine.id)) ? 100000+rank.get(String(routine.id)) : Number.MAX_SAFE_INTEGER);
function personRoutineOrder(pid, rows) {
  const rank=personRoutineRanks(pid);
  return [...rows].sort((a,b)=>routinePlace(a,rank)-routinePlace(b,rank));
}
// A date's own order comes first; routines never moved on that date follow their person's order.
function routineDayOrder(rows, day) {
  let saved=[];
  try { saved=JSON.parse(store.get(`routine-order:${day}`) || "[]"); } catch { saved=[]; }
  const rank=new Map(saved.map((id,index)=>[String(id),index])), people=new Map();
  const personRank=(routine)=>{if(!people.has(routine.person_id))people.set(routine.person_id,personRoutineRanks(routine.person_id));return routinePlace(routine,people.get(routine.person_id));};
  return [...rows].sort((a,b)=>(rank.get(String(a.id)) ?? Number.MAX_SAFE_INTEGER)-(rank.get(String(b.id)) ?? Number.MAX_SAFE_INTEGER) || personRank(a)-personRank(b));
}
function saveRoutineDayOrder(allRows, visibleRows, day, from, to) {
  const ordered=routineDayOrder(allRows,day), visibleIds=new Set(visibleRows.map((routine)=>String(routine.id)));
  const visible=ordered.filter((routine)=>visibleIds.has(String(routine.id))), [moved]=visible.splice(from,1);
  visible.splice(to,0,moved);
  let next=0;
  const merged=ordered.map((routine)=>visibleIds.has(String(routine.id))?visible[next++]:routine);
  store.set(`routine-order:${day}`,JSON.stringify(merged.map((routine)=>String(routine.id))));
}
const ROUTINE_PRESETS = [
  {key:"make_bed", activity:"make_bed"}, {key:"brush_teeth", activity:"brush_teeth"},
  {key:"wash_face", activity:"wash_face"}, {key:"get_dressed", activity:"get_dressed"},
  {key:"breakfast", activity:"breakfast"}, {key:"pack_bag", activity:"pack_bag"},
  {key:"fill_bottle", activity:"fill_bottle"}, {key:"go_to_school", activity:"go_to_school"},
  {key:"hang_coat", activity:"hang_coat"}, {key:"snack", activity:"snack"},
  {key:"homework", activity:"homework"}, {key:"play_outside", activity:"play_outside"},
  {key:"feed_pet", activity:"feed_pet"}, {key:"tidy_toys", activity:"tidy_toys"},
  {key:"pajamas", activity:"pajamas"}, {key:"read", activity:"read"},
  {key:"clean", activity:"clean"}, {key:"shower", activity:"shower"},
  {key:"bedtime", activity:"bedtime"}, {key:"tidy_home", activity:"tidy_home"},
  {key:"laundry", activity:"laundry"}, {key:"wash_dishes", activity:"wash_dishes"},
  {key:"clean_bathroom", activity:"clean_bathroom"}, {key:"wake_up", activity:"wake_up"}
];
// Every preset owns one activity ID. Reusing an ID would reuse its artwork in every color set.
if (new Set(ROUTINE_PRESETS.map((preset)=>preset.activity)).size !== ROUTINE_PRESETS.length) {
  throw new Error("Each routine preset must have a unique icon activity ID.");
}
function routineAgeGroup(bornOn) {
  if (!bornOn) return null;
  const birth = fromIso(bornOn), today = new Date();
  let age = today.getFullYear() - birth.getFullYear();
  if (today.getMonth() < birth.getMonth() || (today.getMonth() === birth.getMonth() && today.getDate() < birth.getDate())) age -= 1;
  if (age < 0) return null;
  return age <= 2 ? "0_2" : age <= 5 ? "3_5" : age <= 8 ? "6_8" : age <= 12 ? "9_12" : "13_plus";
}
function routinePresetPicker(members, existing, returnTo=viewRoutines) {
  const today = isoDay(new Date());
  return modal((finish) => {
    let personId = String(members[0]?.id || ""), selected = new Set();
    const status = el("p", {class:"small", role:"status"});
    const list = el("div", {class:"ui-routine-preset-list"});
    const personSelect = el("select", {class:"ui-routine-preset-person", "aria-label":t("routine_presets_for"), onchange:(event) => { personId=event.target.value; selected=new Set(); draw(); }},
      members.map((member) => el("option", {value:member.id, selected:String(member.id)===personId}, member.name)));
    const draw = () => {
      const member = members.find((item) => String(item.id) === personId), options = ROUTINE_PRESETS;
      list.replaceChildren(...options.map((preset) => {
        const name = t("routine_preset_" + preset.key), legacyName = "routine_preset_" + preset.key;
        const added = existing.some((routine) => routine.person_id === member.id &&
          (routine.name.toLocaleLowerCase() === name.toLocaleLowerCase() || routine.name === legacyName));
        return el("label", {class:"ui-routine-preset" + (added ? " already-added" : "")},
          el("input", {type:"checkbox", checked:selected.has(preset.key), disabled:added, onchange:(event) => {
            if (event.target.checked) selected.add(preset.key); else selected.delete(preset.key);
            status.textContent = "";
          }}), routineArt(preset.activity,member?.routine_icon_set || "neutral", "ui-routine-preset-art"),
          el("span", {class:"grow ui-routine-preset-label"}, el("span", {class:"block"}, name), added && el("span", {class:"small"}, t("routine_presets_added"))));
      }));
      if (!options.length) list.replaceChildren(el("p", {class:"small"}, t("routine_presets_unavailable")));
    };
    draw();
    const add = async () => {
      if (!selected.size) { status.textContent=t("routine_presets_choose"); return; }
      const member = members.find((item) => String(item.id) === personId), picks = ROUTINE_PRESETS.filter((preset) => selected.has(preset.key));
      const button = actions.querySelector(".primary"); button.disabled=true;
      try {
        for (const preset of picks) {
          const name=t("routine_preset_" + preset.key);
          if (existing.some((routine) => routine.person_id === member.id &&
            (routine.name.toLocaleLowerCase() === name.toLocaleLowerCase() || routine.name === "routine_preset_" + preset.key))) continue;
          await post("/api/routines", {name, person_id:member.id, days:[0,1,2,3,4,5,6], weeks:"all", starts_on:today, stars:1, created_by:person?.id});
          existing.push({person_id:member.id,name});
        }
        finish(true);
        toast(t("routine_presets_saved", {n:picks.length, name:member.name}));
        returnTo();
      } catch (error) { finish(null); problem(error); returnTo(); }
    };
    const actions = el("div", {class:"row gap wrap"},
      el("button", {type:"button",class:"primary grow",onclick:add}, t("routine_presets_add")),
      el("button", {type:"button",class:"secondary","data-leaves":"",onclick:()=>finish(null)}, t("cancel")));
    return [el("h3", {id:"routine-presets-title"}, t("routine_presets")), el("p", {class:"small"}, t("routine_presets_hint")), personSelect, list, status, actions];
  }, "routine-presets-title");
}
// Add a routine, Yusri's routines and Family routines in one line: shorter labels when the line gets narrow, and only
// + for Add when it is very narrow (CSS container query on .ui-routine-add-row). Same on the Routines page and a person's.
function routineAddRow(onAdd, onPresets, onFamily) {
  const label = (long, short) => [el("span", {class:"ui-add-long"}, long), el("span", {class:"ui-add-short"}, short)];
  return el("div", {class:"ui-routine-add-row"},
    el("button", {type:"button", class:"primary ui-routine-add-main", "aria-label":t("add_routine"), title:t("add_routine"), onclick:onAdd},
      icon("plus"), el("span", {class:"ui-add-text"}, ...label(t("add_routine"), t("add_routine_short")))),
    el("button", {type:"button", class:"secondary", "aria-label":t("routine_presets"), title:t("routine_presets"), onclick:onPresets},
      icon("spark"), ...label(t("routine_presets"), t("routine_kind_everyday_short"))),
    el("button", {type:"button", class:"secondary", "aria-label":t("family_routines"), title:t("family_routines"), onclick:onFamily},
      icon("people"), ...label(t("family_routines"), t("family_routines_short"))));
}
// A folding section of the Routines page that stays open or closed as the person left it, also after switching pages.
function routineFold(key, title, ...content) {
  const fold = el("details", {class:"ui-routine-people-details", open:store.get("routinesOpen:" + key) === "1"}, el("summary", {}, title), ...content);
  fold.addEventListener("toggle", () => store.set("routinesOpen:" + key, fold.open ? "1" : "0"));
  return fold;
}
// Family routines: a routine kept once with its picture, added to anyone from a list with a search box on top.
function familyRoutineArt(item) {
  if (item.has_image) return el("img", {class:"ui-routine-preset-art", src:`/api/routines/family/${item.id}/icon`, alt:"", "aria-hidden":"true", loading:"lazy"});
  const activity = routineActivity(item.name);
  return activity ? routineArt(activity, "neutral", "ui-routine-preset-art") : el("span", {class:"ui-routine-preset-art ui-family-routine-blank", "aria-hidden":"true"}, icon("repeat"));
}
function familyRoutinePicker(members, existing, returnTo=viewRoutines) {
  const today = isoDay(new Date()), allowed = childMay("routines", "all"), grownUp = !person?.child || person?.role === "admin";
  // After an edit the page behind shows the new name once the list closes, however it is closed.
  let changedAny = false;
  return modal((finish) => {
    let personId = String(members[0]?.id || ""), selected = new Set(), items = [], search = "", picked = null, editing = null;
    const status = el("p", {class:"small", role:"status"});
    const list = el("div", {class:"ui-routine-preset-list"});
    const personSelect = members.length > 1 && el("select", {class:"ui-routine-preset-person", "aria-label":t("routine_presets_for"),
      onchange:(event) => { personId=event.target.value; selected=new Set(); draw(); }},
      members.map((member) => el("option", {value:member.id, selected:String(member.id)===personId}, member.name)));
    const searchBox = el("input", {type:"search", class:"ui-family-routine-search", placeholder:t("routine_search"), "aria-label":t("routine_search"),
      oninput:(event) => { search=event.target.value.trim().toLocaleLowerCase(); draw(); }});
    const has = (member, item) => existing.some((routine) => routine.person_id === member.id &&
      (routine.family_routine_id === item.id || routineLabel(routine.name).toLocaleLowerCase() === routineLabel(item.name).toLocaleLowerCase()));
    const draw = () => {
      const member = members.find((m) => String(m.id) === personId);
      const shown = items.filter((item) => routineLabel(item.name).toLocaleLowerCase().includes(search));
      list.replaceChildren(...shown.map((item) => {
        const added = member && has(member, item);
        return el("label", {class:"ui-routine-preset ui-family-routine" + (added ? " already-added" : "")},
          el("input", {type:"checkbox", checked:selected.has(item.id), disabled:added, onchange:(event) => {
            event.target.checked ? selected.add(item.id) : selected.delete(item.id); status.textContent = ""; }}),
          familyRoutineArt(item),
          el("span", {class:"grow ui-routine-preset-label"}, el("span", {class:"block"}, routineLabel(item.name)),
            el("span", {class:"small"}, added ? t("routine_presets_added") : item.stars ? `${item.stars} ⭐` : "")),
          allowed && el("span", {class:"ui-family-routine-actions"},
          grownUp && el("button", {type:"button", class:"mini secondary", "aria-label":t("family_routine_edit", {r:routineLabel(item.name)}),
            title:t("family_routine_edit", {r:routineLabel(item.name)}), onclick:(event) => { event.preventDefault(); event.stopPropagation(); openForm(item); }}, icon("edit")),
          el("button", {type:"button", class:"mini secondary", "aria-label":t("family_routine_remove", {r:routineLabel(item.name)}),
            title:t("family_routine_remove", {r:routineLabel(item.name)}), onclick:async (event) => {
              event.preventDefault(); event.stopPropagation();
              if (!(await sure(t("family_routine_remove_q"), { yes: t("remove"), danger: true }))) return;
              try { await api(`/api/routines/family/${item.id}`, {method:"DELETE"}); selected.delete(item.id); await load(); } catch (error) { problem(error); }
            }}, icon("x"))));
      }));
      if (!items.length) list.replaceChildren(el("p", {class:"small"}, t("family_routines_none")));
      else if (!shown.length) list.replaceChildren(el("p", {class:"small"}, t("routine_search_empty")));
    };
    const load = async () => { items = await api("/api/routines/family"); draw(); };
    // A new family routine: a name, stars and a picture, kept once.
    const newName = el("input", {type:"text", maxlength:120, "aria-label":t("routine_name"), placeholder:t("routine_name")});
    const newStars = el("input", {type:"number", min:0, max:10, value:1, class:"star-n", "aria-label":t("stars_per_tick")});
    const preview = el("img", {class:"ui-routine-custom-icon-preview", alt:"", "aria-hidden":"true", hidden:true});
    const fileInput = el("input", {type:"file", accept:"image/png,.png", "aria-label":t("routine_custom_icon"), onchange:(event) => {
      const file = event.target.files?.[0]; if (!file) return;
      if (file.type !== "image/png" || !file.name.toLocaleLowerCase().endsWith(".png")) { event.target.value=""; toast(t("routine_icon_png_only")); return; }
      if (file.size > 10 * 1024 * 1024) { event.target.value=""; toast(t("routine_icon_too_large")); return; }
      picked = file; preview.src = URL.createObjectURL(file); preview.hidden = false; }});
    // New and Edit share one form; Edit changes the routine for everyone who has it.
    const closeForm = () => { newName.value = ""; newStars.value = 1; fileInput.value = ""; picked = null; preview.hidden = true; editing = null;
      formHint.hidden = true; form.hidden = true; if (newButton) newButton.hidden = false; };
    const openForm = (item) => {
      editing = item; newName.value = item.name.startsWith("routine_preset_") ? routineLabel(item.name) : item.name; newStars.value = item.stars;
      fileInput.value = ""; picked = null; preview.hidden = !item.has_image; if (item.has_image) preview.src = `/api/routines/family/${item.id}/icon`;
      formHint.hidden = false; form.hidden = false; if (newButton) newButton.hidden = true; newName.focus(); form.scrollIntoView?.({block:"nearest"});
      startsHere(form);
    };
    const create = async () => {
      const name = newName.value.trim(), stars = Math.max(0, Math.min(10, Number(newStars.value) || 0));
      if (!name) { newName.focus(); return; }
      try {
        const keep = editing && routineLabel(editing.name) === name ? editing.name : name;  // an unchanged packaged name keeps its key
        const {id} = editing ? await api(`/api/routines/family/${editing.id}`, {method:"PATCH", body:JSON.stringify({name:keep, stars}), headers:{"Content-Type":"application/json"}})
          : await post("/api/routines/family", {name, stars});
        if (picked) { const upload = new FormData(); upload.append("file", picked); await api(`/api/routines/family/${id}/icon`, {method:"POST", body:upload}); }
        if (editing) changedAny = true; closeForm();
        toast(t("saved")); await load();
      } catch (error) { problem(error); await load(); }
    };
    const formHint = el("p", {class:"small", hidden:true}, t("family_routine_edit_hint"));
    const form = el("div", {class:"ui-family-routine-new", hidden:true}, formHint,
      el("div", {class:"row gap ui-family-routine-name"}, newName, el("label", {class:"row ui-family-routine-stars"}, newStars, "⭐")),
      el("div", {class:"row gap ui-routine-custom-icon-preview-row"}, el("label", {class:"ui-routine-icon-upload"}, t("routine_custom_icon"), fileInput), preview),
      el("div", {class:"row gap"}, el("button", {type:"button", class:"primary", onclick:create}, t("save")),
        el("button", {type:"button", class:"secondary", "data-leaves":"", onclick:closeForm}, t("cancel"))));
    const newButton = allowed && el("button", {type:"button", class:"secondary ui-family-routine-new-btn", onclick:() => { closeForm(); form.hidden = false; newButton.hidden = true; newName.focus(); }}, icon("plus"), t("family_routine_new"));
    const add = async () => {
      if (!selected.size) { status.textContent=t("routine_presets_choose"); return; }
      const member = members.find((m) => String(m.id) === personId), picks = items.filter((item) => selected.has(item.id) && !has(member, item));
      const button = actions.querySelector(".primary"); button.disabled = true;
      try {
        for (const item of picks) {
          await post("/api/routines", {name:item.name, person_id:member.id, days:[0,1,2,3,4,5,6], weeks:"all", starts_on:today,
            stars:item.stars, family_routine_id:item.id, created_by:person?.id});
          existing.push({person_id:member.id, name:item.name, family_routine_id:item.id});
        }
        finish(true); toast(t("routine_presets_saved", {n:picks.length, name:member.name})); returnTo();
      } catch (error) { finish(null); problem(error); returnTo(); }
    };
    const actions = el("div", {class:"row gap wrap"},
      el("button", {type:"button", class:"primary grow", onclick:add}, t("routine_presets_add")),
      el("button", {type:"button", class:"secondary", "data-leaves":"", onclick:() => finish(null)}, t("cancel")));
    load().catch(problem);
    return [titleRow("h3", el("span", {id:"family-routines-title"}, t("family_routines")), infoTip(t("family_routines"), () => [el("p", {class:"small"}, t("family_routines_info"))])),
      personSelect, searchBox, list, newButton, form, status, actions];
  }, "family-routines-title").then((value) => { if (changedAny && value == null) returnTo(); return value; });
}
function routineIconKey(name) {
  if (typeof name !== "string") return null;
  const normalized = name.toLocaleLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  return /wake ?up|aufwach|aufsteh/.test(normalized) ? "wake_up" :
    /tidy home|home tid|wohnung.*aufraum|zuhause.*aufr/.test(normalized) ? "tidy_home" :
    /laundry|wasch.*wasche|wasche.*wasch/.test(normalized) ? "laundry" :
    /wash dish|dishwash|geschirr.*spul|spul.*geschirr/.test(normalized) ? "wash_dishes" :
    /clean bathroom|bathroom clean|bad.*putz|bad.*rein/.test(normalized) ? "clean_bathroom" :
    /bedtime|bettzeit|abendroutine|schlafenszeit|zu bett gehen/.test(normalized) ? "bedtime" :
    /pajama|schlafanzug/.test(normalized) ? "pajamas" :
    /make bed|bett machen|bett beziehen/.test(normalized) ? "make_bed" :
    /clean|cleaning|putz|reinig/.test(normalized) ? "clean" :
    /zahn|tooth|brush/.test(normalized) ? "brush_teeth" :
    /gesicht|face|wash face/.test(normalized) ? "wash_face" : /anzieh|dress|kleidung|clothes/.test(normalized) ? "get_dressed" :
    /fruhstuck|breakfast/.test(normalized) ? "breakfast" : /tasche|bag|schul/.test(normalized) ? "pack_bag" :
    /flasche|bottle/.test(normalized) ? "fill_bottle" : /schule|school/.test(normalized) ? "go_to_school" :
    /mantel|coat|jacke/.test(normalized) ? "hang_coat" : /snack|zwischenmahlzeit/.test(normalized) ? "snack" :
    /hausaufgabe|homework|lernen/.test(normalized) ? "homework" : /draussen|outside|outdoor/.test(normalized) ? "play_outside" :
    /haustier|pet|hund|katze/.test(normalized) ? "feed_pet" : /spiel|toy|aufraum|tidy/.test(normalized) ? "tidy_toys" :
    /lesen|read|buch|story|geschichte/.test(normalized) ? "read" : null;
}
function routineArt(activity,style="neutral",className="ui-routine-art") {
  if (!activity || !ROUTINE_PRESETS.some((preset) => preset.activity === activity)) return el("span", {class:`${className} is-empty`, "aria-hidden":"true"});
  const iconSet = ["neutral","pink","blue"].includes(style) ? style : "neutral";
  const color=iconSet==="neutral"?"green":iconSet;
  const img = el("img", {class:`${className} routine-art-${iconSet}`, src:`routine-icons/${iconSet}/${activity}_${color}.webp`, alt:"", "aria-hidden":"true"});
  if (typeof uiTheme === "function" && uiTheme()?.folder) img.setAttribute("src", themedArt(img.getAttribute("src")));
  return img;
}
function routineActivity(name) {
  if (typeof name !== "string") return null;
  return routinePresetForName(name)?.activity || olderPresetArt(name) || routineIconKey(name);
}
function routineTileIcon(routineOrName,style="neutral",className="ui-home-routine-icon") {
  const routine=typeof routineOrName==="object"&&routineOrName?routineOrName:null;
  const name=routine?.name??routineOrName;
  if(routine?.has_custom_icon)return el("img",{class:className,src:`/api/routines/${routine.id}/icon`,alt:"","aria-hidden":"true",loading:"lazy"});
  return routineArt(routineActivity(name),style,className);
}
export function routineKind(routine) { return routineActivity(routine.name) ? "everyday" : "other"; }
function routineHomeVisible(routine,includeEveryday) { return includeEveryday || routineKind(routine) !== "everyday"; }
function expandRoutineBoard(board, trigger) {
  if (board.classList.contains("is-fullscreen")) {
    const activeDialog = board.closest("dialog");
    if (activeDialog?.open) activeDialog.close();
    return;
  }
  const dialog = el("dialog", {class:"ui-routine-full-dialog"}), placeholder = document.createComment("routine-board-position");
  board.before(placeholder);
  board.classList.add("is-fullscreen");
  trigger.setAttribute("aria-label", t("ui_collapse_routine_card")); trigger.title=t("ui_collapse_routine_card"); trigger.replaceChildren(icon("x"));
  dialog.append(board); document.body.append(dialog);
  dialog.addEventListener("close", () => {
    placeholder.before(board); placeholder.remove(); board.classList.remove("is-fullscreen"); dialog.remove();
    trigger.setAttribute("aria-label", t("ui_expand_routine_card")); trigger.title=t("ui_expand_routine_card"); trigger.replaceChildren(icon("fullscreen"));
    trigger.focus({preventScroll:true});
  }, {once:true});
  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
  dialog.showModal();
}
let homeRoutineSelectedIds = null, homeRoutineMemberIds = new Set(), homeRoutineShowEveryday = false;
const personRoutineShowEveryday = new Set();  // people whose page shows Yusri's routines, kept when the page draws again
export function routineColumnsCard(list, members, redraw) {
  const groups = members.map((member) => ({member, routines:personRoutineOrder(member.id, (list || []).filter((routine) => routine.person_id === member.id))})).filter((group) => group.routines.length);
  const day = isoDay(new Date()), locked = !childMay("routines", "tick");
  const memberIds=new Set(members.map((member)=>String(member.id)));
  if (!homeRoutineSelectedIds) homeRoutineSelectedIds=new Set(memberIds);
  for (const id of memberIds) if (!homeRoutineMemberIds.has(id)) homeRoutineSelectedIds.add(id);
  for (const id of homeRoutineMemberIds) if (!memberIds.has(id)) homeRoutineSelectedIds.delete(id);
  homeRoutineMemberIds=memberIds;
  const selected=homeRoutineSelectedIds;
  const filters=el("div",{class:"ui-home-routine-filters", role:"group", "aria-label":t("routine_filter_people")});
  const columns=el("div",{class:"ui-home-routine-columns"});
  const kindToggle=el("button",{type:"button",class:"ui-home-routine-kind-toggle"+(homeRoutineShowEveryday?" is-selected":""),"aria-pressed":String(homeRoutineShowEveryday),title:t(homeRoutineShowEveryday?"routine_home_hide_everyday":"routine_home_show_everyday"),"aria-label":t(homeRoutineShowEveryday?"routine_home_hide_everyday":"routine_home_show_everyday"),onclick:()=>{
    homeRoutineShowEveryday=!homeRoutineShowEveryday;
    kindToggle.classList.toggle("is-selected",homeRoutineShowEveryday); kindToggle.setAttribute("aria-pressed",String(homeRoutineShowEveryday));
    kindToggle.title=t(homeRoutineShowEveryday?"routine_home_hide_everyday":"routine_home_show_everyday");
    kindToggle.setAttribute("aria-label",kindToggle.title); draw();
  }},icon("sun"));
  const drawFilters=()=>filters.replaceChildren(...members.map((member)=>{
    const id=String(member.id), included=selected.has(id);
    return el("button",{type:"button",class:"ui-home-routine-filter"+(included?" is-selected":""),"aria-label":member.name,title:member.name,"aria-pressed":String(included),onclick:()=>{included?selected.delete(id):selected.add(id);draw();}},familyAvatar(member));
  }));
  const draw=()=>{
    drawFilters();
    const visible=groups.map(({member,routines})=>({member,routines:routines.filter((routine)=>routineHomeVisible(routine,homeRoutineShowEveryday))}))
      .filter(({member,routines})=>selected.has(String(member.id))&&routines.length);
    columns.replaceChildren(...visible.map(({member,routines}) => el("section", {class:"ui-home-routine-column", style:`--who:${familyTone(member.id)}`},
    el("h4", {}, familyAvatar(member), member.name),
    el("div", {class:"ui-home-routine-list", tabindex:0, "aria-label":member.name}, routines.flatMap((routine) => routine.slots.map((slot) => {
      const name = routineLabel(routine.name), sub = routine.total > 1 ? slot.name : "";
      const completionMark=el("span", {class:"ui-home-routine-done-mark", "aria-hidden":"true"}, ...(slot.done?[icon("check")]:[]));
      const button = el("button", {type:"button", class:"ui-home-routine-item" + (slot.done ? " is-done" : ""), disabled:locked,
        "aria-label":[name,sub,slot.done?t("routine_day_done"):t("routine_day_due")].filter(Boolean).join(" · "),
        onclick:async () => {
          const done=!slot.done; button.disabled=true;
          try {
            const saved=await putJson(`/api/routines/${routine.id}/days/${day}`, {person_id:person?.id,done,slot:slot.name});
            slot.done=done; routine.done_count+=done?1:-1; button.classList.toggle("is-done",done);
            button.setAttribute("aria-label",[name,sub,done?t("routine_day_done"):t("routine_day_due")].filter(Boolean).join(" · "));
            completionMark.replaceChildren(...(done?[icon("check")]:[])); redraw?.(routine);
            if (done) celebrateRoutine(saved.celebration);
          } catch (error) { problem(error); }
          finally { button.disabled=locked; }
      }}, completionMark, routineTileIcon(routine,member.routine_icon_set || "neutral"),
        el("span", {class:"ui-home-routine-name"}, name), sub && el("span", {class:"ui-home-routine-slot"}, sub));
      return button;
    }))))));
    if(!visible.length) columns.replaceChildren(el("div",{class:"ui-home-routine-empty"},el("p",{class:"small"},selected.size===0?t("routine_filter_none_selected"):groups.length?t("routine_person_empty"):t("routine_columns_empty"))));
  };
  const board = el("section", {class:"card ui-home-routine-board", "aria-label":t("routines")});
  const expand = el("button", {type:"button",class:"ui-routine-expand", "aria-label":t("ui_expand_routine_card"),title:t("ui_expand_routine_card"),onclick:() => expandRoutineBoard(board,expand)}, icon("fullscreen"));
  board.append(el("div", {class:"ui-home-routine-head"}, el("h3", {class:"ui-section-title"}, el("a",{href:"#routines",class:"ui-home-routine-title",onclick:(event)=>{event.preventDefault();openPage("routines",viewRoutines);}},icon("repeat"),t("routines"))),
    el("div", {class:"ui-home-routine-controls"}, filters, kindToggle, expand)), columns);
  draw();
  return board;
}
// Stars and rewards (KR1). Stars are counted by the server from ticks; a parent sets rewards and marks one as given.
// Why a tick on this routine earns no stars and plays no celebration, or null when it does (D7, the same reasons as in the iPhone app):
// the server counts stars only for a person with a date of birth who is not an admin (household/stars.py).
export function whyNoStars(r) {
  const p = r.person_id == null ? null : (people || []).find((x) => x.id === r.person_id);
  if (!p) return r.person_id == null ? t("stars_why_everyone") : null;
  if (p.role === "admin") return t("stars_why_admin", { name: p.name });
  if (!p.child) return t("stars_why_no_birthday", { name: p.name });
  return r.stars > 0 ? null : t("stars_why_zero");
}
const isChildId = (pid) => { const p = (people || []).find((x) => x.id === pid); return !!p && p.child && p.role !== "admin"; };
const starsNextText = (n) => (n.reached ? t("stars_reached", { r: n.name }) : t(n.missing === 1 ? "stars_next_one" : "stars_next", { r: n.name, n: n.missing }));
function starCard(s, back=viewRoutines) {
  const goal = s.next, share = goal ? Math.max(0, Math.min(100, Math.round((s.stars / goal.stars) * 100))) : 0;
  return el("button", { class: "card star-card", onclick: () => viewStars(s.person_id,back) },
    el("span", { class: "bold block" }, "⭐ ", t(s.stars === 1 ? "stars_of_one" : "stars_of", { n: s.name, s: s.stars })),
    el("span", { class: "small block" }, goal ? starsNextText(goal) : isChild() ? t("stars_no_reward_child") : t("stars_no_reward")),
    goal ? el("span", { class: "bar-track block star-track" }, el("span", { class: "bar-fill star-fill", style: `width:${Math.max(share, 2)}%` })) :
      el("span", {class:"bar-track block star-track star-track-empty", role:"img", "aria-label":t("ui_reward_add_first")}));
}
const starCards = (list,back=viewRoutines) => (list || []).length ? el("div", { class: "star-cards" }, list.map((item)=>starCard(item,back))) : null;
function rewardEffectSelect(value, onchange = null, name = null) {
  return el("label", {class:"reward-effect-control"},
    el("select", {name, "aria-label":t("ui_reward_effect"), ...(onchange && {onchange})}, Object.keys(REWARD_EFFECTS).map((effect) =>
      el("option", {value:effect, selected:effect === (value || "stars")}, t("ui_reward_effect_" + effect)))));
}
export async function viewStars(pid, back = viewRoutines, backLabel = "routines") {
  page("routines", "stars" + pid);
  try {
    const s = await api(`/api/stars/${pid}`), grown = !isChild() && childMay("routines", "all");
    const again = () => viewStars(pid, back, backLabel);
    const give = async (w) => { if (!(await sure(t("stars_give_q", { r: w.name, n: w.stars }), { yes: t("ui_mark_collected") }))) return; try { await post(`/api/rewards/${w.id}/redeem${person ? "?person_id=" + person.id : ""}`, {}); toast(t("stars_given", { r: w.name })); again(); } catch (e) { problem(e); } };
    const drop = async (w) => { if (!(await sure(t("stars_drop_q", { r: w.name }), { yes: t("remove"), danger: true }))) return; try { await api(`/api/rewards/${w.id}`, { method: "DELETE" }); again(); } catch (e) { problem(e); } };
    // Rewards as one table (Hadi, 4 Dec 2026): Reward, Stars and Celebration, an ✕ on each row, and one Edit and one
    // Save for the whole table. Mark collected stays on a reached reward.
    let editing = false;
    const table = el("div", { class: "reward-table-wrap", "data-keep": "" });
    const cell = (w, f) => editing
      ? f === "name" ? el("input", { name: "rname", maxlength: 80, value: w.name, "aria-label": t("stars_reward"), "data-id": w.id, "data-clear": "off" })
        : f === "stars" ? el("input", { name: "rstars", inputmode: "numeric", maxlength: 4, value: String(w.stars), class: "star-n", "aria-label": t("stars_needed"), "data-id": w.id, "data-clear": "off" })
        : rewardEffectSelect(w.effect, null, "effect")
      : f === "name" ? [el("span", { class: "bold block" }, w.name), w.reached ? el("span", { class: "tag" }, t("stars_can_have", { n: w.stars })) : null]
        : f === "stars" ? `${w.stars} ⭐`
        : t("ui_reward_effect_" + (w.effect || "stars"));
    const drawTable = () => table.replaceChildren(
      el("table", { class: "reward-table" + (editing ? " is-editing" : "") },
        el("thead", {}, el("tr", {}, el("th", {}, t("stars_reward")), el("th", {}, t("stars_needed")), el("th", {}, t("ui_reward_effect")), grown && el("th", { "aria-label": t("remove") }))),
        el("tbody", {}, s.rewards.map((w) => el("tr", { "data-id": w.id },
          el("td", {}, cell(w, "name")), el("td", { class: "nowrap" }, cell(w, "stars")), el("td", {}, cell(w, "effect")),
          grown && el("td", { class: "reward-table-actions" },
            !editing && w.reached && el("button", { type: "button", class: "primary mini-text", onclick: () => give(w) }, t("ui_mark_collected")),
            el("button", { type: "button", class: "mini", "aria-label": t("ui_reward_remove", { r: w.name }), title: t("remove"), onclick: () => drop(w) }, icon("x"))))))),
      grown && el("div", { class: "row gap reward-table-buttons" }, editing
        ? [el("button", { type: "button", class: "secondary grow", "data-leaves": "", onclick: () => { editing = false; drawTable(); } }, t("cancel")),
           el("button", { type: "button", class: "primary grow", onclick: saveAll }, t("save"))]
        : el("button", { type: "button", class: "secondary grow", onclick: () => { editing = true; drawTable(); } }, icon("edit"), t("edit"))));
    const saveAll = async () => {
      const rows = [...table.querySelectorAll("tbody tr")].map((tr) => {
        const w = s.rewards.find((r) => String(r.id) === tr.dataset.id);
        return { w, name: tr.querySelector("[name=rname]").value.trim(), stars: parseInt(tr.querySelector("[name=rstars]").value, 10), effect: tr.querySelector("[name=effect]").value };
      });
      if (rows.some((r) => !r.name || !(r.stars > 0))) { toast(t("fill_required")); return; }
      try {
        for (const r of rows.filter((r) => r.name !== r.w.name || r.stars !== r.w.stars || r.effect !== (r.w.effect || "stars")))
          await api(`/api/rewards/${r.w.id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify({ name: r.name, stars: r.stars, effect: r.effect }) });
        toast(t("saved")); again();
      } catch (err) { problem(err); }
    };
    const add = el("form", { class: "row wrap gap star-add", "data-keep": "", onsubmit: async (e) => {
      e.preventDefault();
      const name = e.target.elements.rname.value.trim(), n = parseInt(e.target.elements.rstars.value, 10);
      if (!name || !(n > 0)) { toast(t("fill_required")); return; }
      try { await post(`/api/stars/${pid}/rewards`, { name, stars: n, effect:e.target.elements.effect.value, created_by: person?.id }); again(); } catch (err) { problem(err); }
    } }, el("input", { name: "rname", maxlength: 80, placeholder: t("stars_reward_eg"), "aria-label": t("stars_reward") }),
      el("input", { name: "rstars", inputmode: "numeric", maxlength: 4, placeholder: "⭐", "aria-label": t("stars_needed"), class: "star-n" }),
      rewardEffectSelect("stars",null,"effect"),
      el("button", { class: "primary", "aria-label": t("add"), title: t("add") }, icon("plus")));
    show(el("button", { class: "link", onclick: back }, icon("back"), t(backLabel)),
      el("h2", {}, t("stars_title", { n: s.name })),
      el("div", { class: "card star-card" }, el("span", { class: "bold block star-big" }, "⭐ ", String(s.stars)), el("span", { class: "small block" }, s.next ? starsNextText(s.next) : t("stars_no_reward"))),
      el("h3", { class: "group" }, t("stars_rewards")),
      el("p", {class:"small"}, t(grown ? "ui_rewards_collect" : "ui_rewards_collect_child")),
      grown && el("p", {class:"small"}, t("ui_reward_effect_hint")),
      el("div", { class: "card tight" }, s.rewards.length ? (drawTable(), table)
        : el("p", { class: "small" }, grown ? t("stars_no_reward") : t("stars_no_reward_child")),
        grown && add),
      el("h3", { class: "group" }, t("stars_history")),
      el("div", { class: "card tight" }, s.history.length ? s.history.map((h) => el("div", { class: "row between star-row" },
        el("span", { class: "small" }, `${niceDate(h.day)} · ${h.name}${h.kind === "redeemed" ? " · " + t("ui_reward_collected") : ""}`),
        el("span", { class: h.kind === "redeemed" ? "bold star-minus" : "bold star-plus" }, (h.n > 0 ? "+" : "−") + Math.abs(h.n))))
        : el("p", { class: "small" }, t("stars_history_none", { d: niceDate(s.since) }))));
  } catch (e) { loadFailed(e, { title: t("stars_rewards"), again: () => viewStars(pid, back, backLabel), back: el("button", { class: "link", onclick: back }, icon("back"), t(backLabel)) }); }
}
export let routineBackY = null;
export async function viewRoutines() {
  page("routines");
  lives(viewRoutines);
  try {
    const today = isoDay(new Date());
    routineMonth = routineMonth || thisMonth();
    routineDay = routineDay || today;
    setPeople(await api("/api/people"));
    const [list, planned, starred] = await Promise.all([api(`/api/routines?month=${routineMonth}`), api(`/api/routines/on/${routineDay}`), api("/api/stars").catch(() => [])]);
    const filterPeople=people.filter((member)=>(isAdmin()||member.id===person?.id)&&list.some((routine)=>routine.person_id===member.id));
    const allowedPeople=new Set(filterPeople.map((member)=>String(member.id)));
    if(!allowedPeople.has(String(routinePersonFilter)))routinePersonFilter=String(filterPeople[0]?.id || "");
    const peopleFilters=el("div",{class:"ui-routine-filter-people",role:"group","aria-label":t("routine_filter_people")});
    const filterTools=el("div",{class:"ui-routine-filter-tools"});
    const kindToggle=el("button",{type:"button",class:"ui-home-routine-kind-toggle ui-routine-page-kind-toggle"+(routineShowEveryday?" is-selected":""),
      "aria-pressed":String(routineShowEveryday),title:t(routineShowEveryday?"routine_home_hide_everyday":"routine_home_show_everyday"),
      "aria-label":t(routineShowEveryday?"routine_home_hide_everyday":"routine_home_show_everyday"),onclick:()=>{routineShowEveryday=!routineShowEveryday;viewRoutines();}},icon("sun"));
    // Typing draws the whole page again; the focus and the caret in this box come back through keepPlace in show().
    const search=el("input",{type:"search",class:"ui-routine-search",placeholder:t("routine_search"),"aria-label":t("routine_search"),value:routineSearchText,oninput:(event)=>{routineSearchText=event.target.value;viewRoutines();}});
    const drawRoutineFilters=()=>peopleFilters.replaceChildren(...filterPeople.map((member)=>{
      const id=String(member.id), included=routinePersonFilter===id;
      return el("button",{type:"button",class:"ui-home-routine-filter"+(included?" is-selected":""),"aria-label":member.name,title:member.name,"aria-pressed":String(included),onclick:()=>{routinePersonFilter=id;viewRoutines();}},familyAvatar(member));
    }));
    drawRoutineFilters();
    const matchesSearch=(routine)=>routineLabel(routine.name).toLocaleLowerCase().includes(routineSearchText.trim().toLocaleLowerCase());
    const visibleByKind=(routine)=>routineHomeVisible(routine,routineShowEveryday);
    const filteredPlanned=()=>planned.filter((routine)=>String(routine.person_id)===routinePersonFilter&&visibleByKind(routine)&&matchesSearch(routine));
    const filteredList=()=>list.filter((routine)=>String(routine.person_id)===routinePersonFilter&&visibleByKind(routine)&&matchesSearch(routine));
    const title = fromIso(routineMonth + "-15").toLocaleDateString(locale(), { month: "long", year: "numeric" });
    const move = (by) => { routineMonth = moveMonth(routineMonth, by); viewRoutines(); };
    const moveDay = (by) => { routineDay = plusDays(routineDay, by); routineMonth = monthOf(routineDay); viewRoutines(); };
    const summary = el("p", { class: "small" });
    const sum = () => { const rows=filteredPlanned(), a = rows.reduce((n, r) => n + r.done_count, 0), b = rows.reduce((n, r) => n + r.total, 0); summary.textContent = b ? t("routine_status", { a, b }) : ""; };
    sum();
    filterTools.replaceChildren(peopleFilters,kindToggle);
    const orderedDay=routineDayOrder(planned,routineDay).filter((routine)=>String(routine.person_id)===routinePersonFilter&&visibleByKind(routine)&&matchesSearch(routine));
    const dayItems=orderedDay.map((routine,index)=>el("div",{class:"ui-routine-day-order-row"},routineDayRow(routine,routineDay,sum),
      orderedDay.length>1&&el("div",{class:"ui-routine-order-controls"},
        el("button",{type:"button",class:"secondary mini",disabled:index===0,"aria-label":t("routine_move_top"),title:t("routine_move_top"),onclick:()=>{saveRoutineDayOrder(planned,orderedDay,routineDay,index,0);viewRoutines();}},icon("top")),
        el("button",{type:"button",class:"secondary mini",disabled:index===0,"aria-label":t("routine_move_up"),title:t("routine_move_up"),onclick:()=>{saveRoutineDayOrder(planned,orderedDay,routineDay,index,index-1);viewRoutines();}},icon("up")),
        el("button",{type:"button",class:"secondary mini",disabled:index===orderedDay.length-1,"aria-label":t("routine_move_down"),title:t("routine_move_down"),onclick:()=>{saveRoutineDayOrder(planned,orderedDay,routineDay,index,index+1);viewRoutines();}},icon("down")),
        el("button",{type:"button",class:"secondary mini",disabled:index===orderedDay.length-1,"aria-label":t("routine_move_bottom"),title:t("routine_move_bottom"),onclick:()=>{saveRoutineDayOrder(planned,orderedDay,routineDay,index,orderedDay.length-1);viewRoutines();}},icon("bottom")))));
      show(backToMore("routines"), el("h2", {}, t("routines")),
      routineFold("people",t("routine_manage_people"),el("div", {class:"ui-routine-people-grid"}, people.filter((member) => isAdmin() || member.id === person?.id).map((member) => {
        const owned=list.filter((routine)=>routine.person_id===member.id);
        return el("button", {type:"button",class:"card ui-routine-person",onclick:()=>viewPersonRoutines(member.id)},
          familyAvatar(member,personMark(member)),el("span",{class:"grow"},el("strong",{},member.name),el("span",{class:"small block"},t("ui_routine_person_summary",{count:owned.length}))),icon("forward"));
      }))),
      starred.length > 0 && routineFold("stars", t("routine_stars_progress"), starCards(starred)),
      childMay("routines", "all") && people.length > 0 && routineAddRow(() => routineForm({ days: "", weeks: "all" }), () => routinePresetPicker(people, list), () => familyRoutinePicker(people, list)),
      el("div", { class: "row between" }, el("button", { class: "secondary", "aria-label": t("earlier"), onclick: () => moveDay(-1) }, icon("back")),
        el("button", { class: "link bold", onclick: () => { routineDay = today; routineMonth = monthOf(today); viewRoutines(); } }, routineDay === today ? `${t("today")}, ${niceDate(today)}` : dayName(routineDay)),
        el("button", { class: "secondary", "aria-label": t("later_month"), onclick: () => moveDay(1) }, icon("forward"))), el("p"),
      el("div",{class:"ui-routine-filter-bar"},search,filterTools),
      el("div", { class: "card" }, el("div", { class: "row between" }, el("h3", {}, t("routine_planned_day")), summary),
        orderedDay.length>1&&el("p",{class:"small ui-routine-order-hint"},t("routine_order_hint")),
        orderedDay.length ? dayItems : !list.length ? emptyState("repeat", t("routines_none"), childMay("routines", "all") && [t("add_routine"), () => routineForm({ days: "", weeks: "all" })]) : el("p", { class: "small" }, filteredPlanned().length===0&&(planned.length>0||routineSearchText.trim())?t("routine_filter_no_day"):t("routine_nothing_day")),
        routineDay > today && orderedDay.length > 0 && el("p", { class: "small" }, t("routine_future"))),
      filteredList().length > 0 && el("h3", { class: "group" }, t("routine_progress_month")),
      filteredList().length > 0 && el("div", { class: "row between" }, el("button", { class: "secondary", "aria-label": t("earlier"), onclick: () => move(-1) }, icon("back")), el("span", { class: "bold" }, title),
        el("button", { class: "secondary", "aria-label": t("later_month"), onclick: () => move(1) }, icon("forward"))), el("p"),
      filteredList().length > 0 && el("div", { class: "card" }, filteredList().map((r) => el("div", {class:"line row"},
        el("button", {type:"button", class:"grow ui-task-details", onclick: () => { routineBackY = window.scrollY; viewRoutine(r.id); }},
          el("span", {class:"bold block"}, routineName(r)), el("span", {class:"tag block"}, rhythmText(r)),
          el("span", {class:"small block"}, progressText(r.progress)), progressBar(r.progress)),
        childMay("routines", "all") && el("button", {type:"button", class:"mini danger", "aria-label":t("remove"),
          title:t("remove"), onclick:() => removeRoutine(r)}, icon("trash"))))));
    if (routineBackY !== null) { window.scrollTo(0, routineBackY); routineBackY = null; }  // back from a routine: where it was
  } catch (e) { loadFailed(e, { title: t("routines"), again: viewRoutines }); }
}
const routinesBack = () => el("button", { class: "link", onclick: viewRoutines }, icon("back"), t("routines"));
async function viewPersonRoutines(pid) {
  page("routines", "person" + pid); lives(()=>viewPersonRoutines(pid));
  try {
    setPeople(await api("/api/people")); const member=people.find((profile)=>profile.id===pid);
    if(!member){viewRoutines();return;}
    const [list,starred]=await Promise.all([api(`/api/routines?month=${routineMonth||thisMonth()}`),isChildId(pid)?api(`/api/stars/${pid}`).then((s)=>[s]).catch(()=>[]):Promise.resolve([])]);
    let owned=list.filter((routine)=>routine.person_id===pid);
    const allowed=childMay("routines","all"), style=member.routine_icon_set||"neutral", orderKey=`routine-person-order:${pid}`;
    const orderedOwned=()=>personRoutineOrder(pid,owned);
    // Moving redraws only the list, so search and the Yusri's routines choice stay as they are.
    const saveOrder=(ordered)=>post("/api/routines/order",{person_id:pid,ids:ordered.map((item)=>item.id)});
    const moveOwned=(routine,target)=>{const ordered=orderedOwned(),index=ordered.findIndex((item)=>item.id===routine.id);if(index<0||target<0||target>=ordered.length)return;ordered.splice(target,0,ordered.splice(index,1)[0]);ordered.forEach((item,place)=>{item.position=place;});drawItems();saveOrder(ordered).catch(problem);};
    // An order this phone kept before 0.1.149 becomes the family's, once.
    if(allowed&&owned.length>1&&owned.every((item)=>item.position==null)&&personRoutineRanks(pid).size){const kept=orderedOwned();kept.forEach((item,place)=>{item.position=place;});saveOrder(kept).then(()=>store.set(orderKey,"[]")).catch(()=>{});}
    const canSetStyle=member.id===person?.id||isAdmin();
    const styleButtons=canSetStyle&&["neutral","pink","blue"].map((set)=>el("button",{type:"button",class:"ui-routine-style-choice"+(style===set?" is-selected":""),"aria-label":t("ui_routine_style_"+set),title:t("ui_routine_style_"+set),"aria-pressed":String(style===set),onclick:async()=>{
      try { await putJson(`/api/people/${pid}/look`,{by:person.id,routine_icon_set:set}); member.routine_icon_set=set; viewPersonRoutines(pid); }
      catch(error){problem(error);}
    }},routineArt("brush_teeth",set,"ui-routine-style-art")));
    let searchText="", personShowEveryday=personRoutineShowEveryday.has(pid), selecting=false;
    const selectedRoutines=new Set();
    const openBulkEdit=()=>modal((finish)=>{
      const starSelect=el("select",{"aria-label":t("routine_bulk_stars")},
        [el("option",{value:"",selected:true},t("routine_bulk_keep")),...Array.from({length:11},(_,n)=>el("option",{value:String(n)},String(n)))]);
      const days=new Set(), weekdays=[0,1,2,3,4,5,6], dayBox=el("div",{class:"row wrap day-chips"});
      const drawDays=()=>dayBox.replaceChildren(
        el("button",{type:"button",class:"chip"+(days.size===7?" on":""),"aria-pressed":String(days.size===7),onclick:()=>{weekdays.forEach((day)=>days.add(day));drawDays();}},t("routine_all_short")),
        ...weekdays.map((day)=>el("button",{type:"button",class:"chip"+(days.has(day)?" on":""),"aria-label":t("day_"+day),"aria-pressed":String(days.has(day)),onclick:()=>{days.has(day)?days.delete(day):days.add(day);drawDays();}},shortDay(day))));
      drawDays();
      const save=async()=>{
        if(starSelect.value===""&&!days.size){finish(null);return;}
        const button=actions.querySelector(".primary");button.disabled=true;
        let failed=0;
        for(const id of selectedRoutines){
          const routine=owned.find((item)=>String(item.id)===id);if(!routine)continue;
          const body={name:routine.name,person_id:routine.person_id,days:days.size?[...days]:routine.days.split(",").map(Number),slots:routine.slots?JSON.parse(routine.slots):[],weeks:routine.weeks,start_time:routine.start_time||null,duration_minutes:routine.duration_minutes||null,starts_on:routine.starts_on||null,ends_on:routine.ends_on||null,note:routine.note||null,stars:starSelect.value===""?routine.stars:Number(starSelect.value)};
          try{await putJson(`/api/routines/${routine.id}`,body);}catch{failed++;}
        }
        finish(true);selectedRoutines.clear();selecting=false;viewPersonRoutines(pid);
        if(failed)toast(t("routine_bulk_failed",{n:failed}));
      };
      const actions=el("div",{class:"row gap wrap"},el("button",{type:"button",class:"primary grow",onclick:save},t("save")),el("button",{type:"button",class:"secondary","data-leaves":"",onclick:()=>finish(null)},t("cancel")));
      return [el("h3",{id:"routine-bulk-title"},t("routine_bulk_edit")),el("label",{},t("routine_bulk_stars"),starSelect),el("div",{class:"field-label"},t("routine_days")),el("p",{class:"small"},t("routine_bulk_days_hint")),dayBox,actions];
    },"routine-bulk-title");
    const kindButtons=el("div",{class:"ui-routine-kind-buttons",role:"group","aria-label":t("routine_filter_type")});
    const itemList=el("div",{class:"ui-routine-person-routines"});
    const drawKindButtons=()=>kindButtons.replaceChildren(el("button",{type:"button",class:"chip"+(personShowEveryday?" on":""),
      "aria-label":t(personShowEveryday?"routine_home_hide_everyday":"routine_home_show_everyday"),
      title:t(personShowEveryday?"routine_home_hide_everyday":"routine_home_show_everyday"),"aria-pressed":String(personShowEveryday),
      onclick:()=>{personShowEveryday=!personShowEveryday;personShowEveryday?personRoutineShowEveryday.add(pid):personRoutineShowEveryday.delete(pid);drawKindButtons();drawItems();}},
      el("span",{class:"ui-routine-kind-long"},t("routine_kind_everyday")),el("span",{class:"ui-routine-kind-short"},t("routine_kind_everyday_short"))));
    const searchBox=el("input",{type:"search",class:"ui-routine-search",placeholder:t("routine_search"),"aria-label":t("routine_search"),value:searchText,oninput:(event)=>{searchText=event.target.value.trim().toLocaleLowerCase();drawItems();}});
    const setRoutineSelected=(routineId,checked)=>{
      if(checked)selectedRoutines.add(String(routineId));else selectedRoutines.delete(String(routineId));
      drawPersonTools();drawItems();
    };
    const drawItems=()=>{
      const visible=orderedOwned().filter((routine)=>(personShowEveryday||routineKind(routine)!=="everyday")&&routineLabel(routine.name).toLocaleLowerCase().includes(searchText));
      const items=visible.map((routine)=>{
      const personOrderIndex=orderedOwned().findIndex((item)=>item.id===routine.id),personOrderCount=orderedOwned().length;
      const selector=selecting&&el("label",{class:"ui-routine-select"},el("input",{type:"checkbox",checked:selectedRoutines.has(String(routine.id)),"aria-label":t("select_routine",{name:routineLabel(routine.name)}),onchange:(event)=>setRoutineSelected(routine.id,event.target.checked)}));
      const actions=allowed?[
        el("button",{class:"mini danger","aria-label":t("remove"),onclick:async()=>{if(await sure(t("routine_remove_q"), { yes: t("remove"), danger: true })){try{await api(`/api/routines/${routine.id}`,{method:"DELETE"});viewPersonRoutines(pid);}catch(error){problem(error);}}}},icon("trash"))
      ].filter(Boolean):[];
      const order=el("div",{class:"ui-routine-person-order"},
        el("button",{type:"button",class:"mini secondary","aria-label":t("routine_move_top"),title:t("routine_move_top"),disabled:personOrderIndex===0,onclick:()=>moveOwned(routine,0)},icon("top")),
        el("button",{type:"button",class:"mini secondary","aria-label":t("routine_move_up"),title:t("routine_move_up"),disabled:personOrderIndex===0,onclick:()=>moveOwned(routine,personOrderIndex-1)},icon("up")),
        el("button",{type:"button",class:"mini secondary","aria-label":t("routine_move_down"),title:t("routine_move_down"),disabled:personOrderIndex===personOrderCount-1,onclick:()=>moveOwned(routine,personOrderIndex+1)},icon("down")),
        el("button",{type:"button",class:"mini secondary","aria-label":t("routine_move_bottom"),title:t("routine_move_bottom"),disabled:personOrderIndex===personOrderCount-1,onclick:()=>moveOwned(routine,personOrderCount-1)},icon("bottom")));
      return el("div",{class:"card ui-routine-person-item"+(selecting?" is-selecting":""),role:selecting?"checkbox":allowed?"button":null,tabindex:selecting||allowed?0:null,
        "aria-checked":selecting?String(selectedRoutines.has(String(routine.id))):null,
        "aria-label":selecting?t("select_routine",{name:routineLabel(routine.name)}):allowed?t("edit_routine_named",{name:routineLabel(routine.name)}):null,
        onclick:(event)=>{if(event.target.closest?.("button,label,input,.ui-routine-item-controls"))return;if(selecting)setRoutineSelected(routine.id,!selectedRoutines.has(String(routine.id)));else if(allowed)routineForm(routine,()=>viewPersonRoutines(pid),{shortAll:true});},
        onkeydown:(event)=>{if(event.target!==event.currentTarget||!( ["Enter"," "].includes(event.key)))return;event.preventDefault();if(selecting)setRoutineSelected(routine.id,!selectedRoutines.has(String(routine.id)));else if(allowed)routineForm(routine,()=>viewPersonRoutines(pid),{shortAll:true});}},selector,routineTileIcon(routine,style,"ui-routine-art"),
        el("span",{class:"grow"},el("strong",{},routineLabel(routine.name)),el("span",{class:"small block"},rhythmText(routine))),
        el("div",{class:"ui-routine-item-controls"},order,el("div",{class:"ui-routine-item-actions"},actions)));
      });
      itemList.replaceChildren(...(items.length?items:[el("p",{class:"small"},t(searchText?"routine_search_empty":"routines_none"))]));
    };
    drawKindButtons();
    const filterActions=el("div",{class:"ui-routine-person-filter-actions"});
    const selectionActions=el("div",{class:"ui-routine-selection-actions"});
    const drawPersonTools=()=>selectionActions.replaceChildren(...[
      allowed&&el("button",{type:"button",class:"chip ui-routine-select-toggle"+(selecting?" on":""),"aria-label":t(selecting?"cancel":"select_items"),title:t(selecting?"cancel":"select_items"),"aria-pressed":String(selecting),onclick:()=>{selecting=!selecting;selectedRoutines.clear();drawPersonTools();drawItems();}},t(selecting?"cancel":"select_items")),
      allowed&&el("button",{type:"button",class:"chip ui-routine-bulk-edit", "aria-label":t("routine_bulk_edit"),title:t("routine_bulk_edit"),disabled:selectedRoutines.size<2,onclick:openBulkEdit},icon("edit"),t("edit"))
    ].filter((control)=>control!==false&&control!=null));
    drawPersonTools();
    const toolbarRow=el("div",{class:"ui-routine-person-toolbar-row"},selectionActions,kindButtons);
    filterActions.append(searchBox,toolbarRow);
    const detail=el("div",{class:"ui-routine-person-settings"},
      el("div",{class:"ui-routine-person-style"},titleRow("h3",t("ui_routine_icon_set"),infoTip(t("ui_routine_icon_set"),()=>[el("p",{class:"small"},t("ui_routine_icon_set_info"))])),
        !canSetStyle&&el("p",{class:"small"},t("ui_routine_style_current",{style:t("ui_routine_style_"+style)}))),
      isChildId(pid)&&starred.length?starCards(starred,()=>viewPersonRoutines(pid)):null,
      el("div",{class:"ui-routine-person-toolbar"},
        canSetStyle&&el("div",{class:"ui-routine-style-choices",role:"group","aria-label":t("ui_routine_icon_set")},styleButtons),
        allowed&&routineAddRow(()=>routineForm({name:"",days:"",weeks:"all",person_id:pid,stars:0},()=>viewPersonRoutines(pid),{shortAll:true}),
          ()=>routinePresetPicker([member],list,()=>viewPersonRoutines(pid)),()=>familyRoutinePicker([member],list,()=>viewPersonRoutines(pid)))),
      el("div",{class:"ui-routine-person-filters"},filterActions),itemList);
    drawItems();
    show(el("button",{class:"link",onclick:viewRoutines},icon("back"),t("routines")),el("h2",{},member.name),detail);
  } catch(error){loadFailed(error, { title: t("routines"), again: () => viewPersonRoutines(pid), back: routinesBack() });}
}
async function viewRoutine(id) {
  page("routines", id);
  lives(() => viewRoutine(id));
  try {
    const r = (await api(`/api/routines?month=${routineMonth}`)).find((x) => x.id === id);
    if (!r) { viewRoutines(); return; }
    const p = r.progress, today = isoDay(new Date()), blanks = (fromIso(p.days[0].date).getDay() + 6) % 7;
    const several = p.times_a_day > 1;  // a day with several times opens that date, where each one has its own box
    const canTick = childMay("routines", "tick");
    const tick = async (d) => {
      if (several) { routineDay = d.date; routineMonth = monthOf(d.date); viewRoutines(); return; }
      try { const done = !d.done, saved = await putJson(`/api/routines/${id}/days/${d.date}`, { person_id: person?.id, done }); await viewRoutine(id); if (done) celebrateRoutine(saved.celebration); } catch (e) { problem(e); }
    };
    const cell = (d) => el("button", { class: `cell routine-day${d.done && d.due ? " did" : d.extra ? " did" : d.done_count > 0 ? " part" : d.due ? " due" : ""}${d.date === today ? " now" : ""}`, disabled: d.date > today || (!canTick && !several), "aria-pressed": String(d.done),
      "aria-label": `${niceDate(d.date)}: ${d.done_count > 0 && !d.done ? t("routine_status", { a: d.done_count, b: d.total }) : t(d.done ? "routine_day_done" : d.due ? "routine_day_due" : "routine_day_free")}`, onclick: () => tick(d) }, String(fromIso(d.date).getDate()));
    const move = (by) => { routineMonth = moveMonth(routineMonth, by); viewRoutine(id); };
    const title = fromIso(routineMonth + "-15").toLocaleDateString(locale(), { month: "long", year: "numeric" });
    show(el("button", { class: "link", onclick: viewRoutines }, icon("back"), t("routines")), el("h2", {}, routineName(r)), el("p", { class: "small" }, rhythmText(r)),
      el("div", { class: "row between" }, el("button", { class: "secondary", "aria-label": t("earlier"), onclick: () => move(-1) }, icon("back")), el("span", { class: "bold" }, title),
        el("button", { class: "secondary", "aria-label": t("later_month"), onclick: () => move(1) }, icon("forward"))), el("p"),
      el("div", { class: "card" }, el("div", { class: "month" }, [0, 1, 2, 3, 4, 5, 6].map((n) => el("div", { class: "tag center" }, shortDay(n))), Array.from({ length: blanks }, () => el("span")), p.days.map(cell)),
        el("p", { class: "small" }, t(several ? "routine_tap_hint_times" : "routine_tap_hint")), !isChild() && whyNoStars(r) && el("p", { class: "small" }, whyNoStars(r)), el("div", { class: "legend" }, el("span", {}, el("span", { class: "key did" }), t("routine_day_done")), several && el("span", {}, el("span", { class: "key part" }), t("routine_day_part")), el("span", {}, el("span", { class: "key due" }), t("routine_day_due")))),
      el("div", { class: "card" }, el("h3", {}, t("routine_month")),
        el("div", { class: "item" }, t("routine_planned"), el("span", { class: "bold" }, String(p.planned))),
        el("div", { class: "item" }, t("routine_done"), el("span", { class: "bold" }, `${p.done} / ${p.planned_so_far}${p.percent != null ? ` · ${p.percent} %` : ""}`)),
        p.extra > 0 && el("div", { class: "item" }, t("routine_extra_days"), el("span", { class: "bold" }, String(p.extra))),
        p.minutes > 0 && el("div", { class: "item" }, t("routine_time"), el("span", { class: "bold" }, hours(p.minutes))),
        el("div", { class: "item" }, t("routine_streak"), el("span", { class: "bold" }, String(p.streak)))),
      childMay("routines", "all") && el("button", { class: "secondary wide", onclick: () => routineForm(r) }, icon("edit"), t("edit")));
  } catch (e) { loadFailed(e, { title: t("routines"), again: () => viewRoutine(id), back: routinesBack() }); }
}
function routineForm(routine, returnTo=viewRoutines, options={}) {
  const r = { ...routine }, days = new Set(r.days ? r.days.split(",").map(Number) : []);
  let isNew = !r.id, selectedIcon = null, removeIcon = false, previewUrl = null;
  if(isNew&&!Number.isInteger(r.stars))r.stars=0;
  const why = el("p", { class: "small", role: "status" }), sayWhy = () => { why.textContent = whyNoStars(r) || ""; why.hidden = !why.textContent; };
  sayWhy();
  if (isNew && isChild()) r.person_id = person.id;
  const chosen = new Set(/^[1-5]/.test(r.weeks) ? r.weeks.split(",") : []);
  let kind = /^[1-5]/.test(r.weeks) ? "month" : r.weeks || "all";
  const slots = r.slots ? JSON.parse(r.slots) : [];
  const slotBox = el("div");
  const drawSlots = () => { slotBox.replaceChildren(...slots.map((slot, i) => el("div", { class: "slot-row" },
    el("input", { value: slot.name, maxlength: 60, placeholder: t("slot_name"), "aria-label": t("slot_name"), oninput: (e) => { slot.name = e.target.value; } }),
    timeField(t("start_time"), {value:slot.time || "", oninput:(e) => { slot.time = e.target.value; }}, false),
    el("button", { type: "button", class: "mini", "aria-label": t("remove"), onclick: () => { slots.splice(i, 1); drawSlots(); } }, icon("x")))),
    el("button", { type: "button", class: "link", onclick: () => { slots.push({ name: "", time: "" }); drawSlots(); } }, icon("plus"), t("slot_add"))); };
  const dayBox = el("div", { class: "row wrap day-chips" });
  const weekdays = [0, 1, 2, 3, 4, 5, 6];
  const drawDays = () => dayBox.replaceChildren(
    el("button", {type:"button", class:"chip" + (days.size === weekdays.length ? " on" : ""),
      "aria-pressed":String(days.size === weekdays.length), onclick:() => { weekdays.forEach((n) => days.add(n)); drawDays(); }}, options.shortAll?t("routine_all_short"):t("ui_all_days")),
    ...weekdays.map((n) => el("button", { type: "button", class: "chip" + (days.has(n) ? " on" : ""), "aria-pressed": String(days.has(n)), "aria-label": t("day_" + n),
      onclick: () => { if (days.has(n)) days.delete(n); else days.add(n); drawDays(); } }, shortDay(n))));
  const weekBox = el("div", { class: "row wrap day-chips" });
  const drawWeeks = () => { weekBox.hidden = kind !== "month"; weekBox.replaceChildren(...["1", "2", "3", "4", "5"].map((w) => el("button", { type: "button", class: "chip" + (chosen.has(w) ? " on" : ""), "aria-pressed": String(chosen.has(w)), "aria-label": t("week_n", { n: w }),
    onclick: () => { if (chosen.has(w)) chosen.delete(w); else chosen.add(w); drawWeeks(); } }, w))); };
  drawDays(); drawWeeks(); drawSlots();
  const iconPreview=el("img",{class:"ui-routine-custom-icon-preview",alt:"","aria-hidden":"true",hidden:true});
  if(r.has_custom_icon)iconPreview.src=`/api/routines/${r.id}/icon`;
  iconPreview.hidden=!r.has_custom_icon;
  const iconInput=el("input",{type:"file",accept:"image/png,.png","aria-label":t("routine_custom_icon"),onchange:(event)=>{
    const file=event.target.files?.[0];if(!file)return;
    if(file.type!=="image/png"||!file.name.toLocaleLowerCase().endsWith(".png")){event.target.value="";toast(t("routine_icon_png_only"));return;}
    if(file.size>10*1024*1024){event.target.value="";toast(t("routine_icon_too_large"));return;}
    selectedIcon=file;removeIcon=false;
    if(previewUrl)URL.revokeObjectURL(previewUrl);
    previewUrl=URL.createObjectURL(file);iconPreview.src=previewUrl;iconPreview.hidden=false;
  }});
  const iconUpload=el("label",{class:"ui-routine-icon-upload"},t("routine_custom_icon"),iconInput);
  const iconHint=el("p",{class:"small"},t("routine_custom_icon_hint"));
  const iconSection=el("div",{class:"ui-routine-custom-icon-section"},
    iconUpload,iconHint,
    el("div",{class:"ui-routine-custom-icon-preview-row"},iconPreview,
      r.has_custom_icon&&el("button",{type:"button",class:"secondary",onclick:()=>{removeIcon=true;selectedIcon=null;iconInput.value="";iconPreview.hidden=true;}},t("routine_icon_reset"))));
  const updateIconVisibility=()=>{
    const locked=!!routineActivity(r.name);
    if(locked&&selectedIcon){selectedIcon=null;iconInput.value="";iconPreview.hidden=!r.has_custom_icon;}
    iconUpload.hidden=locked;iconHint.hidden=locked;iconSection.hidden=locked&&!r.has_custom_icon;
  };
  const nameField=field(t("routine_name"),{value:r.name||"",maxlength:120,required:true},(v)=>{r.name=v;updateIconVisibility();});
  updateIconVisibility();
  const heading=el("h2",{},isNew?t("add_routine"):t("edit"));
  const form = el("form", { class: "card", "data-keep": "", novalidate: true, onsubmit: async (ev) => {
    ev.preventDefault();
    if (!allFilled()) return;
    if (!days.size || (kind === "month" && !chosen.size)) { toast(t("routine_needs_days")); return; }
    const times = slots.map((s) => ({ name: s.name.trim(), time: s.time || null })).filter((s) => s.name);
    if (new Set(times.map((s) => s.name.toLowerCase())).size < times.length) { toast(t("err_same_slot")); return; }
    const minutes = parseInt(r.duration_minutes, 10);
    const body = { stars: Number.isInteger(r.stars) ? r.stars : 0, name: r.name, person_id: r.person_id || null, days: [...days], slots: times, weeks: kind === "month" ? [...chosen].sort().join(",") : kind, start_time: r.start_time || null,
      duration_minutes: minutes > 0 ? minutes : null, starts_on: r.starts_on || null, ends_on: r.ends_on || null, note: r.note || null, created_by: person?.id };
    try {
      if(!r.id){const saved=await post("/api/routines",body);r.id=saved.id;isNew=false;heading.textContent=t("edit");}
      else await putJson(`/api/routines/${r.id}`,body);
      if(removeIcon&&r.id){await api(`/api/routines/${r.id}/icon`,{method:"DELETE"});r.has_custom_icon=false;removeIcon=false;}
      if(selectedIcon&&r.id){const upload=new FormData();upload.append("file",selectedIcon);await api(`/api/routines/${r.id}/icon`,{method:"POST",body:upload});r.has_custom_icon=true;selectedIcon=null;}
      returnTo();
    } catch (err) { problem(err); }
  } },
    nameField,iconSection,
    !isChild() && personSelectOne(r.person_id, (v) => { r.person_id = v; sayWhy(); }),
    el("div", { class: "field-label required" }, t("routine_days")), dayBox,
    el("label", {}, t("routine_weeks"), el("select", { onchange: (e) => { kind = e.target.value; drawWeeks(); } }, [["all", "weeks_all"], ["other", "weeks_other"], ["month", "weeks_month"]].map(([v, k]) => el("option", { value: v, selected: v === kind }, t(k))))),
    weekBox,
    el("div", { class: "field-label" }, t("slots_label")), el("p", { class: "small" }, t("slots_hint")), slotBox,
    el("div", { class: "grid2" }, field(t("start_time"), { type: "time", value: r.start_time || "" }, (v) => { r.start_time = v; }), field(t("routine_minutes"), { value: r.duration_minutes || "", inputmode: "numeric" }, (v) => { r.duration_minutes = v; })),
    el("div", { class: "grid2" }, field(t("routine_from"), { type: "date", value: r.starts_on || "" }, (v) => { r.starts_on = v; }), field(t("routine_until"), { type: "date", value: r.ends_on || "" }, (v) => { r.ends_on = v; })),
    field(t("note"), { value: r.note || "", maxlength: 500 }, (v) => { r.note = v; }),
    !isChild() && el("label", {}, t("stars_per_tick"), el("select", { "aria-label": t("stars_per_tick"), onchange: (e) => { r.stars = Number(e.target.value); sayWhy(); } },
      Array.from({ length: 11 }, (_, n) => el("option", { value: n, selected: n === (r.stars ?? 0) }, n ? "⭐".repeat(Math.min(n, 3)) + (n > 3 ? ` ${n}` : "") : t("stars_none"))))),
    el("p", { class: "small" }, t("stars_per_tick_hint")), !isChild() && why,
    el("button", { class: "primary wide" }, t("save")));
  show(el("button", { class: "link", onclick: returnTo }, icon("back"), t("routines")), heading, form,
    !isNew && el("button", { class: "danger wide", onclick: () => removeRoutine(r) }, t("remove")),
    el("p", { class: "small" }, t("required_hint")));
}
// Statistics: choose a period and filters once, and every section follows. All figures come from the server, in code.
export const stats = { section: "overview", period: "this_month", first: "", last: "", store: "", category: "", person: "", measure: "spent", by: "category",
  rkind: "", often: "", rstars: "", rsort: "name", rsearch: "" };  // the routines' own filters on Routines and tasks

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setRoutineBackY = (v) => { routineBackY = v; };
export const setRoutineDay = (v) => { routineDay = v; };
export const setRoutineMonth = (v) => { routineMonth = v; };
