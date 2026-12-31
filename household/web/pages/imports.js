// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Import a plan (F1, F2, F3): a file the family brings, a phone calendar's export, a PDF or a photo becomes rows, every row is shown with the line it came from and a
// choice (Event, Task, Reminder, Routine, Both, Skip) for whom, and only Save saves, all at once.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { go, page, loadFailed } from "../chrome.js";
import { $, aiJob, api, el, icon, lang, niceDate, person, post, problem, show, t, toast } from "../core.js";
import { dateControl } from "../date-picker.js";
import { TEXT } from "../i18n/en.js";
import { calSource, people, personSelect, setCalSource } from "./calendar.js";
import { pick } from "./home.js";
import { fileButton, save, shrink } from "./scan.js";
import { timeField } from "../time-picker.js";
import { markChanged } from "../unsaved.js";

const IMPORT_CHOICES = ["event", "task", "reminder", "routine", "both", "skip"];
let importBack = null, importBackLabel = null, importPerson = null;

// The start: a name for the plan, for whom (one or more people, as for an event), and the file. From a child's page the child is already chosen.
export async function viewImports(opts = {}) {
  page("imports");
  if (opts.back) { importBack = opts.back; importBackLabel = opts.backLabel || null; }
  if ("person_id" in opts) importPerson = opts.person_id;
  const back = importBack || (() => go("calendar"));
  try {
    const [sources, family] = await Promise.all([api("/api/imports/sources"), api("/api/people")]);
    const name = el("input", { list: "import-sources", maxlength: 80, placeholder: t("imp_name_place"), "aria-label": t("imp_name") });
    let ids = importPerson != null ? [importPerson] : [];
    const whoChips = () => personSelect(ids, (v) => { ids = v; }, "for_whom", "imp_for_hint", family);
    const who = el("div", {}, whoChips());
    const known = sources.map((s) => el("option", { value: s.name }));
    // a plan imported before offers the same people again
    name.oninput = () => { const s = sources.find((x) => x.name.toLowerCase() === name.value.trim().toLowerCase()); if (s && s.person_ids.length) { ids = [...s.person_ids]; who.replaceChildren(whoChips()); } };
    const pastYear = el("input", { type: "checkbox" });
    const pick = (files) => {
      if (!name.value.trim()) { toast(t("imp_need_name")); name.focus(); return; }
      const documents = files.filter(isDocument);
      if (documents.length && files.length > 1) { toast(t("imp_one_document")); return; }
      if (documents.length) readDocument(files[0], name.value.trim(), ids);
      else readImport(files, name.value.trim(), ids, pastYear.checked);
    };
    const phone = el("details", { class: "imp-phone" }, el("summary", { class: "bold" }, t("imp_phone")),
      ...["google", "android", "iphone", "outlook"].map((k) => el("p", { class: "small" }, el("span", { class: "bold block" }, t("imp_phone_" + k + "_name")), t("imp_phone_" + k))),
      el("p", { class: "small" }, t("imp_phone_after")));
    show(el("button", { class: "link", onclick: back }, icon("back"), importBackLabel || t("calendar")), el("h2", {}, t("imp_title")),
      opts.shared && el("div", { class: "card" }, el("p", { class: "bold" }, t("share_got", { f: opts.shared.map((f) => f.name).join(", ") })),
        el("p", { class: "small" }, t("share_name_first")), el("button", { class: "primary wide", onclick: () => pick(opts.shared) }, t("share_use"))),
      el("div", { class: "card", "data-keep": "" },
        el("label", {}, t("imp_name"), name), el("datalist", { id: "import-sources" }, ...known),
        who,
        el("label", { class: "row gap imp-check" }, pastYear, el("span", {}, t("imp_past_year"))),
        fileButton("primary wide", t("imp_choose"), { look: "file", multiple: true, accept: ".csv,.tsv,.txt,.ics,.zip,.pdf,text/csv,text/calendar,application/zip,application/pdf,image/*", onfile: pick }),
        el("p", { class: "small" }, t("imp_kinds")), phone),
      sources.length > 0 && el("div", { class: "card" }, el("h3", {}, t("imp_known")),
        ...sources.map((s) => el("div", { class: "item" }, el("span", { class: "grow" }, el("span", { class: "bold block" }, s.name),
          el("span", { class: "tag block" }, t("imp_rows", { n: s.rows }))),
          el("button", { class: "secondary", onclick: () => { setCalSource(s.id); go("calendar"); } }, t("imp_show"))))));
  } catch (e) { loadFailed(e, { title: t("imp_title"), again: () => viewImports(opts), back: el("button", { class: "link", onclick: back }, icon("back"), importBackLabel || t("calendar")) }); }
}

