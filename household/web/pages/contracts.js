// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Contracts, papers and warranties (C1–C7), and what only they use.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { backToMore, lives, page, loadFailed } from "../chrome.js";
import { $, counted, api, el, euros, filterBar, icon, modal, money, niceDate, oneSeparator, person, pinLink, post, problem, putJson, show, soon, sure, t, toCents, toast, emptyState, plusMenu } from "../core.js";
import { dateControl } from "../date-picker.js";
import { dayName, fromIso, isoDay, locale, nameOf, people, personSelectOne, plusDays, setPeople } from "./calendar.js";
import { backLink, backTo, isAdmin, childMay } from "./models.js";
import { openReceipt } from "./purchases.js";
import { allFilled, field, fileButton, scan, shrink } from "./scan.js";
import { markChanged } from "../unsaved.js";

// What the family pays regularly, until when, and whether it was cancelled. Yusri keeps only what the family typed or
// confirmed; the server works out the last day to cancel from it. No legal rules, no advice, no letters (the house rules).
// A child never sees this page (pin.CHILD_NEVER, pageAllowed).
const SCAN_FILES = "image/*,application/pdf";
const conFilter = { kind: "", person: "", status: "current", soon: "" };
let conSearch = "";
const CON_CATEGORIES = { contract: ["subscription", "phone", "energy", "insurance", "health", "other"], paper: ["id_card", "passport", "licence", "residence", "car_check", "other"], warranty: ["other"] };
const conCat = (i) => t(`con_cat_${i.kind}_${i.category}`);
const conSoon = (iso) => iso && iso <= plusDays(isoDay(new Date()), 30);
const conRhythm = (n) => t({ 1: "con_every_1", 3: "con_every_3", 6: "con_every_6", 12: "con_every_12" }[n]);
const conPrice = (i) => (i.price_cents == null ? null : `${money(i.price_cents)} ${conRhythm(i.every_months)}`);
const conNotice = (i) => (i.notice_unit ? counted("con_notice_" + i.notice_unit, i.notice_count) : null);
const conMonths = (n) => counted("con_months", n);
function conRight(i) {
  const today = isoDay(new Date());
  if (i.status === "ended") return el("span", { class: "small" }, t("con_ended"));
  if (i.status === "cancelled") return el("span", { class: "small", style: "white-space:nowrap" }, i.ends_on ? t("con_until", { d: shortDate(i.ends_on) }) : t("con_cancelled"));
  if (i.kind !== "contract") return el("span", { class: i.expires_on < today ? "expired" : i.remind_on && i.remind_on <= today ? "soon" : "small", style: "white-space:nowrap" }, t("con_expires_short", { d: shortDate(i.expires_on) }));
  if (i.cancel_by) return el("span", { class: conSoon(i.cancel_by) ? "expired" : "small", style: "white-space:nowrap" }, t("con_until", { d: shortDate(i.cancel_by) }));
  return el("span", { class: "tag", style: "white-space:nowrap" }, t("con_no_date"));
}
const shortDate = (iso) => fromIso(iso).toLocaleDateString(locale(), { day: "2-digit", month: "2-digit", ...(iso.slice(0, 4) === String(new Date().getFullYear()) ? {} : { year: "numeric" }) });
function conMeta(i) {
  const who = i.person_id ? nameOf(i.person_id) : t("everyone");
  if (i.status === "cancelled") return [t(i.confirmed ? "con_cancelled_ok" : "con_cancelled_wait"), who].join(" · ");
  if (i.kind === "contract") return [conPrice(i) || conCat(i), who].join(" · ");
  return [i.kind === "warranty" ? t("con_kind_warranty") : conCat(i), who].join(" · ");
}
export async function viewContracts() {
  page("contracts");
  lives(viewContracts);
  try {
    const [data, family] = await Promise.all([api("/api/contracts"), api("/api/people")]);
    setPeople(family);
    const today = isoDay(new Date()), q = conSearch.trim().toLowerCase();
    const shownItems = data.items.filter((i) => (!conFilter.kind || i.kind === conFilter.kind) && (!conFilter.person || String(i.person_id ?? "family") === conFilter.person)
      && (conFilter.status === "all" || (conFilter.status === "current" ? i.status !== "ended" : i.status === conFilter.status))
      && (!conFilter.soon || (i.kind === "contract" ? conSoon(i.cancel_by) : i.remind_on && i.remind_on <= today))
      && (!q || [i.name, i.provider, i.number, i.note].some((x) => (x || "").toLowerCase().includes(q))));
    const search = el("span", { class: "clearable", style: "margin:0;flex:1" }, el("input", { type: "search", value: conSearch, placeholder: t("search_short"), "aria-label": t("con_search"), "data-clear": "1", style: "margin:0",
      oninput: (e) => { conSearch = e.target.value; clearTimeout(viewContracts.typing); viewContracts.typing = setTimeout(viewContracts, 250); } }));
    // The filters live in the Filter button only (the house rules).
    const may = childMay("contracts", "all");  // someone who may only look sees no button that would be refused
    const add = may && data.items.length > 0 && plusMenu("add", [["camera", t("con_scan"), conScan, false, SCAN_FILES], ["edit", t("con_type"), () => contractForm({ kind: "contract" })]]);
    const bar = filterBar({ search, after: add, apply: (picks) => { Object.assign(conFilter, picks); viewContracts(); }, groups: [
      { key: "kind", title: t("con_what"), options: [["", t("filter_all")], ["contract", t("con_kind_contract")], ["paper", t("con_kind_paper")], ["warranty", t("con_kind_warranty")]], value: conFilter.kind, start: "" },
      { key: "status", title: t("con_status"), options: [["current", t("con_s_current")], ["cancelled", t("con_cancelled")], ["ended", t("con_ended")], ["all", t("filter_all")]], value: conFilter.status, start: "current" },
      { key: "soon", title: t("con_soon_title"), options: [["", t("filter_all")], ["soon", t("con_soon")]], value: conFilter.soon, start: "" },
      ...(people.length > 1 ? [{ key: "person", title: t("for_whom"), options: [["", t("filter_all")], ["family", t("everyone")], ...people.map((p) => [String(p.id), p.name])], value: conFilter.person, start: "" }] : [])] });
    show(backTo ? backLink() : backToMore("contracts"), el("h2", {}, t("contracts")),  // from a Statistics figure: back to Statistics
      el("div", { class: "card" }, el("div", { class: "row between" },
        el("div", {}, el("div", { class: "small" }, t("con_per_month")), el("div", { class: "bold con-total" }, money(data.per_month_cents))),
        el("div", { class: "right" }, el("div", { class: "small" }, t("con_per_year")), el("div", { class: "bold con-total" }, money(data.per_year_cents)))),
        data.items.some((i) => i.kind === "contract") && el("button", { class: "secondary wide con-year", onclick: () => contractYear(new Date().getFullYear()) }, icon("chart"), t("con_year"))),
      bar,
      shownItems.length ? el("div", { class: "card tight" }, ...shownItems.map((i) => el("div", { class: "item", role: "button", tabindex: 0, onclick: () => contractPage(i.id) },
        el("div", { class: "grow" }, el("div", { class: "bold" }, i.name), el("div", { class: "tag" }, conMeta(i))), conRight(i))))
        : data.items.length ? emptyState("search", t("con_none_match")) : emptyState("file", t("con_none")),
      // Nothing saved yet: the two ways to begin stand open on the page (UX-44); later they are behind the +.
      may && !data.items.length && el("div", { class: "quick two" }, fileButton("secondary", t("con_scan"), { look: "camera", accept: SCAN_FILES, onfile: conScan, needsAi: true }),
        el("button", { class: "primary", onclick: () => contractForm({ kind: "contract" }) }, icon("edit"), t("con_type"))));
  } catch (e) { loadFailed(e, { title: t("contracts"), again: viewContracts, back: backTo ? backLink() : backToMore("contracts") }); }
}
// One contract, paper or warranty: the date that matters on top, its details, then Price, Cancelled and More.
export async function contractPage(id) {
  page("contracts", id);
  lives(() => contractPage(id));
  let i, family;
  try { [i, family] = await Promise.all([api(`/api/contracts/${id}`), api("/api/people")]); } catch (e) { return loadFailed(e, { title: t("contracts"), again: () => contractPage(id), back: contractsBack() }); }
  setPeople(family);
  const today = isoDay(new Date());
  const row = (label, value) => value != null && value !== "" && el("div", { class: "item" }, el("span", { class: "bold" }, t(label)), el("span", { class: "small right" }, value));
  let top;
  if (i.kind !== "contract") {
    top = el("div", { class: "card" }, el("div", { class: "small" }, t("con_expires")), el("div", { class: i.expires_on < today ? "expired con-big" : "con-big" }, dayName(i.expires_on)),
      i.remind_on && el("div", { class: "tag" }, t("con_remind_from", { d: niceDate(i.remind_on) })));
  } else if (i.status === "cancelled" || i.status === "ended") {
    top = el("div", { class: "card" }, el("div", { class: "small" }, t(i.status === "ended" ? "con_ended" : "con_cancelled")),
      el("div", { class: "con-big" }, i.ends_on ? t("con_ends_on", { d: niceDate(i.ends_on) }) : t("con_no_end")),
      i.cancelled_on && el("div", { class: "tag" }, [t("con_cancelled_on", { d: niceDate(i.cancelled_on) }), i.cancelled_how && t("con_how_" + i.cancelled_how)].filter(Boolean).join(" · ")),
      i.status === "cancelled" && el("div", { class: i.confirmed ? "tag" : "soon" }, t(i.confirmed ? "con_confirmed" : "con_not_confirmed")));
  } else {
    top = el("div", { class: "card" }, el("div", { class: "small" }, t("con_last_day")),
      i.cancel_by ? el("div", { class: conSoon(i.cancel_by) ? "expired con-big" : "con-big" }, dayName(i.cancel_by)) : el("div", { class: "con-big" }, "–"),
      el("div", { class: "tag" }, i.cancel_by
        ? (i.missing.length || !i.notice_unit ? t("con_typed_day") : t("con_from_term", { d: niceDate(i.next_term_ends_on), f: conNotice(i) }))
        : t(i.missing.includes("term_ends_on") ? "con_add_term" : "con_add_notice")));
  }
  const history = i.prices.length > 1 && el("div", { class: "card" }, el("h3", {}, t("con_prices")),
    ...i.prices.slice().reverse().map((p) => el("div", { class: "item" }, el("span", {}, t("con_from", { d: niceDate(p.from_on) })), el("span", { class: "bold" }, money(p.price_cents)))));
  const details = el("div", { class: "card tight" },
    row("con_what", i.kind === "warranty" ? t("con_kind_warranty") : conCat(i)), row("for_whom", i.person_id ? nameOf(i.person_id) : t("everyone")),
    row("con_provider", i.provider), row("con_price_label", conPrice(i)), row("con_start", i.starts_on && niceDate(i.starts_on)),
    row("con_term", i.term_ends_on && niceDate(i.term_ends_on)), row("con_renews", i.kind === "contract" && (i.renews_months ? conMonths(i.renews_months) : t("con_no_renew"))),
    row("con_notice", conNotice(i)), row("con_number", i.number), row("note", i.note),
    i.receipt_id && el("button", { class: "link", onclick: () => openReceipt(i.receipt_id) }, icon("receipt"), t("con_open_receipt")));
  const more = () => modal((finish) => [el("h3", {}, i.name),
    i.status === "cancelled" && el("button", { class: "secondary wide", onclick: async () => { finish(null); try { await api(`/api/contracts/${i.id}/cancelled`, { method: "DELETE" }); contractPage(i.id); } catch (e) { problem(e); } } }, t("con_undo_cancel")),
    i.status !== "ended" && el("button", { class: "secondary wide", onclick: async () => { finish(null); if (!(await sure(t("con_end_q"), { yes: t("con_end_yes") }))) return; try { await post(`/api/contracts/${i.id}/ended`, {}); contractPage(i.id); } catch (e) { problem(e); } } }, t("con_end")),
    el("button", { class: "danger wide", onclick: async () => { finish(null); if (!(await sure(t("con_remove_q"), { yes: t("remove"), danger: true }))) return; try { await api(`/api/contracts/${i.id}`, { method: "DELETE" }); viewContracts(); } catch (e) { problem(e); } } }, icon("trash"), t("remove")),
    el("button", { class: "secondary wide", onclick: () => finish(null) }, t("close"))]);
  // Edit is one tap away on all three kinds, always in the last row beside More (Hadi, 23 Dec 2026); a contract has Price and Cancelled above it.
  const button = (key, tap, sign) => el("button", { class: "secondary", type: "button", onclick: tap }, sign && icon(sign), t(key));
  const buttons = el("div", { class: "con-buttons" }, i.kind === "contract" && [button("con_price", () => conPriceForm(i)), button("con_cancelled", () => conCancelForm(i))],
    button("edit", () => contractForm(i), "edit"), button("con_more", more));
  show(el("button", { class: "link", onclick: viewContracts }, icon("back"), t("contracts")), el("h2", {}, i.name), top, details, history, childMay("contracts", "all") && buttons);
}
const contractsBack = () => el("button", { class: "link", onclick: viewContracts }, icon("back"), t("contracts"));
// Type in or check a scan: one form for all three kinds. Only a name is needed (and an expiry date for papers and
// warranties); everything else stays empty until the family adds it. A note box for anything else.
export async function contractForm(start, scanned = false) {
  page("contracts", "form");
  if (!people.length) { try { setPeople(await api("/api/people")); } catch (e) { return loadFailed(e, { title: t("contracts"), again: () => contractForm(start, scanned), back: contractsBack() }); } }
  const r = { every_months: 1, renews_months: 0, category: "other", ...start }, isNew = !r.id;
  if (!isNew) r.cancel_by = start.typed_cancel_by || null;  // only a day the family typed, never the worked-out one
  r.price = r.price_cents != null ? euros(r.price_cents) : "";
  const box = el("div");
  const select = (label, value, options, onchange) => el("label", {}, t(label), el("select", { onchange: (e) => onchange(e.target.value) },
    options.map(([v, text]) => el("option", { value: v, selected: String(v) === String(value ?? "") }, text))));
  const draw = () => {
    const contract = r.kind === "contract";
    if (!CON_CATEGORIES[r.kind].includes(r.category)) r.category = CON_CATEGORIES[r.kind][0];
    box.replaceChildren(...[
      isNew && !r.purchase_id && select("con_what", r.kind, [["contract", t("con_kind_contract")], ["paper", t("con_kind_paper")], ["warranty", t("con_kind_warranty")]], (v) => { r.kind = v; draw(); }),
      field(t("con_name"), { value: r.name || "", maxlength: 120, required: true, placeholder: t(contract ? "con_name_hint" : "con_name_hint_paper") }, (v) => { r.name = v; }),
      r.kind !== "warranty" && select("con_category", r.category, CON_CATEGORIES[r.kind].map((c) => [c, t(`con_cat_${r.kind}_${c}`)]), (v) => { r.category = v; }),
      personSelectOne(r.person_id, (v) => { r.person_id = v; }),
      ...(contract ? [
        field(t("con_provider"), { value: r.provider || "", maxlength: 120 }, (v) => { r.provider = v; }),
        el("div", { class: "grid2" }, field(t("con_price_label"), { value: r.price, inputmode: "decimal" }, (v) => { r.price = v; }),
          select("con_rhythm", r.every_months, [1, 3, 6, 12].map((n) => [n, conRhythm(n)]), (v) => { r.every_months = +v; })),
        el("div", { class: "grid2" }, field(t("con_start"), { type: "date", value: r.starts_on || "" }, (v) => { r.starts_on = v; }),
          field(t("con_term"), { type: "date", value: r.term_ends_on || "" }, (v) => { r.term_ends_on = v; })),
        el("div", { class: "grid2" }, field(t("con_notice"), { type: "number", min: 0, max: 999, step: 1, value: r.notice_count ?? "", inputmode: "numeric" }, (v) => { r.notice_count = v; }),
          select("con_unit", r.notice_unit || "months", [["days", t("con_unit_days")], ["weeks", t("con_unit_weeks")], ["months", t("con_unit_months")]], (v) => { r.notice_unit = v; })),
        select("con_renews", r.renews_months, [[0, t("con_no_renew")], ...[1, 3, 6, 12, 24].map((n) => [n, conMonths(n)])], (v) => { r.renews_months = +v; }),
        field(t("con_last_day_own"), { type: "date", value: r.cancel_by || "" }, (v) => { r.cancel_by = v; }),
        el("p", { class: "small" }, t("con_last_day_hint")),
        field(t("con_number"), { value: r.number || "", maxlength: 80 }, (v) => { r.number = v; })]
        : [el("div", { class: "grid2" }, field(t("con_expires"), { type: "date", value: r.expires_on || "", required: true }, (v) => { r.expires_on = v; }),
          select("con_remind", r.remind_months ?? (r.kind === "paper" ? 3 : 0), [[0, t("con_remind_none")], 1, 2, 3, 6].map((n) => (Array.isArray(n) ? n : [n, counted("con_months_before", n)])), (v) => { r.remind_months = +v; }))]),
      el("label", {}, t("note"), el("textarea", { maxlength: 500, rows: 3, "aria-label": t("note"), oninput: (e) => { r.note = e.target.value; } }, r.note || ""))].filter(Boolean));
  };
  draw();
  const form = el("form", { class: "card", "data-keep": "", novalidate: true, onsubmit: async (ev) => {
    ev.preventDefault();
    if (!allFilled()) return;
    const contract = r.kind === "contract", typed = String(r.notice_count ?? "").trim(), count = typed === "" ? -1 : Number(typed);
    if (contract && typed !== "" && !(Number.isInteger(count) && count >= 0 && count <= 999)) return toast(t("con_notice_number"));  // never dropped quietly
    const body = { kind: r.kind, category: r.kind === "warranty" ? "other" : r.category, name: r.name, provider: contract ? r.provider || null : null, person_id: r.person_id || null,
      price_cents: contract && String(r.price).trim() ? toCents(r.price) : null, every_months: r.every_months, starts_on: contract ? r.starts_on || null : null,
      term_ends_on: contract ? r.term_ends_on || null : null, renews_months: contract ? r.renews_months || 0 : 0,
      notice_count: contract && count >= 0 ? count : null, notice_unit: contract && count >= 0 ? r.notice_unit || "months" : null, cancel_by: contract ? r.cancel_by || null : null,
      number: contract ? r.number || null : null, note: r.note || null, expires_on: contract ? null : r.expires_on || null,
      remind_months: contract ? null : r.remind_months ?? (r.kind === "paper" ? 3 : 0), purchase_id: r.purchase_id || null, created_by: person?.id ?? null };
    try {
      const id = isNew ? (await post("/api/contracts", body)).id : (await putJson(`/api/contracts/${r.id}`, body), r.id);
      toast(t("saved")); contractPage(id);
    } catch (err) { problem(err); }
  } }, scanned && el("div", { class: "notice" }, t("con_check_scan")), box, el("button", { class: "primary wide" }, t("save")));
  show(el("button", { class: "link", onclick: () => (isNew ? viewContracts() : contractPage(r.id)) }, icon("back"), isNew ? t("contracts") : r.name),
    el("h2", {}, isNew ? t(r.kind === "warranty" ? "con_add_warranty" : "con_type") : t("edit")), form);
  if (scanned) markChanged();  // what the scan read is not saved yet
}
// Price (C3): a new price from a date. The old ones stay in the history.
function conPriceForm(i) {
  const v = { price: "", from_on: isoDay(new Date()) };
  modal((finish) => [el("h3", {}, t("con_new_price")),
    el("label", {}, t("con_price_label"), el("input", { inputmode: "decimal", oninput: (e) => { oneSeparator(e.target); v.price = e.target.value; } })),
    el("label", {}, t("con_from_label"), dateControl({ value: v.from_on || "", "aria-label": t("con_from_label"), oninput: (e) => { v.from_on = e.target.value; } })),
    el("div", { class: "row gap" }, el("button", { class: "secondary grow", "data-leaves": "", onclick: () => finish(null) }, t("cancel")),
      el("button", { class: "primary grow", onclick: async () => {
        const cents = toCents(v.price);
        if (cents == null || !v.from_on) return toast(t("con_price_needed"));
        try { await post(`/api/contracts/${i.id}/prices`, { price_cents: cents, from_on: v.from_on }); finish(null); toast(t("saved")); contractPage(i.id); } catch (e) { problem(e); }
      } }, t("save")))]);
}
// Cancelled (C4): what the family did, nothing more. Yusri gives no hint how to cancel.
function conCancelForm(i) {
  page("contracts");
  const v = { cancelled_on: i.cancelled_on || isoDay(new Date()), cancelled_how: i.cancelled_how || "", ends_on: i.ends_on || i.term_ends_on || "", confirmed: !!i.confirmed };
  const form = el("form", { class: "card", "data-keep": "", novalidate: true, onsubmit: async (ev) => {
    ev.preventDefault();
    if (!v.cancelled_on) return toast(t("con_cancel_needed"));
    try { await putJson(`/api/contracts/${i.id}/cancelled`, { cancelled_on: v.cancelled_on, cancelled_how: v.cancelled_how || null, ends_on: v.ends_on || null, confirmed: v.confirmed }); toast(t("saved")); contractPage(i.id); }
    catch (err) { problem(err); }
  } },
    field(t("con_cancelled_label"), { type: "date", value: v.cancelled_on, required: true }, (x) => { v.cancelled_on = x; }),
    el("label", {}, t("con_how"), el("select", { onchange: (e) => { v.cancelled_how = e.target.value; } },
      [["", t("con_how_none")], ...["phone", "email", "post", "online", "in_person"].map((k) => [k, t("con_how_" + k)])].map(([k, text]) => el("option", { value: k, selected: k === v.cancelled_how }, text)))),
    field(t("con_ends_label"), { type: "date", value: v.ends_on }, (x) => { v.ends_on = x; }),
    el("label", { class: "tick" }, el("input", { type: "checkbox", checked: v.confirmed, onchange: (e) => { v.confirmed = e.target.checked; } }), t("con_confirmed_tick")),
    el("button", { class: "primary wide" }, t("save")));
  show(el("button", { class: "link", onclick: () => contractPage(i.id) }, icon("back"), i.name), el("h2", {}, t("con_cancelled")), form);
}
// Year (C5): what each contract cost in one year. Sums only, for the family's own papers.
async function contractYear(year) {
  page("contracts");
  let y;
  try { y = await api(`/api/contracts/year/${year}`); } catch (e) { return loadFailed(e, { title: t("con_year"), again: () => contractYear(year), back: contractsBack() }); }
  const now = new Date().getFullYear();
  show(el("button", { class: "link", onclick: viewContracts }, icon("back"), t("contracts")), el("h2", {}, t("con_year")),
    el("label", {}, t("con_year_pick"), el("select", { onchange: (e) => contractYear(+e.target.value) }, [now, now - 1, now - 2, now - 3].map((n) => el("option", { value: n, selected: n === year }, String(n))))),
    el("div", { class: "card tight" }, y.rows.length ? y.rows.map((r) => el("div", { class: "item" }, el("div", { class: "grow" }, el("div", { class: "bold" }, r.name), el("div", { class: "tag" }, t(`con_cat_contract_${r.category}`))),
      el("span", { class: "bold" }, money(r.cents)))) : el("p", { class: "small" }, t("con_year_none")),
      y.rows.length > 0 && el("div", { class: "item" }, el("span", { class: "bold" }, t("con_year_total")), el("span", { class: "bold" }, money(y.cents)))),
    el("p", { class: "small" }, t("con_year_note")),
    isAdmin() && y.rows.length > 0 && pinLink(`/api/export/contracts.csv?year=${year}`, "secondary wide", t("con_year_csv")));
}
// Scan (C2): the photo or PDF is read in memory; the form opens with what was found, to be checked before saving.
async function conScan(file) {
  const form = new FormData();
  form.append("file", await shrink(file), file.name || "contract.jpg");
  toast(t("con_reading"), null, 60000);
  try {
    const found = await api("/api/contracts/read", { method: "POST", body: form });
    toast(t("con_read_done"));
    const keep = Object.fromEntries(Object.entries(found).filter(([k, v]) => v != null && k !== "ai"));
    contractForm({ kind: "contract", every_months: 1, renews_months: 0, ...keep }, true);
  } catch (e) {
    if (e.message === "nothing_found") { toast(t("con_read_nothing")); contractForm({ kind: "contract" }); } else problem(e);
  }
}
