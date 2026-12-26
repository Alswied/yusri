// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The market page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { page, loadFailed, failedCard } from "../chrome.js";
import { $, counted, amount, api, el, filterBar, home, icon, lang, modal, money, niceDate, dotted, leftToRight, onItsOwn, person, post, problem, putJson, quietShow, setQuietShow, shortUnit, show, shown, shownNumber, sure, t, tab, toast, typedNumber, decimalMark, localeTag } from "../core.js";
import { dateControl } from "../date-picker.js";
import { colour } from "./calendar.js";
import { chartTable } from "./charts.js";
import { asked } from "./home.js";
import { backLink, isAdmin, placeBack, placeTabs, placeTitle } from "./models.js";
import { barcodeButton, field, fileButton } from "./scan.js";

// Market data: product and price files a person brings. The page shows how full a file is and what an import
// would do, before anything is saved. Yusri fetches nothing itself.
const MARKET_CHOICES = ["name", "brand", "pack", "category", "price"], MARKET_COLUMNS = ["barcode", "name", "brand", "pack", "category", "market", "price", "kind", "valid_from", "valid_to", "date"];
export const num = (n) => Number(n || 0).toLocaleString(localeTag());
const marketBusy = () => show(el("div", { class: "busy", role: "status" }, el("div", { class: "spin" }), el("div", { class: "bold" }, t("mk_reading")), el("div", { class: "small" }, t("mk_reading_hint"))));
const marketCounts = (c) => t("mk_counts", { a: num(c.new), b: num(c.updated), u: num(c.unchanged), s: num(c.skipped) });
const marketBack = () => el("button", { class: "link", onclick: viewMarket }, icon("back"), t("market_title"));
const marketSize = (m) => { if (!m.pack_amount) return m.pack_text;
  const n = String(m.pack_amount).replace(".", decimalMark());
  return m.pack_unit === "piece" ? `${n} ${t(m.pack_amount === 1 ? "unit_piece_one" : "unit_piece")}` : leftToRight(`${n} ${m.pack_unit}`); };
