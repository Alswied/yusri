// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The shop page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { go, page, loadFailed } from "../chrome.js";
import { $, counted, amount, api, el, fillNames, filterBar, icon, lang, modal, money, niceDate, niceWhen, offlineSince, onAndroid, oneSeparator, onIphone, person, post, problem, sendTick, sendWaiting, setShopEditing, setShopTimer, shopEditing, shopTimer, show, shown, store, t, tab, toast, unitPicker, waitingTicks, writtenOther, decimalMark, LANG_NAMES, otherLang, emptyState, dotted, leftToRight, rowMenu, rowOpen } from "../core.js";
import { pick } from "./home.js";
import { childMay, isChild } from "./models.js";
import { field, productField, save, suggestions } from "./scan.js";
import { editStock } from "./stock.js";

// Two people can shop from one list, so it refreshes itself, leaving what someone's typing alone.
// Taking the list along. A page on the home network can't write to another app, so the text is copied and the phone does the rest.
function listText(items) {
  const lines = items.filter((i) => i.status === "open").map((i) => `${amount(i.quantity)}${i.unit ? " " + i.unit : ""} × ${shown(i.name)}${i.note ? ` (${i.note})` : ""}`);
  return { title: t("note_title", { d: niceDate(new Date().toLocaleDateString("sv")) }), lines };
}
const androidSend = (title, text) => `intent:#Intent;action=android.intent.action.SEND;type=text/plain;S.android.intent.extra.SUBJECT=${encodeURIComponent(title)};S.android.intent.extra.TEXT=${encodeURIComponent(text)};end`;
export function copyText(box) {  // the clipboard API needs HTTPS, and this older way doesn't
  box.focus(); box.setSelectionRange(0, box.value.length);
  try { return document.execCommand("copy"); } catch { return false; }
}
// One tap, one result (UX-32): the phone's own share window where the browser has one, else the text is copied and a short message
// says what to do with it. Only a browser that refuses to copy gets the text itself, to copy by hand.
async function copyList(items) {
  const { title, lines } = listText(items), text = lines.join("\n");
  if (navigator.share) { try { await navigator.share({ title, text }); return; } catch (e) { if (e.name === "AbortError") return; /* closed again */ } }
  if (onAndroid()) { location.href = androidSend(title, text); return; }
  const box = el("textarea", { readonly: true, rows: Math.min(lines.length + 1, 8), "aria-label": t("note_text"), class: "wide copy-box" });
  box.value = `${title}\n${text}`;
  document.body.append(box);
  const copied = copyText(box);
  box.remove();
  if (copied) return toast(t(onIphone() ? "note_paste_ios" : "note_paste"));
  modal((finish) => [el("h3", {}, t("copy_list")), el("p", { class: "small" }, t("note_copy_by_hand")), box, el("button", { class: "secondary wide", type: "button", onclick: () => finish(null) }, t("close"))]);
}
// Adding to the shopping list: a small window where typing offers saved products, so the same product isn't written twice.
// `save` runs while the window is still open: when it fails, what was typed stays there (a full disk, no connection).
async function addPopup(save) {
  return modal((finish) => {
    const name = el("input", { placeholder: t("item_placeholder"), maxlength: 200, "aria-label": t("item_placeholder"), autocomplete: "off" });
    const amount = el("input", { value: "1", inputmode: "decimal", "aria-label": t("quantity"), oninput: (e) => oneSeparator(e.target) });
    const chips = suggestions(name, (p) => { name.value = shown(p.name); name.dispatchEvent(new Event("input")); amount.focus(); amount.select(); });
    const add = async (e) => {
      e?.preventDefault();
      const n = parseFloat(amount.value.replace(",", "."));
      if (!name.value.trim()) { name.classList.add("missing"); name.focus(); return; }
      if (adding.disabled) return;
      adding.disabled = true;
      try { await save({ name: name.value.trim(), quantity: n > 0 ? n : 1 }); finish(true); } catch (err) { adding.disabled = false; problem(err); }
    };
    const adding = el("button", { class: "primary grow" }, t("add_to_list"));
    setTimeout(() => name.focus(), 50);
    return [el("h3", {}, t("add_to_list")),
      el("form", { onsubmit: add }, el("label", {}, t("name"), name), chips, el("label", {}, t("quantity"), amount),
        el("div", { class: "row gap" }, el("button", { type: "button", class: "secondary grow", "data-leaves": "", onclick: () => finish(null) }, t("cancel")), adding))];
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
    const m = sel.value, save = (market) => api(`/api/shopping/${i.id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify({ market }) });
    if (m === NO_MARKET) {
      // The app's own box, not the browser's built-in one: that one wears the address in its title and offers to stop all boxes.
      await modal((finish) => {
        const input = el("input", { maxlength: 60, "aria-label": t("market_name_q") });
        const ok = async () => {
          const name = input.value.trim().slice(0, 60);
          if (!name) return finish(null);
          try { await save(name); finish(true); } catch (e) { problem(e); }  // the window stays, with the name in it
        };
        input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); ok(); } });
        return [el("label", {}, t("market_name_q"), input), el("div", { class: "row gap" },
          el("button", { class: "secondary grow", "data-leaves": "", onclick: () => finish(null) }, t("cancel")),
          el("button", { class: "primary grow", onclick: ok }, t("save")))];
      });
    } else { try { await save(m); } catch (e) { problem(e); } }
    done();
  };
  return sel;
}
export async function viewShop() {
  page("shop");
  const list = el("div", { class: "shop-list" }), header = el("div"), offline = el("div"), findRow = el("div");
  let current = [], markets = [], drawn = "", opening = true;
  let shopSearch = "";
  const matches = (i) => { const q = shopSearch.trim().toLowerCase(); return !q || [shown(i.name), i.name, i.note].some((v) => v && v.toLowerCase().includes(q)); };
  const change = async (fn) => { try { await fn(); refresh(); } catch (e) { problem(e); } };
  const patchItem = (id, body) => api(`/api/shopping/${id}`, { method: "PATCH", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const addOne = async () => {
    if (await addPopup((item) => post("/api/shopping", { person_id: person?.id, ...item }))) refresh();
  };
  // A line that is no known product is changed in a window over the list, which stays where it is (UX-34).
  async function editLine(i) {
    const was = shown(i.name), other = writtenOther(i.name), d = { name: was, quantity: String(i.quantity).replace(".", decimalMark()), unit: i.unit || "", note: i.note || "" };
    const input = (label, key, attrs = {}) => field(label, { value: d[key], ...attrs }, (v) => { d[key] = v; });
    setShopEditing(i.id);
    let body = null, saving = false;
    const saved = await modal((finish) => [el("h3", {}, t("edit_item")), el("form", { onsubmit: async (e) => {
      e.preventDefault();
      const quantity = parseFloat(d.quantity.replace(",", "."));
      if (!d.name.trim() || !(quantity > 0)) { toast(t("fill_required")); return; }
      if (saving) return;
      saving = true;
      body = { quantity, unit: d.unit.trim(), note: d.note.trim(), ...(d.name.trim() !== was && { name: d.name.trim() }) };  // the stored name stays unless someone changed it
      try { await patchItem(i.id, body); finish(true); } catch (err) { saving = false; problem(err); }  // not saved: the window stays, with what was typed
    } }, productField(t("name"), { value: d.name, maxlength: 200, required: true }, (v) => { d.name = v; }),
      other && other.toLowerCase() !== was.toLowerCase() && el("div", { class: "tag" }, `${LANG_NAMES[otherLang()]}: ${other}`),
      el("div", { class: "grid2" }, input(t("quantity"), "quantity", { inputmode: "decimal", required: true }), unitPicker(t("unit"), d.unit, (v) => { d.unit = v; })),
      input(t("note"), "note", { maxlength: 500 }),
      el("div", { class: "row gap" }, el("button", { class: "secondary grow", type: "button", "data-leaves": "", onclick: () => finish(null) }, t("cancel")), el("button", { class: "primary grow" }, t("save_item"))))]);
    setShopEditing(null);
    if (!saved) return;
    refresh();
    if (body.name) fillNames();
  }
  // Off the list, with Undo in the short message: one wrong tap loses nothing (UX-33).
  const removeItem = (i) => change(async () => {
    await api(`/api/shopping/${i.id}`, { method: "DELETE" });
    toast(t("line_removed", { x: shown(i.name) }), { label: t("task_undo"), run: () => change(async () => {
      const back = await post(`/api/shopping/${i.id}/restore`, {});
      if (i.status === "ticked" && back.id === i.id) await sendTick(i.id, true, i.name);
    }) });
  });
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
      if (!p) return editLine(i);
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
    const done = i.status === "ticked";
    const why = i.reason === "sure" ? t("why_sure", { n: String(i.pace_per_week ?? "?").replace(".", decimalMark()), d: niceDate(i.runs_out) }) : i.reason === "runs_out" ? t("why_runs_out", { d: niceDate(i.runs_out) }) : i.reason === "ran_out" ? t("why_ran_out") : i.reason === "low" ? t("why_low") : null;
    const where = childMay("shopping", "all") && !offlineSince ? marketPicker(i) : null;
    // The circle ticks and the name opens the line, as on the iPhone (UX-06). Who may not change it, and everybody in the shop with no
    // connection, where nothing can be changed, ticks on the name as well.
    // A product's own form needs the right to see products and to change stock; without both it would only end in a refusal.
    const may = childMay("shopping", "all"), form = !i.product_id || (childMay("products", "see") && childMay("stock", "change"));
    const open = may && form && !offlineSince && (() => (i.product_id ? openProduct(i) : editLine(i)));
    const box = el("input", { type: "checkbox", checked: done, "aria-label": shown(i.name), disabled: !childMay("shopping", "tick"), onchange: (e) => change(() => sendTick(i.id, e.target.checked, i.name)) });
    const words = [el("span", { class: "bold name" }, shown(i.name)),
      (why || (!isChild() && i.estimate_cents) || i.note) && el("span", { class: "tag block" }, dotted([i.note, why, !isChild() && i.estimate_cents && t("about_each", { p: money(i.estimate_cents) })]))];
    return el("div", { class: "item shop" + (done ? " done" : "") },
      ...(open ? [el("label", { class: "tick only" }, box), rowOpen("grow", open, ...words)] : [el("label", { class: "grow tick" }, box, el("span", { class: "grow" }, ...words))]),
      may && rowMenu(shown(i.name), [open && ["edit", t("edit"), open], ["trash", t("remove"), () => removeItem(i), true]]),
      el("div", { class: "shop-controls" }, where, amountStepper(i)));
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
      shopCopy.hidden = !current.some((i) => i.status === "open");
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
      offline.replaceChildren(...(offlineSince ? [el("p", { class: "notice" }, t("shop_offline", { d: offlineSince === "1" ? "" : niceWhen(offlineSince) }), " ", t("away_only_shop"), waiting.length ? " " + counted("ticks_waiting", waiting.length) : "")] : []));
      header.replaceChildren(el("p", { class: "small" }, counted("next_trip", v.days_to_trip, { d: t("day_" + (new Date(v.next_trip + "T12:00:00").getDay() + 6) % 7), n: v.days_to_trip }),
        v.runs_out_before_trip > 0 ? " · " : "", v.runs_out_before_trip > 0 ? el("span", { class: "soon" }, t("runs_out_warning", { n: v.runs_out_before_trip })) : ""));
      const decide = (r, buying) => change(() => post(`/api/products/${r.product_id}/buying`, { person_id: person?.id, buying }));
      // The market boxes come a moment after their rows. Until then the list keeps its height, or the page would move under the finger near its end.
      list.style.minHeight = `${list.offsetHeight}px`;
      setTimeout(() => { list.style.minHeight = ""; });
      list.replaceChildren(...[childMay("products", "change") && v.to_decide.length > 0 && el("div", { class: "card" }, el("h3", {}, t("decide_title")), el("p", { class: "small" }, t("decide_hint")),
        v.to_decide.map((r) => el("div", { class: "line" }, el("div", { class: "bold" }, shown(r.name)), el("div", { class: "row gap" },
          el("button", { class: "secondary grow", onclick: () => decide(r, "one_off") }, t("buying_once")), el("button", { class: "primary grow", onclick: () => decide(r, "regular") }, t("buying_always")))))),
        !v.items.length ? emptyState("cart", t("list_empty"), childMay("shopping", "add") && [t("add_to_list"), addOne]) : !v.items.some(matches) ? emptyState("search", t("filter_none"), [t("filter_clear"), () => { shopFind.value = shopSearch = ""; refresh(); }])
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
  const shopCopy = el("button", { class: "secondary", hidden: true, onclick: () => copyList(current) }, icon("copy"), t("copy_list"));  // only with something to take along
  const shopAdd = childMay("shopping", "add") && el("button", { class: "primary add-btn", "aria-label": t("add_to_list"), title: t("add_to_list"), onclick: addOne }, icon("plus"));
  try { await refresh(); opening = false; } catch (e) { return loadFailed(e, { title: t("shop"), again: viewShop }); }
  show(el("h2", {}, t("shop")),
    childMay("shopping", "all") && el("div", { class: "quick two" }, el("button", { class: "primary", onclick: async () => {
      try { const r = await post("/api/shopping/generate", { person_id: person?.id }); toast(r.added ? t("list_made", { n: r.added }) : t("list_nothing")); refresh(); } catch (e) { problem(e); }
    } }, icon("cart"), t("make_list")),
      shopCopy), offline, header,
    findRow, list);
  setShopTimer(setInterval(() => refresh(true), 8000));
}

