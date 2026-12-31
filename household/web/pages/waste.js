// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The waste page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { drawChrome, lives, page, loadFailed } from "../chrome.js";
import { $, counted, aiJob, api, el, icon, keepPlace, lang, post, problem, putJson, setTab, show, sure, t, tab, toast, slotOf, emptyState, plusMenu, rowMenu, rowOpen } from "../core.js";
import { dateControl } from "../date-picker.js";
import { alertSelect, people, personSelect, setPeople } from "./calendar.js";
import { binDot, binName, byMonth, setWastePast, wastePast, weekdayDate } from "./kids.js";
import { childMay, viewMore } from "./models.js";
import { field, fileButton, save, shrink } from "./scan.js";
import { stay } from "./stock.js";
import { markChanged } from "../unsaved.js";

const CALENDAR_FILES = "application/pdf,image/*";
export async function viewWaste() {
  page("waste");
  setTab("waste"); drawChrome(); lives(viewWaste);
  try {
    const [w, family] = await Promise.all([api(`/api/waste${wastePast ? "?all=true" : ""}`), api("/api/people")]), bins = w.settings.bins, find = (k) => bins.find((b) => b.key === k);
    setPeople(family);
    const may = childMay("bins", "change");  // someone who may only look sees no button that would be refused
    const remove = async (p) => {
      if (!(await sure(t("waste_remove_q"), { yes: t("remove"), danger: true }))) return;
      try { await api(`/api/waste/pickups/${p.id}?language=${lang}`, { method: "DELETE" }); await stay(viewWaste); } catch (e) { problem(e); }
    };
    const line = (p) => { const b = find(p.bin);
      return el("div", { class: "kid-row" },
        rowOpen("grow", may && (() => pickupForm(w, p)), el("span", { class: "bold" }, binDot(b?.color), binName(b)),
          el("span", { class: "tag" }, weekdayDate(p.day), b && !b.on ? " · " + t("waste_no_remind") : "")),
        may && rowMenu(`${binName(b)}, ${weekdayDate(p.day)}`, [["edit", t("edit"), () => pickupForm(w, p)], ["trash", t("remove"), () => remove(p), true]])); };
    // The dates first (UX-43): once there are any, reading a calendar and adding by hand stand behind the + beside the first month.
    const [first, ...months] = byMonth(w.pickups, line);
    const tools = may && el("div", { class: "row list-tools" }, el("button", { class: "secondary add-btn", type: "button", "aria-label": t("waste_settings"), title: t("waste_settings"), onclick: () => wasteSettings(w) }, icon("settings")),
      plusMenu("add", [["file", t("waste_read"), (f) => readWaste(w, f), false, CALENDAR_FILES], ["plus", t("waste_add"), () => pickupForm(w, null)]]));
    show(el("button", { class: "link", onclick: viewMore }, icon("back"), t("more")), el("h2", {}, t("waste")),
      w.pickups.length ? [el("div", { class: "row between list-top" }, first, tools), ...months] : [emptyState("bin", t("waste_none")),
        may && fileButton("primary wide", t("waste_read"), { look: "file", accept: CALENDAR_FILES, onfile: (f) => readWaste(w, f), needsAi: true }),
        may && el("div", { class: "quick two" }, el("button", { class: "secondary", onclick: () => pickupForm(w, null) }, icon("plus"), t("waste_add_btn")),
          el("button", { class: "secondary", onclick: () => wasteSettings(w) }, icon("bin"), t("waste_settings_btn")))],
      el("button", { class: "link", onclick: () => { setWastePast(!wastePast); viewWaste(); } }, t(wastePast ? "waste_coming" : "waste_past")));
  } catch (e) { loadFailed(e, { title: t("waste"), again: viewWaste }); }
}
function binSelect(bins, value, onvalue) {
  return el("select", { "aria-label": t("waste_bin"), onchange: (e) => onvalue(e.target.value || null) },
    !value && el("option", { value: "", selected: true }, "?"), bins.map((b) => el("option", { value: b.key, selected: b.key === value }, binName(b))));
}
function pickupForm(w, p) {
  const bins = w.settings.bins, d = { day: p?.day || "", bin: p?.bin || (bins.find((b) => b.on) || bins[0]).key };
  const y = window.scrollY, back = async () => { await viewWaste(); window.scrollTo(0, y); };
  const save = async (e) => {
    e.preventDefault();
    if (!d.day || !d.bin) { toast(t("fill_required")); return; }
    try {
      if (p) await putJson(`/api/waste/pickups/${p.id}?language=${lang}`, d);
      else await post("/api/waste/pickups", { rows: [d], source: "hand", language: lang });
      back();
    } catch (err) { problem(err); }
  };
  show(el("button", { class: "link", onclick: back }, icon("back"), t("waste")), el("h2", {}, t(p ? "waste_edit" : "waste_add")),
    el("form", { class: "card", "data-keep": "", onsubmit: save },
      field(t("waste_day"), { type: "date", value: d.day, required: true }, (v) => { d.day = v; }),
      el("label", {}, t("waste_bin"), binSelect(bins, d.bin, (v) => { d.bin = v; })),
      el("button", { class: "primary wide" }, t("save"))));
}
function wasteSettings(w) {
  const s = structuredClone(w.settings);
  s.person_ids = s.person_ids?.length ? s.person_ids : s.person_id ? [s.person_id] : [];
  s.person_id = null;
  const [alertBox, , alertValue] = alertSelect(s, () => null);  // one phone alert for every bin day, a whole-day entry
  const list = el("div");
  // Adding or removing a bin draws them all again: keepPlace gives the focus and the caret back to the name box.
  const drawBins = () => keepPlace(list, () => list.replaceChildren(...s.bins.map((b, i) => el("div", { class: "bin-edit" },
    el("input", { type: "checkbox", checked: !!b.on, "aria-label": t("waste_remind"), title: t("waste_remind"), onchange: (e) => { b.on = e.target.checked; } }),
    el("input", { value: binName(b), maxlength: 40, "aria-label": t("waste_bin_name"), oninput: (e) => {
      const v = e.target.value; if (slotOf(lang) === "de") { if (b.name_en === b.name_de) b.name_en = v; b.name_de = v; } else { if (b.name_de === b.name_en) b.name_de = v; b.name_en = v; } } }),
    el("input", { type: "color", value: b.color, "aria-label": t("waste_bin_color"), oninput: (e) => { b.color = e.target.value; } }),
    s.bins.length > 1 && el("button", { type: "button", class: "mini", "aria-label": t("remove"), title: t("remove"), onclick: () => { s.bins.splice(i, 1); drawBins(); } }, icon("x"))))));
  drawBins();
  const provider = async (e) => {
    const p = e.target.value;
    if (await sure(t("waste_provider_q"), { yes: t("waste_provider_yes") })) {
      const on = new Map(s.bins.map((b) => [b.key, b.on]));
      s.bins = w.presets[p].map((b) => ({ ...b, on: on.has(b.key) ? on.get(b.key) : true }));
      drawBins();
    }
    s.provider = p;
  };
  const save = async (e) => {
    e.preventDefault();
    if (s.bins.some((b) => !b.name_de.trim() || !b.name_en.trim())) { toast(t("fill_required")); return; }
    s.alert = alertValue();
    try { await putJson(`/api/settings/waste?language=${lang}`, s); toast(t("saved")); viewWaste(); } catch (err) { problem(err); }
  };
  show(el("button", { class: "link", onclick: viewWaste }, icon("back"), t("waste")), el("h2", {}, t("waste_settings")),
    el("form", { class: "card", "data-keep": "", onsubmit: save },
      el("label", {}, t("waste_provider"), el("select", { onchange: provider }, Object.entries(w.providers).map(([k, name]) => el("option", { value: k, selected: k === s.provider }, name || t("waste_other"))))),
      personSelect(s.person_ids, (ids) => { s.person_ids = ids; }, "waste_who", "waste_who_hint"),
      alertBox,
      el("h3", {}, t("waste_bins")), el("p", { class: "small" }, t("waste_bins_hint")), list,
      el("button", { type: "button", class: "secondary", onclick: () => { s.bins.push({ key: "b" + Date.now().toString(36), name_de: t("waste_bin_new"), name_en: t("waste_bin_new"), color: "#888888", on: true }); drawBins(); } }, icon("plus"), t("waste_bin_add")),
      el("button", { class: "primary wide" }, t("save"))));
}
async function readWaste(w, file) {
  const job = aiJob({ text: t("reading_calendar") });
  show(el("div", { class: "busy", role: "status" }, el("div", { class: "spin" }), job.line, el("div", { class: "small" }, t("waste_reading_hint"))));
  const form = new FormData();
  const pdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name || "");
  form.append("file", pdf ? file : await shrink(file), file.name || "calendar.jpg");
  try { reviewWaste(w, await api("/api/waste/read", { method: "POST", body: form, headers: job.headers }), pdf ? file : null); } catch (e) { problem(e); viewWaste(); }
}
// Every row is only offered. Code's rows start ticked; a colour or bin Yusri doesn't know, or a day only the AI saw,
// starts unticked. Changes here redraw only this list, so the page doesn't jump.
function reviewWaste(w, res, file) {
  const bins = w.settings.bins, find = (k) => bins.find((b) => b.key === k);
  const rows = res.rows.map((r) => ({ ...r, use: !!r.bin && r.flag !== "unknown_bin" }));
  let replace = w.pickups.length > 0;
  const box = el("div", { "data-keep": "" }), status = el("p", { class: "small" });
  const line = (r) => el("div", { class: "kid-row" + (r.use ? "" : " off") },
    el("input", { type: "checkbox", checked: r.use, "aria-label": t("waste_save"), onchange: (e) => { r.use = e.target.checked; e.target.closest(".kid-row").classList.toggle("off", !r.use); } }),
    el("div", { class: "grow" },
      el("div", { class: "waste-edit" }, binDot(r.bin ? find(r.bin)?.color : r.color),
        dateControl({ value: r.day || "", "aria-label": t("waste_day"), onchange: (e) => { r.day = e.target.value; } }),
        binSelect(bins, r.bin, (v) => { r.bin = v; if (v) { r.use = true; draw(); } })),
      r.bin && !find(r.bin)?.on && el("div", { class: "tag" }, t("waste_no_remind")),
      r.flag && el("div", { class: "tag expired" }, t("waste_flag_" + r.flag, { x: r.said || "" })),
      r.ai === "missed" && el("div", { class: "tag soon" }, t("waste_ai_missed")),
      r.ai === "extra" && el("div", { class: "tag soon" }, t("waste_ai_extra"))));
  const draw = () => { const y = window.scrollY; box.replaceChildren(...byMonth(rows, line)); window.scrollTo(0, y); };
  const check = async (e) => {
    const button = e.currentTarget; button.disabled = true; status.textContent = t("waste_checking");
    const form = new FormData(); form.append("file", file, file.name || "calendar.pdf");
    try {
      const c = await api("/api/waste/check", { method: "POST", body: form }), missed = new Set(c.missed), agree = new Set(c.agree);
      rows.forEach((r) => { const k = `${r.day}|${r.bin}`; r.ai = missed.has(k) ? "missed" : agree.has(k) ? "agree" : r.ai; });
      c.extra.forEach((x) => { if (!rows.some((r) => r.day === x.day && r.bin === x.bin)) rows.push({ ...x, use: false, ai: "extra" }); });
      rows.sort((a, b) => (a.day || "9").localeCompare(b.day || "9"));
      status.textContent = t("waste_checked", { a: c.agree.length, n: c.agree.length + c.missed.length });
      draw();
    } catch (err) { status.textContent = ""; button.disabled = false; problem(err); }
  };
  const save = async () => {
    const chosen = rows.filter((r) => r.use);
    if (chosen.some((r) => !r.bin || !r.day)) { toast(t("err_unknown_bin")); return; }
    try {
      const r = await post("/api/waste/pickups", { rows: chosen.map(({ day, bin }) => ({ day, bin })), source: res.method === "pdf" ? "pdf" : "photo", replace, language: lang });
      toast(t("waste_saved", { n: r.added })); viewWaste();
    } catch (err) { problem(err); }
  };
  const counts = bins.map((b) => [b, rows.filter((r) => r.bin === b.key).length]).filter(([, n]) => n);
  draw();
  show(el("button", { class: "link", onclick: viewWaste }, icon("back"), t("waste")), el("h2", {}, counted("waste_found", rows.length)),
    el("p", { class: "small" }, t(res.method === "pdf" ? "waste_by_code" : "waste_by_ai"), " ", counts.map(([b, n]) => `${binName(b)} ${n}`).join(" · ")),
    el("p", { class: "small" }, t("waste_review_hint", { b: bins.filter((b) => b.on).map(binName).join(", ") || "–" })),
    file && el("button", { class: "secondary wide", onclick: check }, icon("cpu"), t("waste_check")), status,
    box,
    el("button", { class: "secondary", onclick: () => { rows.push({ day: "", bin: (bins.find((b) => b.on) || bins[0]).key, use: true }); draw(); } }, icon("plus"), t("waste_add_row")),
    w.pickups.length > 0 && el("label", { class: "tick" }, el("input", { type: "checkbox", checked: replace, onchange: (e) => { replace = e.target.checked; } }), t("waste_replace")),
    el("div", { class: "row gap" }, el("button", { class: "secondary grow", "data-leaves": "", onclick: viewWaste }, t("cancel")), el("button", { class: "primary grow", "data-saves": "", onclick: save }, t("waste_save"))));
  markChanged();  // the reading took a while, and nothing of it is saved yet
}

