// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The charts page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { $, api, el, money, niceDate, problem, t } from "../core.js";
import { locale } from "./calendar.js";

// ---- Statistics. Charts are drawn here with no library, so they work offline. All figures come
// from the server; this page only draws them. Text stays in text colours; a mark carries the series.
export let statProduct = null;
export const monthName = (m) => new Date(m + "-15T12:00:00").toLocaleDateString(locale(), { month: "short", year: "2-digit" });
export function chartTable(headers, rows) {
  return el("details", {}, el("summary", {}, t("show_table")), el("table", {}, el("thead", {}, el("tr", {}, headers.map((h) => el("th", { scope: "col" }, h)))),
    el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c) => el("td", {}, String(c))))))));
}
export function barRows(rows, label, format) {
  const top = Math.max(...rows.map((r) => Math.abs(r.value)), 1);
  return el("div", { class: "bars" }, rows.map((r) => el("div", { class: "bar-row" },
    el("div", { class: "row between" }, el("span", {}, label(r)), el("span", { class: "bold" }, format(r.value))),
    el("div", { class: "bar-track" }, el("div", { class: "bar-fill", style: `width:${Math.max(Math.abs(r.value) / top * 100, 1)}%` })))));
}
function priceLine(points) {
  const W = 340, H = 170, pad = 12, base = 22;
  const values = points.map((p) => p.cents), low = Math.min(...values), high = Math.max(...values), span = high - low || 1;
  const x = (i) => pad + (points.length > 1 ? i * (W - pad * 2) / (points.length - 1) : (W - pad * 2) / 2);
  const y = (v) => pad + (high - v) / span * (H - pad * 2 - base);
  const readout = el("p", { class: "small", "aria-live": "polite" }, t("tap_point"));
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("class", "line-chart"); svg.setAttribute("role", "img");
  const mark = (tag, attrs) => { const n = document.createElementNS(ns, tag); Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v)); svg.append(n); return n; };
  mark("polyline", { points: points.map((p, i) => `${x(i)},${y(p.cents)}`).join(" "), class: "line" });
  const per = points[0].per ? t("per_" + (points[0].per === "l" ? "l" : points[0].per)) : t("per_item");
  const say = (p) => { readout.textContent = `${niceDate(p.purchased_on)}, ${p.store || ""}: ${money(p.cents)} ${per}`; };
  points.forEach((p, i) => {
    mark("circle", { cx: x(i), cy: y(p.cents), r: 5, class: "point" });
    const hit = mark("circle", { cx: x(i), cy: y(p.cents), r: 18, class: "hit", tabindex: 0 });
    hit.addEventListener("click", () => say(p)); hit.addEventListener("mouseenter", () => say(p));
  });
  const text = (value, px, anchor) => { const n = mark("text", { x: px, y: H - 4, "text-anchor": anchor, class: "axis" }); n.textContent = value; };
  text(niceDate(points[0].purchased_on), pad, "start");
  if (points.length > 1) text(niceDate(points[points.length - 1].purchased_on), W - pad, "end");
  return el("div", {}, el("p", { class: "small" }, `${money(points[points.length - 1].cents)} ${per}`), readout, svg,
    chartTable([t("date"), t("store"), t("price")], points.map((p) => [niceDate(p.purchased_on), p.store || "", money(p.cents)])));
}
export async function drawPrice(box) {
  if (!statProduct) { box.replaceChildren(); return; }
  try { const points = await api(`/api/stats/price/${statProduct}`); box.replaceChildren(points.length ? priceLine(points) : el("p", { class: "small" }, t("need_two_prices"))); } catch (e) { problem(e); }
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setStatProduct = (v) => { statProduct = v; };