async function readImport(files, source, personIds, pastYear) {
  show(el("div", { class: "busy", role: "status" }, el("div", { class: "spin" }), el("div", { class: "bold" }, t("imp_reading"))));
  const form = new FormData();
  files.forEach((file) => form.append("file", file, file.name || "plan"));
  form.append("source", source);
  if (pastYear) form.append("past", "year");
  try {
    const r = await api("/api/imports/read", { method: "POST", body: form });
    const people = await api("/api/people");
    drawImport({ ...r, name: source, person_ids: personIds, people, remove: new Set(r.gone.map((g) => g.id)) });
  } catch (e) { problem(e); viewImports(); }
}

const isDocument = (file) => /\.(pdf|jpe?g|png|heic|heif|webp)$/i.test(file.name || "") || /^(application\/pdf|image\/)/.test(file.type || "");

// A PDF or a photo, one page at a time, so the family sees how far it is: code finds the dates, the AI makes the rows.
async function readDocument(file, source, personIds) {
  const job = aiJob({ quiet: true });  // one ticket for the whole document: its pages wait in the line of AI jobs as one
  const busy = (text) => show(el("div", { class: "busy", role: "status" }, el("div", { class: "spin" }), el("div", { class: "bold" }, text), job.line));
  busy(t("imp_reading"));
  const pdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name || "");
  const body = pdf ? file : await shrink(file, 2400);
  const send = (url, extra = {}) => {
    const form = new FormData();
    form.append("file", body, file.name || (pdf ? "plan.pdf" : "plan.jpg"));
    Object.entries(extra).forEach(([k, v]) => form.append(k, v));
    return api(url, { method: "POST", body: form, headers: job.headers });
  };
  try {
    const info = await send("/api/imports/pages");
    let rows = [];
    const methods = new Set();
    for (let i = 0; i < info.pages; i++) {
      busy(info.pages > 1 ? t("imp_page_of", { n: i + 1, m: info.pages }) : t("imp_reading"));
      const r = await send("/api/imports/page", { page: i });
      rows = rows.concat(r.rows);
      methods.add(r.method);
    }
    const r = await post("/api/imports/review", { source, rows, info: { pages: info.pages } });
    const people = await api("/api/people");
    drawImport({ ...r, name: source, person_ids: personIds, people, remove: new Set(r.gone.map((g) => g.id)), methods: [...methods] });
  } catch (e) { problem(e); viewImports(); }
}

