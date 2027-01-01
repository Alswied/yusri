// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The stats page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { areaChip, backToMore, go, page, loadFailed } from "../chrome.js";
import { $, counted, api, catName, dec, el, otherOf, filterBar, icon, inLanguage, lang, loadCategories, money, niceDate, person, photoUrl, pinLink, post, problem, review, setPhotoUrl, setReview, show, shown, store, t, writtenIn } from "../core.js";
import { fromIso, isoDay, locale, plusDays } from "./calendar.js";
import { barRows, chartTable, drawPrice, monthName, setStatProduct, statProduct } from "./charts.js";
import { viewContracts } from "./contracts.js";
import { cheapestCard } from "./extras.js";
import { pick } from "./home.js";
import { backTo, setBackTo } from "./models.js";
import { viewPurchases } from "./purchases.js";
import { isChildId, progressBar, progressText, routineKind, stats } from "./routines.js";
import { drawReview, openReviewLine, field, fillOtherNames, receiptLanguage } from "./scan.js";

const STAT_SECTIONS = ["overview", "explore", "prices", "use", "people_tasks"];
// What the Filter offers on each section, so every choice in it changes what you see.
const STAT_FILTERS = { overview: ["period", "store", "category", "person"], explore: ["period", "store", "category", "person"], prices: ["store", "category"],
  use: ["period", "category", "person"], people_tasks: ["period", "person", "rkind", "often", "rstars", "rsort"] };
