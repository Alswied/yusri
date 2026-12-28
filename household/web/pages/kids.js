// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The kids page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { drawChrome, lives, page, loadFailed } from "../chrome.js";
import { $, counted, aiJob, api, el, icon, infoTip, lang, modal, niceDate, person, post, problem, putJson, rowMenu, setTab, show, store, sure, t, tab, toast, localeTag, nameKey, slotOf, emptyState, rowOpen } from "../core.js";
import { dateControl } from "../date-picker.js";
import { TEXT } from "../i18n/en.js";
import { people } from "./calendar.js";
import { pick } from "./home.js";
import { viewImports } from "./imports.js";
import { num } from "./market.js";
import { isAdmin, viewMore } from "./models.js";
import { allFilled, field, save, shrink } from "./scan.js";
import { stay } from "./stock.js";
import { markChanged } from "../unsaved.js";

// ---- Children: check-ups, dentist, vaccinations and own activities, each with a reminder task to book it.
const KID_KINDS = ["u", "dental", "vaccine", "own"];
const kidName = (i) => (i[nameKey()]);
const ageText = (a) => { if (!a) return ""; const [, n, u] = a.match(/^(\d+)([dwmy])$/); return n === "0" ? t("age_birth") : `${n} ${t("age_" + u)}`; };
function kidStatus(i) {
  if (i.status === "skipped") return el("span", { class: "tag" }, t("st_skipped") + (i.skip_note ? " · " + i.skip_note : ""));
  const d = { done: i.done_on, due: i.until, book: i.from, missed: i.until, later: i.from }[i.status];
  return el("span", { class: "tag " + ({ done: "good", due: "soon", book: "soon", missed: "expired" }[i.status] || "") }, t("st_" + i.status, { d: niceDate(d) }));
}
export async function viewKids() {
  page("kids");
  setTab("kids"); drawChrome(); lives(viewKids);
  try {
    const [list, people, setting] = await Promise.all([api(`/api/kids?language=${lang}`), api("/api/people"), api("/api/settings/kids")]);
    // Saves by itself once the number is changed (#2), like every one-value setting.
    const saveLead = async () => { const n = parseInt(lead.value, 10); if (!(n >= 0) || n === setting.lead_days) return; try { await putJson(`/api/settings/kids?language=${lang}`, { lead_days: n }); setting.lead_days = n; toast(t("saved_auto")); } catch (e) { problem(e); } };
    const lead = el("input", { value: String(setting.lead_days), inputmode: "numeric", "aria-label": t("kid_lead"), onchange: saveLead });
    show(el("button", { class: "link", onclick: viewMore }, icon("back"), t("more")), el("h2", {}, t("kids")),
      
      list.length ? el("div", { class: "card tight" }, list.map((k) => el("button", { class: "menu-row", onclick: () => viewKid(k.id) },
        el("span", { class: "menu-icon" }, icon("child")),
        el("span", { class: "grow" }, el("span", { class: "bold block" }, k.name),
          el("span", { class: "tag block" }, t("kid_age", { d: niceDate(k.born_on) })),
          el("span", { class: "tag block " + (k.waiting ? "soon" : "") }, k.waiting ? t("kid_waiting", { n: k.waiting }) : k.next ? t("kid_next", { x: kidName(k.next), d: niceDate(k.next.from) }) : t("kid_all_done")),
          k.missed > 0 && el("span", { class: "tag block expired" }, t("kid_missed", { n: k.missed })), bookletTag(k.id)),
        icon("forward")))) : emptyState("child", t("kids_none"), [t("kid_add"), () => kidForm()]),
      list.length > 0 && el("button", { class: "primary wide", onclick: () => kidForm() }, icon("plus"), t("kid_add")),
      list.length > 0 && el("div", { class: "card" }, el("label", {}, t("kid_lead"), lead), el("p", { class: "small" }, t("kid_lead_hint"))));
  } catch (e) { loadFailed(e, { title: t("kids"), again: viewKids }); }
}
// The lists are filled in from the home country's schedule. Yusri has one only for the countries in
// household/checkups/, so elsewhere there is nothing to choose: the page says so instead of offering empty lists.
function kidKinds(chosen, schedule) {
  if (schedule === false) return el("p", { class: "small" }, t("kid_no_schedule"));
  return el("fieldset", { class: "plain" }, el("legend", { class: "small" }, t("kid_kinds")),
    ["u", "dental", "vaccine"].map((k) => el("label", { class: "tick" }, el("input", { type: "checkbox", checked: chosen.has(k), onchange: (e) => { if (e.target.checked) chosen.add(k); else chosen.delete(k); } }), t("kind_" + k))));
}
// A child is added with a full name, nickname and birth date. A saved family member can be marked as a child by full name.
async function kidForm() {
  const d = { name: "", nickname: "", born_on: "" }, chosen = new Set(["u", "dental", "vaccine"]);
  let page = null, schedule = true;
  try { schedule = (await api("/api/settings/kids")).schedule !== false; } catch (e) { void e; }  // offline: show the lists as before
  const save = async (e) => {
    e.preventDefault();
    if (!allFilled()) return;
    if (!d.checked) { toast(t("kid_check_needed")); return; }  // the parents check every counted or read date (no medical advice)
    try {
      const r = await post("/api/kids", { name: d.name.trim(), nickname: d.nickname.trim(), born_on: d.born_on, kinds: [...chosen], language: lang });
      if (page) reviewPage(await api(`/api/kids/${r.id}?language=${lang}`), page); else viewKid(r.id);
    } catch (err) { problem(err); }
  };
  const fromPhoto = async (file) => {
    if (!file) return;
    try { page = await readPage(file); } catch (err) { problem(err); }
    if (page) Object.assign(d, { name: page.child || d.name, nickname: d.nickname || (page.child || d.name).trim().split(/\s+/)[0].slice(0, 8), born_on: page.born_on || d.born_on });
    draw();
    if (page) markChanged();  // read from the photo, not saved yet
  };
  const draw = () => {
    show(el("button", { class: "link", onclick: viewKids }, icon("back"), t("kids")), el("h2", {}, t("kid_add")),
      el("label", { class: "secondary wide filebtn-wrap", "data-needs-ai": "" }, icon("camera"), t("kid_from_photo"), el("input", { type: "file", accept: "image/*,application/pdf", "aria-label": t("kid_from_photo"), onchange: (e) => fromPhoto(e.target.files[0]) })),
      el("p", { class: "small" }, t(page ? "kid_from_photo_done" : "kid_from_photo_hint")),
      el("form", { class: "card", "data-keep": "", novalidate: true, onsubmit: save },
        field(t("kid_name"), { maxlength: 40, required: true, value: d.name }, (v) => { d.name = v; }),
        field(t("person_nickname"), { maxlength: 8, required: true, value: d.nickname }, (v) => { d.nickname = v; }),
        field(t("kid_born"), { type: "date", required: true, value: d.born_on }, (v) => { d.born_on = v; }), kidKinds(chosen, schedule),
        el("div", { class: "row gap kid-check" },
          el("label", { class: "tick grow" }, el("input", { type: "checkbox", checked: d.checked, onchange: (e) => { d.checked = e.target.checked; } }), t("kid_check")),
          infoTip(t("kid_check"), () => [el("p", { class: "small" }, t("kid_check_what")), el("p", { class: "small" }, t("kid_check_where"))])),
        el("button", { class: "primary wide" }, t("save"))));
  };
  draw();
}
const kidsBack = () => el("button", { class: "link", onclick: viewKids }, icon("back"), t("kids"));
async function viewKid(id) {
  page("kids", id);
  setTab("kids"); drawChrome(); lives(() => viewKid(id));
  try {
    const k = await api(`/api/kids/${id}?language=${lang}`);
    if (bookletReady?.kid === id) { const read = bookletReady.page; bookletReady = null; return reviewPage(k, read); }
    const waiting = pendingBooklet(id);
    if (waiting) return bookletWait(k, waiting.job);
    const photo = el("input", { type: "file", accept: "image/*,application/pdf", "data-needs-ai": "", "aria-label": t("kid_photo"), onchange: (e) => readBooklet(k, e.target.files[0]) });
    const section = (kind) => {
      const rows = k.items.filter((i) => i.kind === kind);
      return rows.length > 0 && [el("h3", { class: "group" }, t("kind_" + kind)), el("div", { class: "card tight" }, rows.map((i) => kidLine(k, i)))];
    };
    const removeList = async () => {
      if (!(await sure(t("kid_remove_q", { n: k.name }), { yes: t("remove"), danger: true }))) return;
      try { await api(`/api/kids/${k.id}`, { method: "DELETE" }); viewKids(); } catch (e) { problem(e); }
    };
    show(el("button", { class: "link", onclick: viewKids }, icon("back"), t("kids")), el("h2", {}, k.name),
      // What is rarely done with the whole child stands behind ⋯, so no red button is on the page all the time (UX-42).
      el("div", { class: "row between" }, el("p", { class: "small" }, t("kid_age", { d: niceDate(k.born_on) })), rowMenu(k.name, [["edit", t("kid_edit"), () => kidEdit(k)], ["x", t("kid_remove"), removeList, true],
        isAdmin() && ["trash", t("kid_erase"), () => kidErase(k.id), true]])),
      el("div", { class: "quick two" }, el("label", { class: "secondary filebtn-wrap" }, icon("camera"), t("kid_photo_btn"), photo),
        el("button", { class: "secondary", onclick: () => kidLineForm(k, null) }, icon("plus"), t("kid_own_btn")),
        el("button", { class: "secondary", onclick: () => viewImports({ person_id: k.id, back: () => viewKid(k.id) }) }, icon("file"), t("imp_kid_btn"))),
      el("div", { class: "row gap" }, el("p", { class: "small grow" }, t("kid_scan_short")), bookletInfo()),
      k.schedule === false && k.items.length === 0 && el("p", { class: "small" }, t("kid_no_schedule")),
      KID_KINDS.flatMap((x) => section(x) || []),
      kidRemoved(k));
  } catch (e) { loadFailed(e, { title: t("kids"), again: () => viewKid(id), back: kidsBack() }); }
}
// Delete a child completely (household/erase.py): what goes is counted first, and the admin types the child's name.
async function kidErase(id) {
  page("kids", "erase" + id);
  try {
    const p = await api(`/api/kids/${id}/erase`);
    let typed = "";
    const btn = el("button", { class: "danger wide", disabled: true, onclick: async () => {
      try { await post(`/api/kids/${id}/erase`, { by: person.id, name: typed }); toast(t("kid_erase_done", { n: p.name })); viewKids(); } catch (e) { problem(e); }
    } }, icon("trash"), t("kid_erase"));
    const row = (n, key) => n > 0 && el("li", {}, t(key, { x: n }));
    show(el("button", { class: "link", onclick: () => viewKid(id) }, icon("back"), p.name), el("h2", {}, t("kid_erase")),
      el("div", { class: "card" },
        el("p", { class: "bold" }, t("kid_erase_gone", { n: p.name })),
        el("ul", { class: "small" }, el("li", {}, t("kid_erase_profile")), row(p.checks, "kid_erase_checks"), row(p.done, "kid_erase_done_dates"),
          row(p.tasks + p.events, "kid_erase_entries"), row(p.routines, "kid_erase_routines"), row(p.rewards, "kid_erase_rewards"), row(p.redemptions, "kid_erase_redemptions"), row(p.asked, "kid_erase_asked"), row(p.papers, "kid_erase_papers"), el("li", {}, t("kid_erase_links"))),
        el("p", { class: "bold" }, t("kid_erase_kept")),
        el("ul", { class: "small" }, p.shared > 0 && el("li", {}, counted("kid_erase_shared", p.shared, { x: p.shared, n: p.name })), el("li", {}, t("kid_erase_household"))),
        el("p", { class: "small" }, t("kid_erase_backup")),
        el("label", {}, t("kid_erase_type", { n: p.name }), el("input", { autocomplete: "off", oninput: (e) => {
          typed = e.target.value; btn.disabled = typed.trim().toLowerCase() !== p.name.toLowerCase();
        } })),
        btn));
  } catch (e) { loadFailed(e, { title: t("kid_erase"), again: () => kidErase(id), back: el("button", { class: "link", onclick: () => viewKid(id) }, icon("back"), t("kids")) }); }
}
// Removed lines, folded away at the bottom: a line removed by mistake comes back with one tap, done date included.
// Opened once, the list stays open for that child while lines are brought back or deleted, so the next is one tap away.
let kidRemovedOpen = null;
function kidRemoved(k) {
  if (!k.removed?.length) return null;
  const back = async (i) => {
    try { await post(`/api/kids/items/${i.id}/restore?language=${lang}`, {}); toast(t("kid_brought_back", { x: kidName(i) })); await stay(() => viewKid(k.id)); } catch (e) { problem(e); }
  };
  const erase = async (i) => {
    if (!(await sure(t("kid_erase_line_q", { x: kidName(i) }), { yes: t("delete_word"), danger: true }))) return;
    try { await post(`/api/kids/items/${i.id}/erase`, {}); toast(t("kid_line_erased", { x: kidName(i) })); await stay(() => viewKid(k.id)); } catch (e) { problem(e); }
  };
  return el("details", { class: "card tight", style: "margin-top:16px", open: kidRemovedOpen === k.id, ontoggle: (e) => { kidRemovedOpen = e.target.open ? k.id : null; } },
    el("summary", { class: "bold" }, t("kid_removed", { n: k.removed.length })),
    el("p", { class: "small" }, t("kid_removed_hint")),
    k.removed.map((i) => el("div", { class: "kid-row" },
      el("div", { class: "grow" }, el("div", {}, kidName(i)), el("div", { class: "tag" }, t("kind_" + i.kind) + (i.done_on || i.last_done_on ? " · " + t("st_done", { d: niceDate(i.done_on || i.last_done_on) }) : ""))),
      el("button", { class: "secondary", onclick: () => back(i) }, t("kid_bring_back_btn")),
      el("button", { class: "mini", "aria-label": t("kid_erase_line"), title: t("kid_erase_line"), onclick: () => erase(i) }, icon("trash")))));
}
function kidLine(k, i) {
  const when = i.from && i.until && i.until !== i.from ? t("kid_window", { a: niceDate(i.from), b: niceDate(i.until) }) : niceDate(i.from);
  const age = i.from_age && !i.from_on && !i.last_done_on ? ` · ${ageText(i.from_age)}${i.until_age && i.until_age !== i.from_age && i.until_age !== "0d" ? " – " + ageText(i.until_age) : ""}` : "";
  const done = async () => {
    const day = await askDate(t("kid_done_on"), i.done_on || new Date().toLocaleDateString("sv"));
    if (day === null) return;
    try { await post(`/api/kids/items/${i.id}/done?language=${lang}`, { done_on: day || null, person_id: person?.id }); await stay(() => viewKid(k.id)); } catch (e) { problem(e); }
  };
  const skipped = i.status === "skipped";
  return el("div", { class: "kid-row" + (skipped ? " skipped" : "") },
    rowOpen("grow", () => kidLineForm(k, i), el("span", { class: "bold" }, kidName(i)),
      el("span", {}, kidStatus(i)),
      el("span", { class: "tag" }, when + age),
      i.remind_on && !["done", "missed", "skipped"].includes(i.status) && el("span", { class: "tag" }, counted("kid_remind", i.lead_days, { d: niceDate(i.remind_on), n: i.lead_days })),
      i.note && el("span", { class: "tag" }, i.note)),
    el("button", { class: "mini", "aria-label": t("kid_mark_done"), title: t("kid_mark_done"), onclick: done }, icon("check")),
    rowMenu(kidName(i), [["edit", t("edit"), () => kidLineForm(k, i)],
      i.status !== "done" && [skipped ? "calendar" : "bellOff", t(skipped ? "kid_plan_again" : "kid_not_planned"), () => kidPlan(k, i, !skipped, () => stay(() => viewKid(k.id)))],
      ["trash", t("remove"), () => kidLineRemove(k, i, () => stay(() => viewKid(k.id))), true]]));
}
// Not planned: the line stays, greyed, with an optional reason, and has no reminder. Plan again undoes it.
async function kidPlan(k, i, skip, after) {
  const save = (note) => post(`/api/kids/items/${i.id}/skip?language=${lang}`, { skip, note: note || null });
  if (skip) {
    const saved = await modal((finish) => {
      const input = el("input", { maxlength: 200, placeholder: t("kid_skip_note_eg"), "aria-label": t("kid_skip_note") });
      return [el("p", {}, t("kid_skip_q")), el("label", {}, t("kid_skip_note"), input), el("div", { class: "row gap" },
        el("button", { class: "secondary grow", "data-leaves": "", onclick: () => finish(null) }, t("cancel")),
        el("button", { class: "primary grow", onclick: async () => { try { await save(input.value.trim()); finish(true); } catch (e) { problem(e); } } }, t("kid_not_planned")))];
    });
    if (!saved) return;
  }
  try {
    if (!skip) await save(null);
    toast(t(skip ? "kid_skipped" : "kid_planned", { x: kidName(i) }));
    await after();
  } catch (e) { problem(e); }
}
async function kidLineRemove(k, i, after) {
  if (!(await sure(t("kid_line_remove_q"), { yes: t("remove"), danger: true }))) return;
  try { await api(`/api/kids/items/${i.id}?language=${lang}`, { method: "DELETE" }); await after(); } catch (e) { problem(e); }
}
const askDate = (text, value) => modal((finish) => {
  const box = dateControl({ value: value || "", "aria-label": text });
  const input = box.querySelector("input");
  return [el("div", { class: "date-field" }, el("label", {}, text), box), el("div", { class: "row gap" },
    el("button", { class: "secondary grow", "data-leaves": "", onclick: () => finish(null) }, t("cancel")),
    el("button", { class: "secondary grow", onclick: () => finish("") }, t("kid_undo")),
    el("button", { class: "primary grow", onclick: () => finish(input.value || null) }, t("save")))];
});
function kidEdit(k) {
  const d = { born_on: k.born_on }, chosen = new Set(KID_KINDS.filter((x) => x !== "own" && k.items.some((i) => i.kind === x)));
  const save = async (e) => {
    e.preventDefault();
    try { await putJson(`/api/kids/${k.id}`, { born_on: d.born_on, kinds: [...chosen], language: lang }); viewKid(k.id); } catch (err) { problem(err); }
  };
  show(el("button", { class: "link", onclick: () => viewKid(k.id) }, icon("back"), k.name), el("h2", {}, t("kid_edit")),
    el("form", { class: "card", "data-keep": "", onsubmit: save }, field(t("kid_born"), { type: "date", value: k.born_on, required: true }, (v) => { d.born_on = v; }), kidKinds(chosen, k.schedule),
      el("button", { class: "primary wide" }, t("save"))));
}
function ageField(label, value, onvalue) {
  const parsed = (value || "").match(/^(\d+)([dwmy])$/) || [null, "", "m"];
  let n = parsed[1], u = parsed[2];
  const send = () => onvalue(n ? `${n}${u}` : null);
  return el("label", {}, label, el("div", { class: "row gap age-row" },
    el("input", { value: n, inputmode: "numeric", "aria-label": label, oninput: (e) => { n = e.target.value.replace(/\D/g, ""); send(); } }),
    el("select", { "aria-label": label, onchange: (e) => { u = e.target.value; send(); } }, ["d", "w", "m", "y"].map((x) => el("option", { value: x, selected: x === u }, t("age_" + x))))));
}
function kidLineForm(k, i) {
  const d = i ? { kind: i.kind, name: kidName(i), from_age: i.from_age, until_age: i.until_age, from_on: i.from_on, until_on: i.until_on, every_months: i.every_months, remind_days: i.remind_days, note: i.note }
    : { kind: "own", name: "", from_age: null, until_age: null, from_on: null, until_on: null, every_months: null, remind_days: null, note: null };
  // Back on the child's page, the list is where it was.
  const y = window.scrollY, back = async () => { await viewKid(k.id); window.scrollTo(0, y); };
  const doneWas = i ? i.done_on || i.last_done_on || "" : "";
  let doneOn = doneWas;
  let byAge = i ? !i.from_on && !!i.from_age : false;
  const ages = el("div", {}, ageField(t("kid_from_age"), d.from_age, (v) => { d.from_age = v; }), ageField(t("kid_until_age"), d.until_age, (v) => { d.until_age = v; }));
  const dates = el("div", { class: "grid2" }, field(t("kid_from_on"), { type: "date", value: d.from_on || "" }, (v) => { d.from_on = v || null; }), field(t("kid_until_on"), { type: "date", value: d.until_on || "" }, (v) => { d.until_on = v || null; }));
  const pick = () => { ages.hidden = !byAge; dates.hidden = byAge; };
  pick();
  const num = (v) => { const n = parseInt(v, 10); return n >= 0 ? n : null; };
  const save = async (e) => {
    e.preventDefault();
    const body = { ...d, language: lang, from_age: byAge ? d.from_age : null, until_age: byAge ? d.until_age : null, from_on: byAge ? null : d.from_on, until_on: byAge ? null : d.until_on };
    if (!body.name.trim()) { toast(t("fill_required")); return; }
    try {
      if (i) await putJson(`/api/kids/items/${i.id}`, body); else await post(`/api/kids/${k.id}/items`, body);
      if (i && doneOn !== doneWas) await post(`/api/kids/items/${i.id}/done?language=${lang}`, { done_on: doneOn || null, person_id: person?.id, replace: true });
      back();
    } catch (err) { problem(err); }
  };
  show(el("button", { class: "link", onclick: back }, icon("back"), k.name), el("h2", {}, t(i ? "kid_line_edit" : "kid_own")),
    el("form", { class: "card", "data-keep": "", onsubmit: save },
      field(t("kid_line_name"), { value: d.name, maxlength: 200, required: true }, (v) => { d.name = v; }),
      el("label", {}, t("kid_when"), el("select", { onchange: (e) => { byAge = e.target.value === "age"; pick(); } },
        el("option", { value: "date", selected: !byAge }, t("kid_by_date")), el("option", { value: "age", selected: byAge }, t("kid_by_age")))),
      ages, dates,
      i && field(t(i.every_months ? "kid_last_done" : "kid_done_on"), { type: "date", value: doneWas }, (v) => { doneOn = v || ""; }),
      i && el("p", { class: "small" }, t("kid_done_hint")),
      field(t("kid_every"), { value: d.every_months ?? "", inputmode: "numeric" }, (v) => { d.every_months = num(v) || null; }), el("p", { class: "small" }, t("kid_every_hint")),
      field(t("kid_remind_days", { n: k.lead_days }), { value: d.remind_days ?? "", inputmode: "numeric" }, (v) => { d.remind_days = num(v); }),
      field(t("note"), { value: d.note || "", maxlength: 500 }, (v) => { d.note = v || null; }),
      el("button", { class: "primary wide" }, t("save"))),
    i && i.status !== "done" && el("button", { class: "link", onclick: () => kidPlan(k, i, i.status !== "skipped", back) }, t(i.status === "skipped" ? "kid_plan_again" : "kid_not_planned")),
    i && el("button", { class: "link", onclick: () => kidLineRemove(k, i, back) }, icon("trash"), t("kid_line_remove")));
}
// A booklet photo is read once. What it says is only offered: each row is checked before anything is saved.
// Reading takes up to a minute, so it goes on while the family uses another page or app (like receipts): this phone
// remembers the reading for two hours, and the child's page picks it up again, or shows it once it's done.
const BOOKLET_KEY = "yusri-booklet";
let bookletReady = null;  // { kid, page }: read while another page was open, waiting to be checked
function pendingBooklet(kidId) {
  try { const p = JSON.parse(store.get(BOOKLET_KEY) || "null"); return p && Date.now() - p.at < 2 * 3600e3 && (kidId == null || p.kid === kidId) ? p : null; } catch { return null; }
}
function bookletTag(kidId) {
  if (bookletReady?.kid === kidId) return el("span", { class: "tag block good" }, t("kid_read_waiting"));
  return pendingBooklet(kidId) && el("span", { class: "tag block soon" }, t("reading_booklet"));
}
function bookletBusy(k, job) {
  const box = el("div", { class: "busy", role: "status" }, el("div", { class: "spin" }), job.line,
    el("div", { class: "small" }, t("kid_reading_hint")), el("div", { class: "notice" }, t("kid_reads_on")));
  show(el("button", { class: "link", onclick: viewKids }, icon("back"), t("kids")), el("h2", {}, k.name), box);
  return box;
}
async function readBooklet(k, file) {
  if (!file) return;
  const job = aiJob({ text: t("reading_booklet") }), busy = bookletBusy(k, job);
  const form = new FormData();
  form.append("file", await shrink(file), file.name || "booklet.jpg");
  store.set(BOOKLET_KEY, JSON.stringify({ job: job.id, kid: k.id, at: Date.now() }));
  try {
    const read = await api("/api/kids/read", { method: "POST", body: form, headers: job.headers });
    store.set(BOOKLET_KEY, "");
    if (busy.isConnected) return reviewPage(k, read);
    bookletReady = { kid: k.id, page: read };  // another page is open: say so, and keep it for the child's page
    toast(t("kid_read_ready", { n: k.name }));
  } catch (e) {
    if (e.message === "network") { if (busy.isConnected) bookletWait(k, job.id); return; }  // another app or the screen went off: Yusri reads on
    store.set(BOOKLET_KEY, "");
    if (e.message === "stale") return;
    if (busy.isConnected) { problem(e); viewKid(k.id); } else toast(t("kid_read_failed", { n: k.name }));
  }
}
// A reading whose answer this phone missed: ask Yusri for it until it's there.
function bookletWait(k, id) {
  const busy = bookletBusy(k, aiJob({ id, text: t("reading_booklet") }));
  const ask = async () => {
    if (!busy.isConnected) return;  // another page: the child's page picks it up again later
    let r = null;
    try { r = await (await fetch(`/api/kids/read/result?job=${id}`)).json(); } catch { /* still no connection: ask again */ }
    if (!r || r.state === "reading") return setTimeout(ask, 3000);
    store.set(BOOKLET_KEY, "");
    if (r.state === "done") return reviewPage(k, r.page);
    if (bookletReady?.kid === k.id) { const read = bookletReady.page; bookletReady = null; return reviewPage(k, read); }
    toast(r.state === "failed" ? (TEXT[lang]["err_" + r.code] ? t("err_" + r.code) : t("err_other")) : t("kid_read_gone"));
    viewKid(k.id);
  };
  ask();
}
// When to scan, which booklet, and what happens to the lines Yusri already counted (ⓘ beside the button).
const bookletInfo = () => infoTip(t("kid_scan_title"), () => ["kid_scan_need", "kid_scan_which", "kid_scan_vaccines", "kid_scan_checkups", "kid_scan_private"].map((x) => el("p", { class: "small" }, t(x))));
async function reviewPage(k, page) {
  let m;
  try { m = await post(`/api/kids/${k.id}/match`, page); } catch (e) { problem(e); viewKid(k.id); return; }
  const items = k.items, label = (r) => (r.type === "window" ? `${r.code}: ${t("kid_window", { a: niceDate(r.from), b: niceDate(r.until) })}` : r.names.join(", ") || r.code);
  // A date for a line no longer on the list (removed, or its list not chosen) offers to bring that line back.
  m.rows.forEach((r) => { if (!r.item_id && r.restore) r.item_id = "restore"; r.use = r.type === "window" || (!!r.item_id && !r.flag); });
  const line = (r) => el("div", { class: "line" },
    el("label", { class: "tick" }, el("input", { type: "checkbox", checked: r.use, onchange: (e) => { r.use = e.target.checked; } }), el("span", { class: "bold" }, label(r))),
    r.flag && el("div", { class: "tag expired" }, t("kid_flag_" + r.flag, { d: niceDate(r.other_on) })),
    r.type === "window" ? el("div", { class: "tag" }, t("kid_window_hint", { x: kidName(items.find((i) => i.id === r.item_id)) })) :
      el("div", {},
        el("label", {}, t("kid_belongs"), el("select", { onchange: (e) => { r.item_id = ["new", "restore"].includes(e.target.value) ? e.target.value : e.target.value ? Number(e.target.value) : null; } },
          el("option", { value: "", selected: !r.item_id }, t("kid_skip")),
          r.restore && el("option", { value: "restore", selected: r.item_id === "restore" }, t("kid_bring_back", { x: r["restore_" + slotOf(lang)] })),
          el("option", { value: "new" }, t("kid_new_line")),
          items.map((i) => el("option", { value: i.id, selected: i.id === r.item_id }, kidName(i) + (i.done_on ? ` · ${t("done")}` : ""))))),
        field(t("kid_done_on"), { type: "date", value: r.done_on || "" }, (v) => { r.done_on = v || null; })));
  const apply = async () => {
    let n = 0;
    try {
      for (const r of m.rows.filter((x) => x.use && x.item_id)) {
        if (r.type === "window") await post(`/api/kids/items/${r.item_id}/window?language=${lang}`, { from_on: r.from, until_on: r.until });
        else if (r.done_on) {
          let id = r.item_id;
          if (id === "new") id = (await post(`/api/kids/${k.id}/items`, { name: label(r) || "?", from_on: r.done_on, language: lang })).id;
          if (id === "restore") id = (await post(`/api/kids/${k.id}/restore?language=${lang}`, { code: r.restore })).id;
          await post(`/api/kids/items/${id}/done?language=${lang}`, { done_on: r.done_on, person_id: person?.id });
        } else continue;
        n += 1;
      }
      toast(t("kid_applied", { n })); viewKid(k.id);
    } catch (e) { problem(e); }
  };
  show(el("button", { class: "link", onclick: () => viewKid(k.id) }, icon("back"), k.name), el("h2", {}, t("kid_read_title")),
    m.other_child && el("div", { class: "notice bad" }, t("kid_other_child", { n: m.child || "?", d: niceDate(m.born_on) || "?" })),
    el("p", { class: "small" }, t(m.rows.length ? "kid_read_hint" : "kid_read_nothing")),
    m.rows.length > 0 && el("div", { class: "card", "data-keep": "" }, m.rows.map(line)),
    el("div", { class: "row gap" }, el("button", { class: "secondary", "data-leaves": "", onclick: () => viewKid(k.id) }, t("cancel")),
      m.rows.length > 0 && el("button", { class: "primary grow", "data-saves": "", onclick: apply }, t("kid_apply"))));
  markChanged();  // the reading took up to a minute, and nothing of it is saved yet
}

// Bin collection: the company's calendar, read once and checked by a person, with a task the evening before.
export let wastePast = false;
export const binName = (b) => (b ? (b[nameKey()]) : "?");
export const binDot = (color) => el("span", { class: "bin-dot", style: `background:${color || "transparent"}` });
export const weekdayDate = (iso) => iso ? new Date(iso + "T12:00:00").toLocaleDateString(localeTag(), { weekday: "short", day: "numeric", month: "numeric", year: "numeric" }) : "";
const monthTitle = (iso) => new Date(iso + "T12:00:00").toLocaleDateString(localeTag(), { month: "long", year: "numeric" });
export function byMonth(rows, line) {
  const groups = new Map();
  rows.forEach((r, i) => { const k = (r.day || "9999-99").slice(0, 7); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(line(r, i)); });
  return [...groups].flatMap(([k, lines]) => [el("h3", { class: "group" }, k === "9999-99" ? t("waste_day") : monthTitle(k + "-01")), el("div", { class: "card tight" }, lines)]);
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setWastePast = (v) => { wastePast = v; };