// The review: one card per row, the line from the file beside it, and nothing saved until Save.
function drawImport(state) {
  page("imports");
  const { rows, gone, people } = state;
  const kinds = [...new Set(rows.map((r) => r.kind))];
  // Who a row is for: the plan's people unless this row was given its own. Shown as names; the pencil opens the chips.
  const idsOf = (r) => r.person_ids ?? state.person_ids;
  const names = (ids) => ids.length ? people.filter((p) => ids.includes(p.id)).map((p) => p.name).join(", ") : t("everyone");
  const whoRow = (r) => {
    const box = el("div", { class: "imp-who" });
    const closed = () => box.replaceChildren(el("button", { type: "button", class: "link imp-who-link", "aria-label": t("imp_for_change") },
      t("imp_for", { w: names(idsOf(r)) }), " ", icon("edit")));
    box.onclick = (e) => { if (e.target.closest(".imp-who-link")) box.replaceChildren(personSelect(idsOf(r), (v) => { r.person_ids = v; }, "for_whom", "imp_for_row_hint", people)); };
    closed();
    return box;
  };
  const choiceSel = (value, onchange, label) => el("select", { "aria-label": label || t("imp_as"), onchange: (e) => onchange(e.target.value) },
    value === "" && el("option", { value: "", selected: true }, t("imp_as_keep")),
    ...IMPORT_CHOICES.map((c) => el("option", { value: c, selected: c === value }, t("imp_c_" + c))));
  const preset = (r) => (r.flags.includes("no_date") ? "skip" : state.presets[r.kind].choice);
  const counts = ["new", "changed", "same"].map((s) => [s, rows.filter((r) => r.status === s).length]).filter(([, n]) => n);
  const info = state.info || {};
  const leftOut = [info.past > 0 && t("imp_past", { n: info.past }), info.twice > 0 && t("imp_twice", { n: info.twice }),
    info.unread > 0 && t("imp_unread_files", { n: info.unread })].filter(Boolean);
  const rowCard = (r) => {
    const lead = el("label", { class: "imp-lead", hidden: !["reminder", "both"].includes(r.choice) }, t("imp_lead"),
      el("input", { type: "number", min: 0, max: 90, value: r.lead, inputmode: "numeric", oninput: (e) => { r.lead = Math.max(0, Math.min(90, +e.target.value || 0)); } }));
    const card = el("div", { class: "card imp-row" + (r.choice === "skip" ? " imp-skip" : ""), "data-kind": r.kind },
      el("div", { class: "row between wrap" },
        el("span", { class: "badge" + (r.status === "new" ? " on" : r.status === "changed" ? " warn" : "") }, t("imp_s_" + r.status)),
        el("span", { class: "tag" }, t("imp_k_" + r.kind)), r.flags.includes("no_date") && el("span", { class: "badge bad" }, t("imp_no_date")),
        r.flags.includes("repeat_unread") && el("span", { class: "badge warn" }, t("imp_repeat_unread")),
        r.flags.includes("repeat_dates") && el("span", { class: "badge" }, t("imp_repeat_dates")),
        r.flags.includes("not_in_file") && el("span", { class: "badge bad" }, t("imp_not_in_file")),
        r.flags.includes("wrong_weekday") && el("span", { class: "badge warn" }, t("imp_wrong_weekday")),
        r.flags.includes("only_code") && el("span", { class: "badge warn" }, t("imp_only_code")),
        r.flags.includes("end_from_code") && el("span", { class: "badge" }, t("imp_end_from_code")),
        r.flags.includes("photo") && el("span", { class: "badge warn" }, t("imp_photo"))),
      r.repeat !== "none" && el("p", { class: "small" }, t("imp_repeats_" + r.repeat) + (r.until ? " · " + t("imp_until") + " " + niceDate(r.until) : "")),
      el("p", { class: "small imp-source" }, r.source_text),
      el("label", {}, t("imp_what"), el("input", { value: r.title, maxlength: 200, oninput: (e) => { r.title = e.target.value; } })),
      el("div", { class: "row wrap gap" },
        el("label", { class: "grow" }, t("imp_on"), dateControl({ value: r.starts_on || "", "aria-label": t("imp_on"), onchange: (e) => { r.starts_on = e.target.value || null; } })),
        r.ends_on && el("label", { class: "grow" }, t("imp_until"), dateControl({ value: r.ends_on || "", "aria-label": t("imp_until"), onchange: (e) => { r.ends_on = e.target.value || null; } })),
        r.start_time && timeField(t("imp_time"), {class:"grow", value:r.start_time, onchange:(e) => { r.start_time = e.target.value || null; }})),
      el("label", {}, t("imp_as"), choiceSel(r.choice, (v) => { r.choice = v; lead.hidden = !["reminder", "both"].includes(v); card.classList.toggle("imp-skip", v === "skip"); })),
      whoRow(r), lead);
    return card;
  };
  const list = el("div", { "data-keep": "" }, ...rows.map(rowCard));
  // One kind at once: its choice, and for a reminder how many days before. Saved with the source for next time.
  const forAll = kinds.map((k) => {
    const ofKind = () => rows.filter((r) => r.kind === k && r.status !== "same");
    const lead = el("label", { class: "imp-kind-lead", hidden: !["reminder", "both"].includes(state.presets[k].choice) }, el("span", {}, t("imp_lead")),
      el("input", { type: "number", min: 0, max: 90, value: state.presets[k].lead, inputmode: "numeric",
        onchange: (e) => { const n = Math.max(0, Math.min(90, +e.target.value || 0)); state.presets[k].lead = n; ofKind().forEach((r) => { r.lead = n; }); list.replaceChildren(...rows.map(rowCard)); } }));
    return el("div", { class: "imp-kind" }, el("span", {}, t("imp_k_" + k)),
      choiceSel(state.presets[k].choice, (v) => {
        state.presets[k].choice = v;
        lead.hidden = !["reminder", "both"].includes(v);
        ofKind().forEach((r) => { r.choice = v; });
        list.replaceChildren(...rows.map(rowCard));
      }, t("imp_all_kind", { k: t("imp_k_" + k) })), lead);
  });
  // From a phone export with several calendars: a person and a choice for each calendar at once.
  const calendars = (info.calendars || []).length > 1 ? el("div", { class: "card" }, el("h3", {}, t("imp_calendars")),
    ...info.calendars.map((k) => {
      const mine = rows.filter((r) => r.calendar === k.name);
      return el("div", { class: "imp-cal" }, el("div", { class: "row between" }, el("span", { class: "bold" }, k.name), el("span", { class: "tag" }, t("imp_rows", { n: k.rows }))),
        el("div", { class: "row wrap gap" },
          personSelect(state.person_ids, (v) => { mine.forEach((r) => { r.person_ids = v; }); list.replaceChildren(...rows.map(rowCard)); }, "for_whom", "imp_for_cal_hint", people),
          el("label", { class: "grow" }, t("imp_as"), choiceSel("", (v) => { mine.filter((r) => r.status !== "same").forEach((r) => { r.choice = v || preset(r); }); list.replaceChildren(...rows.map(rowCard)); },
            t("imp_cal_as", { k: k.name })))));
    })) : null;
  const save = async () => {
    const sent = rows.filter((r) => r.status !== "same" || r.choice !== "skip");
    const body = { source: state.name, person_ids: state.person_ids, by: person?.id ?? null, language: lang,
      rows: sent.map((r) => ({ ...r, person_id: null, person_ids: r.person_ids ?? null })),
      remove: [...state.remove], presets: Object.fromEntries(kinds.map((k) => [k, state.presets[k]])) };
    try {
      const done = await post("/api/imports/save", body);
      toast(t("imp_saved", { e: done.events, t: done.tasks, r: done.routines, x: done.removed }));
      setCalSource(done.source_id); go("calendar");
    } catch (e) {
      const bad = /^row_(\d+)_(.+)$/.exec(e.message);  // one row can't be saved: say which and why, nothing was saved
      if (!bad) return problem(e);
      const why = TEXT[lang]["imp_bad_" + bad[2]] ? t("imp_bad_" + bad[2]) : t("imp_bad_other");
      toast(t("imp_bad_row", { r: sent[+bad[1]]?.title || "?", why }));
    }
  };
  show(el("button", { class: "link", onclick: () => viewImports() }, icon("back"), t("imp_title")), el("h2", {}, state.name),
    el("p", { class: "small" }, [...counts.map(([s, n]) => t("imp_count_" + s, { n })), t("imp_for", { w: names(state.person_ids) })].join(" · ")),
    leftOut.length > 0 && el("p", { class: "small" }, leftOut.join(" ")),
    ...(state.methods || []).map((m) => el("p", { class: "small" }, icon("info"), " ", t("imp_method_" + m))),
    calendars,
    el("div", { class: "card", "data-keep": "" }, el("h3", {}, t("imp_choose_all")), el("div", { class: "imp-kinds" }, ...forAll)),
    list,
    gone.length > 0 && el("div", { class: "card" }, el("h3", {}, t("imp_gone")), el("p", { class: "small" }, t("imp_gone_hint")),
      ...gone.map((g) => el("label", { class: "item" }, el("input", { type: "checkbox", checked: state.remove.has(g.id),
        onchange: (e) => { if (e.target.checked) state.remove.add(g.id); else state.remove.delete(g.id); } }),
      el("span", { class: "grow" }, `${g.starts_on ? niceDate(g.starts_on) + " · " : ""}${g.title}`)))),
    el("div", { class: "bar stick" }, el("button", { class: "primary wide", "data-saves": "", onclick: save }, t("imp_save"))));
  if (state.methods) markChanged();  // read page by page from a PDF or a photo, not saved yet
}