// Routines and tasks (Hadi, 4 Dec 2026): find routines by person, kind, how often, stars, and sort by how they go.
const routineOften = (r) => (r.weeks !== "all" ? "weeks" : String(r.days).split(",").length === 7 ? "daily" : "some");
function routineStatRows(habits, names) {
  const words = stats.rsearch.trim().toLocaleLowerCase();
  const shownHabits = habits.filter((h) => (!stats.rkind || routineKind(h) === stats.rkind) && (!stats.often || routineOften(h) === stats.often)
    && (!stats.rstars || (stats.rstars === "with") === (h.stars > 0)) && (!words || h.name.toLocaleLowerCase().includes(words)));
  const pct = (h) => h.progress.percent ?? -1;
  const order = { name: (a, b) => a.name.localeCompare(b.name), most: (a, b) => pct(b) - pct(a) || a.name.localeCompare(b.name), least: (a, b) => pct(a) - pct(b) || a.name.localeCompare(b.name) };
  return shownHabits.sort(order[stats.rsort] || order.name).map((h) => el("div", { class: "line" },
    el("div", { class: "bold" }, h.name), el("div", { class: "small" }, [!stats.person && (names.get(h.person_id) || t("everyone")), progressText(h.progress)].filter(Boolean).join(" · ")), progressBar(h.progress, isChildId(h.person_id))));
}
function statRange() {
  const today = new Date(), iso = isoDay(today), y = today.getFullYear(), m = today.getMonth();
  const back = (n) => isoDay(new Date(y, m - n, 1));
  switch (stats.period) {
    case "last_month": return [back(1), isoDay(new Date(y, m, 0))];
    case "m3": return [back(2), iso];
    case "m6": return [back(5), iso];
    case "m12": return [back(11), iso];
    case "this_year": return [`${y}-01-01`, iso];
    case "all": return ["", iso];
    case "custom": return [stats.first || back(0), stats.last || iso];
    default: return [back(0), iso];
  }
}
const measureText = (measure, value) => (measure === "spent" || measure === "saved" ? money(value) : String(Math.round(value * 100) / 100));
const groupLabel = (by, key) => (by === "category" ? catName(key) : by === "product" ? shown(key) : by === "month" ? monthName(key) : by === "week" ? niceDate(key) : by === "weekday" ? t("day_" + key) : by === "person" ? key || t("everyone") : key);
function changeNote(now, before, smallerIsGood) {
  if (now == null || !before) return null;
  const change = Math.round((now - before) / before * 100);
  const good = change === 0 ? "" : (change < 0) === Boolean(smallerIsGood) ? " good-change" : " bad-change";
  return el("span", { class: "delta" + good }, change === 0 ? "=" : icon(change > 0 ? "up" : "down"), ` ${Math.abs(change)} %`);
}
function statTile(label, value, now, before, smallerIsGood, open = null) {
  const parts = [el("div", { class: "small" }, label), el("div", { class: "hero" }, value), changeNote(now, before, smallerIsGood)];
  return open ? el("button", { class: "tile tile-link", type: "button", onclick: open, "aria-label": `${label}: ${value}` }, ...parts, icon("forward"))
    : el("div", { class: "tile" }, ...parts);
}
// A tile opens what it counts (#6): Purchases per item or per receipt, with Statistics' period, store, category and
// person already set, and a back link to Statistics. Only receipts, as the totals count only receipts.
function openCounted(view) {
  const [first, last] = statRange();
  Object.assign(buys, { search: "", month: "", range: { from: first || "", to: last }, store: stats.store, category: stats.category, person: stats.person, source: "receipt", view });
  setBackTo({ go: viewStats, label: "statistics" });
  viewPurchases();
}
function trendColumns(rows, by) {
  const top = Math.max(...rows.map((r) => r.value), 1);
  const readout = el("p", { class: "small", "aria-live": "polite" }, t("tap_hint"));
  const short = (k) => (by === "month" ? fromIso(k + "-15").toLocaleDateString(locale(), { month: "narrow" }) : String(fromIso(k).getDate()));
  const every = Math.ceil(rows.length / 12);
  return el("div", {}, readout, el("div", { class: "columns" }, rows.map((r, i) => el("button", { class: "column", "aria-label": `${groupLabel(by, r.key)}: ${money(r.value)}`, onclick: () => { readout.textContent = `${groupLabel(by, r.key)}: ${money(r.value)}`; } },
    r.value > 0 && el("span", { class: "col-bar", style: `height:${Math.max(r.value / top * 100, 2)}%` }), i % every === 0 && el("span", { class: "col-label" }, short(r.key))))),
    chartTable([t("sort_period"), t("amount_col")], rows.map((r) => [groupLabel(by, r.key), money(r.value)])));
}
// What stands out (ML7): each finding worked out by code, with its numbers, and ✕ to dismiss it for good.
function standsOutText(f) {
  if (f.kind === "price") return t(f.percent > 0 ? "out_price_up" : "out_price_down", { a: shown(f.product), s: f.store, p: money(f.cents), u: money(f.usual_cents), n: Math.abs(f.percent), k: f.earlier });
  if (f.kind === "duplicate") return t("out_duplicate", { s: f.store, p: money(f.cents), a: niceDate(f.first_on), b: niceDate(f.second_on) });
  return t("out_thrown", { a: shown(f.product), x: f.thrown, y: f.bought, n: f.percent, m: Math.round(f.days / 30) });
}
function standsOutCard(items) {
  const box = el("div", { class: "card" }, el("h3", {}, t("out_title")), el("p", { class: "small" }, t("out_hint")));
  items.forEach((f) => {
    const row = el("div", { class: "item out-item" }, el("span", { class: "grow" }, f.new && el("span", { class: "badge on" }, t("out_new")), " ", standsOutText(f)),
      el("button", { class: "mini", "aria-label": t("out_dismiss"), title: t("out_dismiss"), onclick: async () => {
        try { await post("/api/insights/dismiss", { key: f.key, person_id: person?.id ?? null }); row.remove(); } catch (e) { problem(e); }
      } }, icon("x")));
    box.append(row);
  });
  return box;
}
function findingText(f) {
  if (f.kind === "change") return t(f.percent > 0 ? "find_up" : "find_down", { n: Math.abs(f.percent) });
  if (f.kind === "top_category") return t("find_category", { a: catName(f.key), n: f.percent });
  if (f.kind === "top_store") return t("find_store", { a: f.key, n: f.percent });
  if (f.kind === "saved") return t("find_saved", { p: money(f.cents) });
  if (f.kind === "waste") return t("find_waste", { p: money(f.cents) });
  return t("find_week", { p: money(f.cents) });
}
function statQuery() {
  const [first, last] = statRange(), q = new URLSearchParams({ last, measure: stats.measure, by: stats.by });
  if (first) q.set("first", first);
  for (const k of ["store", "category", "person"]) if (stats[k]) q.set(k, stats[k]);
  return q;
}
function drill(key) {  // from a total down to what's inside it
  if (stats.by === "category") { stats.category = key; stats.by = "product"; }
  else if (stats.by === "store") { stats.store = key; stats.by = "category"; }
  else if (stats.by === "person") { stats.person = key; stats.by = "category"; }
  else if (stats.by === "month") { const [y, m] = key.split("-").map(Number); stats.period = "custom"; stats.first = `${key}-01`; stats.last = isoDay(new Date(y, m, 0)); stats.by = "category"; }
  else if (stats.by === "week") { stats.period = "custom"; stats.first = key; stats.last = plusDays(key, 6); stats.by = "category"; }
  else return;
  viewStats();
}
function exploreCard(r) {
  const pick = (key, values, label) => el("label", {}, t(key === "measure" ? "stat_show" : "stat_by"), el("select", { onchange: (e) => { stats[key] = e.target.value; viewStats(); } }, values.map((v) => el("option", { value: v, selected: v === stats[key] }, t(label + v)))));
  const v = r.view, shownRows = v.rows.filter((x) => x.value !== 0 || stats.by === "weekday" || stats.by === "month" || stats.by === "week").slice(0, 50);
  const top = Math.max(...shownRows.map((x) => Math.abs(x.value)), 1), can = ["category", "store", "person", "month", "week"].includes(stats.by);
  return [el("div", { class: "card" }, el("div", { class: "grid2" }, pick("measure", ["spent", "saved", "items", "receipts"], "m_"), pick("by", ["category", "store", "product", "month", "week", "weekday", "person"], "g_")),
    el("p", { class: "bold stat-total" }, `${t("stat_total")}: ${measureText(stats.measure, v.total)}`),
    shownRows.length ? shownRows.map((x) => el(can ? "button" : "div", { class: "bar-row explore-row", ...(can ? { onclick: () => drill(x.key) } : {}) },
      el("div", { class: "row between" }, el("span", { class: "clip-line" }, groupLabel(stats.by, x.key)), el("span", { class: "bold nowrap" }, measureText(stats.measure, x.value)),),
      el("div", { class: "row between tag" }, el("span", {}, `${x.share} %`), x.before != null ? changeNote(x.value, x.before, stats.measure === "spent") : null),
      el("div", { class: "bar-track" }, el("div", { class: "bar-fill", style: `width:${Math.max(Math.abs(x.value) / top * 100, 1)}%` })))) : el("p", { class: "small" }, t("no_period_data")),
    can && shownRows.length > 0 && el("p", { class: "small" }, t("drill_hint")), v.hidden > 0 && el("p", { class: "small" }, counted("more_lines", v.hidden)),
    chartTable([t("stat_by"), t("m_" + stats.measure), "%"], v.rows.map((x) => [groupLabel(stats.by, x.key), measureText(stats.measure, x.value), x.share])),
    pinLink(`/api/analytics.csv?${statQuery()}`, "secondary wide", t("download_view")))];
}
export async function viewStats() {
  page("stats");
  try {
    const [first, last] = statRange();
    // What the filter narrows on each section: a choice shows only where it changes something.
    const narrows = STAT_FILTERS[stats.section] || [];
    const narrow = new URLSearchParams({ first, last });
    for (const k of ["store", "category", "person"]) if (stats[k] && narrows.includes(k)) narrow.set(k, stats[k]);
    const family = stats.section === "people_tasks" ? await api("/api/people") : [];
    const whose = narrows.includes("person") && stats.person ? (family.length ? family : await api("/api/people")).find((x) => x.name === stats.person)?.id : null;
    const [r, s, habits, out, cheap, deals] = await Promise.all([api(`/api/analytics?${statQuery()}`), api(`/api/stats?${narrow}`), api(`/api/routines${whose ? "?person_id=" + whose : ""}`), api("/api/insights"),
      api(`/api/cheapest?language=${lang}`).catch(() => null),  // the cheapest shop (H3), only while it is on
      api(`/api/contracts/costs?first=${first}&last=${last}`).catch(() => null)]);  // contracts (C1): their own group, never added to spending
    const change = (key, value) => { stats[key] = value; viewStats(); };
    const periods = ["this_month", "last_month", "m3", "m6", "m12", "this_year", "all", "custom"];
    const all = { period: { key: "period", title: t("stat_period"), options: periods.map((x) => [x, t("p_" + x)]), value: stats.period, start: "this_month" },
      store: { key: "store", title: t("store"), options: [["", t("filter_all")], ...r.choices.stores.map((x) => [x, x])], value: stats.store, start: "" },
      category: { key: "category", title: t("category"), options: [["", t("filter_all")], ...r.choices.categories.map((x) => [x, catName(x)])], value: stats.category, start: "" },
      person: (family.length ? family.length > 1 : r.choices.people.length > 1) && { key: "person", title: t("family_people"), options: [["", t("filter_all")], ...(family.length ? family.map((x) => x.name) : r.choices.people).map((x) => [x, x])], value: stats.person, start: "" },
      rkind: { key: "rkind", title: t("routine_filter_type"), options: [["", t("filter_all")], ["everyday", t("routine_kind_everyday")], ["other", t("routine_kind_other")]], value: stats.rkind, start: "" },
      often: { key: "often", title: t("rs_often"), options: [["", t("filter_all")], ["daily", t("rs_often_daily")], ["some", t("rs_often_some")], ["weeks", t("rs_often_weeks")]], value: stats.often, start: "" },
      rstars: { key: "rstars", title: t("home_card_stars"), options: [["", t("filter_all")], ["with", t("rs_stars_with")], ["without", t("rs_stars_without")]], value: stats.rstars, start: "" },
      rsort: { key: "rsort", title: t("rs_sort"), options: [["name", t("sort_name")], ["most", t("rs_sort_most")], ["least", t("rs_sort_least")]], value: stats.rsort, start: "name" } };
    // One row (#3b): the section menu and Filter, then a line that says which period is shown and what it's compared with.
    const section = el("select", { class: "stat-section", "aria-label": t("stat_section"), onchange: (e) => change("section", e.target.value) },
      STAT_SECTIONS.map((k) => el("option", { value: k, selected: k === stats.section }, t("s_" + k))));
    // Own dates count as soon as both are there and in order, with no button to tap (UX-46).
    const dates = { first, last }, wrong = el("p", { class: "small problem", role: "alert", hidden: true }, t("dates_order"));
    const setDate = (key, v) => {
      dates[key] = v;
      wrong.hidden = !dates.first || !dates.last || dates.first <= dates.last;
      if (!wrong.hidden || !dates.first || !dates.last) return;  // what is shown stays until the dates are right
      Object.assign(stats, dates); viewStats();
    };
    const bar = el("div", { class: "stat-bar" },
      filterBar({ search: section, groups: narrows.map((k) => all[k]).filter(Boolean), apply: (picks) => { Object.assign(stats, picks); viewStats(); } }),
      narrows.includes("period") && stats.period === "custom" && el("div", { class: "grid2" }, field(t("stat_from"), { type: "date", value: first }, (v) => setDate("first", v)), field(t("stat_to"), { type: "date", value: last }, (v) => setDate("last", v))),
      narrows.includes("period") && stats.period === "custom" && wrong,
      narrows.includes("period") && el("p", { class: "small" }, [t("p_" + stats.period), stats.period === "all" || stats.section !== "overview" ? "" : t("stat_compare", { a: niceDate(r.before_first), b: niceDate(r.before_last) })].filter(Boolean).join(" · ")));
    const compare = stats.period !== "all";
    const none = !r.now.receipts && !s.consumption.length && !s.tasks.length;
    // Contracts (C1): their own figure, a tile that opens Contracts like the others open what they count. It shows
    // even in a period with no receipts, as contracts are paid anyway.
    const contractsCard = () => deals?.cents > 0 && el("button", { class: "card link-card", type: "button", "aria-label": `${t("contracts")}: ${money(deals.cents)}`,
      onclick: () => { setBackTo({ go: viewStats, label: "statistics" }); viewContracts(); } },
      areaChip("file", "contracts"), el("span", { class: "grow" }, el("span", { class: "bold block" }, t("contracts")), el("span", { class: "tag block" }, t("con_stats_row"))),
      el("span", { class: "link-card-value" }, money(deals.cents)), icon("forward"));
    const overview = () => [el("div", { class: "card tiles" },
        statTile(t("spent"), money(r.now.spent), r.now.spent, compare && r.before.spent, true, () => openCounted("items")),
        statTile(t("stat_receipts"), String(r.now.receipts), r.now.receipts, compare && r.before.receipts, false, () => openCounted("receipts")),
        statTile(t("stat_average"), r.now.average != null ? money(r.now.average) : "–", r.now.average, compare && r.before.average, true, () => openCounted("receipts")),
        statTile(t("stat_saved"), money(r.now.saved), r.now.saved, compare && r.before.saved, false, () => { Object.assign(stats, { section: "explore", measure: "saved", by: "store" }); viewStats(); }),
        r.now.waste != null && statTile(t("stat_waste"), money(r.now.waste), r.now.waste, compare && r.before.waste, true, () => change("section", "use")),
        statTile(t("stat_items"), dec(Math.round(r.now.items * 100) / 100), r.now.items, compare && r.before.items, false, () => openCounted("items"))),
      contractsCard(),
      out.items.length > 0 && standsOutCard(out.items),
      r.findings.length > 0 && el("div", { class: "card" }, el("h3", {}, t("stat_notice")), r.findings.map((f) => el("div", { class: "item" }, findingText(f)))),
      r.now.receipts > 0 && el("div", { class: "card" }, el("h3", {}, t(r.trend_by === "week" ? "trend_week" : "by_month")), trendColumns(r.trend, r.trend_by))];
    const known = s.price_products.some((p) => p.product_id === statProduct);
    if (!known) setStatProduct(s.price_products[0]?.product_id ?? null);
    const priceBox = el("div");
    const prices = () => [cheapestCard(cheap), el("div", { class: "card" }, el("h3", {}, t("price_changes")), s.price_products.length ? el("label", {}, t("pick_product"), el("select", { onchange: (e) => { setStatProduct(+e.target.value); drawPrice(priceBox); } },
      s.price_products.map((p) => el("option", { value: p.product_id, selected: p.product_id === statProduct }, shown(p.product))))) : el("p", { class: "small" }, t("need_two_prices")), priceBox)];
    const proof = s.no_receipt.entered || s.no_receipt.estimated || s.no_receipt.unknown;
    const use = () => [s.consumption.length > 0 ? el("div", { class: "card" }, el("h3", {}, t("used_thrown")),
        el("div", { class: "legend" }, el("span", {}, el("i", { class: "key used" }), t("legend_used")), el("span", {}, el("i", { class: "key thrown" }), t("legend_thrown"))),
        (() => { const top = Math.max(...s.consumption.map((x) => x.used + x.thrown), 1); return s.consumption.map((x) => el("div", { class: "bar-row" }, el("div", { class: "row between" }, el("span", {}, shown(x.product)), el("span", { class: "bold" }, `${dec(x.used)} / ${dec(x.thrown)}${x.unit ? " " + x.unit : ""}`)),
          el("div", { class: "bar-track split" }, x.used > 0 && el("div", { class: "bar-fill", style: `width:${x.used / top * 100}%` }), x.thrown > 0 && el("div", { class: "bar-fill alt", style: `width:${x.thrown / top * 100}%` })))); })(),
        chartTable([t("name"), t("legend_used"), t("legend_thrown")], s.consumption.map((x) => [shown(x.product), dec(x.used), dec(x.thrown)]))) : el("p", { class: "small" }, t("no_period_data")),
      s.medicines_expiring.length > 0 && el("div", { class: "card" }, el("h3", {}, t("medicines_soon")), s.medicines_expiring.map((m) => el("div", { class: "item" }, m.product, el("span", { class: "tag" }, niceDate(m.expires_on))))),
      proof ? el("div", { class: "card" }, el("h3", {}, t("no_receipt_title")), el("p", { class: "small" }, t("no_receipt_note")),
        el("div", { class: "item" }, t("typed_prices"), el("span", { class: "bold" }, money(s.no_receipt.entered))), el("div", { class: "item" }, t("estimated_prices"), el("span", { class: "bold" }, "≈ " + money(s.no_receipt.estimated))), el("div", { class: "item" }, t("unknown_prices"), el("span", { class: "bold" }, String(s.no_receipt.unknown)))) : null];
    const names = new Map(family.map((p) => [p.id, p.name]));
    const routineList = el("div");
    const drawRoutineList = () => { const rows = routineStatRows(habits, names); routineList.replaceChildren(...(rows.length ? rows : [el("p", { class: "small" }, t("rs_none"))])); };
    const peopleTasks = () => [habits.length > 0 && el("div", { class: "card" }, el("h3", {}, t("routines_this_month")),
        el("input", { type: "search", class: "wide", value: stats.rsearch, placeholder: t("rs_search"), "aria-label": t("rs_search"), oninput: (e) => { stats.rsearch = e.target.value; drawRoutineList(); } }),
        (drawRoutineList(), routineList)),
      s.tasks.length > 0 && el("div", { class: "card" }, el("h3", {}, t("tasks_done")), barRows(s.tasks.map((x) => ({ ...x, value: x.count })), (x) => x.label || t("everyone"), String)),
      !habits.length && !s.tasks.length && el("p", { class: "small" }, t("no_period_data"))];
    const body = none && stats.section === "overview" ? [el("p", { class: "small" }, t("no_period_data")), contractsCard()] : ({ overview, explore: () => exploreCard(r), prices, use, people_tasks: peopleTasks })[stats.section]();
    show(backToMore("statistics"), el("h2", {}, t("statistics")), bar, ...body.filter(Boolean));
    if (stats.section === "prices") drawPrice(priceBox);
  } catch (e) { loadFailed(e, { title: t("statistics"), again: viewStats }); }
}

