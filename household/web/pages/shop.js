// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The shop page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { go, page, loadFailed } from "../chrome.js";
import { $, amount, api, el, fillNames, filterBar, icon, lang, modal, money, niceDate, niceWhen, offlineSince, oneSeparator, person, post, problem, sendTick, sendWaiting, setShopEditing, setShopTimer, shopEditing, shopTimer, show, shown, store, t, tab, toast, unitPicker, waitingTicks, writtenOther, decimalMark, LANG_NAMES, otherLang, emptyState, dotted, leftToRight } from "../core.js";
import { pick } from "./home.js";
import { childMay, isChild } from "./models.js";
import { field, productField, save, suggestions } from "./scan.js";
import { editStock } from "./stock.js";

// Two people can shop from one list, so it refreshes itself, leaving what someone's typing alone.
// Taking the list along. A page on the home network can't write to another app, so the text is copied and the phone does the rest.
const onIphone = () => /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const onAndroid = () => /Android/.test(navigator.userAgent);
function listText(items) {
  const lines = items.filter((i) => i.status === "open").map((i) => `${amount(i.quantity)}${i.unit ? " " + i.unit : ""} × ${shown(i.name)}${i.note ? ` (${i.note})` : ""}`);
  return { title: t("note_title", { d: niceDate(new Date().toLocaleDateString("sv")) }), lines };
}
const androidSend = (title, text) => `intent:#Intent;action=android.intent.action.SEND;type=text/plain;S.android.intent.extra.SUBJECT=${encodeURIComponent(title)};S.android.intent.extra.TEXT=${encodeURIComponent(text)};end`;
export function copyText(box) {  // the clipboard API needs HTTPS, and this older way doesn't
  box.focus(); box.setSelectionRange(0, box.value.length);
  try { return document.execCommand("copy"); } catch { return false; }
}
async function copyList(items, panel) {
  const { title, lines } = listText(items);
  if (!lines.length) { toast(t("list_empty")); return; }
  const whole = `${title}\n${lines.join("\n")}`;
  const box = el("textarea", { readonly: true, rows: Math.min(lines.length + 1, 8), "aria-label": t("note_text"), class: "wide" });
  box.value = whole;
  panel.replaceChildren(el("div", { class: "card" }, box));
  const copied = copyText(box);
  box.blur();
  panel.firstChild.append(...[el("p", { class: "small" }, t(copied ? (onIphone() ? "note_paste_ios" : "note_paste") : "note_copy_by_hand")),
    onIphone() && el("a", { href: "mobilenotes://" }, el("button", { class: "secondary wide", type: "button" }, t("open_notes"))),
    el("button", { class: "link", type: "button", onclick: () => panel.replaceChildren() }, t("close"))].filter(Boolean));
  if (navigator.share) { try { await navigator.share({ title, text: lines.join("\n") }); } catch { /* cancelled: the text is still copied */ } }
  else if (onAndroid()) location.href = androidSend(title, lines.join("\n"));
}
// Adding to the shopping list: a small window where typing offers saved products, so the same product isn't written twice.
async function addPopup() {
  return modal((finish) => {
    const name = el("input", { placeholder: t("item_placeholder"), maxlength: 200, "aria-label": t("item_placeholder"), autocomplete: "off" });
    const amount = el("input", { value: "1", inputmode: "decimal", "aria-label": t("quantity"), oninput: (e) => oneSeparator(e.target) });
    const chips = suggestions(name, (p) => { name.value = shown(p.name); name.dispatchEvent(new Event("input")); amount.focus(); amount.select(); });
    const add = (e) => {
      e?.preventDefault();
      const n = parseFloat(amount.value.replace(",", "."));
      if (!name.value.trim()) { name.classList.add("missing"); name.focus(); return; }
      finish({ name: name.value.trim(), quantity: n > 0 ? n : 1 });
    };
    setTimeout(() => name.focus(), 50);
    return [el("h3", {}, t("add_to_list")),
      el("form", { onsubmit: add }, el("label", {}, t("name"), name), chips, el("label", {}, t("quantity"), amount),
        el("div", { class: "row gap" }, el("button", { type: "button", class: "secondary grow", "data-leaves": "", onclick: () => finish(null) }, t("cancel")), el("button", { class: "primary grow" }, t("add_to_list"))))];
  });
}
// Shopping by market: each line has a market (chosen, or where the family buys it most), the list is grouped by it,
// and a chip shows one market's lines, so one shop is finished before the next. The chip is kept on this phone.
// Which market the list is filtered to, as this phone last left it. Read the first time the list is drawn, not while
// the page loads: core.js is still being made at that moment.
let shopMarket = null;
const marketNow = () => (shopMarket ??= store.get("shopMarket") || "");
const NO_MARKET = "\u0000none";
function marketGroups(items, only) {
  const order = [], by = new Map();
  for (const i of items) {
    const key = i.market ? i.market.toLowerCase() : NO_MARKET;
    if (!by.has(key)) { by.set(key, { name: i.market, items: [] }); order.push(key); }
    by.get(key).items.push(i);
  }
  order.sort((a, b) => (a === NO_MARKET) - (b === NO_MARKET) || by.get(b).items.length - by.get(a).items.length);
  // One market chosen: its lines, then those with no market yet, so nothing is forgotten
  return order.filter((k) => !only || k === only.toLowerCase() || k === NO_MARKET).map((k) => by.get(k));
}
// A select is as wide as its longest option; this one is as wide as the market it shows (Hadi, 19 Dec 2026: "Lidl" and
// "Bizim" sat in a box made for a long name). The box's own max-width in style.css still holds a long name in.
function fitToChosen(sel) {
  // Measured with a real span in the page, not a canvas: the canvas knew neither the app's font once it had loaded nor
  // the letter spacing, so "ROSSMANN" came out as "ROSSMANI" (Hadi, 19 Dec 2026). The room for the box's own padding,
  // border and drop-down arrow (a padding of its own) is added on top, and the measuring runs again when the fonts have arrived.
  const fit = () => {
    const css = getComputedStyle(sel);
    const probe = el("span", { "aria-hidden": "true" }, sel.options[sel.selectedIndex]?.text || "");
    probe.style.cssText = `position:absolute;visibility:hidden;white-space:pre;font:${css.font};letter-spacing:${css.letterSpacing};text-transform:${css.textTransform}`;
    document.body.append(probe);
    const text = probe.getBoundingClientRect().width;
    probe.remove();
    const room = parseFloat(css.paddingLeft) + parseFloat(css.paddingRight) + parseFloat(css.borderLeftWidth) + parseFloat(css.borderRightWidth);
    sel.style.width = Math.ceil(text + room + 6) + "px";  // room already holds the arrow's padding; 6px of air
  };
  fit();
  document.fonts?.ready.then(fit);
}
async function pickMarket(i, markets, done) {
  const sel = el("select", { class: "market-pick", "aria-label": t("market") }, el("option", { value: "" }, t("market_none")),
    ...markets.map((m) => el("option", { value: m, selected: i.market && m.toLowerCase() === i.market.toLowerCase() }, m)),
    el("option", { value: NO_MARKET }, t("market_other")));
  if (i.market && !markets.some((m) => m.toLowerCase() === i.market.toLowerCase())) sel.prepend(el("option", { value: i.market, selected: true }, i.market));
  sel.onchange = async () => {
    let m = sel.value;
    if (m === NO_MARKET) {
      // The app's own box, not the browser's built-in one: that one wears the address in its title and offers to stop all boxes.
      m = await modal((finish) => {
        const input = el("input", { maxlength: 60, "aria-label": t("market_name_q") });
        const ok = () => finish(input.value.trim().slice(0, 60));
        input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); ok(); } });
        return [el("label", {}, t("market_name_q"), input), el("div", { class: "row gap" },
          el("button", { class: "secondary grow", "data-leaves": "", onclick: () => finish(null) }, t("cancel")),
          el("button", { class: "primary grow", onclick: ok }, t("save")))];
      });
      m = (m || "").trim().slice(0, 60);
      if (!m) { done(); return; }
    }
    try { await api(`/api/shopping/${i.id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify({ market: m }) }); } catch (e) { problem(e); }
    done();
  };
  return sel;
}
export async function viewShop() {
  page("shop");
  const list = el("div"), header = el("div"), panel = el("div"), offline = el("div"), findRow = el("div");
  let current = [], markets = [], drawn = "", editing = null, opening = true;
  let shopSearch = "";
  const matches = (i) => { const q = shopSearch.trim().toLowerCase(); return !q || [shown(i.name), i.name, i.note].some((v) => v && v.toLowerCase().includes(q)); };
  const change = async (fn) => { try { await fn(); refresh(); } catch (e) { problem(e); } };
  const patchItem = (id, body) => api(`/api/shopping/${id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const addOne = async () => {
    const got = await addPopup();
    if (got) await change(() => post("/api/shopping", { person_id: person?.id, ...got }));
  };
  function editRow(i) {
    const was = shown(i.name), other = writtenOther(i.name), d = { name: was, quantity: String(i.quantity).replace(".", decimalMark()), unit: i.unit || "", note: i.note || "" };
    const input = (label, key, attrs = {}) => field(label, { value: d[key], ...attrs }, (v) => { d[key] = v; });
    const close = () => { setShopEditing(null); editing = null; refresh(); };
    const save = async (e) => {
      e.preventDefault();
      const quantity = parseFloat(d.quantity.replace(",", "."));
      if (!d.name.trim() || !(quantity > 0)) { toast(t("fill_required")); return; }
      const body = { quantity, unit: d.unit.trim(), note: d.note.trim() };
      if (d.name.trim() !== was) body.name = d.name.trim();  // the stored name stays unless someone changed it
      try { await patchItem(i.id, body); setShopEditing(null); editing = null; refresh(); if (body.name) fillNames(); } catch (err) { problem(err); }
    };
    return el("form", { class: "line", "data-keep": "", onsubmit: save }, productField(t("name"), { value: d.name, maxlength: 200, required: true }, (v) => { d.name = v; }),
      other && other.toLowerCase() !== was.toLowerCase() && el("div", { class: "tag" }, `${LANG_NAMES[otherLang()]}: ${other}`),
      el("div", { class: "grid2" }, input(t("quantity"), "quantity", { inputmode: "decimal", required: true }), unitPicker(t("unit"), d.unit, (v) => { d.unit = v; })),
      input(t("note"), "note", { maxlength: 500 }),
      el("div", { class: "row gap" }, el("button", { class: "secondary", type: "button", "data-leaves": "", onclick: close }, t("cancel")), el("button", { class: "primary grow" }, t("save_item"))));
  }
  // Taps on - and + save in order. The count shows at once, and the list is read again after each save.
  let steps = Promise.resolve();
  function amountStepper(i) {
    const count = el("span", { class: "qty", "aria-label": t("list_amount") });
    const minus = el("button", { class: "step", "aria-label": t("one_less"), onclick: () => step(-1) }, icon("minus"));
    const plus = el("button", { class: "step", "aria-label": t("one_more"), onclick: () => step(1) }, icon("plus"));
    const draw = () => { count.textContent = i.unit ? leftToRight(`${amount(i.quantity)} ${i.unit}`) : amount(i.quantity); minus.disabled = i.quantity <= 1; };
    if (!childMay("shopping", "all")) { minus.hidden = plus.hidden = true; }  // a child allowed only to tick or add (P1)
    const step = (by) => {
      if (by < 0 && i.quantity <= 1) return;
      i.quantity = Math.round((i.quantity + by) * 1000) / 1000;
      draw();
      const target = i.quantity;
      steps = steps.then(() => patchItem(i.id, { quantity: target })).then(() => refresh(), (e) => { problem(e); refresh(); });
    };
    draw();
    return el("div", { class: "stepper" }, minus, count, plus);
  }
  async function openProduct(i) {  // the product's own page, where its level, name and details are changed
    try {
      const p = (await api("/api/products")).find((x) => x.id === i.product_id);
      if (!p) { setShopEditing(i.id); refresh(); return; }
      clearInterval(shopTimer);
      editStock(p, () => go("shop"));
    } catch (e) { problem(e); }
  }
  function marketPicker(i) {  // drawn at once, filled in place: a select is quick, and a refresh redraws it
    const box = el("span", { class: "market-at" });
    pickMarket(i, markets, () => refresh()).then((sel) => { box.append(sel); fitToChosen(sel); });
    return box;
  }
  function row(i) {
    // The list is drawn again after every tick: the form being filled in stays the same one, with what was typed.
    if (shopEditing === i.id) { if (editing?.id !== i.id) editing = { id: i.id, node: editRow(i) }; return editing.node; }
    const done = i.status === "ticked";
    const why = i.reason === "sure" ? t("why_sure", { n: String(i.pace_per_week ?? "?").replace(".", decimalMark()), d: niceDate(i.runs_out) }) : i.reason === "runs_out" ? t("why_runs_out", { d: niceDate(i.runs_out) }) : i.reason === "ran_out" ? t("why_ran_out") : i.reason === "low" ? t("why_low") : null;
    const where = childMay("shopping", "all") && !offlineSince ? marketPicker(i) : null;
    return el("div", { class: "item shop" + (done ? " done" : "") },
      el("label", { class: "grow tick" }, el("input", { type: "checkbox", checked: done, disabled: !childMay("shopping", "tick"), onchange: (e) => change(() => sendTick(i.id, e.target.checked, i.name)) }),
        el("span", { class: "grow" }, el("span", { class: "bold name" }, shown(i.name)),
          (why || (!isChild() && i.estimate_cents) || i.note) && el("span", { class: "tag block" }, dotted([i.note, why, !isChild() && i.estimate_cents && t("about_each", { p: money(i.estimate_cents) })])))),
      childMay("shopping", "all") && el("button", { class: "mini", "aria-label": t("remove"), title: t("remove"), onclick: () => change(() => api(`/api/shopping/${i.id}`, { method: "DELETE" })) }, icon("x")),
      el("div", { class: "shop-controls" }, where,
        childMay("shopping", "all") && el("button", { class: "mini", "data-leaves": "page", "aria-label": t("edit_item"), title: t("edit_item"), onclick: () => (i.product_id ? openProduct(i) : (setShopEditing(i.id, refresh()))) }, icon("edit")),
        amountStepper(i)));
  }
  async function refresh(fromTimer) {
    if (tab !== "shop" || (fromTimer === true && shopEditing !== null)) return;  // don't wipe a form someone is filling in
    try {
      const v = await api("/api/shopping"), waiting = waitingTicks();
      // The 8-second refresh redrew the whole list even when nothing had changed, and a redraw closes an open dropdown:
      // the market list vanished while Hadi was choosing (19 Dec 2026). From the timer, redraw only what really changed,
      // and never while a select in the list has the focus. A tap of the person's own always redraws.
      const seen = JSON.stringify([v, waiting, offlineSince, shopMarket, shopSearch]);
      if (fromTimer === true && (seen === drawn || (list.contains(document.activeElement) && document.activeElement.matches("select")))) return;
      drawn = seen;
      for (const q of waiting) { const i = v.items.find((x) => x.id === q.id); if (i) i.status = q.ticked ? "ticked" : "open"; }  // ticks still on this phone (P3)
      if (waiting.length) v.items.sort((a, b) => (a.status === "ticked") - (b.status === "ticked"));  // as Yusri orders them: ticked last
      if (waiting.length && !offlineSince) sendWaiting();  // home again: send what waited
      const ticked = v.items.filter((i) => i.status === "ticked");
      current = v.items;
      markets = v.markets || [];
      const hasMarkets = v.items.some((i) => i.market);
      if (marketNow() && !v.items.some((i) => i.market && i.market.toLowerCase() === marketNow().toLowerCase())) shopMarket = "";  // that shop is done
      const here = marketGroups(v.items, "").filter((g) => g.name);
      const pick = (m) => { shopMarket = m; store.set("shopMarket", m); refresh(); };
      // The same filter bar as every list (#1): search, Filter (which market) and +. Drawn again only when the markets
      // change, so typing in the search isn't interrupted by the 8-second refresh.
      const names = here.map((g) => g.name), now = here.find((g) => g.name.toLowerCase() === marketNow().toLowerCase())?.name ?? "";
      if (findRow.dataset.markets !== JSON.stringify([now, names])) {
        findRow.dataset.markets = JSON.stringify([now, names]);
        findRow.replaceChildren(filterBar({ search: shopFind, after: shopAdd,
          groups: names.length ? [{ key: "market", title: t("market"), options: [["", t("market_all")], ...names.map((n) => [n, n])], value: now, start: "" }] : [],
          apply: (p) => pick(p.market) }));
      }
      const total = isChild() ? 0 : v.items.reduce((a, i) => a + (i.estimate_cents || 0), 0);
      offline.replaceChildren(...(offlineSince ? [el("p", { class: "notice" }, t("shop_offline", { d: offlineSince === "1" ? "" : niceWhen(offlineSince) }), " ", t("away_only_shop"), waiting.length ? " " + t("ticks_waiting", { n: waiting.length }) : "")] : []));
      header.replaceChildren(el("p", { class: "small" }, v.days_to_trip === 1 ? t("next_trip_one") : t("next_trip", { d: t("day_" + (new Date(v.next_trip + "T12:00:00").getDay() + 6) % 7), n: v.days_to_trip }),
        v.runs_out_before_trip > 0 ? " · " : "", v.runs_out_before_trip > 0 ? el("span", { class: "soon" }, t("runs_out_warning", { n: v.runs_out_before_trip })) : ""));
      const decide = (r, buying) => change(() => post(`/api/products/${r.product_id}/buying`, { person_id: person?.id, buying }));
      list.replaceChildren(...[childMay("products", "change") && v.to_decide.length > 0 && el("div", { class: "card" }, el("h3", {}, t("decide_title")), el("p", { class: "small" }, t("decide_hint")),
        v.to_decide.map((r) => el("div", { class: "line" }, el("div", { class: "bold" }, shown(r.name)), el("div", { class: "row gap" },
          el("button", { class: "secondary grow", onclick: () => decide(r, "one_off") }, t("buying_once")), el("button", { class: "primary grow", onclick: () => decide(r, "regular") }, t("buying_always")))))),
        !v.items.length ? emptyState("cart", t("list_empty"), childMay("shopping", "add") && [t("add_to_list"), addOne]) : !v.items.some(matches) ? emptyState("search", t("no_purchases"))
          : !hasMarkets ? el("div", { class: "card" }, v.items.filter(matches).map(row))
          : el("div", {}, marketGroups(v.items.filter(matches), marketNow()).map((g) => el("div", { class: "card" },
            el("p", { class: "market-head" }, g.name || t("market_none"), " ", el("span", { class: "tag" }, String(g.items.filter((i) => i.status === "open").length))),
            g.items.map(row)))),
        total > 0 && el("p", { class: "small right" }, t("about_total", { p: money(total) })),
        childMay("shopping", "all") && ticked.length > 0 && el("div", { class: "card" }, el("p", { class: "small" }, t("ticked_hint")),
          el("button", { class: "secondary wide", onclick: async () => {
            try { const r = await post("/api/shopping/to-stock", { person_id: person?.id }); toast(r.skipped ? t("skipped_n") : t("added_n", { n: r.added })); refresh(); } catch (e) { problem(e); }
          } }, t("ticked_to_stock")))].filter(Boolean));
    } catch (e) { if (opening) throw e; problem(e); clearInterval(shopTimer); }
  }
  // Like every other page: the list is read first and the page drawn once, so it doesn't open empty and then jump.
  setShopEditing(null);
  const shopFind = el("input", { type: "search", placeholder: t("search_list"), "aria-label": t("search_list"), oninput: (e) => { shopSearch = e.target.value; refresh(); } });
  const shopAdd = childMay("shopping", "add") && el("button", { class: "primary add-btn", "aria-label": t("add_to_list"), title: t("add_to_list"), onclick: addOne }, icon("plus"));
  try { await refresh(); opening = false; } catch (e) { return loadFailed(e, { title: t("shop"), again: viewShop }); }
  show(el("h2", {}, t("shop")),
    childMay("shopping", "all") && el("div", { class: "quick two" }, el("button", { class: "primary", onclick: async () => {
      try { const r = await post("/api/shopping/generate", { person_id: person?.id }); toast(r.added ? t("list_made", { n: r.added }) : t("list_nothing")); refresh(); } catch (e) { problem(e); }
    } }, icon("cart"), t("make_list")),
      el("button", { class: "secondary", onclick: () => copyList(current, panel) }, icon("copy"), t("copy_list"))), offline, panel, header,
    findRow, list);
  setShopTimer(setInterval(() => refresh(true), 8000));
}

