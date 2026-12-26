// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
import { $, el, glide, icon, lang, modal, niceDate, shown, t, localeTag } from "./core.js";

// Yusri's own date box (Hadi, 9 December 2026). The browser's date popup cannot be styled: it matches neither the
// chosen theme nor the rest of the app, and on a phone it takes over the screen. So a date box here is a button that
// says the date, and tapping it opens a floating sheet with three wheels - day, month, year - like a phone's own
// picker but in Yusri's colours. The value a form sends is unchanged: YYYY-MM-DD, carried by a hidden input, so
// every page that reads .value, listens for input/change or marks a missing field keeps working as it did.

const datePad2 = (n) => String(n).padStart(2, "0");
// Days in a month, month counted 1-12. Day 0 of the next month is the last day of this one, leap years included.
const dateDays = (year, month) => new Date(Date.UTC(year, month, 0)).getUTCDate();
function dateSplit(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ""));
  if (!m) return null;
  const [y, mo, d] = m.slice(1).map(Number);
  return mo < 1 || mo > 12 || d < 1 || d > dateDays(y, mo) ? null : { year: y, month: mo, day: d };
}
// A day past the end of the month is pulled back to the last day, so 31 January stays a real date when the month
// wheel moves to February.
const dateJoin = (year, month, day) => `${year}-${datePad2(month)}-${datePad2(Math.min(day, dateDays(year, month)))}`;
// Keeps a date inside the box's own min/max. Strings compare the same way the dates do, because the format sorts.
function dateLimit(iso, min, max) {
  if (min && dateSplit(min) && iso < min) return min;
  if (max && dateSplit(max) && iso > max) return max;
  return iso;
}
// The years a wheel offers: wide enough for a birth date and for a contract that runs on, and never outside min/max.
function dateYears(iso, min, max) {
  const here = dateSplit(iso)?.year ?? new Date().getFullYear();
  const now = new Date().getFullYear();
  let first = Math.min(here, now - 100), last = Math.max(here, now + 20);
  if (min && dateSplit(min)) first = Math.max(first, dateSplit(min).year);
  if (max && dateSplit(max)) last = Math.min(last, dateSplit(max).year);
  first = Math.min(first, here); last = Math.max(last, here);
  return Array.from({ length: last - first + 1 }, (_, i) => first + i);
}
const DATE_ROW = 40;  // one wheel row, in px; the sheet's CSS uses the same number

export const dateLocale = () => (localeTag());
const dateMonthName = (month) => new Date(Date.UTC(2021, month - 1, 1)).toLocaleDateString(dateLocale(), { month: "long", timeZone: "UTC" });
// The date written out above the wheels, so it is read before it is taken: "Wed, 9 December 2026".
const dateSpelled = (iso) => new Date(iso + "T12:00:00").toLocaleDateString(dateLocale(),
  { weekday: "short", day: "numeric", month: "long", year: "numeric" });
const dateToday = () => { const n = new Date(); return dateJoin(n.getFullYear(), n.getMonth() + 1, n.getDate()); };

// One wheel. The rows scroll and snap; the row inside the band in the middle is the chosen one. It is also a slider
// for the keyboard, so arrow keys, Home and End work without a finger.
function dateWheel(name, onpick) {
  // A tap on a row beside the middle picks it, which is what a finger expects; the wheel then rolls it into place.
  const list = el("ul", { onclick: (event) => {
    const row = event.target.closest("li");
    const index = row && [...list.childNodes].indexOf(row);
    if (index >= 0 && index !== at) { goTo(index, true); onpick(rows[index].value); }
  } });
  let rows = [], at = 0, settle = null, quiet = false, first = true;
  const wheel = el("div", { class: "date-wheel", role: "slider", tabindex: "0", "aria-label": name,
    onkeydown: (event) => {
      const offsets = { ArrowUp: -1, ArrowLeft: -1, ArrowDown: 1, ArrowRight: 1 };
      let next = at;
      if (Object.hasOwn(offsets, event.key)) next = at + offsets[event.key];
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = rows.length - 1;
      else return;
      event.preventDefault();
      next = Math.max(0, Math.min(rows.length - 1, next));
      if (next !== at) { goTo(next, true); onpick(rows[next].value); }
    } }, list);
  wheel.addEventListener("wheel", (event) => {
    event.preventDefault();
    const next = Math.max(0, Math.min(rows.length - 1, at + Math.sign(event.deltaY || event.deltaX)));
    if (next !== at) { goTo(next, true); onpick(rows[next].value); }
  }, { passive: false });
  // A finger's scroll is read once it comes to rest, so the sheet is not rebuilt on every pixel.
  const rested = () => {
    if (quiet) return;
    const next = Math.max(0, Math.min(rows.length - 1, Math.round(wheel.scrollTop / DATE_ROW)));
    if (next !== at) { at = next; mark(); onpick(rows[at].value); }
  };
  wheel.addEventListener("scroll", () => { clearTimeout(settle); settle = setTimeout(rested, 90); });
  const mark = () => {
    list.childNodes.forEach((node, i) => node.classList.toggle("on", i === at));
    wheel.setAttribute("aria-valuemin", "0");
    wheel.setAttribute("aria-valuemax", String(Math.max(0, rows.length - 1)));
    wheel.setAttribute("aria-valuenow", String(at));
    wheel.setAttribute("aria-valuetext", rows[at] ? rows[at].text : "");
  };
  // quiet keeps the scroll this move causes from being read back as the family's own scroll. The wheels are built
  // before the sheet is on the screen, and a wheel with no height yet cannot be scrolled, so the first move waits
  // for the sheet to be laid out - otherwise every wheel would open on 1 January of its earliest year.
  const goTo = (index, smooth) => {
    at = index; mark(); quiet = true;
    let waited = 0;
    const place = () => {
      // The wheels are built before the sheet is put on the screen, and a wheel with no height yet cannot be
      // scrolled. So the first move waits for the sheet to be laid out, for up to a second; without this every
      // wheel would open on the first row instead of on the date the box holds.
      if (!wheel.clientHeight && waited++ < 60) { requestAnimationFrame(place); return; }
      if (smooth) wheel.scrollTo({ top: index * DATE_ROW, behavior: glide() });
      else wheel.scrollTop = index * DATE_ROW;
      clearTimeout(settle);
      setTimeout(() => { quiet = false; }, smooth ? 400 : 80);
    };
    place();
  };
  wheel.fill = (items, value) => {
    const same = rows.length === items.length && rows.every((r, i) => r.value === items[i].value);
    rows = items;
    if (!same) list.replaceChildren(...items.map((r) => el("li", {}, r.text)));
    const index = Math.max(0, items.findIndex((r) => r.value === value));
    if (!same || index !== at || first) { first = false; goTo(index, false); } else mark();
  };
  return wheel;
}