export async function correctReceipt(r, lineId = null) {
  await loadCategories();
  setPhotoUrl(null);
  const correcting = { correcting: r.id, store: r.store, branch: r.branch, currency: r.currency, date: r.purchased_on, total_cents: r.total_cents,
    lines: r.lines.map((l) => ({ ...l, purchase_id: l.id })) };
  const printed = receiptLanguage();  // a saved receipt is corrected in its own language too
  if (printed) correcting.lines.forEach((l) => { l.name = inLanguage(l.name, printed); l.other_name = writtenIn(l.name, otherOf(printed)); });
  setReview(correcting);
  // Opened from one line of the receipt (Hadi, 10 Dec 2026): that line is open, and its name has the caret.
  const at = lineId == null ? -1 : correcting.lines.findIndex((l) => l.purchase_id === lineId);
  openReviewLine(correcting.lines[at] || null);
  drawReview();
  fillOtherNames();
  const line = at < 0 ? null : document.querySelectorAll("main .receipt-line")[at];
  if (line) { line.scrollIntoView({ block: "center" }); line.querySelector("input")?.focus({ preventScroll: true }); }
}
// Purchases' filter, kept while the app is open. range: { from, to } when Statistics opened it for a period (#6).
export const buys = { search: "", month: "", range: null, store: "", category: "", person: "", source: "", view: "items" };
