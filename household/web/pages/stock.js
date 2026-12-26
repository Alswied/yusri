// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The stock page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { go, lives, page, loadFailed } from "../chrome.js";
import { $, counted, CATEGORIES, amount, api, askAmount, catName, categoryPicker, countText, el, fillNames, filterBar, home, icon, lang, oneLanguage, loadCategories, loadNames, money, niceDate, ownCategories, packMissing, person, post, pricePair, problem, quietShow, setQuietShow, show, shown, soldAs, soldMode, soon, store, sure, t, toast, writtenOther, decimalMark, otherLang, emptyState, dotted, packSize, rowMenu, rowOpen } from "../core.js";
import { childMay, isChild, placeBack, placeTabs, placeTitle } from "./models.js";
import { allFilled, barcodeButton, barcodeField, expiryRule, field, firstReceipt, followName, nameField, save, translateState } from "./scan.js";
import { markChanged } from "../unsaved.js";

export let productsShow = "all", productsCat = "", productsSearch = "";
export async function viewProducts() {
  page("products"); lives(viewProducts);
  try {
    const [saved] = await Promise.all([api("/api/products"), loadCategories()]);
    const rows = saved.sort((a, b) => shown(a.name).localeCompare(shown(b.name), lang));
    const list = el("div");
    const mayEdit = childMay("stock", "change");  // the edit form saves to the stock: whoever may only look gets no form that would be refused
    const line = (i) => el("div", { class: "item", ...(mayEdit && { role: "button", tabindex: 0, onclick: () => editStock(i, viewProducts) }) },
      el("div", { class: "grow" }, el("div", { class: "bold" }, shown(i.name)),
        el("div", { class: "tag" }, [catName(i.category), i.brand, i.barcode, i.pack_amount && `${i.pack_amount} ${i.pack_unit === "piece" ? t("unit_piece") : i.pack_unit || ""}`.trim()].filter(Boolean).join(" · "))),
      el("div", { class: "right tag" }, i.quantity > 0 ? t("in_stock_n", { n: amount(i.quantity) }) : t("none_left")));
    const kinds = [...new Set(rows.map((i) => i.category))].sort((a, b) => catName(a).localeCompare(catName(b), lang));
    if (productsCat && !kinds.includes(productsCat)) productsCat = "";
    const shows = { all: () => true, in_stock: (i) => i.quantity > 0, used_up: (i) => !(i.quantity > 0), no_barcode: (i) => !i.barcode };
    const draw = () => {
      const q = productsSearch.trim().toLowerCase();
      const found = rows.filter((i) => (shows[productsShow] || shows.all)(i) && (!productsCat || i.category === productsCat)
        && (!q || [i.name, shown(i.name), writtenOther(i.name), i.brand, i.barcode].some((x) => x?.toLowerCase().includes(q))));
      list.replaceChildren(found.length ? el("div", { class: "card" }, found.map(line)) : rows.length ? emptyState("search", t("filter_none"), [t("filter_clear"), () => { productsShow = "all"; productsCat = productsSearch = ""; viewProducts(); }]) : emptyState("tag", t("products_none")));
    };
    // The same filter bar as every list (#1): search, and what to show and the category in the Filter sheet.
    // Names is the other tab of Products (Hadi, 11 Dec 2026), no longer a row on this page.
    show(placeBack("products"), el("h2", {}, placeTitle("products", "products")), placeTabs("products"),
      filterBar({
        search: el("input", { type: "search", value: productsSearch, placeholder: t("search_products"), "aria-label": t("search_products"), oninput: soon((e) => { productsSearch = e.target.value; draw(); }) }),
        groups: [{ key: "show", title: t("filter_show"), options: Object.keys(shows).map((k) => [k, t("prod_" + k)]), value: productsShow, start: "all" },
          { key: "cat", title: t("category"), options: [["", t("filter_all")], ...kinds.map((c) => [c, catName(c)])], value: productsCat, start: "" }],
        apply: (p) => { productsShow = p.show; productsCat = p.cat; viewProducts(); } }),
      list);
    draw();
  } catch (e) { loadFailed(e, { title: placeTitle("products", "products"), again: viewProducts, back: placeBack("products") }); }
}
// Back from a change, the list is where it was, so nobody loses their place.
export const stay = async (draw) => { const y = window.scrollY; setQuietShow(true); try { await draw(); } finally { setQuietShow(false); } window.scrollTo(0, y); };
export async function editStock(i, back = viewStock) {
  await loadCategories();
  const y = window.scrollY, home = async () => { await back(); window.scrollTo(0, y); };
  const was = shown(i.name), otherWas = writtenOther(i.name), d = { name: was, other: otherWas, quantity: Math.round(i.quantity * 100) / 100, unit: i.unit || "", note: i.note || "", category: i.category, brand: i.brand || "", barcode: i.barcode || "", pack_amount: i.pack_amount, pack_unit: i.pack_unit || "", buying: i.buying || "", reorder_at: String(i.reorder_at ?? 1).replace(".", decimalMark()) };
  const lots = i.lots.map((l) => ({ ...l, was: l.expires_on }));
  const input = (label, key, attrs = {}) => field(label, { value: d[key], ...attrs }, (v) => { d[key] = v; });
  const level = input(t("reorder_at"), "reorder_at", { inputmode: "decimal" });
  level.hidden = d.buying !== "regular";
  const save = async (e) => {
    e.preventDefault();
    const quantity = d.quantity ?? (i.quantity === 0 ? 0 : null);  // an empty box keeps a used-up item at 0
    if (!d.name.trim() || !(quantity >= 0) || packMissing(d)) { toast(t("fill_required")); return; }
    if ((d.barcode || "").trim() && !/^\d{8,14}$/.test((d.barcode || "").trim())) { toast(t("err_bad_barcode")); return; }
    const pack = d.pack_amount;
    const body = { person_id: person?.id, language: lang, category: d.category, brand: d.brand.trim(), barcode: (d.barcode || "").trim(), pack_amount: pack > 0 ? pack : null, pack_unit: pack > 0 ? d.pack_unit : "", unit: d.unit || "", note: d.note.trim(), buying: d.buying || null, reorder_at: Math.max(parseFloat(d.reorder_at.replace(",", ".")) || 0, 0),
      lots: lots.filter((l) => (l.expires_on || null) !== l.was).map((l) => ({ event_id: l.event_id, expires_on: l.expires_on || null })) };
    if (quantity !== Math.round(i.quantity * 100) / 100) body.quantity = quantity;
    if (d.name.trim() !== was) body.name = d.name.trim();  // nothing is renamed unless someone changed it
    // Both names filled in are taken as written, so a new name never goes to the translator.
    if (d.other.trim() && (body.name || d.other.trim() !== otherWas)) body.other_name = d.other.trim();
    try {
      await api(`/api/stock/${i.id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
      await loadNames(); toast(t("saved")); await home(); if (body.name) fillNames();
    } catch (err) { problem(err); }
  };
  show(el("button", { class: "link", onclick: home }, icon("back"), t("stock")), el("h2", {}, t("edit_product")), el("form", { class: "card", "data-keep": "", onsubmit: save }, input(t("name_in", { l: t("receipt_lang_" + lang) }), "name", { maxlength: 200, required: true }),
    !oneLanguage() && input(t("name_in", { l: t("receipt_lang_" + otherLang()) }), "other", { maxlength: 200 }),
    !oneLanguage() && (!otherWas || otherWas.toLowerCase() === was.toLowerCase()) && el("p", { class: "small" }, t("names_same")),
    soldAs(d), el("p", { class: "small" }, t("sold_hint")),
    categoryPicker(d, () => {}),
    input(t("brand"), "brand", { maxlength: 80 }), barcodeField(d),
    lots.length > 1 && el("p", { class: "small" }, t("expires_lots_hint")),
    lots.map((l) => field(lots.length > 1 ? t("expires_lot", { q: amount(l.quantity), d: niceDate(l.bought_on) }) : t("expires"), { type: "date", value: l.expires_on || "" }, (v) => { l.expires_on = v; })),
    input(t("note"), "note", { maxlength: 500 }),
    d.category !== "medicine" && el("label", {}, t("buying"), el("select", { onchange: (e) => { d.buying = e.target.value; level.hidden = d.buying !== "regular"; } }, [["", "buying_unset"], ["regular", "buying_always"], ["one_off", "buying_once"]].map(([v, k]) => el("option", { value: v, selected: v === d.buying }, t(k))))),
    level,
    el("p", { class: "small" }, t("edit_stock_hint")),
    el("div", { class: "row gap" }, el("button", { class: "secondary", type: "button", "data-leaves": "", onclick: home }, t("cancel")), el("button", { class: "primary grow" }, t("save_item")))),
    i.quantity > 0 && el("button", { class: "link danger-link", type: "button", onclick: () => throwAway(i, home) }, icon("trash"), t("thrown")));
}
// Thrown away: how much went bad. It counts as waste, not as used, so the pace Yusri learns stays right.
async function throwAway(i, after) {
  const n = await askAmount(t("how_many_thrown", { x: shown(i.name), q: amount(i.quantity) + (i.unit ? " " + i.unit : "") }), i.quantity);
  if (!n) return;
  try { await post(`/api/stock/${i.id}`, { person_id: person?.id, change: -n, reason: "thrown" }); toast(t("thrown_done", { x: shown(i.name) })); await after(); } catch (e) { problem(e); }
}
// Down counts as used, so Yusri learns the pace. Up corrects the count. Taps save in order and don't redraw the list.
// Down right after up undoes that tap, so a slip of the finger isn't recorded as use. The count of ups lasts until the list reloads.
function stepper(i) {
  let queue = Promise.resolve(), extra = 0;
  const count = el("span", { class: "qty", "aria-live": "polite" });
  const minus = el("button", { class: "step", "aria-label": t("use_one"), onclick: () => step(-1) }, icon("minus"));
  const plus = el("button", { class: "step", "aria-label": t("add_one"), onclick: () => step(1) }, icon("plus"));
  const draw = () => { count.textContent = countText(i); minus.disabled = i.quantity <= 0; };
  if (!childMay("stock", "change")) { minus.hidden = plus.hidden = true; }  // a child who may only see the stock (P1)
  const step = (way) => {
    const by = way < 0 ? -Math.min(1, i.quantity) : 1;
    if (!by) return;
    const undo = way < 0 && extra > 0;
    extra += way > 0 ? 1 : undo ? -1 : 0;
    i.quantity = Math.round((i.quantity + by) * 1000) / 1000;
    draw();
    const target = i.quantity;
    queue = queue.then(() => (way < 0 && !undo ? api(`/api/stock/${i.id}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ person_id: person?.id, change: by, reason: "used" }) })
      : api(`/api/stock/${i.id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify({ person_id: person?.id, quantity: target }) }))).catch((e) => { problem(e); viewStock(); });
  };
  draw();
  return el("div", { class: "stepper" }, minus, count, plus);
}
// The list can be sorted, and in select mode one action applies to every chosen item. Both stay on this device or screen.
export let stockPicked = null, stockFilter = "all", stockCat = "", stockSearch = "";
const stockSort = () => store.get("stockSort") || "name";
function sortStock(list) {
  const how = stockSort(), byName = (a, b) => shown(a.name).localeCompare(shown(b.name), lang);
  const rule = { category: (a, b) => catName(a.category).localeCompare(catName(b.category), lang), expiry: (a, b) => (a.expires_on || "9999").localeCompare(b.expires_on || "9999"), amount: (a, b) => a.quantity - b.quantity, name: () => 0 }[how] || (() => 0);
  return [...list].sort((a, b) => rule(a, b) || byName(a, b));
}
export async function viewStock() {
  page("stock"); lives(viewStock);
  try {
    const today = new Date().toISOString().slice(0, 10);
    const soon = new Date(Date.now() + 14 * 864e5).toISOString().slice(0, 10);
    const [everything] = await Promise.all([api("/api/stock"), loadCategories()]), kinds = [...new Set(everything.map((i) => i.category))].sort((a, b) => catName(a).localeCompare(catName(b), lang));
    if (stockCat && !kinds.includes(stockCat)) stockCat = "";
    const passes = { all: () => true, soon: (i) => i.expires_on && i.expires_on <= soon, regular: (i) => i.buying === "regular", one_off: (i) => i.buying === "one_off", undecided: (i) => !i.buying };
    const filtered = sortStock(everything.filter((i) => (passes[stockFilter] || passes.all)(i) && (!stockCat || i.category === stockCat)));
    const found = (i) => { const q = stockSearch.trim().toLowerCase(); return !q || [shown(i.name), i.name, i.brand, i.barcode, catName(i.category)].some((v) => v && String(v).toLowerCase().includes(q)); };
    let items = filtered.filter(found);
    const change = async (item, reason) => {
      const n = await askAmount(t("how_many"), item.quantity);
      if (!n) return;
      try { await post(`/api/stock/${item.id}`, { person_id: person?.id, change: -n, reason }); await stay(viewStock); } catch (e) { problem(e); }
    };
    const bulk = el("div", { class: "bulk" });
    const run = async (action, wanted = () => true) => {
      const chosen = items.filter((i) => stockPicked.has(i.id) && wanted(i));
      let failed = 0;
      for (const [at, i] of chosen.entries()) {
        try { await action(i); } catch (e) {
          failed += 1;
          if (e.message === "disk_full") { problem(e); stockPicked = new Set(chosen.slice(at).map((x) => x.id)); return stay(viewStock); }  // the rest stays chosen
        }
      }
      toast(failed ? t("bulk_some_failed", { n: failed }) : t("bulk_done", { n: chosen.length }));
      stockPicked = null;
      await stay(viewStock);
    };
    const patch = (i, body) => api(`/api/stock/${i.id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify({ person_id: person?.id, ...body }) });
    const drawBulk = () => {
      bulk.hidden = !stockPicked;
      if (!stockPicked) return;
      const n = stockPicked.size;
      bulk.replaceChildren(el("div", { class: "row between" }, el("span", { class: "bold" }, t("bulk_selected", { n })),
        el("button", { class: "link", onclick: () => { const all = stockPicked.size < items.length; stockPicked = new Set(all ? items.map((i) => i.id) : []); viewStock(); } }, t(n < items.length ? "select_all" : "select_none"))),
        n > 0 && el("div", { class: "bulk-actions" },
          el("button", { class: "secondary", onclick: () => run((i) => patch(i, { buying: "regular" }), (i) => i.category !== "medicine") }, t("buying_always")),
          el("button", { class: "secondary", onclick: () => run((i) => patch(i, { buying: "one_off" }), (i) => i.category !== "medicine") }, t("buying_once")),
          el("button", { class: "secondary", onclick: async () => { if (await sure(t("bulk_thrown_q", { n }), { yes: t("thrown"), danger: true })) run((i) => api(`/api/stock/${i.id}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ person_id: person?.id, change: -i.quantity, reason: "thrown" }) })); } }, icon("trash"), t("thrown")),
          el("label", { class: "bulk-cat" }, t("category"), el("select", { onchange: (e) => { if (e.target.value) run((i) => patch(i, { category: e.target.value })); } }, el("option", { value: "" }, "…"), [...CATEGORIES.slice(0, -1), ...ownCategories, "other"].map((c) => el("option", { value: c }, catName(c)))))));
    };
    const list = el("div"), may = childMay("stock", "change");
    const drawList = () => list.replaceChildren(!items.length ? (everything.length ? emptyState("search", t("filter_none"), [t("filter_clear"), () => { stockFilter = "all"; stockCat = stockSearch = ""; viewStock(); }]) : emptyState("stock", t("no_stock"), firstReceipt())) : el("div", { class: "card tight" }, items.map((i) => {
        const late = i.expires_on && i.expires_on < today, close = i.expires_on && i.expires_on <= soon;
        if (stockPicked) return el("label", { class: "stock-row pick" }, el("input", { type: "checkbox", checked: stockPicked.has(i.id), "aria-label": shown(i.name), onchange: (e) => { if (e.target.checked) stockPicked.add(i.id); else stockPicked.delete(i.id); drawBulk(); } }),
          el("span", { class: "stock-text" }, el("span", { class: "bold stock-name" }, shown(i.name)), el("span", { class: "tag stock-kind block" }, catName(i.category))), el("span", { class: "qty" }, countText(i)));
        return el("div", { class: "stock-row" },
          rowOpen("stock-text", may && (() => editStock(i)), el("span", { class: "bold stock-name" }, shown(i.name)),
            el("span", { class: "stock-meta" }, el("span", { class: "tag stock-kind" }, dotted([catName(i.category), packSize(i)])),
              close && el("span", { class: "tag nowrap " + (late ? "expired" : "soon") }, t(late ? "expired" : "expires_on", { d: niceDate(i.expires_on) })))),
          stepper(i),
          may && rowMenu(shown(i.name), [["edit", t("edit"), () => editStock(i)], i.quantity > 0 && ["trash", t("thrown"), () => throwAway(i, () => stay(viewStock)), true]]));
      })));
    show(el("h2", {}, t("stock")),
      childMay("stock", "change") && el("div", { class: "quick two" }, barcodeButton("primary", t("quick_scan"), startAdd, true), barcodeButton("secondary", t("quick_photo"), startAdd, false)),
      (everything.length > 0 || may) && filterBar({
        // As in Shop: the round + at the end of the search row, there from the first day on
        after: may && el("button", { class: "primary add-btn", type: "button", "aria-label": t("add"), title: t("add"), onclick: () => startAdd(null) }, icon("plus")),
        search: el("input", { type: "search", value: stockSearch, placeholder: t("search_stock"), "aria-label": t("search_stock"), class: "stock-search",
          oninput: (e) => { stockSearch = e.target.value; items = filtered.filter(found); if (stockPicked) stockPicked = new Set(); drawList(); drawBulk(); } }),
        groups: [{ key: "show", title: t("filter_show"), options: ["all", "soon", "regular", "one_off", "undecided"].map((o) => [o, t("filter_" + o)]), value: stockFilter, start: "all" },
          { key: "sort", title: t("order_by"), options: ["name", "category", "expiry", "amount"].map((o) => [o, t("sort_" + o)]), value: stockSort(), start: "name" },
          { key: "cat", title: t("category"), options: [["", t("filter_all")], ...kinds.map((c) => [c, catName(c)])], value: stockCat, start: "" }],
        apply: (p) => { store.set("stockSort", p.sort); stockFilter = p.show; stockCat = p.cat; if (stockPicked) stockPicked = new Set(); viewStock(); },
        extra: everything.length > 0 && el("button", { class: "link", type: "button", onclick: () => { stockPicked = stockPicked ? null : new Set(); viewStock(); } }, t(stockPicked ? "cancel" : "select_items")) }),
      list, bulk);
    drawList();
    drawBulk();
  } catch (e) { loadFailed(e, { title: t("stock"), again: viewStock }); }
}

async function startAdd(code) {
  await loadCategories();
  const item = { barcode: code, name: "", brand: null, quantity: 1, unit: null, pack_amount: null, pack_unit: null, category: "food", expires_on: null, produced_on: null, note: null, price_cents: null };
  let known = null, estimate = null, listed = null, hints = [];
  if (code) {
    try {
      ({ product: known, estimate, market: listed, market_prices: hints = [] } = await api(`/api/lookup?barcode=${code}`));
      if (known) Object.assign(item, { name: shown(known.name), brand: known.brand, category: known.category, unit: known.unit, pack_amount: known.pack_amount ?? null, pack_unit: known.pack_unit ?? null });
      // Not one of ours, but in an imported product list: its name, brand and pack size, to check before saving.
      // The name goes into the box of its language: in another one, the main box stays empty and the translation adds it after saving.
      else if (listed) Object.assign(item, { brand: listed.brand, unit: "", pack_amount: listed.pack_amount ?? null, pack_unit: listed.pack_amount ? listed.pack_unit : null },
        listed.name_language && listed.name_language !== lang ? { name: "", other_name: listed.name } : { name: listed.name });
    } catch (e) { problem(e); }
  }
  drawAdd(item, code, known, estimate, listed, hints);
}
// Prices from imported market lists, as small chips under the price boxes. A tap puts one into Price per …; nothing is filled by itself.
// A market price is the price of one pack. Sold by weight or volume, it becomes a price per kg or litre when the list
// knows the pack size, else it's the total for one pack.
const BASE_FACTOR = { weight: { g: 0.001, kg: 1 }, volume: { ml: 0.001, cl: 0.01, l: 1 } };
function hintPrice(item, h) {
  const mode = soldMode(item);
  if (mode === "pack" || mode === "piece") return { per: h.price_cents };
  const factor = BASE_FACTOR[mode]?.[h.pack_unit];
  return factor && h.pack_amount > 0 ? { per: Math.round(h.price_cents / (h.pack_amount * factor)) } : { total: h.price_cents };
}
function priceHints(item, hints, prices) {
  if (!hints?.length) return null;
  const use = (h) => { const p = hintPrice(item, h); if (p.per != null) prices.use(p.per); else prices.useTotal(p.total); };
  return el("div", { class: "price-hints" }, el("p", { class: "small" }, t("market_price_hints")),
    el("div", { class: "row wrap price-hint-row" }, ...hints.map((h) => el("button", { type: "button", class: "chip price-hint", "aria-label": t("market_price_use", { p: money(h.price_cents), m: h.market }),
      onclick: () => use(h) }, t("market_price_pack", { m: h.market, p: money(h.price_cents), d: niceDate(h.data_date) })))));
}
function estimateText(e) {
  if (!e?.cents) return t("est_none");
  return e.basis === "same_product" ? t("est_same", { p: money(e.cents) }) : counted("est_similar", e.count, { p: money(e.cents), n: e.count });
}
function drawAdd(item, code, known, estimate, listed = null, hints = []) {
  const note = el("div", { class: "notice" }, estimateText(estimate));
  // The estimate is for an unknown price: once a price is typed or tapped, it goes.
  const prices = pricePair(item, false, () => { note.hidden = item.price_cents != null; });
  const check = async () => {
    const q = new URLSearchParams({ category: item.category, quantity: item.quantity > 0 ? item.quantity : 1 });
    if (item.barcode) q.set("barcode", item.barcode);
    if (item.name) q.set("name", item.name);
    if (item.pack_amount && item.pack_unit) { q.set("pack_amount", item.pack_amount); q.set("pack_unit", item.pack_unit); }
    try { note.textContent = estimateText((await api(`/api/lookup?${q}`)).estimate); } catch { /* the estimate is only a help */ }
  };
  const otherField = !oneLanguage() && field(t("name_in_opt", { l: t("receipt_lang_" + otherLang()) }), { value: item.other_name || writtenOther(item.name) || "", maxlength: 200 }, (v) => { item.other_name = v; typedOther = !!v.trim(); otherOnly(); });
  let typedOther = !!(item.other_name || writtenOther(item.name));
  const fillOther = (text) => { if (typedOther) return; item.other_name = text; otherField.querySelector("input").value = text; };
  const turn = {};  // whose translation is on its way: never part of what is saved
  const otherState = otherField && translateState(turn, otherLang(), () => followName(turn, item.name || "", otherLang(), () => typedOther, fillOther, 0));
  const form = el("form", { class: "card", "data-keep": "", novalidate: true, onchange: check, onsubmit: async (e) => {
    e.preventDefault();
    if (!allFilled()) return;
    if (packMissing(item)) { toast(t("fill_required")); return; }
    try {
      await post("/api/additions", { ...item, language: lang, other_name: item.other_name?.trim() || null, person_id: person?.id, name: item.name, brand: item.brand || null, barcode: item.barcode || null });
      toast(t("added")); go("stock");
    } catch (err) { problem(err); }
  } },
    nameField(item, { value: item.name, maxlength: 200, required: true, autofocus: !known && !item.other_name }, (p) => {
      Object.assign(item, { name: shown(p.name), brand: p.brand, category: p.category, unit: p.unit, pack_amount: p.pack_amount ?? null, pack_unit: p.pack_unit ?? null, barcode: item.barcode || p.barcode, similar: [] });
      drawAdd(item, code, p, estimate, null, hints);
      markChanged();  // drawn again with what was chosen: still unsaved
    }),
    otherField, otherState,
    categoryPicker(item, () => { const f = $("view").querySelector("form"); if (f) { expiryRule(f, item); f.dispatchEvent(new Event("change")); } }),
    soldAs(item, () => prices.sync()), el("p", { class: "small" }, t("sold_hint")),
    !isChild() && prices.box, !isChild() && priceHints(item, hints, prices),
    field(t("expires"), { type: "date", value: item.expires_on || "", "data-expiry": "1" }, (v) => { item.expires_on = v || null; }),
    !isChild() && note, !isChild() && el("p", { class: "small" }, t("estimate_note")),
    el("details", {}, el("summary", {}, t("details")),
      field(t("brand"), { value: item.brand || "", maxlength: 80 }, (v) => { item.brand = v || null; }),
      barcodeField(item),
      field(t("produced"), { type: "date", value: item.produced_on || "" }, (v) => { item.produced_on = v || null; }),
      field(t("note"), { value: item.note || "", maxlength: 500 }, (v) => { item.note = v || null; })),
    el("button", { class: "primary wide" }, t("add_item")));
  expiryRule(form, item);
  // Only the other language's name written is enough: the server saves it in that language, and the translation adds this one.
  const mainName = form.querySelector("input"), otherOnly = () => {
    const optional = !item.name?.trim() && !!item.other_name?.trim();
    if (optional) mainName.removeAttribute("data-required"); else mainName.setAttribute("data-required", "1");
    mainName.setAttribute("aria-required", optional ? "false" : "true");
    mainName.previousElementSibling?.classList.toggle("required", !optional);
    if (optional) mainName.classList.remove("missing");
  };
  mainName.addEventListener("input", () => {
    otherOnly();
    if (otherField && childMay("scan", "on")) { if (!typedOther) fillOther(""); followName(turn, mainName.value, otherLang(), () => typedOther, fillOther); }
  });
  otherOnly();
  show(el("button", { class: "link", onclick: () => go("stock") }, icon("back"), t("stock")), el("h2", {}, t("add_item")),
    code && el("p", { class: "small" }, t("barcode_found", { b: code })),
    code && el("div", { class: known || listed ? "notice good" : "notice" }, known ? t("known_product")
      : listed ? t("from_market_list", { f: listed.source, d: niceDate(listed.data_date) }) : t("new_product")),
    form, el("p", { class: "small" }, t("required_hint")));
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setProductsSearch = (v) => { productsSearch = v; };
export const setStockPicked = (v) => { stockPicked = v; };
export const setStockSearch = (v) => { stockSearch = v; };
