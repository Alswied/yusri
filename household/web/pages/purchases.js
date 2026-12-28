// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The purchases page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { cardTitle, go, page, loadFailed } from "../chrome.js";
import { $, amount, api, catName, categoryPicker, counted, el, fillNames, filterBar, icon, lang, loadCategories, modal, money, niceDate, niceWhen, person, post, pricePair, problem, putJson, show, shown, soldMode, soon, store, sure, t, toast, typedNumber, decimalMark, localeTag, emptyState } from "../core.js";
import { people } from "./calendar.js";
import { monthName } from "./charts.js";
import { contractForm } from "./contracts.js";
import { backLink, backTo, isAdmin, pageAllowed, placeBack, placeTabs, placeTitle, viewAdvanced, viewModels } from "./models.js";
import { field, firstReceipt, productField, save } from "./scan.js";
import { copyText } from "./shop.js";
import { buys, correctReceipt } from "./stats.js";

export async function viewPurchases() {
  page("purchases");
  try {
    const rows = await api("/api/purchases");
    // The home answers with the newest 2,000 lines. Are there more, their true total is asked for beside it, and the older ones only
    // when somebody wants them: at the end of the list, for a search or a filter, or for a period they lie in. Until then no part is
    // ever added up as if it were all.
    let whole = rows.length < 2000, totals = null, failed = false, fetching = null;
    const oldest = rows.at(-1)?.date || "";
    const people = [...new Set(rows.map((r) => r.person).filter(Boolean))].sort();
    const months = [...new Set(rows.map((r) => r.date.slice(0, 7)))], stores = [...new Set(rows.map((r) => r.store).filter(Boolean))].sort(), kinds = [...new Set(rows.map((r) => r.category))].sort();
    months.sort().reverse();  // newest first, so the chips are the latest months
    if (whole && buys.month && !months.includes(buys.month)) buys.month = "";
    const none = () => (rows.length ? emptyState("search", t("filter_none"), [t("filter_clear"), () => { Object.assign(buys, { search: "", month: "", range: null, store: "", category: "", person: "", source: "" }); viewPurchases(); }]) : emptyState("receipt", t("purchases_none"), firstReceipt()));
    const list = el("div");
    const row = (r) => el("div", { class: "item", role: "button", tabindex: 0, onclick: () => (r.kind === "receipt" ? openReceipt(r.receipt_id) : editAddition(r)) },
      el("div", { class: "grow" }, el("div", { class: "bold" }, shown(r.name)),
        el("div", { class: "tag" }, [niceDate(r.date), r.store || t("no_receipt_tag"), catName(r.category), `${amount(r.quantity)}${r.unit ? " " + r.unit : ""}`].join(" · ")),
        (r.expires_on || r.note) && el("div", { class: "tag" }, [r.expires_on && t("expires_on", { d: niceDate(r.expires_on) }), r.note].filter(Boolean).join(" · "))),
      el("div", { class: "right bold" }, r.price_cents != null ? money(r.price_cents) : r.estimated_cents != null ? "≈ " + money(r.estimated_cents) : "–"));
    const inRange = (d) => (!buys.range?.from || d >= buys.range.from) && (!buys.range?.to || d <= buys.range.to);
    // Per receipt (#6): the lines that match, gathered under their receipt, with what they add up to. A tap opens it.
    const receiptRow = (g) => el("div", { class: "item", role: "button", tabindex: 0, onclick: () => openReceipt(g.id) },
      el("div", { class: "grow" }, el("div", { class: "bold" }, g.store || "?"), el("div", { class: "tag" }, [niceDate(g.date), counted("lines", g.lines), g.person].filter(Boolean).join(" · "))),
      el("div", { class: "right bold" }, money(g.cents)));
    // A long list comes in parts: the total counts everything, and Show more brings the next part (UX-45).
    const PART = 300;
    let least = PART;  // how many the list shows: kept when the older ones come
    const inParts = (all, one, total) => {
      const card = el("div", { class: "card" }), more = el("button", { class: "secondary wide", type: "button", onclick: () => add() });
      let shownNow = 0;
      const add = () => {
        if (shownNow >= all.length && !whole) { least = shownNow + PART; getOlder(); return; }
        const upTo = shownNow ? shownNow + PART : least;
        card.append(...all.slice(shownNow, upTo).map(one)); shownNow = Math.min(all.length, upTo); least = Math.max(PART, shownNow);
        more.hidden = shownNow >= all.length && (whole || total == null); more.textContent = t("show_more_n", { n: Math.min(PART, (whole || shownNow < all.length ? all.length : total) - shownNow) });
      };
      add();
      return [card, more];
    };
    const getOlder = () => fetching ||= (async () => {
      failed = false; more(true);
      try {
        const have = new Set(rows.map((r) => r.kind + r.id));
        rows.push(...(await api(`/api/purchases?offset=${rows.length}`)).filter((r) => !have.has(r.kind + r.id))); whole = true;
      } catch (e) { if (e.message === "stale") return; failed = true; }
      fetching = null; const y = window.scrollY; draw(); window.scrollTo(0, y);
    })();
    const more = (busy = false) => { if (!whole) older.replaceChildren(...(failed ? [el("div", { class: "notice" }, t("buy_older_failed"), " ", el("button", { class: "link", type: "button", onclick: getOlder }, t("try_again")))]
      : busy || fetching || wanted() ? [el("p", { class: "small", role: "status" }, t("buy_older_loading"))] : [])); else older.replaceChildren(); };
    const older = el("div");
    // Does what is asked for reach further back than what is here?
    const wanted = () => !whole && !!(buys.search.trim() || buys.store || buys.category || buys.person || buys.source || (buys.month && buys.month <= oldest.slice(0, 7)) || (buys.range && (!buys.range.from || buys.range.from <= oldest)));
    const draw = () => {
      const q = buys.search.trim().toLowerCase();
      const receipts = buys.view === "receipts";
      const filtered = !!(q || buys.month || buys.range || buys.store || buys.category || buys.person || buys.source);
      if (wanted() && !failed) getOlder();
      more();
      // What the list adds up to: its own lines when they are all here, else the home's total, and until that is known no sum at all.
      const sum = (word, n, cents) => (wanted() ? t("buy_so_far", { n }) : whole || filtered ? `${counted(word, n)} · ${money(cents)}` : totals ? `${counted(word, receipts ? totals.receipts : totals.lines)} · ${money(receipts ? totals.receipt_cents : totals.cents)}` : t("buy_newest", { n }));
      const found = rows.filter((r) => (!buys.month || r.date.startsWith(buys.month)) && inRange(r.date) && (!buys.store || r.store === buys.store) && (!buys.category || r.category === buys.category)
        && (!buys.person || r.person === buys.person) && (!(buys.source || receipts) || r.kind === (receipts ? "receipt" : buys.source))
        && (!q || [r.name, shown(r.name), r.store, r.note].some((x) => x?.toLowerCase().includes(q))));
      const total = found.reduce((a, r) => a + (r.price_cents || 0), 0);
      if (receipts) {
        const groups = new Map();
        for (const r of found) {
          const g = groups.get(r.receipt_id) || { id: r.receipt_id, store: r.store, date: r.date, person: r.person, lines: 0, cents: 0 };
          g.lines += 1; g.cents += r.price_cents || 0; groups.set(r.receipt_id, g);
        }
        if (!whole && rows.at(-1).receipt_id != null) groups.delete(rows.at(-1).receipt_id);  // its other lines may be among the older ones: no half receipt
        list.replaceChildren(el("p", { class: "small" }, sum("receipts", groups.size, total)),
          ...(groups.size ? inParts([...groups.values()], receiptRow, filtered ? null : totals?.receipts) : wanted() ? [] : [none()]), older);
        return;
      }
      list.replaceChildren(el("p", { class: "small" }, sum("lines", found.length, total)),
        ...(found.length ? inParts(found, row, filtered ? null : totals?.lines) : wanted() ? [] : [none()]), older);
    };
    const monthName = (m) => new Date(m + "-15T12:00:00").toLocaleDateString(localeTag(), { month: "long", year: "numeric" });
    // The same filter bar as every list (#1): search, and in the sheet items or receipts, the month (or the period
    // Statistics opened it with), store, category, where it came from and who added it.
    const range = buys.range && [buys.range.from ? niceDate(buys.range.from) : "…", niceDate(buys.range.to)].join(" – ");
    // A tab of Purchases; opened from a Statistics tile it goes back there.
    let choices;
    show(backTo ? backLink() : placeBack("purchases"), el("h2", {}, placeTitle("purchases", "purchases")), placeTabs("purchases"),
      filterBar({
        search: el("input", { type: "search", value: buys.search, placeholder: t("search_items"), "aria-label": t("search_items"), oninput: soon((e) => { buys.search = e.target.value; least = PART; draw(); }) }),
        groups: choices = [{ key: "view", title: t("buy_view"), options: [["items", t("buy_items")], ["receipts", t("buy_receipts")]], value: buys.view, start: "items" },
          { key: "month", title: t("month"), options: [["", t("filter_all")], ...(range ? [["range", range]] : []), ...months.map((m) => [m, monthName(m)])], value: range ? "range" : buys.month, start: "" },
          { key: "store", title: t("store"), options: [["", t("filter_all")], ...stores.map((x) => [x, x])], value: buys.store, start: "" },
          { key: "category", title: t("category"), options: [["", t("filter_all")], ...kinds.map((c) => [c, catName(c)])], value: buys.category, start: "" },
          buys.view === "items" && { key: "source", title: t("buy_source"), options: [["", t("filter_all")], ["receipt", t("buy_from_receipt")], ["addition", t("buy_no_receipt")]], value: buys.source, start: "" },
          (people.length > 1 || !whole) && { key: "person", title: t("family_people"), options: [["", t("filter_all")], ...people.map((x) => [x, x])], value: buys.person, start: "" }].filter(Boolean),
        apply: (p) => { const keep = p.month === "range"; Object.assign(buys, p, { month: keep ? "" : p.month, range: keep ? buys.range : null }); viewPurchases(); } }),
      list);
    draw();
    if (!whole) api("/api/purchases/totals").then((all) => {
      totals = all;
      // The Filter sheet offers what the older ones hold too.
      const say = { month: [...(range ? [["range", range]] : []), ...all.months.map((m) => [m, monthName(m)])], store: all.stores.map((x) => [x, x]), category: all.categories.map((x) => [x, catName(x)]), person: all.people.map((x) => [x, x]) };
      for (const g of choices) if (say[g.key]) g.options.splice(1, Infinity, ...say[g.key]);
      const y = window.scrollY; draw(); window.scrollTo(0, y);
    }).catch(() => { /* no total then: the list says that it shows the newest */ });
  } catch (e) { loadFailed(e, { title: placeTitle("purchases", "purchases"), again: viewPurchases, back: backTo ? backLink() : placeBack("purchases") }); }
}
async function editAddition(r) {
  await loadCategories();
  const d = { name: shown(r.name), quantity: String(r.quantity).replace(".", decimalMark()), category: r.category, expires_on: r.expires_on || "", note: r.note || "" };
  const money_ = { quantity: r.quantity, unit: r.unit, pack_amount: r.pack_amount, pack_unit: r.pack_unit, price_cents: r.price_cents };
  const prices = pricePair(money_);
  const input = (label, key, attrs = {}) => field(label, { value: d[key], ...attrs }, (v) => { d[key] = v; });
  const save = async (e) => {
    e.preventDefault();
    const quantity = parseFloat(d.quantity.replace(",", "."));
    if (!d.name.trim() || !(quantity > 0)) { toast(t("fill_required")); return; }
    const body = { person_id: person?.id, name: d.name.trim(), quantity, category: d.category, unit: r.unit, brand: r.brand, barcode: r.barcode, pack_amount: r.pack_amount, pack_unit: r.pack_unit,
      price_cents: money_.price_cents, expires_on: d.expires_on || null, produced_on: r.produced_on, note: d.note.trim() || null };
    try {
      await api(`/api/additions/${r.id}`, { method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
      toast(t("saved")); viewPurchases(); fillNames();
    } catch (err) { problem(err); }
  };
  const remove = async () => {
    if (!(await sure(t("delete_item_q"), { yes: t("delete_word"), danger: true }))) return;
    try { await api(`/api/additions/${r.id}${person ? "?person_id=" + person.id : ""}`, { method: "DELETE" }); toast(t("deleted_done")); viewPurchases(); } catch (e) { problem(e); }
  };
  show(el("h2", {}, t("edit_addition")), el("p", { class: "small" }, niceDate(r.date)), el("form", { class: "card", "data-keep": "", onsubmit: save }, productField(t("name"), { value: d.name, maxlength: 200, required: true }, (v) => { d.name = v; }),
    field(`${t("quantity")} (${money_.unit || (soldMode(money_) === "pack" ? t("unit_pack") : t("unit_piece"))})`, { value: d.quantity, inputmode: "decimal", required: true }, (v) => { d.quantity = v; money_.quantity = typedNumber(v); prices.sync(); }),
    prices.box,
    categoryPicker(d, () => {}), input(t("expires"), "expires_on", { type: "date" }), input(t("note"), "note", { maxlength: 500 }),
    el("div", { class: "row gap" }, el("button", { class: "secondary", type: "button", "data-leaves": "", onclick: viewPurchases }, t("cancel")), el("button", { class: "primary grow" }, t("save_item")))),
    el("button", { class: "danger wide", onclick: remove }, t("delete_item")));
}
export async function openReceipt(id) {
  try {
    const r = await api(`/api/receipts/${id}`);
    const correcting = () => correctReceipt(r);
    const remove = async () => {
      if (!(await sure(t("delete_receipt_q"), { yes: t("delete_word"), danger: true }))) return;
      try { await api(`/api/receipts/${r.id}${person ? "?person_id=" + person.id : ""}`, { method: "DELETE" }); toast(t("deleted_done")); viewPurchases(); } catch (e) { problem(e); }
    };
    show(el("button", { class: "link", onclick: viewPurchases }, icon("back"), t("purchases")), el("h2", {}, r.store || "?"),
      el("p", { class: "bold" }, money(r.total_cents ?? r.lines_cents)),
      el("p", { class: "small" }, [niceDate(r.purchased_on), r.branch, r.replaces ? t("corrected_note", { d: niceDate(r.created_at.slice(0, 10)) }) : null].filter(Boolean).join(" · ")),
      // A tap on a line opens the correction at that line, so a misread name is fixed where it is seen (Hadi, 10 Dec 2026).
      el("div", { class: "card" }, r.lines.map((l) => el("div", { class: "item", role: "button", tabindex: 0, onclick: () => correctReceipt(r, l.id) },
        el("div", { class: "grow" }, shown(l.name), el("div", { class: "tag" }, [catName(l.category), l.expires_on && t("expires_on", { d: niceDate(l.expires_on) }), l.note].filter(Boolean).join(" · "))),
        el("div", {}, money(l.price_cents))))),
      // C7: keep one line for warranty. One button for the receipt, so a long grocery receipt stays calm.
      pageAllowed("contracts") && r.purchased_on && el("button", { class: "secondary wide", onclick: () => modal((finish) => [el("h3", {}, t("con_warranty_add")), el("p", { class: "small" }, t("con_warranty_pick")),
        el("div", { class: "card tight" }, ...r.lines.map((l) => el("button", { class: "item link", style: "width:100%;text-align:left;justify-content:space-between", onclick: () => { finish(null); go("contracts");
          contractForm({ kind: "warranty", category: "other", name: shown(l.name), purchase_id: l.id, remind_months: 0,
            expires_on: `${+r.purchased_on.slice(0, 4) + 2}${r.purchased_on.slice(4)}`.replace(/-02-29$/, "-02-28") }); } }, el("span", { class: "grow" }, shown(l.name)), el("span", { class: "small" }, money(l.price_cents))))),
        el("button", { class: "secondary wide", onclick: () => finish(null) }, t("close"))]) }, icon("clock"), t("con_warranty_add")),
      el("button", { class: "secondary wide", onclick: correcting }, t("correct_receipt")),
      el("button", { class: "danger wide", onclick: remove }, t("delete_receipt")));
  } catch (e) { loadFailed(e, { title: t("buy_receipts"), again: () => openReceipt(id), fresh: true,
    back: el("button", { class: "link", onclick: viewPurchases }, icon("back"), t("purchases")) }); }
}

export let modelsAt = "here";  // which computer's models the AI model page lists
export const clock = (iso) => iso ? iso.slice(11, 16) : "";
function checkStatus(ck) {  // what the last check of the AI server found, in one line
  if (!ck) return null;
  if (ck.error === "not_home") return el("div", { class: "notice bad" }, t("ai_outside"));
  if (!ck.ok) return el("div", { class: "notice bad" }, t("ai_no_answer", { t: clock(ck.at) }));
  return el("div", { class: "notice " + (ck.installed && ck.vision ? "good" : "bad") }, [counted("ai_ok", ck.models.length, { v: ck.version || "?", n: ck.models.length }),
    !ck.model ? t("ai_no_model_there") : ck.installed === false ? t("ai_not_there", { m: ck.model }) : ck.vision === false ? t("ai_no_images", { m: ck.model }) : ck.vision ? t("ai_reads_images", { m: ck.model }) : null,
    ck.speed ? (ck.speed.tokens_per_s ? t("ai_speed", { n: Math.round(ck.speed.tokens_per_s * 0.75) }) : t("ai_speed_slow")) : null].filter(Boolean).join(" · "));
}
// Setting up an AI server (AI4): one line to paste on it, which fetches the setup script from Yusri with this computer's
// address filled in, the same line with --off to undo it, and the steps by hand folded away. Yusri never installs
// anything on another computer itself.
let setupSystem = null;
function setupStep(st, i) {
  const box = st.command && el("textarea", { class: "cmd", readonly: true, rows: Math.min(6, Math.ceil(st.command.length / 24)), "aria-label": st.title, spellcheck: "false" }, st.command);
  return el("div", { class: "setup-step" }, el("div", { class: "bold" }, i == null ? st.title : `${i + 1}. ${st.title}`), st.text && el("p", { class: "small" }, st.text),
    box, box && el("button", { class: "secondary", type: "button", onclick: () => toast(t(copyText(box) ? "setup_copied" : "setup_select")) }, icon("copy"), t("setup_copy")));
}
function setupSection() {
  const body = el("div", { class: "setup-steps" });
  const draw = async (system) => {
    setupSystem = system;
    chips.querySelectorAll("button").forEach((b) => { const on = b.dataset.system === system; b.className = "chip is-place" + (on ? " on" : ""); b.setAttribute("aria-pressed", on ? "true" : "false"); });
    try {
      const r = await api(`/api/ai-server/steps?system=${system}&language=${lang}`);
      const steps = r.steps.map((st, i) => setupStep(st, i));
      steps[1].append(el("a", { href: "/api/ai-server/script." + (system === "windows" ? "ps1" : "sh"), download: true }, el("button", { class: "secondary", type: "button" }, icon("down"), t("setup_download"))));
      body.replaceChildren(el("p", { class: "small" }, t("setup_for", { a: r.address })), ...steps,
        el("details", { class: "setup-hand" }, el("summary", {}, t("setup_by_hand")), el("div", { class: "setup-steps" }, ...r.manual.map((st) => setupStep(st)))));
    } catch (e) { if (e.message === "not_home") body.replaceChildren(el("div", { class: "notice bad" }, t("setup_no_address"))); else problem(e); }
  };
  const chips = el("div", { class: "row wrap" }, ...["macos", "linux", "windows"].map((sys) => el("button", { type: "button", class: "chip is-place", "data-system": sys, "aria-pressed": "false", onclick: () => draw(sys) }, t("setup_" + sys))));
  const box = el("details", { class: "setup-box", ontoggle: (e) => { if (e.target === box && box.open && !body.childNodes.length) draw(setupSystem || "macos"); } },
    el("summary", {}, t("setup_title")), el("p", { class: "small" }, t("setup_which")), chips, body);
  return box;
}
export function placeCard(pl, act) {
  const admin = isAdmin();
  const address = el("input", { class: "ltr-field", value: pl.other ? pl.other.replace(/^http:\/\//, "").replace(/:11434$/, "") : "", placeholder: t("ai_other_address"), "aria-label": t("ai_other_address"), inputmode: "url", disabled: !admin });
  const status = el("div", {}, checkStatus(pl.check)), when = el("p", { class: "small" }, pl.check ? t("ai_checked_at", { t: clock(pl.check.at) }) : "");
  // One button: Check tries the address, and it is saved only once the server answers. A failed try stays on screen.
  const check = async (e) => {
    const btn = e.currentTarget; btn.textContent = t("ai_checking"); btn.disabled = true;
    try {
      const r = await post("/api/ai-place/check", admin ? { by: person?.id, other: address.value } : {});
      if (r.saved !== false) { if (r.saved) toast(t("ai_saved")); viewModels(); return; }
      status.replaceChildren(r.check.ok || r.check.error === "not_home" ? checkStatus(r.check) : el("div", { class: "notice bad" }, t("ai_try_failed"))); when.textContent = "";
    } catch (err) { problem(err); }
    btn.textContent = t("ai_check"); btn.disabled = false;
  };
  // Find AI servers: one knock on Ollama's port at each home address, only on this tap. A hit fills the address and checks it.
  const found = el("div", { class: "row wrap" });
  const find = async (e) => {
    const btn = e.currentTarget; btn.textContent = t("ai_finding"); btn.disabled = true;
    try {
      const r = await post("/api/ai-server/find", { by: person?.id });
      // Which addresses were knocked on, and whether that was all of them. A home network can be wider than Yusri
      // can knock on, and "nothing answered" said of a quarter of it sends somebody hunting instead of typing the
      // address in. Measured on this Mac on 9 December 2026: the network is a /22 and only its first /24 was tried.
      const where = r.network && el("p", { class: "small wide" }, t("ai_searched", { net: r.network }));
      found.replaceChildren(...(r.found.length ? [el("p", { class: "small wide" }, t("ai_found")), ...r.found.map((f) => el("button", { type: "button", class: "chip",
        onclick: (ev) => { address.value = f.address; check({ currentTarget: checkBtn }); } }, f.version ? `${f.address} · Ollama ${f.version}` : f.address)), where]
        : [el("div", { class: "notice bad wide" }, r.whole ? t("ai_found_none") : t("ai_found_part", { net: r.network })), where]).filter(Boolean));
    } catch (err) { problem(err); }
    btn.textContent = t("ai_find"); btn.disabled = false;
  };
  const checkBtn = (admin || pl.where === "other") && el("button", { class: "primary wide", onclick: check }, t("ai_check"));
  const toHere = () => act(async () => { await putJson("/api/ai-place", { by: person?.id, where: "here" }); toast(t("ai_saved")); modelsAt = "here"; });
  const otherBox = el("div", { class: "place-box", hidden: pl.where !== "other" },
    el("label", {}, t("ai_other_address"), address),
    checkBtn, admin && el("button", { class: "secondary wide", type: "button", onclick: find }, icon("search"), t("ai_find")),
    found, status, when,
    el("p", { class: "small" }, t("ai_other_hint")),
    setupSection());
  const chips = el("div", { class: "row wrap" }, ...["here", "other"].map((w) => el("button", { type: "button", class: "chip" + (w === pl.where ? " on" : ""), "aria-pressed": w === pl.where ? "true" : "false", disabled: !admin,
    onclick: () => { if (w === "here") { if (pl.where !== "here") toHere(); else otherBox.hidden = true; } else { otherBox.hidden = false; address.focus(); } } }, t(w === "here" ? "ai_here" : "ai_other"))));
  const last = pl.last;
  return el("div", { class: "card place-card" }, cardTitle("cpu", "home", t("ai_where")), chips, !admin && el("p", { class: "small" }, t("ai_place_admin")), otherBox,
    last ? el("p", { class: "small" }, t("ai_last"), " · ", el("span", { class: "bold" }, `${last.ai_host === "here" ? t("ai_last_here") : last.ai_host} · ${last.model} · ${niceWhen(last.at)}`))
      : el("p", { class: "small" }, t("ai_last_none")),
    // Settings for trying things out live on their own page, so it's clear where they start and end
    el("button", { class: "menu-row advanced-row", type: "button", onclick: viewAdvanced }, el("span", { class: "menu-icon", "data-area": "home" }, icon("spark")),
      el("span", { class: "grow" }, el("span", { class: "bold block" }, t("ai_advanced")), el("span", { class: "tag block" }, t(pl.advanced_on ? "ai_advanced_on" : "ai_advanced_off"))), icon("forward")));
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setModelsAt = (v) => { modelsAt = v; };