export async function viewMarket() {
  page("market");
  try {
    const o = await api("/api/market");
    const open = (source, name, file) => marketPreview({ source, name, file, options: { mapping: {}, fields: null, require: [], data_date: null, market: null, include_unusual: false, skip_no_price: false, sheet: null, name_language: null, app_language: lang } });
    show(backLink(), el("h2", {}, t("market_title")),
      el("div", { class: "card" }, el("h3", {}, t("mk_bring")), el("p", { class: "small" }, t("mk_bring_hint")),
        fileButton("primary wide", t("mk_choose"), { accept: ".csv,.tsv,.txt,.json,.jsonl,.xlsx,text/csv,text/plain,application/json,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", onfile: (file) => open("upload", file.name, file), look: "file" }),
        // Yusri ships no list any more: the address to copy, the family opens it in its own browser. Yusri fetches nothing.
        el("p", { class: "small" }, t("mk_get_hint")),
        el("div", { class: "row between" }, el("code", { class: "place-path" }, o.data_url),
          el("button", { class: "mini", type: "button", "aria-label": t("phone_copy"), title: t("phone_copy"),
            onclick: async () => { try { await navigator.clipboard.writeText(o.data_url); toast(t("phone_copied")); } catch { prompt(t("phone_copy_by_hand"), o.data_url); } } }, icon("copy"))),
        el("p", { class: "tag mk-folder" }, t("mk_folder"), " ", el("span", { class: "mk-path" }, o.folder)),
        o.files.length ? o.files.map((f) => el("button", { class: "secondary wide", onclick: () => open("folder", f.name) }, icon("file"), `${f.name} · ${niceDate(f.modified)}`)) : el("p", { class: "small" }, t("mk_folder_empty"))),
      el("div", { class: "card" }, el("h3", {}, t("mk_stored")),
        o.products ? [el("div", { class: "tiles" }, el("div", { class: "tile" }, el("div", { class: "tag" }, t("mk_products")), el("div", { class: "hero" }, num(o.products))),
          el("div", { class: "tile" }, el("div", { class: "tag" }, t("mk_prices")), el("div", { class: "hero" }, num(o.prices)))),
          el("p", { class: "small" }, icon("calendar"), " ", t("mk_from", { d: niceDate(o.newest) })),
          o.products_stale && el("div", { class: "notice" }, counted("mk_products_old", Math.round(o.stale_days / 7))),
          ...o.markets.map((m) => el("div", { class: "item" }, el("div", { class: "grow" }, el("div", { class: "bold" }, m.market), el("div", { class: m.stale ? "tag soon" : "tag" }, t("mk_from", { d: niceDate(m.newest) }))), el("div", { class: "right tag" }, num(m.prices)))),
          el("button", { class: "secondary wide", style: "margin-top:12px", onclick: () => { pcFromMore = false; viewMarketPick(); } }, icon("chart"), t("mk_compare")),
          el("button", { class: "secondary wide", style: "margin-top:8px", onclick: () => viewMarketEntries() }, icon("edit"), t("mk_entries"), o.fixed ? el("span", { class: "tag" }, ` · ${t("mk_fixed_n", { n: num(o.fixed) })}`) : null)]
          : el("p", { class: "small" }, t("mk_none"))),
      o.imports.length > 0 && el("div", { class: "card" }, el("h3", {}, t("mk_imports")),
        o.imports.map((i) => el("div", { class: "item" }, el("div", { class: "grow" }, el("div", { class: "bold clip-line" }, i.filename),
          el("div", { class: "tag" }, `${niceDate(i.created_at.slice(0, 10))} · ${t("mk_kind_" + i.kind)}${i.undone_at ? " · " + t("mk_was_undone") : ""}`),
          el("div", { class: "tag" }, marketCounts({ new: i.rows_new, updated: i.rows_updated, unchanged: i.rows_unchanged, skipped: i.rows_skipped }))),
          // The newest is taken back exactly (Undo); an older one loses only what it alone brought (Remove).
          i.can_undo && el("button", { class: "secondary", onclick: async () => {
            if (!(await sure(t(i.newest ? "mk_undo_sure" : "mk_remove_sure"), { yes: t(i.newest ? "mk_undo" : "mk_remove"), danger: true }))) return;
            try { await post(`/api/market/imports/${i.id}/undo`, {}); toast(t(i.newest ? "mk_undone" : "mk_removed")); } catch (e) { problem(e); }
            viewMarket();
          } }, t(i.newest ? "mk_undo" : "mk_remove"))))));
  } catch (e) { loadFailed(e, { title: t("market_title"), again: viewMarket, back: backLink() }); }
}
async function marketPreview(state) {
  marketBusy();
  let p;
  try {
    const form = new FormData();
    if (state.file) { form.append("file", state.file, state.file.name); form.append("modified", new Date(state.file.lastModified || Date.now()).toISOString()); }
    form.append("source", state.source); form.append("name", state.name); form.append("options", JSON.stringify(state.options));
    p = await api("/api/market/preview", { method: "POST", body: form });
  } catch (e) { problem(e); return viewMarket(); }
  Object.assign(state, { file: null, source: p.source, name: p.name });
  const o = state.options, again = () => marketPreview(state), headers = p.columns.map((c) => c.header);
  if (!o.fields) o.fields = MARKET_CHOICES.filter((f) => p.fields[f].mapped);
  if (!o.data_date) o.data_date = p.data_date;
  if (!o.name_language) o.name_language = p.name_language;  // as told or guessed, so the import keeps what the page shows
  const fieldRow = (f) => {
    const info = p.fields[f], can = MARKET_CHOICES.includes(f);
    if (!info.mapped) return el("div", { class: "mk-row off" }, el("span", { class: "mk-box" }), el("div", { class: "grow" }, el("div", {}, t("mk_f_" + f)), el("div", { class: "tag" }, t("mk_not_in_file"))), el("span", { class: "mk-pct" }, "–"));
    return el("label", { class: "mk-row" }, can ? el("input", { type: "checkbox", checked: o.fields.includes(f), "aria-label": t("mk_f_" + f), onchange: (e) => { o.fields = e.target.checked ? [...o.fields, f] : o.fields.filter((x) => x !== f); again(); } }) : el("span", { class: "mk-box" }, icon("check")),
      el("div", { class: "grow" }, el("div", {}, t("mk_f_" + f)), el("div", { class: "bar-track mk-track" }, el("div", { class: "bar-fill", style: `width:${info.percent}%` }))),
      el("span", { class: "bold mk-pct", title: `${num(info.filled)} / ${num(p.rows)}` }, `${info.percent}%`));
  };
  const needs = (fields) => fields.every((f) => o.require.includes(f)), need = (fields, on) => { o.require = on ? [...new Set([...o.require, ...fields])] : o.require.filter((f) => !fields.includes(f)); again(); };
  const priced = p.fields.price.mapped, reasons = Object.entries(p.skipped).sort((a, b) => b[1] - a[1]);
  page("market");
  show(marketBack(), el("h2", {}, t("mk_import")),
    el("div", { class: "card" }, el("div", { class: "bold clip-line" }, icon("file"), " ", p.name),
      el("div", { class: "tag" }, `${t("mk_kind_" + p.kind)} · ${p.size < 1e6 ? Math.max(Math.round(p.size / 1e3), 1) + " KB" : Math.round(p.size / 1e6) + " MB"} · ${p.format.toUpperCase()}`),
      p.sheets.length > 1 && el("label", { style: "margin-top:10px" }, t("mk_sheet"), el("select", { "aria-label": t("mk_sheet"), onchange: (e) => { Object.assign(o, { sheet: e.target.value, mapping: {}, fields: null, name_language: null }); again(); } },
        p.sheets.map((n) => el("option", { value: n, selected: n === p.sheet }, n))), el("span", { class: "tag" }, t("mk_sheet_hint"))),
      p.imported_before && el("div", { class: "notice", style: "margin-top:10px" }, t("mk_again", { d: niceDate(p.imported_before.slice(0, 10)) })),
      el("div", { class: "tiles", style: "margin-top:12px" }, el("div", { class: "tile" }, el("div", { class: "tag" }, t("mk_rows")), el("div", { class: "hero" }, num(p.rows))),
        el("div", { class: "tile" }, el("div", { class: "tag" }, t("mk_complete")), el("div", { class: "hero" }, `${p.complete_percent}%`)))),
    el("div", { class: "card" }, el("p", { class: "small" }, t("mk_how_full")),
      ["barcode", ...MARKET_CHOICES, ...(priced ? ["market"] : [])].map(fieldRow),
      priced && (!p.fields.market.filled || o.market != null) && el("label", { style: "margin-top:10px" }, t("mk_market_name"), el("input", { value: o.market || "", placeholder: "REWE", onchange: (e) => { o.market = e.target.value.trim() || null; again(); } }), el("span", { class: "tag" }, t("mk_market_hint"))),
      el("label", { style: "margin-top:10px" }, t("mk_file_date"), dateControl({ value: o.data_date || "", "aria-label": t("mk_file_date"), onchange: (e) => { o.data_date = e.target.value || null; again(); } })),
      p.name_language && el("label", { style: "margin-top:10px" }, t("mk_names_in"), el("select", { "aria-label": t("mk_names_in"), onchange: (e) => { o.name_language = e.target.value; again(); } },
        ["de", "en"].map((l) => el("option", { value: l, selected: l === p.name_language }, t("mk_lang_" + l)))), el("span", { class: "tag" }, t("mk_names_in_hint"))),
      el("label", { class: "tick mk-opt" }, el("input", { type: "checkbox", checked: needs(["name"]), onchange: (e) => need(["name"], e.target.checked) }), t("mk_need_name")),
      el("label", { class: "tick mk-opt" }, el("input", { type: "checkbox", checked: needs(["name", "brand", "pack"]), onchange: (e) => need(["name", "brand", "pack"], e.target.checked) }), t("mk_need_all")),
      o.skip_no_price && el("label", { class: "tick mk-opt" }, el("input", { type: "checkbox", checked: true, onchange: (e) => { o.skip_no_price = e.target.checked; again(); } }), t("mk_skip_no_price")),
      (p.skipped.unusual || o.include_unusual) && el("label", { class: "tick mk-opt" }, el("input", { type: "checkbox", checked: o.include_unusual, onchange: (e) => { o.include_unusual = e.target.checked; again(); } }), t("mk_unusual")),
      el("details", {}, el("summary", {}, t("mk_columns")), el("p", { class: "small" }, t("mk_columns_hint")),
        MARKET_COLUMNS.map((f) => el("label", {}, t("mk_f_" + f), el("select", { onchange: (e) => { o.mapping[f] = e.target.value; again(); } },
          el("option", { value: "" }, t("mk_col_none")), headers.map((h) => el("option", { value: h, selected: p.columns.some((c) => c.header === h && c.field === f) }, h))))))),
    el("div", { class: "card" }, el("div", { class: "bold" }, marketCounts(p.counts)),
      p.counts.older > 0 && el("p", { class: "small" }, counted("mk_older", p.counts.older, { n: num(p.counts.older) })),
      priced && el("p", { class: "small" }, t("mk_products_too", { a: num(p.products.new), b: num(p.products.updated) })),
      // Kept as products, only their price left out: an offer that ended, a price that can't be read.
      Object.keys(p.no_price || {}).length > 0 && el("details", {}, el("summary", {}, t("mk_no_price", { n: num(Object.values(p.no_price).reduce((a, b) => a + b, 0)) })),
        el("p", { class: "small" }, t("mk_no_price_hint")),
        el("label", { class: "tick mk-opt" }, el("input", { type: "checkbox", checked: !!o.skip_no_price, onchange: (e) => { o.skip_no_price = e.target.checked; again(); } }), t("mk_skip_no_price")),
        Object.entries(p.no_price).sort((a, b) => b[1] - a[1]).map(([why, n]) => el("div", { class: "row small skip-row" }, el("span", { class: "grow" }, t("mk_s_" + why)), el("span", { class: "bold" }, num(n))))),
      p.uncertain > 0 && el("p", { class: "small" }, counted("mk_uncertain", p.uncertain, { n: num(p.uncertain) })),
      reasons.length > 0 && el("details", {}, el("summary", {}, t("mk_skipped_why")), reasons.map(([why, n]) => el("div", { class: "row small skip-row" }, el("span", { class: "grow" }, t("mk_s_" + why)), el("span", { class: "bold" }, num(n)),
        el("button", { type: "button", class: "mini", "aria-label": t("mk_why_more"), title: t("mk_why_more"), onclick: () => skipInfo(why, n) }, icon("info"))))),
      p.samples.length > 0 && el("details", {}, el("summary", {}, t("mk_sample")), el("div", { class: "mk-table" }, el("table", {}, el("thead", {}, el("tr", {}, ["barcode", "name", "brand", "pack"].map((f) => el("th", { scope: "col" }, t("mk_f_" + f))))),
        el("tbody", {}, p.samples.map((s) => el("tr", {}, [s.barcode, s.name, s.brand, marketSize(s)].map((c) => el("td", {}, c || "")))))))),
      el("button", { class: "primary wide", style: "margin-top:12px", onclick: async () => {
        marketBusy();
        try { const r = await post("/api/market/import", { source: state.source, name: state.name, options: o, person_id: person?.id }); toast(t("mk_imported", { a: num(r.counts.new), b: num(r.counts.updated) })); } catch (e) { problem(e); }
        viewMarket();
      } }, t("mk_import"))));
}
// Why a kind of row is left out, in plain words: what it is, why Yusri skips it, and what a person can do.
const skipInfo = (why, n) => modal((finish) => [el("h3", { class: "row" }, icon("info"), t("mk_s_" + why)), el("p", { class: "bold" }, n === 1 ? t("mk_row_left_out") : counted("mk_rows_left_out", n, { n: num(n) })),
  el("p", { class: "info-text" }, t("mk_x_" + why)), el("button", { class: "secondary wide", onclick: () => finish(null) }, t("close"))]);
