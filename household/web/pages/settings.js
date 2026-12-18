// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The settings page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { askHelp, drawChrome, page } from "../chrome.js";
import { $, APP_VERSION, api, catName, el, icon, infoTip, lang, modal, niceWhen, person, personColour, personMark, pinBox, post, problem, putJson, setLang, setPerson, show, shown, store, sure, t, titleRow, toast, decimalMark, homeLanguages, LANG_NAMES } from "../core.js";
import { dateControl } from "../date-picker.js";
import { TEXT } from "../i18n/en.js";
import { colour, people } from "./calendar.js";
import { num } from "./market.js";
import { GROWN_UP_PAGES, MAY_ADULT_DEFAULT, MAY_LEVELS, isAdmin, subPage, viewProfile } from "./models.js";
import { shortDay } from "./routines.js";
import { field, save } from "./scan.js";
import { copyText } from "./shop.js";

export async function viewPeople() {
  page("people");
  try {
    const [everybody, device] = await Promise.all([api("/api/people"), api("/api/session")]), admins = everybody.filter((p) => p.role === "admin").map((p) => p.name).join(", ");
    setPerson({ ...person, ...(everybody.find((p) => p.id === person?.id) || {}) });
    // Adding a person is the last row of the list, with its + on the right like every other row's arrow.
    const addRow = isAdmin() && el("button", { class: "item person-row", type: "button", onclick: () => addPerson() },
      el("span", { class: "login-avatar small-avatar add-avatar" }, icon("plus")), el("span", { class: "grow bold" }, t("add_person")), icon("plus"));
    subPage("family_people",
      !isAdmin() && el("div", { class: "notice" }, t("people_admin_only", { names: admins || "–" })),
      el("div", { class: "card" }, ...everybody.map((p) => el(isAdmin() ? "button" : "div", { class: "item person-row", ...(isAdmin() ? { onclick: () => editPerson(p, everybody) } : {}) },
        el("span", { class: "login-avatar small-avatar", style: `--who:${colour(p.id)}` }, p.name.slice(0, 1).toUpperCase()),
        el("span", { class: "grow" }, el("span", { class: "bold block" }, p.name), el("span", { class: "tag block" }, [p.role === "admin" && t("role_admin"), p.child && t("role_child"), p.has_pin && t("role_pin"), p.language === "de" ? "Deutsch" : "English"].filter(Boolean).join(" · "))),
        isAdmin() && icon("edit"))), addRow),
      isAdmin() && trustCard(device));
  } catch (e) { problem(e); }
}
// Add a full name, app-wide nickname and optional birth date together; a birth date creates the child profile.
const addPerson = () => modal((finish) => {
  const name = el("input", { maxlength: 40, autocomplete: "name", required: true, "aria-label": t("person_full_name") });
  const nickname = el("input", { maxlength: 8, autocomplete: "nickname", required: true, "aria-label": t("person_nickname") });
  const bornBox = dateControl({ max: new Date().toISOString().slice(0, 10), "aria-label": t("person_born") });
  const born = bornBox.querySelector("input");
  const save = async () => {
    if (!name.value.trim()) return name.focus();
    if (!nickname.value.trim() || nickname.value.trim().length > 8) return nickname.focus();
    try { await post("/api/people", { name: name.value, nickname: nickname.value, born_on: born.value || null, language: lang }); finish(true); toast(t("saved")); viewPeople(); } catch (e) { problem(e); }
  };
  name.addEventListener("keydown", (e) => { if (e.key === "Enter") save(); });
  nickname.addEventListener("keydown", (e) => { if (e.key === "Enter") save(); });
  setTimeout(() => name.focus(), 50);
  const identityInfo = (key) => infoTip(t(key), () => [el("p", { class: "small" }, t("person_identity_info"))]);
  return [el("h3", {}, t("add_person")), el("label", {}, titleRow("span", t("person_full_name"), identityInfo("person_full_name")), name),
    el("label", {}, titleRow("span", t("person_nickname"), identityInfo("person_nickname")), nickname),
    el("div", { class: "date-field" }, el("label", {}, t("person_born_optional")), bornBox),
    el("div", { class: "row gap" }, el("button", { class: "secondary grow", onclick: () => finish(null) }, t("cancel")), el("button", { class: "primary grow", onclick: save }, t("add")))];
});
// Your own PIN (P1): two boxes so a typo can't lock you out, an eye to see them, and the ⓘ for a forgotten one.
export function pinCard() {
  const now = person.has_pin && pinBox(t("pin_current")), first = pinBox(t("pin_new")), again = pinBox(t("pin_again"));
  const setPin = async (value) => {
    if (value !== null && !/^\d{4,8}$/.test(value)) { toast(t("pin_rule")); first.input.focus(); return; }
    if (value !== null && value !== again.input.value) { toast(t("pin_mismatch")); again.input.focus(); return; }
    if (value === null && !(await sure(t("pin_remove_sure")))) return;
    if (now && !now.input.value) { toast(t("pin_current_needed")); now.input.focus(); return; }
    // The card is drawn from person.has_pin, so take the server's answer before redrawing: otherwise the card keeps
    // the old value until the whole app is loaded again and tells you your PIN is off when it is on.
    try {
      const saved = await putJson(`/api/people/${person.id}/pin`, { by: person.id, pin: value, current: now ? now.input.value : null });
      Object.assign(person, { has_pin: !!saved.has_pin });
      toast(t(value === null ? "pin_removed" : "pin_saved"));
      viewProfile();
    } catch (e) { problem(e); }
  };
  const why = () => ["pin_why_what", "pin_why_admin", "pin_why_forgot", "pin_why_limit"].map((k) => el("p", { class: "small" }, t(k)));
  return el("div", { class: "card profile-setting-card" }, titleRow("h3", t("pin_yours"), infoTip(t("pin_yours"), why)),
    el("p", { class: "small" }, t(person.has_pin ? "pin_yours_on" : "pin_yours_off")),
    now && now.field, first.field, again.field,
    el("button", { class: "primary wide", onclick: () => setPin(first.input.value) }, t(person.has_pin ? "pin_change_btn" : "pin_set")),
    person.has_pin && el("button", { class: "secondary wide", style: "margin-top:10px", onclick: () => setPin(null) }, t("pin_remove")));
}
// Calendar on the phones (F4), its own page under More: the phone's calendar app is about calendars, not about people.
export async function viewFeeds() {
  page("feeds");
  try { const everybody = await api("/api/people"); subPage("feed_title", feedsCard(everybody)); } catch (e) { problem(e); }
}
// The family calendar on the phones (F4): a private link per person for the phone's own calendar app. The links load
// on a tap, so the People page itself never asks for the household PIN.
function feedsCard(everybody) {
  const body = el("div", {});
  const names = new Map(everybody.map((p) => [p.id, p.name]));
  const open = async () => {
    let list;
    try { list = await api("/api/feeds"); } catch (e) { problem(e); return; }
    const mine = isAdmin() ? everybody : everybody.filter((p) => p.id === person.id);
    const who = el("select", { "aria-label": t("feed_for") }, ...mine.map((p) => el("option", { value: p.id, selected: p.id === person.id }, p.name)));
    const option = (key) => { const box = el("input", { type: "checkbox", checked: true }); return [box, el("label", { class: "tick mk-opt" }, box, el("span", {}, t("feed_" + key)))]; };
    const [bins, binsRow] = option("bins"), [plans, plansRow] = option("plans"), [alerts, alertsRow] = option("alerts");
    // The link comes back once, from the call that made or renewed it: only its hash is stored, so nothing can show it
    // again. It is put on the screen here, where the person is standing with the phone, and the list says so afterwards.
    const showOnce = (made) => {
      const box = el("textarea", { class: "cmd", readonly: true, rows: 2, spellcheck: "false", "aria-label": t("feed_link") }, made.url);
      const panel = el("div", { class: "feed" }, el("h3", {}, t("feed_once_title")), el("p", { class: "small" }, t("feed_once_hint")),
        // the code as a picture, never as markup: an <img> cannot run anything the SVG might carry
        el("img", { src: "data:image/svg+xml," + encodeURIComponent(made.qr), alt: t("feed_qr"), class: "feed-qr" }), box,
        el("div", { class: "row gap" }, el("button", { class: "secondary grow", type: "button", onclick: () => toast(t(copyText(box) ? "setup_copied" : "setup_select")) }, icon("copy"), t("setup_copy")),
          el("button", { class: "primary grow", type: "button", onclick: open }, t("feed_once_done"))));
      body.replaceChildren(panel);
    };
    const make = async () => {
      try { showOnce(await post("/api/feeds", { person_id: +who.value, by: person.id, bins: bins.checked, plans: plans.checked, alerts: alerts.checked })); toast(t("feed_made")); } catch (e) { problem(e); }
    };
    const renew = async (f) => {
      if (!(await sure(t("feed_renew_sure", { n: names.get(f.person_id) || "?" })))) return;
      try { showOnce(await post(`/api/feeds/${f.id}/renew?by=${person.id}`, {})); } catch (e) { problem(e); }
    };
    const remove = async (f) => {
      if (!(await sure(t("feed_remove_sure", { n: names.get(f.person_id) || "?" })))) return;
      try { await api(`/api/feeds/${f.id}?by=${person.id}`, { method: "DELETE" }); open(); } catch (e) { problem(e); }
    };
    const shown = list.filter((f) => isAdmin() || f.person_id === person.id);
    body.replaceChildren(...[...shown.map((f) => {
      const parts = [f.bins && t("feed_bins_short"), f.plans && t("feed_plans_short"), f.alerts && t("feed_alerts_short")].filter(Boolean).join(" · ");
      return el("div", { class: "feed" }, el("div", { class: "row between" }, el("span", { class: "bold" }, names.get(f.person_id) || "?"),
        el("span", { class: "tag" }, f.last_used_at ? t("feed_used", { d: niceWhen(f.last_used_at) }) : t("feed_unused"))),
      parts && el("p", { class: "small" }, parts),
      el("p", { class: "small" }, t("feed_hidden")),  // the link itself is not stored, so there is nothing to show here
      el("div", { class: "row gap" }, el("button", { class: "secondary grow", type: "button", onclick: () => renew(f) }, icon("calendar"), t("feed_renew")),
        el("button", { class: "danger grow", type: "button", onclick: () => remove(f) }, icon("trash"), t("feed_remove"))));
    }), shown.length === 0 ? el("p", { class: "small" }, t("feed_none")) : null,
    el("h3", {}, t("feed_new")), mine.length > 1 ? el("label", {}, t("feed_for"), who) : null, binsRow, plansRow, alertsRow,
    el("button", { class: "primary wide", onclick: make }, t("feed_make"))].filter(Boolean));  // replaceChildren would print a null
  };
  body.append(el("button", { class: "secondary wide", onclick: open }, t("feed_show")));
  return el("div", { class: "card" }, el("h3", { class: "row" }, icon("calendar"), t("feed_title")), el("p", { class: "small" }, t("feed_hint")),
    el("details", { class: "imp-phone" }, el("summary", { class: "bold" }, t("feed_how")),
      ...["iphone", "android", "google"].map((k) => el("p", { class: "small" }, el("span", { class: "bold block" }, t("feed_how_" + k + "_name")), t("feed_how_" + k)))),
    body);
}
function editPerson(p, everybody) {
  page("people");
  const name = el("input", { value: p.full_name || p.name, maxlength: 40, "aria-label": t("person_full_name") });
  const nickname = el("input", { value: p.nickname || p.name, maxlength: 8, "aria-label": t("person_nickname") });
  const language = el("select", {}, [...new Set([...homeLanguages(), p.language])].map((l) => el("option", { value: l, selected: l === p.language }, LANG_NAMES[l] || l)));
  const bornBox = dateControl({ value: p.born_on || "", max: new Date().toISOString().slice(0, 10), "aria-label": t("person_born") });
  const born = bornBox.querySelector("input");
  const child = el("input", { type: "checkbox", checked: !!p.born_on }), admin = el("input", { type: "checkbox", checked: p.role === "admin" });
  const bornRow = el("div", { class: "date-field", hidden: !p.born_on }, el("label", {}, t("person_born")), bornBox), error = el("p", { class: "form-error", role: "alert", hidden: true });
  const lastAdmin = p.role === "admin" && everybody.filter((x) => x.role === "admin").length === 1;
  const sync = () => { bornRow.hidden = !child.checked; admin.disabled = child.checked || lastAdmin; if (child.checked) admin.checked = false; };
  child.onchange = sync; sync();
  const say = (key) => { error.textContent = t(key); error.hidden = false; };
  const save = async () => {
    if (!name.value.trim()) return say("err_empty_name");
    if (!nickname.value.trim() || nickname.value.trim().length > 8) return say("err_nickname_length");
    if (child.checked && !born.value) return say("person_needs_born");
    try {
      // Child first: a child can't be an admin, and a grown-up again may become one.
      if (child.checked && !p.born_on) await post("/api/kids", { person_id: p.id, born_on: born.value, language: lang });
      else if (child.checked && born.value !== p.born_on) await putJson(`/api/kids/${p.id}`, { born_on: born.value, language: lang });
      else if (!child.checked && p.born_on) await api(`/api/kids/${p.id}`, { method: "DELETE" });
      await putJson(`/api/people/${p.id}`, { by: person.id, name: name.value, nickname: nickname.value, language: language.value, role: admin.checked ? "admin" : "member" });
      if (p.id === person.id) { setLang(language.value); store.set("lang", lang); drawChrome(); }
      toast(t("saved")); viewPeople();
    } catch (e) { TEXT[lang]["err_" + e.message] ? say("err_" + e.message) : problem(e); }
  };
  const remove = async () => {
    if (!(await sure(t("person_remove_sure", { name: p.name })))) return;
    try { await api(`/api/people/${p.id}?by=${person.id}`, { method: "DELETE" }); toast(t("person_removed")); viewPeople(); } catch (e) { TEXT[lang]["err_" + e.message] ? say("err_" + e.message) : problem(e); }
  };
  const identityInfo = (key) => infoTip(t(key), () => [el("p", { class: "small" }, t("person_identity_info"))]);
  show(el("button", { class: "link", onclick: viewPeople }, icon("back"), t("family_people")), el("h2", {}, p.name),
    el("div", { class: "card" }, el("label", {}, titleRow("span", t("person_full_name"), identityInfo("person_full_name")), name), el("label", {}, titleRow("span", t("person_nickname"), identityInfo("person_nickname")), nickname), el("label", {}, t("language"), language),
      el("label", { class: "tick mk-opt" }, admin, el("span", {}, t("person_is_admin"), el("span", { class: "tag block" }, lastAdmin ? t("person_last_admin") : t("person_admin_hint")))),
      el("label", { class: "tick mk-opt" }, child, el("span", {}, t("person_is_child"), el("span", { class: "tag block" }, t("person_child_hint")))), bornRow, error,
      el("button", { class: "primary wide", style: "margin-top:14px", onclick: save }, t("save_item"))),
    p.role !== "admin" && mayCard(p, everybody),
    p.has_pin && p.id !== person.id && el("div", { class: "card" }, el("p", { class: "small" }, t("pin_forgot_hint", { n: p.name })),
      el("button", { class: "secondary wide", onclick: async () => {
        if (!(await sure(t("pin_admin_remove_sure", { n: p.name })))) return;
        try { await putJson(`/api/people/${p.id}/pin`, { by: person.id, pin: null }); toast(t("pin_removed")); viewPeople(); } catch (e) { problem(e); }
      } }, t("pin_admin_remove", { n: p.name }))),
    p.id !== person.id && p.devices > 0 && el("div", { class: "card" }, el("p", { class: "small" }, t(p.devices === 1 ? "person_devices_one" : "person_devices", { n: p.name, d: p.devices })),
      el("button", { class: "secondary wide", onclick: async () => {  // #12: a child or anyone left signed in on someone else's phone
        if (!(await sure(t("person_sign_out_q", { n: p.name })))) return;
        try { const r = await post(`/api/people/${p.id}/sign-out`, { by: person.id }); toast(t(r.ended === 1 ? "signed_out_one" : "signed_out_n", { n: r.ended })); viewPeople(); } catch (e) { problem(e); }
      } }, icon("lock"), t("person_sign_out", { n: p.name }))),
    p.id !== person.id && el("div", { class: "card" }, el("p", { class: "small" }, t("person_remove_hint")), el("button", { class: "danger wide", onclick: remove }, icon("trash"), t("person_remove"))));
}
// A level's name: its own words on a page that needs them ("Tick tasks"), else the common ones ("See").
const levelName = (page, level) => (TEXT[lang][`may_${page}_${level}`] ? t(`may_${page}_${level}`) : t("may_" + level));
// Whose data this account may see, as an admin set it (people.may_see on the server). A lit icon means this account
// reaches that person's entries: what is assigned to them, their appointments, and anything tagged for several people
// that names them. Without a stored list the home starts as it always did: a grown-up also sees the children's, a
// child only their own. The family's shared entries (nobody named) always reach everyone and are not in the list.
// An admin's own account is never limited, so it has no icons (Hadi, 5 Dec 2026).
function mayPeopleSeen(p, everybody = []) {
  const self = everybody.find((x) => x.id === p.id) || p;
  if (Array.isArray(p.may_see)) {
    const allowed = new Set([...p.may_see, p.id]);
    return everybody.filter((x) => allowed.has(x.id));
  }
  return p.child ? [self] : [self, ...everybody.filter((x) => x.child && x.id !== p.id)];
}
// What a person may do (P1): one level per page, chosen by an admin. Money, the Children pages and settings never show
// for a child; the grown-up pages (contracts, statistics, price check) are only offered for a grown-up's profile.
function mayCard(p, everybody = []) {
  const may = { ...(p.may || {}) };
  const save = async (page, level) => {
    try { p.may = (await putJson(`/api/people/${p.id}/may`, { by: person.id, may: { [page]: level } })).may; toast(t("saved")); } catch (e) { problem(e); }
  };
  const why = () => (p.child ? ["may_why_levels", "may_why_never", "may_why_home"] :
    ["may_why_levels", "may_adult_hint"]).map((k) => el("p", { class: "small" }, t(k)));
  const pages = Object.entries(MAY_LEVELS).filter(([page]) => !p.child || !GROWN_UP_PAGES.includes(page));
  return el("div", { class: "card" }, titleRow("h3", t("may_title", { n: p.name }), infoTip(t("may_title", { n: p.name }), why)),
    el("p", { class: "small" }, t(p.child ? "may_hint" : "may_adult_hint")),
    ...pages.map(([page, steps]) => el("label", { class: "may-row" }, el("span", { class: "grow" }, t("may_page_" + page)),
      el("select", { onchange: (e) => save(page, e.target.value) }, ...steps.map((level) => el("option", { value: level,
        selected: (may[page] || (p.child ? steps[0] : MAY_ADULT_DEFAULT[page] || steps.at(-1))) === level }, levelName(page, level)))))),
    mayPeopleRow(p, everybody));
}
// Whose data this account may see: one icon per person in the home, lit when this account reaches their entries.
// An admin taps to turn a person on or off; their own icon always stays on, so nobody can be locked out of their own
// entries. Every query reads the saved list (db.scope), so a person switched off disappears from this account's
// calendar, routines and Home at once (Hadi, 5 Dec 2026).
function mayPeopleRow(p, everybody = []) {
  const box = el("div", { class: "may-people" });
  const draw = () => {
    const allowed = new Set(mayPeopleSeen(p, everybody).map((x) => x.id));
    const save = async (id, on) => {
      const next = new Set(allowed);
      if (on) next.add(id); else next.delete(id);
      next.add(p.id);
      try {
        p.may_see = (await putJson(`/api/people/${p.id}/may-see`, { by: person.id, people: [...next] })).people;
        toast(t("saved"));
        draw();
      } catch (e) { problem(e); }
    };
    const choice = (x) => {
      const on = allowed.has(x.id), self = x.id === p.id;
      return el("button", { type: "button", class: "chip may-person" + (on ? " on" : ""), "aria-pressed": String(on),
        disabled: self, style: `--who:${personColour(x)}`,
        "aria-label": t(self ? "may_people_self_of" : on ? "may_people_off" : "may_people_on", { n: x.name }),
        title: t(self ? "may_people_self_of" : on ? "may_people_off" : "may_people_on", { n: x.name }),
        onclick: () => save(x.id, !on) },
        el("span", { class: "may-person-mark" + (x.icon ? "" : " letter"), "aria-hidden": "true" }, personMark(x)),
        el("span", { class: "may-person-name" }, x.name));
    };
    box.replaceChildren(el("span", { class: "small bold block" }, t("may_people_title", { n: p.name })),
      el("p", { class: "small" }, t(p.child ? "may_people_child" : "may_people_adult")),
      el("div", { class: "may-people-list" }, ...everybody.map(choice)),
      el("p", { class: "small" }, t("may_people_shared")));
  };
  draw();
  return box;
}
// Trusting this device (P1): once anyone has a PIN, a profile without one, such as a child's, can only be chosen on a
// phone or tablet a parent trusted here. A stranger's phone on the Wi-Fi then can't choose a child at all.
function trustCard(state) {
  const toggle = async () => {
    try {
      if (state.trusted) await api(`/api/device/trust?by=${person.id}`, { method: "DELETE" }); else await post("/api/device/trust", { by: person.id });
      toast(t("saved")); viewPeople();
    } catch (e) { problem(e); }
  };
  return el("div", { class: "card" }, titleRow("h3", t("trust_title"), infoTip(t("trust_title"), () => ["trust_why_what", "trust_why_when"].map((k) => el("p", { class: "small" }, t(k))))),
    el("p", { class: "small" }, t(state.trusted ? "trust_on" : "trust_off")),
    el("button", { class: state.trusted ? "secondary wide" : "primary wide", onclick: toggle }, t(state.trusted ? "trust_forget" : "trust_this")));
}