// The sheet itself: the three wheels, the date written out, and four buttons of one shape.
export function dateSheet(label, value, { optional = true, min = null, max = null } = {}) {
  let iso = dateLimit(dateSplit(value) ? value : dateToday(), min, max);
  return modal((finish) => {
    const spelled = el("p", { class: "date-chosen" });
    const days = dateWheel(t("ui_date_day"), (d) => set(dateJoin(dateSplit(iso).year, dateSplit(iso).month, d)));
    const months = dateWheel(t("ui_date_month"), (m) => set(dateJoin(dateSplit(iso).year, m, dateSplit(iso).day)));
    const years = dateWheel(t("ui_date_year"), (y) => set(dateJoin(y, dateSplit(iso).month, dateSplit(iso).day)));
    const draw = () => {
      const { year, month, day } = dateSplit(iso);
      spelled.textContent = dateSpelled(iso);
      days.fill(Array.from({ length: dateDays(year, month) }, (_, i) => ({ value: i + 1, text: String(i + 1) })), day);
      months.fill(Array.from({ length: 12 }, (_, i) => ({ value: i + 1, text: dateMonthName(i + 1) })), month);
      years.fill(dateYears(iso, min, max).map((y) => ({ value: y, text: String(y) })), year);
    };
    const set = (next) => { iso = dateLimit(next, min, max); draw(); };
    draw();
    const act = (text, onclick, primary) => el("button", { type: "button", class: primary ? "primary" : "secondary", onclick }, text);
    return [el("div", { class: "date-picker" },
      el("h3", { id: "date-picker-title" }, label),
      spelled,
      el("div", { class: "date-heads" },
        el("span", {}, t("ui_date_day")), el("span", {}, t("ui_date_month")), el("span", {}, t("ui_date_year"))),
      el("div", { class: "date-wheels" }, el("div", { class: "date-band", "aria-hidden": "true" }), days, months, years),
      el("div", { class: "date-acts" }, act(t("ui_date_today"), () => set(dateToday())),
        optional && act(t("ui_date_clear"), () => finish(""))),
      el("div", { class: "date-acts" }, act(t("cancel"), () => finish(null)),
        act(t("ui_date_apply"), () => finish(iso), true)))];
  }, "date-picker-title");
}

// The box on the page. The value lives in a hidden input, exactly as before (YYYY-MM-DD), so a page reading
// .value, listening for input/change, or marking a gap with "missing" needs no change; what the family sees and
// taps is the button beside it. Nothing of the browser's own date box is left, so no browser popup can open.
export function dateControl({ class: layout = "", ...attrs }) {
  const { min = null, max = null } = attrs;
  const label = attrs["aria-label"] || "";
  const input = el("input", { ...attrs, type: "hidden" });
  const shown = el("span", { class: "date-said" });
  const open = el("button", { type: "button", class: "secondary date-open", disabled: attrs.disabled,
    "aria-label": t("ui_date_open", { label }), "aria-haspopup": "dialog",
    onclick: async () => {
      const picked = await dateSheet(label || t("date"), input.value,
        { optional: !attrs["data-required"] && !input.hasAttribute("data-required") && !attrs.required, min, max });
      if (picked === null || picked === input.value || !input.isConnected) return;
      input.value = picked;
      say();
      input.classList.remove("missing");
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
    } }, shown, icon("calendar"));
  const say = () => {
    shown.textContent = input.value ? niceDate(input.value) : t("ui_date_none");
    shown.classList.toggle("date-empty", !input.value);
  };
  say();
  // If a page sets the value itself and says so the usual way, the button says the new date too.
  input.addEventListener("change", say);
  input.addEventListener("input", say);
  return el("div", { class: `date-control ${layout}` }, input, open);
}
// The same shape as timeField: a labelled box for a form.
let dateControlId = 0;
export function dateField(label, { class: layout = "", ...attrs }, showLabel = true) {
  const id = attrs.id || `date-control-${++dateControlId}`;
  const control = dateControl({ ...attrs, id, "aria-label": label });
  return el("div", { class: `date-field ${layout}` },
    showLabel && el("label", { for: id, class: attrs["data-required"] ? "required" : "" }, label),
    control);
}