// Price check (Preisvergleich): every bought product the market data knows, grouped by what it would save. The server
// works out every figure (household/pricecheck.py); this page only draws them, and text goes in as text.
const marketPickAt = { q: "", show: "all", y: 0 };
export let pcFromMore = false;  // opened as a tab of Purchases: its back link goes to More, not to Import market data
const PC_GROUPS = ["cheaper", "cheap", "unclear"];
// The questions answered during this visit stay on the page with a way back, so a wrong tap costs one more tap.
let pcSaid = [];
const PC_ASK_FIRST = 10;  // questions shown at once; the rest come on a tap
const PC_COLOURS = ["var(--brand)", "var(--series-1)", "var(--series-2)", "var(--warn)", "var(--soft)"];
const pcWhole = (n) => leftToRight(home.before ? `${home.symbol}${n}` : `${n}\u00a0${home.symbol}`);
const pcUnit = (u) => (u === "piece" ? t("unit_piece_one") : u);
const pcSize = (per) => marketSize({ pack_amount: per.size[0], pack_unit: per.size[1] });
// A price as the product shows it: per pack when every purchase had the same size, with that size (1,79 €/250 g),
// since a market's pack may differ; else per kg, litre or piece.
const pcMoney = (v, per) => {
  if (v == null) return "–";
  const text = per && !per.pack ? `${money(v)}/${pcUnit(per.unit)}` : per?.size ? `${money(v)}/${pcSize(per)}` : money(v);
  return leftToRight(text).replace(/ /g, "\u00a0");
};
const pcScale = (per) => (per.pack ? (per.size ? t("pc_per_pack", { s: pcSize(per) }) : t("pc_per_item")) : t("pc_per", { u: pcUnit(per.unit) }));
// How many purchases a figure stands on; "3 of 5" when some had no size, or one in another unit, and are left out.
const pcBased = (n, m = n) => (m > n ? counted("pc_based_of", m, { n, m }) : counted("pc_based", n));
const pcSources = (list) => list.length > 0 && el("p", { class: "small pc-caveat" }, t("pc_sources", { f: dotted(list.map(([f, d]) => `${f} (${niceDate(d)})`), ", ") }));
const svgOf = (W, H, label) => {
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`); if (label) { svg.setAttribute("role", "img"); svg.setAttribute("aria-label", label); } else svg.setAttribute("aria-hidden", "true");
  const mark = (tag, attrs, text) => { const n = document.createElementNS(ns, tag); Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v)); if (text != null) n.textContent = text; svg.append(n); return n; };
  return [svg, mark];
};
// A tiny line of what the family paid, with the best market price dashed: only in the "cheaper elsewhere" group.
function pcSpark(values, best) {
  if (!values || values.length < 2) return null;
  const W = 64, H = 24, all = best != null ? [...values, best] : values, lo = Math.min(...all), hi = Math.max(...all), span = hi - lo || 1;
  const y = (v) => H - 3 - (v - lo) / span * (H - 6), x = (i) => 2 + i * (W - 4) / (values.length - 1);
  const [svg, mark] = svgOf(W, H);
  svg.setAttribute("class", "pc-spark"); svg.setAttribute("width", W); svg.setAttribute("height", H);
  if (best != null) mark("line", { x1: 2, x2: W - 2, y1: y(best), y2: y(best), class: "pc-ref" });
  mark("polyline", { points: values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" "), class: "pc-own" });
  mark("circle", { cx: x(values.length - 1), cy: y(values[values.length - 1]), r: 2.5, class: "pc-last" });
  return svg;
}
// Yes to a shop's own brand can only mean similar: another shop sells something like it, never the same thing (P5).
const yesWord = (m) => (m.similar ? "pc_similar" : "mk_same");
const sayMatch = (productId, key, same, barcode) => post("/api/market/matches", { product_id: productId, key, same, person_id: person?.id, ...(barcode && { barcode }) });
// Scan to confirm (P4): the pack's own barcode says which of the entries asked about it is, whatever their names.
const scanToConfirm = (productId, entries, found) => barcodeButton("link pc-scan", t("pc_scan"), async (code) => {
  if (!code) return;
  let r;
  try { r = await api(`/api/market/scan?${new URLSearchParams({ product_id: productId, barcode: code })}`); } catch (e) { return problem(e); }
  if (r.result === "asked") return found(entries.find((m) => m.key === r.entry.key) || r.entry, code);
  if (r.result !== "other") return toast(t("pc_scan_" + r.result));
  if (await sure(t("pc_scan_other", { x: dotted([r.entry.name, r.entry.brand, marketSize(r.entry)]) }), { yes: t("mk_same") })) found(r.entry, code);
}, true);
// After "same", the entry's pack size can be taken over with one tap, when nothing says what one pack of ours holds.
// Whose pack size was taken over with "same": it goes again when that answer is taken back, wherever that is done.
const packsTaken = new Set(), packId = (productId, key) => `${productId} ${key}`;
async function takeEntryPack(productId, m) {
  try { await putJson(`/api/market/pack/${productId}`, { person_id: person?.id, pack_amount: m.pack_amount, pack_unit: m.pack_unit }); packsTaken.add(packId(productId, m.key)); toast(t("pc_pack_saved")); return true; } catch (e) { problem(e); return false; }
}
export async function viewMarketPick(back = false) {
  page("pricecheck");
  if (back !== true) { Object.assign(marketPickAt, { q: "", y: 0, all: false }); pcSaid = []; }
  let o;
  try { o = await api("/api/market/check"); } catch (e) { return loadFailed(e, { title: placeTitle("pricecheck", "pc_title"), again: () => viewMarketPick(back), back: placeBack("pricecheck") }); }
  const all = PC_GROUPS.flatMap((g) => o.groups[g]), unknown = o.without - o.maybe.length;
  // Wide screens: the summary and "cheaper elsewhere" on the left, the other two groups on the right.
  const left = el("div", {class:"pc-results"}), right = el("div"), asking = el("div"), list = el("div", {class:"pc-list"});
  const row = (r) => {
    const you = pcMoney(r.typical, r.per), b = r.best;
    // The group comes from normal prices; a cheaper offer is named beside them, never counted.
    const offer = b && b.offer && b.value < r.typical ? t("pc_r_offer", { m: b.market, v: pcMoney(b.value, r.per), d: niceDate(b.valid_to) }) : null;
    const sub = r.group === "cheaper" ? dotted([t("pc_r_at", { m: r.best_normal.market, v: pcMoney(r.best_normal.value, r.per), y: you }), r.best_normal.similar && t("pc_r_similar"), offer])
      : r.group === "cheap" ? dotted([t("pc_r_cheap", { y: you }), offer])
      : dotted([t("pc_r_you", { s: r.paid.store || t("pc_by_hand"), y: money(r.paid.item) }), ...(r.side || []).map((p) => `${p.market} ${money(p.price_cents)}${p.size ? ` (${marketSize({ pack_amount: p.size[0], pack_unit: p.size[1] })})` : ""}`)]);
    const open = r.group === "cheaper" && !r.saving_year ? (r.saving_small ? t("pc_small", { e: pcWhole(2) }) : t("pc_year_unknown")) : null;
    const basis = r.group !== "unclear" && r.evidence ? counted("pc_basis", r.evidence.typical_purchases) : null;
    const freshness = r.evidence && dotted([t("pc_market_date", { d: niceDate(r.evidence.data_date) }), r.evidence.stale ? t("pc_market_stale", { w: r.evidence.weeks }) : null]);
    const gap = r.group === "cheaper" && r.gap > 0 ? t("pc_gap", { d: pcMoney(r.gap, r.per) }) : null;
    const note = dotted([r.group === "unclear" ? t("pc_why_" + r.why) : null, gap, open, basis,
      r.all_purchases > r.purchases ? pcBased(r.purchases, r.all_purchases) : null, freshness]);
    const right = r.group === "cheaper" && r.saving_year ? el("div", { class: "pc-save" }, `≈ ${pcWhole(r.saving_year)}`, el("span", { class: "tag" }, t("pc_year"))) : null;
    // The whole line shows, over as many lines as it needs; only an amount, its currency
    // and its size never part (Hadi, 23 Dec 2026): \u2060 after a slash keeps "5.51 €/500 g" together, also in Arabic.
    const whole = (text) => text && text.replaceAll(` ${home.symbol}`, `\u00a0${home.symbol}`).replaceAll("/", "/\u2060");
    const summary = el("span", {class:"tag pc-row-text"}, whole(sub));
    const evidence = note && el("div", {class:"tag pc-row-text pc-evidence" + (open && !r.saving_small ? " pc-open" : "")}, whole(note));
    const open_ = () => {
      marketPickAt.y = window.scrollY;
      viewMarketCompare({id:r.product_id,name:r.name});
    };
    return el("div", {class:"item pc-product-row", role:"button", tabindex:0, onclick:open_, onkeydown:(event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); open_(); }
    }},
      el("div", {class:"grow"}, el("div", {class:"bold pc-row-text"}, shown(r.name)),
        el("div", {class:"row pc-sub"}, r.group === "cheaper" ? pcSpark(r.spark, r.best_normal.value) : null, summary),
        evidence),
      right, icon("forward"));
  };
  // Is this the same? Near names in the price list, most bought first (P1). Nothing here counts until someone says same.
  const entryText = (m) => dotted([m.name, m.brand, marketSize(m)]);
  const answer = async (r, m, same, barcode) => {
    marketPickAt.y = window.scrollY;
    try { await sayMatch(r.product_id, m.key, same, barcode); } catch (e) { return problem(e); }
    pcSaid.unshift({ id: r.product_id, name: r.name, key: m.key, text: entryText(m), said: !same ? "mk_not_same" : barcode ? "pc_l_identical" : m.similar ? "pc_similar" : "mk_same", pack: same && m.takes_pack ? m : null });
    viewMarketPick(true);
  };
  const takePack = async (said) => {
    marketPickAt.y = window.scrollY;
    if (await takeEntryPack(said.id, said.pack)) { said.pack = null; viewMarketPick(true); }
  };
  const takeBack = async (said) => {
    marketPickAt.y = window.scrollY;
    if (await takeAnswerBack(said.id, said.key)) { pcSaid = pcSaid.filter((x) => x !== said); viewMarketPick(true); }
  };
  const saidRow = (said) => el("div", { class: "item pc-said", role: "status" }, el("div", { class: "grow" }, el("div", { class: "bold" }, shown(said.name)),
    el("div", { class: "tag" }, dotted([t(said.said), said.text])),
    said.pack && el("button", { class: "link pc-take", onclick: () => takePack(said) }, icon("plus"), t("pc_pack_take", { s: marketSize(said.pack) }))), el("button", { class: "secondary", onclick: () => takeBack(said) }, t("mk_undo")));
  const question = (r) => el("div", { class: "pc-ask" }, el("div", { class: "bold" }, shown(r.name)),
    el("div", { class: "tag" }, dotted([r.times === 1 ? t("pc_bought_one") : t("pc_bought", { n: r.times }), r.paid.store || t("pc_by_hand"), money(r.paid.item),
      r.size && marketSize({ pack_amount: r.size[0], pack_unit: r.size[1] })])),
    ...r.entries.map((m) => el("div", { class: "item mk-suggest" }, el("div", { class: "grow" }, el("div", {}, entryText(m), m.size === "other" ? el("span", { class: "pill" }, t("pc_other_size")) : null, m.similar ? el("span", { class: "pill" }, t("pc_own_brand")) : null),
      el("div", { class: "tag" }, dotted(m.prices.map((p) => `${p.market} ${money(p.price_cents)}`)))),
      el("div", { class: "row" }, el("button", { class: "secondary", "aria-label": `${t("mk_not_same")}: ${entryText(m)}`, onclick: () => answer(r, m, false) }, t("mk_not_same")),
        el("button", { class: "primary", "aria-label": `${t(yesWord(m))}: ${entryText(m)}`, onclick: () => answer(r, m, true) }, icon("check"), t(yesWord(m)))))),
    r.entries.some((m) => m.barcode) && scanToConfirm(r.product_id, r.entries, (m, code) => answer(r, m, true, code)));
  const askSection = (rows) => {
    const first = marketPickAt.all ? rows : rows.slice(0, PC_ASK_FIRST);
    return el("section", { class: "pc-group pc-maybe" }, el("div", { class: "pc-grouph" }, el("h3", {}, t("mk_suggest")), el("span", { class: "tag" }, num(rows.length))),
      el("div", { class: "card" }, el("p", { class: "small" }, t("pc_maybe_hint")), ...pcSaid.map(saidRow), ...first.map(question),
        first.length < rows.length && el("button", { class: "secondary wide", onclick: () => { marketPickAt.all = true; draw(); } }, t("pc_maybe_more", { n: num(rows.length - first.length) }))));
  };
  const nothing = () => el("div", { class: "card pc-nothing" }, el("p", {}, t(o.why_empty ? "pc_empty_" + o.why_empty : "pc_empty")),
    isAdmin() && ["no_list", "no_prices", "old_prices"].includes(o.why_empty) && el("button", { class: "secondary wide", onclick: viewMarket }, icon("file"), t("market_title")));
  const draw = () => {
    const q = marketPickAt.q.trim().toLowerCase();
    const hit = (r) => !q || [r.name, shown(r.name)].some((x) => x?.toLowerCase().includes(q));
    const asks = ["all", "maybe"].includes(marketPickAt.show) ? o.maybe.filter(hit) : [];
    asking.replaceChildren(...(asks.length || pcSaid.length ? [askSection(asks)] : []));
    const blocks = PC_GROUPS.filter((g) => marketPickAt.show === "all" || marketPickAt.show === g).map((g) => [g, o.groups[g].filter(hit)]).filter(([, rows]) => rows.length);
    const section = ([g, rows]) => el("section", { class: "pc-group" }, el("div", { class: "pc-grouph" }, el("h3", {}, t("pc_g_" + g)), el("span", { class: "tag" }, num(rows.length))),
      el("div", { class: "card" }, rows.map(row)));
    const wide = blocks.length <= 1 || !blocks.some(([g]) => g === "cheaper");
    list.classList.toggle("pc-list-wide", wide);
    if (wide) {
      left.replaceChildren(...(blocks.length ? blocks.map(section) : asks.length || pcSaid.length ? [] : [all.length || o.maybe.length ? el("p", { class: "small" }, t("filter_none")) : nothing()]));
      right.replaceChildren();
    } else {
      left.replaceChildren(...blocks.filter(([g]) => g === "cheaper").map(section));
      right.replaceChildren(...blocks.filter(([g]) => g !== "cheaper").map(section));
    }
  };
  const top = o.groups.cheaper.filter((r) => r.saving_year).slice(0, 4);
  const hero = o.possible_year > 0 && el("div", { class: "card pc-hero" }, el("div", { class: "tag" }, t("pc_possible")), el("div", { class: "hero pc-big" }, t("pc_about", { e: pcWhole(o.possible_year) })),
    el("div", { class: "small" }, o.possible_count === 1 ? t("pc_possible_one") : counted("pc_possible_hint", o.possible_count)),
    el("div", { class: "pc-stack", "aria-hidden": "true" }, ...top.map((r, n) => el("div", { style: `flex:${r.saving_year};opacity:${1 - n * 0.22}` }))),
    el("div", { class: "legend pc-legend" }, ...top.map((r, n) => el("span", {}, el("i", { class: "dot small pc-dot", style: `opacity:${1 - n * 0.22}` }), onItsOwn(`${shown(r.name)} ${pcWhole(r.saving_year)}`)))));
  const side = el("div", { class: "pc-side" }, hero || null,
    filterBar({
      search: el("input", { type: "search", value: marketPickAt.q, placeholder: t("pc_search"), "aria-label": t("pc_search"), oninput: (e) => { marketPickAt.q = e.target.value; draw(); } }),
      groups: [{ key: "show", title: t("filter_show"), options: [["all", t("mk_show_all")], ["maybe", t("mk_suggest")], ...PC_GROUPS.map((g) => [g, t("pc_g_" + g)])], value: marketPickAt.show, start: "all" }],
      apply: (picks) => { marketPickAt.show = picks.show; viewMarketPick(true); } }), asking, left);
  list.replaceChildren(side, right);
  setQuietShow(back === true);
  try {
    // A tab of Purchases; opened from Import market data's Price check button it goes back there, without the tabs.
    const place = tab === "pricecheck" || pcFromMore;
    show(place ? placeBack("pricecheck") : marketBack(), el("h2", {}, place ? placeTitle("pricecheck", "pc_title") : t("pc_title")), place && placeTabs("pricecheck"),
      list,
      unknown > 0 && el("p", { class: "small pc-caveat" }, counted("pc_without", unknown, { n: num(unknown) })),
      pcSources(o.sources.map((s) => [s.filename, s.data_date])));
  } finally { setQuietShow(false); }
  draw();
  if (back === true) window.scrollTo(0, marketPickAt.y);
}
// One sentence of what stands out, made from the server's figures.
function pcSentence(i, per) {
  if (i.kind === "cheaper") {
    const paid = i.store ? t("pc_i_paid", { p: pcMoney(i.paid, per), s: i.store, d: niceDate(i.on) }) : t("pc_i_paid_hand", { p: pcMoney(i.paid, per), d: niceDate(i.on) });
    const n = i.normal, o = i.offer;
    const lists = n && t(n.weeks ? "pc_i_lists" : "pc_i_lists_fresh", { m: n.market, v: pcMoney(n.price, per), d: niceDate(n.data_date), w: n.weeks });
    // The yearly saving says what it stands on: the normal price, never an offer.
    const saving = n && i.saving_year ? t("pc_i_saving", { e: pcWhole(i.saving_year), m: n.market, v: pcMoney(n.price, per), y: pcMoney(i.typical, per) }) : "";
    const offer = o && t("pc_i_offer", { m: o.market, v: pcMoney(o.price, per), d: niceDate(o.valid_to) });
    return ["euro", [paid, lists, n && n.stale ? t("pc_i_stale") : "", saving, offer].filter(Boolean).join(" ")];
  }
  if (i.kind === "change") {
    const month = new Date(i.since + "T12:00:00").toLocaleDateString(localeTag(), { month: "long" });
    return [i.up ? "up" : "down", t(i.up ? "pc_i_up" : "pc_i_down", { m: month, n: i.percent, a: pcMoney(i.from, per), b: pcMoney(i.to, per) })];
  }
  const [first, ...rest] = i.shops;
  return ["star", [t("pc_i_shops", { s: first.store, n: first.count, p: pcMoney(first.price, per) }), ...rest.map((s) => t("pc_i_shops_more", { s: s.store, n: s.count, p: pcMoney(s.price, per) }))].join(", ") + "."];
}
// Twelve months: the family's own prices as dots coloured by shop, a thin line through them, and each market price
// as a dashed line across (an offer dotted, up to its last day).
function pcChart(k) {
  const lines = k.prices.filter((p) => !p.old && p.value != null), dots = k.chart;
  if (!dots.length && !lines.length) return null;
  const W = 340, H = 170, L = 6, R = 6, T = 10, B = 18, now = Date.now(), t0 = now - 365 * 864e5;
  const t1 = Math.max(now, ...lines.filter((p) => p.valid_to).map((p) => Date.parse(p.valid_to + "T12:00:00"))) + 7 * 864e5;
  const values = [...dots.map((d) => d.value), ...lines.map((p) => p.value)], lo = Math.min(...values) * 0.92, hi = Math.max(...values) * 1.05, span = hi - lo || 1;
  const x = (day) => L + (Date.parse(day + "T12:00:00") - t0) / (t1 - t0) * (W - L - R), y = (v) => T + (hi - v) / span * (H - T - B);
  const shops = [...new Set(dots.map((d) => d.store || t("pc_by_hand")))], colour = (s) => PC_COLOURS[shops.indexOf(s) % PC_COLOURS.length];
  const [svg, mark] = svgOf(W, H, t("pc_chart", { u: pcScale(k.per) }));
  svg.setAttribute("class", "line-chart pc-chart");
  const labelled = [];
  lines.forEach((p) => {
    const end = p.kind === "offer" && p.valid_to ? Math.min(x(p.valid_to), W - R) : W - R, at = y(p.value);
    mark("line", { x1: L, x2: end, y1: at, y2: at, class: p.kind === "offer" ? "pc-offer" : "pc-ref" });
    if (labelled.some((v) => Math.abs(v - at) < 12)) return;  // too close to a label already there: the prices list names it
    labelled.push(at);
    mark("text", { x: L + 2, y: at - 3, class: "axis" }, dotted([p.market, niceDate(p.data_date)]));
  });
  if (dots.length > 1) mark("polyline", { points: dots.map((d) => `${x(d.day)},${y(d.value)}`).join(" "), class: "pc-own" });
  dots.forEach((d) => mark("circle", { cx: x(d.day), cy: y(d.value), r: 4.5, fill: colour(d.store || t("pc_by_hand")), class: "pc-point" }));
  mark("text", { x: L, y: H - 4, class: "axis" }, niceDate(new Date(t0).toISOString().slice(0, 10)));
  mark("text", { x: W - R, y: H - 4, "text-anchor": "end", class: "axis" }, t("pc_today"));
  return el("div", { class: "card pc-chart-card" }, el("h3", {}, t("pc_chart", { u: pcScale(k.per) })), svg,
    el("div", { class: "legend pc-legend" }, ...shops.map((s) => el("span", {}, el("i", { class: "dot small", style: `background:${colour(s)}` }), s))),
    chartTable([t("date"), t("store"), t("price")], k.history.map((h) => [niceDate(h.day), h.store || t("pc_by_hand"),
      h.left_out ? dotted([money(h.item), t(h.left_out === "unknown" ? "pc_why_size_unknown" : "pc_left_other")]) : pcMoney(h.value, k.per)])));
}
async function takeAnswerBack(productId, key) {
  const id = packId(productId, key), pack = packsTaken.has(id);
  try { await api(`/api/market/matches?${new URLSearchParams({ product_id: productId, key, ...(pack && { pack: "true" }) })}`, { method: "DELETE" }); packsTaken.delete(id); return true; } catch (e) { problem(e); return false; }
}
async function viewMarketCompare(i) {
  page("pricecheck", i.id);
  try {
    const c = await api(`/api/market/compare?product_id=${i.id}`), again = () => viewMarketCompare(i), k = c.check;
    const decide = async (m, same, barcode) => {
      if (!same && packsTaken.has(packId(i.id, m.key)) && !(await takeAnswerBack(i.id, m.key))) return again();  // the size came with "same" and goes with it
      try { await sayMatch(i.id, m.key, same, barcode); } catch (e) { problem(e); return again(); }
      await again();
      if (same && m.takes_pack) toast(t(yesWord(m)), { label: t("pc_pack_take", { s: marketSize(m) }), run: async () => { if (await takeEntryPack(i.id, m)) again(); } });
    };
    const entry = (m) => dotted([m.name, m.brand, marketSize(m), m.barcode]);
    const undo = async (key) => { if (await takeAnswerBack(i.id, key)) again(); };
    const sameCheck = (c.matched.length > 0 || c.suggestions.length > 0 || c.not_same.length > 0) && el("details", { class: "card pc-same", open: !k && c.suggestions.length > 0 }, el("summary", {}, t("pc_same")),
      ...c.matched.map((m) => el("div", { class: "item" }, el("div", { class: "grow" }, el("div", {}, entry(m)),
        el("div", { class: "tag" }, t("pc_l_" + m.level)), el("div", { class: "tag" }, t("mk_from", { d: niceDate(m.data_date) }) + (m.fixed ? ` · ${t("mk_typed")}` : ""))),
        el("div", { class: "row" }, isAdmin() && el("button", { type: "button", class: "mini", "aria-label": t("mk_edit"), title: t("mk_edit"), onclick: () => editMarketEntry(m.key, again) }, icon("edit")),
          el("button", { class: "secondary", onclick: () => decide(m, false) }, t("mk_not_same"))))),
      c.suggestions.length > 0 && el("p", { class: "small bold" }, t("mk_suggest")),
      ...c.suggestions.map((m) => el("div", { class: "item mk-suggest" }, el("div", { class: "grow" }, el("div", {}, entry(m)), el("div", { class: "tag" }, dotted([t("pc_l_" + m.level), m.similar && t("pc_own_brand")]))),
        el("div", { class: "row" }, el("button", { class: "secondary", "aria-label": t("mk_not_same"), title: t("mk_not_same"), onclick: () => decide(m, false) }, icon("x")), el("button", { class: "primary", onclick: () => decide(m, true) }, icon("check"), t(yesWord(m)))))),
      c.suggestions.some((m) => m.barcode) && scanToConfirm(i.id, c.suggestions, (m, code) => decide(m, true, code)),
      c.not_same.length > 0 && el("p", { class: "small bold" }, t("mk_not_same")),
      ...c.not_same.map((m) => el("div", { class: "item mk-suggest" }, el("div", { class: "grow" }, entry(m)), el("button", { class: "secondary", onclick: () => undo(m.key) }, t("mk_undo")))));
    const head = [el("button", { class: "link", onclick: () => viewMarketPick(true) }, icon("back"), t("pc_title")), el("h2", {}, shown(i.name))];
    if (!k) return show(...head, el("div", {class:"card pc-item-detail"},
      el("p", {class:"small"}, c.matched.length ? t("pc_none_here") : t("mk_no_match"))), sameCheck);
    const b = k.best, cheap = k.cheapest || null, unclear = k.group === "unclear";
    // The bought product's pack size, typed here when the receipt had none (Hadi, 4 Dec 2026).
    const packOpen = () => editOwnPack(c.product, c.matched, again);
    const packSize = c.product.pack_amount ? marketSize(c.product) : null;
    const tiles = el("div", { class: "tiles" },
      el("div", { class: "tile" }, el("div", { class: "tag" }, t("pc_you_pay")), el("div", { class: "hero" }, unclear ? money(k.paid.item) : pcMoney(k.paid.value, k.per)),
        el("div", { class: "tag" }, dotted([k.paid.store || t("pc_by_hand"), niceDate(k.paid.on)]))),
      el("div", { class: "tile" }, el("div", { class: "tag" }, t("pc_cheapest")), el("div", { class: "hero pc-best" }, cheap ? pcMoney(cheap.value, k.per) : "–"),
        el("div", { class: "tag" }, cheap?.own ? dotted([cheap.market || t("pc_by_hand"), t("pc_cheapest_own")])
          : b ? dotted([b.market, b.offer ? t("pc_offer_until", { d: niceDate(b.valid_to) }) : niceDate(b.data_date)]) : t("pc_why_" + k.why))));
    const sentences = k.insights.map((s) => pcSentence(s, k.per)).map(([ic, text]) => el("div", { class: "pc-insight" }, el("span", { class: "pc-ic", "aria-hidden": "true" }, icon(ic)), el("div", {}, text)));
    const priceRow = (p) => el("div", { class: "pc-price" + (p.old ? " old" : "") }, el("div", { class: "grow" },
      el("div", {}, p.market, p.kind === "offer" ? el("span", { class: "pill" }, t("pc_offer")) : null, p.old ? el("span", { class: "pill" }, t("pc_old")) : null, p.level === "similar" ? el("span", { class: "pill" }, t("pc_similar")) : null),
      el("div", { class: "tag" }, dotted([p.kind === "offer" && p.valid_to ? t("pc_offer_until", { d: niceDate(p.valid_to) }) : niceDate(p.data_date),
        p.size ? marketSize({ pack_amount: p.size[0], pack_unit: p.size[1] }) : t("pc_why_size_unknown"),
        p.value != null && k.per && !(k.per.pack && p.value === p.price_cents) ? pcMoney(p.value, k.per) : null, p.stale && !p.old ? t("pc_stale") : null]))),
      el("div", { class: "bold nowrap" }, money(p.price_cents)));
    show(...head,
      el("div", { class: "pc-detail" },
        el("div", { class: "card pc-answer" }, tiles, ...sentences,
          unclear && el("p", { class: "small" }, t("pc_unclear_note")),
          k.why === "size_unknown" && el("button", { type: "button", class: "primary wide", onclick: packOpen }, icon("edit"), t("pc_pack_add")),
          (k.few || k.all_purchases > k.purchases) && el("p", { class: "small pc-caveat" }, pcBased(k.purchases, k.all_purchases))),
        unclear ? null : pcChart(k)),
      el("div", { class: "card" }, el("h3", {}, t("pc_prices")), ...k.prices.map(priceRow),
        el("div", { class: "pc-price you" }, el("div", { class: "grow" }, el("div", { class: "bold" }, dotted([t("mk_you"), k.paid.store || t("pc_by_hand")])),
          el("div", { class: "tag" }, dotted([niceDate(k.paid.on), packSize || t("pc_why_size_unknown")]))),
          el("div", { class: "bold nowrap" }, money(k.paid.item)),
          el("button", { type: "button", class: "mini", "aria-label": t("pc_pack"), title: t("pc_pack"), onclick: packOpen }, icon("edit"))),
        k.prices.some((p) => p.old) && el("p", { class: "small pc-caveat" }, t("pc_old_note"))),
      pcSources(k.sources), sameCheck);
  } catch (e) { loadFailed(e, { title: shown(i.name), again: () => viewMarketCompare(i), back: el("button", { class: "link", onclick: () => viewMarketPick(true) }, icon("back"), t("pc_title")) }); }
}
// Entries: what the imports stored, to find one and correct it by hand (#15). A search and one filter, inside Filter.
const marketEntriesAt = { q: "", show: "all", y: 0 };
async function viewMarketEntries(back = false) {
  page("market");
  if (back !== true) Object.assign(marketEntriesAt, { y: 0 });
  const list = el("div"), shows = ["all", "fixed", "no_name", "no_pack"];
  let asked = 0;
  const draw = async () => {
    const mine = ++asked;
    let r;
    try { r = await api(`/api/market/entries?q=${encodeURIComponent(marketEntriesAt.q.trim())}&show=${marketEntriesAt.show}`); }
    catch (e) {
      if (mine !== asked || e.message === "stale") return;
      if (list.children.length) problem(e); else list.replaceChildren(failedCard(e, draw));  // nothing on the page yet: say so there
      return;
    }
    if (mine !== asked) return;  // a newer search is on its way
    const line = (m) => el("div", { class: "item", role: "button", tabindex: 0, onclick: () => { marketEntriesAt.y = window.scrollY; editMarketEntry(m.key, () => viewMarketEntries(true)); } },
      el("div", { class: "grow" }, el("div", { class: "bold" }, m.name || t("mk_show_no_name")),
        el("div", { class: "tag" }, dotted([m.brand, marketSize(m), m.barcode]))),
      m.fixed.length > 0 && el("span", { class: "tag right" }, icon("edit"), " ", t("mk_typed")));
    list.replaceChildren(...[r.entries.length ? el("div", { class: "card" }, r.entries.map(line)) : el("p", { class: "small" }, t(r.total || marketEntriesAt.q || marketEntriesAt.show !== "all" ? "filter_none" : "mk_no_entries")),
      r.total > r.entries.length && el("p", { class: "small" }, t("mk_shown_of", { a: num(r.entries.length), b: num(r.total) }))].filter(Boolean));
  };
  let wait = null;
  setQuietShow(back === true);
  try {
    show(marketBack(), el("h2", {}, t("mk_entries")),
      filterBar({
        search: el("input", { type: "search", value: marketEntriesAt.q, placeholder: t("mk_search_entries"), "aria-label": t("mk_search_entries"),
          oninput: (e) => { marketEntriesAt.q = e.target.value; clearTimeout(wait); wait = setTimeout(draw, 250); } }),
        groups: [{ key: "show", title: t("filter_show"), options: shows.map((k) => [k, t("mk_show_" + k)]), value: marketEntriesAt.show, start: "all" }],
        apply: (picks) => { marketEntriesAt.show = picks.show; viewMarketEntries(true); } }),
      list);
  } finally { setQuietShow(false); }
  await draw();
  if (back === true) window.scrollTo(0, marketEntriesAt.y);
}
// A small form to correct one entry. Only what changed is sent; the server marks it, so imports keep it.
// What one pack holds: a number and its unit, never free text (Hadi, 4 Dec 2026).
const PACK_UNITS = ["ml", "l", "g", "kg", "piece"];
function packSizeFields(d, disabled = false) {
  const unit = el("select", { name: "pack_unit", "aria-label": t("pc_pack_unit"), disabled, onchange: (e) => { d.unit = e.target.value; } },
    PACK_UNITS.map((u) => el("option", { value: u, selected: u === d.unit }, shortUnit(u))));
  return el("div", { class: "grid2" },
    field(t("mk_f_pack"), { name: "pack_amount", value: shownNumber(d.amount), inputmode: "decimal", disabled }, (v) => { d.amount = typedNumber(v); }),
    el("label", {}, t("pc_pack_unit"), unit));
}
// A grown-up says what one pack of a bought product holds. Kept on the product; the receipts stay as they are.
async function editOwnPack(product, matched, done) {
  const hint = (matched || []).find((m) => m.pack_amount && PACK_UNITS.includes(m.pack_unit));
  const d = { amount: product.pack_amount ?? null, unit: PACK_UNITS.includes(product.pack_unit) ? product.pack_unit : hint?.pack_unit || "ml" };
  const saved = await modal((finish) => [el("h3", {}, t("pc_pack_title")),
    el("p", { class: "tag" }, dotted([shown(product.name), product.brand, product.barcode])),
    packSizeFields(d),
    hint && el("p", { class: "small" }, t("pc_pack_market", { s: marketSize(hint) })),
    el("p", { class: "small" }, t("pc_pack_hint")),
    el("div", { class: "row gap", style: "margin-top:10px" }, el("button", { class: "secondary grow", "data-leaves": "", onclick: () => finish(false) }, t("cancel")),
      el("button", { class: "primary grow", onclick: async () => {
        if (!(d.amount > 0)) { toast(t("fill_required")); return; }
        try { await putJson(`/api/market/pack/${product.id}`, { person_id: person?.id, pack_amount: d.amount, pack_unit: d.unit }); toast(t("pc_pack_saved")); finish(true); } catch (e) { problem(e); }
      } }, t("save")))]);
  if (saved) done();
}
async function editMarketEntry(key, back) {
  let m;
  try { m = await api(`/api/market/entry?key=${encodeURIComponent(key)}`); } catch (e) { return problem(e); }
  const admin = isAdmin(), d = { name: m.name || "", brand: m.brand || "", category: m.category || "" };
  const was = { ...d };
  const size = { amount: m.pack_amount ?? null, unit: PACK_UNITS.includes(m.pack_unit) ? m.pack_unit : "ml" }, sizeWas = { ...size };
  const box = (f) => el("label", {}, t("mk_f_" + f), el("input", { value: d[f], disabled: !admin, maxlength: f === "pack" ? 40 : f === "name" ? 120 : 80, oninput: (e) => { d[f] = e.target.value; } }),
    m.fixed.includes(f) ? el("span", { class: "tag" }, icon("edit"), " ", t("mk_typed")) : null);
  const send = async (body, done) => {
    try { await putJson("/api/market/entry", { by: person?.id, key, ...body }); toast(t(done)); return true; } catch (e) { problem(e); return false; }
  };
  const changed = await modal((finish) => [el("h3", {}, t("mk_edit")),
    el("p", { class: "tag" }, dotted([m.barcode, t("mk_from", { d: niceDate(m.data_date) })])),
    ...["name", "brand"].map(box),
    packSizeFields(size, !admin), !m.pack_amount && m.pack_text ? el("p", { class: "tag" }, m.pack_text) : null,
    m.fixed.includes("pack") ? el("span", { class: "tag" }, icon("edit"), " ", t("mk_typed")) : null,
    box("category"),
    m.prices.length > 0 && el("div", { class: "small", style: "margin-top:8px" }, el("div", { class: "bold" }, t("mk_prices")),
      ...m.prices.map((p) => el("div", { class: "row between" }, el("span", {}, p.market, p.kind === "offer" ? ` · ${p.valid_to ? t("mk_offer", { d: niceDate(p.valid_to) }) : t("mk_offer_open")}` : ""), el("span", { class: "bold" }, money(p.price_cents))))),
    el("p", { class: "small" }, admin ? t("mk_edit_hint") : t("mk_admin_only")),
    admin && m.fixed.length > 0 && el("button", { class: "secondary wide", onclick: async () => { if (await send({ release: true }, "mk_release_done")) finish(true); } }, t("mk_release")),
    el("div", { class: "row gap", style: "margin-top:10px" }, el("button", { class: "secondary grow", "data-leaves": "", onclick: () => finish(false) }, admin ? t("cancel") : t("close")),
      admin && el("button", { class: "primary grow", onclick: async () => {
        const body = Object.fromEntries(Object.keys(d).filter((f) => d[f].trim() !== was[f].trim()).map((f) => [f, d[f]]));
        if (size.amount > 0 && (size.amount !== sizeWas.amount || size.unit !== sizeWas.unit)) body.pack = `${size.amount} ${size.unit}`;
        if (!Object.keys(body).length) return finish(false);
        if (await send(body, "mk_saved_fixed")) finish(true);
      } }, t("save")))]);
  if (changed) back();
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setPcFromMore = (v) => { pcFromMore = v; };