// About: what Yusri is, which version runs, and how much room it takes on the computer, part by part.
export const bytes = (n) => n >= 1e9 ? `${(n / 1e9).toFixed(1).replace(".", decimalMark())} GB` : n >= 1e6 ? `${Math.round(n / 1e6)} MB` : `${Math.max(Math.round(n / 1e3), n ? 1 : 0)} KB`;
// A newer Yusri on the server than the files this phone runs: fetch it now and load it, instead of waiting for the
// next opening. Without the service worker (plain HTTP) a reload is enough.
async function updateNow() {
  toast(t("about_updating"));
  const sw = "serviceWorker" in navigator && navigator.serviceWorker.controller;
  if (!sw) { location.reload(); return; }
  const done = new Promise((resolve) => {
    navigator.serviceWorker.addEventListener("message", (e) => { if (e.data?.checked) resolve(); });
    setTimeout(resolve, 30000);
  });
  sw.postMessage({ check: true });
  await done;
  location.reload();
}
export async function viewAbout() {
  page("about");
  try {
    const a = await api("/api/about"), parts = a.storage.filter((p) => p.bytes > 0).sort((x, y) => y.bytes - x.bytes), top = Math.max(...parts.map((p) => p.bytes), 1);
    subPage("about_title",
      el("div", { class: "card about-head" }, el("img", { src: "icon.svg", alt: "", width: 64, height: 64 }), el("div", { class: "hero" }, "Yusri"), el("div", { class: "small" }, t("about_line")),
        el("div", { class: "tag", style: "margin-top:8px" }, `${t("about_version")} ${APP_VERSION} · ${a.credits?.licence || "AGPL-3.0-or-later"}`),
        a.version !== APP_VERSION && el("div", { class: "notice", style: "margin-top:8px" }, t("about_newer", { v: a.version }),
          el("button", { class: "primary wide", style: "margin-top:8px", onclick: updateNow }, t("about_update_now")))),
      el("div", { class: "card" }, el("h3", {}, t("about_story_title")), el("p", { class: "small" }, t("about_story"))),   // W5: what Yusri is
      el("div", { class: "card" }, el("h3", {}, t("about_storage")), el("p", { class: "small" }, t("about_storage_hint")),
        el("div", { class: "tiles" }, el("div", { class: "tile" }, el("div", { class: "tag" }, t("about_sum")), el("div", { class: "hero" }, bytes(a.total))),
          el("div", { class: "tile" }, el("div", { class: "tag" }, t("about_free")), el("div", { class: "hero" }, bytes(a.free)))),
        el("div", { class: "bars", style: "margin-top:10px" }, parts.map((p) => el("div", { class: "bar-row" }, el("div", { class: "row between" }, el("span", {}, t("about_p_" + p.key)), el("span", { class: "bold nowrap" }, bytes(p.bytes))),
          el("div", { class: "bar-track" }, el("div", { class: "bar-fill", style: `width:${Math.max(p.bytes / top * 100, 1)}%` }))))),
        a.model_bytes && el("p", { class: "small", style: "margin-top:10px" }, t("about_model", { m: a.model, s: bytes(a.model_bytes) })),
        // Only an admin is told the folder and the counts (household/routes/about.py), so both are drawn only when
        // they came: without the guard the path leaves an empty tag, and a.counts[k] below would throw and take the
        // whole page with it.
        a.data_dir && el("p", { class: "tag mk-path" }, a.data_dir)),
      a.counts && el("div", { class: "card" }, el("h3", {}, t("about_holds")),
        [["receipts", "about_c_receipts"], ["products", "about_c_products"], ["people", "about_c_people"], ["market_products", "about_c_market"], ["market_prices", "about_c_prices"]].map(([k, text]) =>
          el("div", { class: "item" }, el("span", {}, t(text)), el("span", { class: "bold" }, num(a.counts[k]))))),
      a.credits && el("div", { class: "card" }, el("h3", {}, t("about_credits")),  // W1: the licence and the credits, read from NOTICE
        el("p", { class: "small" }, a.credits.copyright, el("br"), t("about_licence", { l: a.credits.licence })),
        el("p", { class: "small" }, t("about_built_with")),
        el("div", { class: "small" }, ...a.credits.packages.map((p) => el("div", { class: "item" }, el("span", {}, p.name), el("span", { class: "tag right" }, p.licence)))),
        a.credits.separate && el("p", { class: "small" }, t("about_separate", { s: a.credits.separate }))),
      el("div", { class: "card" }, el("h3", {}, t("about_author_title")), el("p", { class: "small" }, t("about_author"))),   // W5: who made it
      a.source && el("div", { class: "card" }, el("h3", {}, t("about_source")), el("p", { class: "small" }, t("about_source_hint")),   // W5: the source, offered to everyone Yusri is served to
        el("a", { href: a.source, target: "_blank", rel: "noopener" }, el("button", { class: "secondary wide", type: "button" }, t("about_source_open")))),
      el("div", { class: "card" }, el("h3", {}, t("about_docs")), el("p", { class: "small" }, t("about_docs_hint")),
        el("a", { href: a.docs, target: "_blank", rel: "noopener" }, el("button", { class: "secondary wide", type: "button" }, t("about_docs_open")))),
      el("div", { class: "card" }, el("p", { class: "small" }, t("about_private")), person && el("button", { class: "secondary wide", onclick: () => askHelp("general", t("askq_general")) }, icon("spark"), t("about_can"))));
  } catch (e) { problem(e); }
}
export async function viewShoppingSettings() {
  page("shopping_set");
  try {
    const shop = await api("/api/settings/shopping");
    const saveShop = async () => { try { await api("/api/settings/shopping", { method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify({ days: shop.days, buffer_days: shop.buffer_days, method: shop.method }) }); toast(t("days_saved")); } catch (e) { problem(e); } };
    const dayBox = el("div", { class: "row wrap day-chips" }), example = el("p", { class: "small" });
    const methodBox = el("div", {}), reserveCard = el("div", { class: "card" });
    const reserves = [0, 0.5, 1, 1.5, 2, 3, 5, 7].includes(shop.buffer_days) ? [0, 0.5, 1, 1.5, 2, 3, 5, 7] : [0, 0.5, 1, 1.5, 2, 3, 5, 7, shop.buffer_days].sort((x, y) => x - y);
    const reserveName = (n) => n === 0 ? t("reserve_none") : n === 0.5 ? t("reserve_half") : n === 1 ? t("reserve_one") : t("reserve_n", { n: String(n).replace(".", decimalMark()) });
    const draw = () => {
      dayBox.replaceChildren(...[0, 1, 2, 3, 4, 5, 6].map((n) => el("button", { type: "button", class: "chip" + (shop.days.includes(n) ? " on" : ""), "aria-pressed": String(shop.days.includes(n)), "aria-label": t("day_" + n),
        onclick: () => {
          if (shop.days.includes(n) && shop.days.length === 1) return toast(t("shop_one_day"));  // without a shopping day there is nothing to plan for
          shop.days = shop.days.includes(n) ? shop.days.filter((d) => d !== n) : [...shop.days, n].sort((x, y) => x - y);
          draw(); saveShop();
        } }, shortDay(n))));
      example.textContent = shop.method === "sure" ? t("shop_example_sure", { days: shop.days.map((d) => t("day_" + d)).join(", ") })
        : t(shop.buffer_days ? "shop_example" : "shop_example_none", { days: shop.days.map((d) => t("day_" + d)).join(", "), r: reserveName(shop.buffer_days) });
      // ML4: a fixed reserve for everything, or as much as each product needs to last, from how steady its use is
      methodBox.replaceChildren(...["reserve", "sure"].map((m) => el("label", { class: "tick mk-opt" },
        el("input", { type: "radio", name: "shop-method", checked: shop.method === m, onchange: () => { shop.method = m; draw(); saveShop(); } }),
        el("span", {}, t("shop_method_" + m), el("span", { class: "tag block" }, t("shop_method_" + m + "_hint"))))));
      reserveCard.hidden = shop.method === "sure";
    };
    draw();
    subPage("set_shopping",
      el("div", { class: "card" }, el("h3", {}, t("shop_days")), el("p", { class: "small" }, t("shop_days_hint")), dayBox),
      el("div", { class: "card" }, el("h3", {}, t("shop_method")), methodBox),
      (reserveCard.append(el("h3", {}, t("shop_reserve")), el("p", { class: "small" }, t("shop_reserve_hint")),
        el("select", { "aria-label": t("shop_reserve"), onchange: (e) => { shop.buffer_days = +e.target.value; draw(); saveShop(); } }, reserves.map((n) => el("option", { value: n, selected: n === shop.buffer_days }, reserveName(n))))), reserveCard),
      el("div", { class: "card" }, el("h3", {}, t("shop_means")), example));
  } catch (e) { problem(e); }
}
export async function viewDepositSettings() {
  page("deposit");
  try {
    const d = await api("/api/settings/deposit");
    const saveDeposit = async () => { try { Object.assign(d, await putJson("/api/settings/deposit", d)); toast(t("deposit_saved")); } catch (e) { problem(e); } };
    subPage("set_deposit", el("div", { class: "card" }, el("p", { class: "small" }, t("deposit_hint")),
      field(t("deposit_words"), { value: d.words.join(", "), maxlength: 400, onchange: saveDeposit }, (v) => { d.words = v.split(",").map((w) => w.trim()).filter(Boolean); }),  // saved on leaving the box (#2)
      el("label", { class: "tick", style: "margin-top:14px" }, el("input", { type: "checkbox", checked: d.count, onchange: (e) => { d.count = e.target.checked; saveDeposit(); } }), t("deposit_count")),
      el("p", { class: "small" }, t("deposit_count_hint"))));
  } catch (e) { problem(e); }
}
export async function viewReminderSettings() {
  page("reminders");
  try {
    const days = await api("/api/settings/warning-days");
    subPage("reminders", el("div", { class: "card" }, el("p", { class: "small" }, t("reminder_days")),
      el("div", { class: "grid3" }, Object.keys(days).map((c) => el("label", {}, catName(c), el("input", { value: days[c], inputmode: "numeric", onchange: async (e) => {
        const n = parseInt(e.target.value, 10);
        if (!(n >= 0 && n <= 365)) { e.target.value = days[c]; return; }
        days[c] = n;
        try { await api("/api/settings/warning-days", { method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify(days) }); toast(t("days_saved")); } catch (err) { problem(err); }
      } }))))));
  } catch (e) { problem(e); }
}
