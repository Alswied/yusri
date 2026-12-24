// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The scan page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { go } from "../chrome.js";
import { $, aiJob, api, categoryPicker, el, euros, home, icon, inLanguage, keepPrinted, nameSlot, oneLanguage, otherOf, infoTip, lang, loadCategories, money, oneSeparator, person, photoUrl, post, pricePair, problem, review, setPhotoUrl, setReview, show, shown, soldAs, store, sure, t, toCents, toast } from "../core.js";
import { dateField } from "../date-picker.js";
import { TEXT } from "../i18n/en.js";
import { pick } from "./home.js";
import { openReceipt } from "./purchases.js";
import { familySectionTitle } from "../schedule-ui.js";
import { timeField } from "../time-picker.js";
import { markChanged } from "../unsaved.js";
import { childMay } from "./models.js";

// A phone photo can be 5 MB and an iPhone may send HEIC: shrink it here so upload is quick on any Wi-Fi.
export async function shrink(file, largest = 2000) {
  if (file.type === "application/pdf") return file;
  try {
    const image = await createImageBitmap(file);
    const scale = Math.min(1, largest / Math.max(image.width, image.height));
    const canvas = el("canvas", { width: Math.round(image.width * scale), height: Math.round(image.height * scale) });
    canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
    return await new Promise((done) => canvas.toBlob((b) => done(b || file), "image/jpeg", 0.88));
  } catch { return file; }
}
// How long reading takes on the computer that will read it, and whether the AI server is away (HH-AI-16).
function readingHint(reading) {
  const n = reading?.seconds, time = !n ? t("reading_hint") : n < 90 ? t("reading_secs", { n: Math.round(n / 5) * 5 }) : t("reading_mins", { n: Math.round(n / 60) });
  if (reading?.away) return [el("div", { class: "notice" }, t("reading_here_slow")), el("div", { class: "small" }, time)];
  return [reading?.where === "server" ? el("div", { class: "small" }, t("reading_server")) : null, el("div", { class: "small" }, time)];
}
function showReceiptProcessing(job, details) {
  const status = el("div", {class:"busy",role:"status"}, el("div", {class:"spin"}), job.line, details);
  const card = el("section", {class:"card ui-receipt-card"},
    familySectionTitle("receipt", "ui_receipts_title"),
    el("p", {class:"ui-receipt-status"}, t("ui_receipt_processing")), status);
  const dashboard = document.querySelector(".ui-family-home");
  if (!dashboard) return show(card);
  const receipt = dashboard.querySelector(".ui-receipt-card");
  if (receipt) receipt.replaceWith(card);
  else dashboard.querySelector(".greet").after(card);
}
export async function scan(file) {
  if (!file) return;
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  setPhotoUrl(file.type === "application/pdf" ? null : URL.createObjectURL(file));
  let reading = null;
  try { reading = (await api("/api/status")).reading; } catch { /* the hint falls back to the plain one */ }
  const job = aiJob();
  showReceiptProcessing(job, readingHint(reading));
  const form = new FormData();
  form.append("file", await shrink(file), file.name || "receipt.jpg");
  form.append("language", lang);
  if (person) form.append("person_id", person.id);
  store.set(SCAN_KEY, JSON.stringify({ job: job.id, at: Date.now() }));
  try { const draft = await api("/api/scan", { method: "POST", body: form, headers: job.headers }); store.set(SCAN_KEY, ""); openReview(draft); }
  catch (e) {
    if (e.message === "network") return scanWait(job.id, file);  // the screen went off or the Wi-Fi dropped: Yusri reads on
    store.set(SCAN_KEY, "");
    if (e.message !== "stale") scanFailed(file, e);
  }
}
// A scan whose answer the phone missed: Yusri keeps reading and saves the draft, so ask for it until it's there.
// Home calls this too, for a scan that was still reading when the page closed (kept for two hours).
const SCAN_KEY = "yusri-scan";
export function pendingScan() {
  try { const p = JSON.parse(store.get(SCAN_KEY) || "null"); return p && Date.now() - p.at < 2 * 3600e3 ? p.job : null; } catch { return null; }
}
export function scanWait(id, file = null) {
  const job = aiJob({ id });
  showReceiptProcessing(job, el("div", {class:"notice"}, t("scan_reads_on")));
  const ask = async () => {
    if (!job.line.isConnected) return;  // another page: Home picks it up again later
    let r = null;
    try { r = await (await fetch(`/api/scan/result?job=${id}`)).json(); } catch { /* still no connection: ask again */ }
    if (!job.line.isConnected) return;
    if (!r || r.state === "reading") return setTimeout(ask, 3000);
    store.set(SCAN_KEY, "");
    if (r.state === "done") return openReview(r.draft);
    scanFailed(file, new Error(r.state === "failed" ? r.code : "other"));
  };
  ask();
}
// The way to a first receipt from a list that is still empty: the camera, for whoever may scan.
export const firstReceipt = () => childMay("scan", "on") && fileButton("primary", t("ui_scan_receipt"), { look: "camera", accept: "image/*", capture: "environment", onfile: scan, needsAi: true });
// A failed read stays on the screen, in plain words, with the photo, until it's tried again or closed.
function scanFailed(file, e) {
  const why = TEXT[lang]["err_" + e.message] ? t("err_" + e.message) : t("err_other");
  show(el("h2", {}, t("scan_failed")),
    el("div", { class: "notice bad", role: "alert" }, why),
    file && el("p", { class: "small" }, t("scan_failed_hint")),
    file && photoUrl && el("img", { class: "photo", src: photoUrl, alt: "" }),
    el("div", { class: "row wrap" },
      file && el("button", { class: "primary grow", onclick: () => scan(file) }, t("scan_try_again")),
      el("button", { class: "secondary grow", onclick: () => go("scan") }, t("scan_close"))));
}

export async function openReview(draft) {
  await loadCategories();
  setReview(draft);
  review.lines.forEach(keepPrinted);
  review.lines.forEach((l) => { l.in_stock = l.price_cents >= 0 && l.category !== "deposit"; });
  drawReview();
  fillOtherNames();
}
function sumNote() {
  const sum = review.lines.reduce((a, l) => a + (l.price_cents || 0), 0);
  if (review.total_cents == null) return ["notice", t("no_total")];
  return sum === review.total_cents ? ["notice good", t("adds_up", { a: money(sum) })] : ["notice bad", t("no_match", { a: money(sum), b: money(review.total_cents) })];
}
function refreshSum() { const [c, m] = sumNote(), n = $("sum"); n.className = c; n.textContent = m; }
export function field(label, attrs, onvalue) {
  const { required, ...rest } = attrs;
  const input = { ...rest, "data-required": required ? "1" : false, "aria-required": required ? "true" : false,
    oninput: (e) => { if (rest.inputmode === "decimal") oneSeparator(e.target); e.target.classList.remove("missing"); onvalue(e.target.value); if ($("sum")) refreshSum(); } };
  if (rest.type === "time") return timeField(label, input);
  if (rest.type === "date") return dateField(label, input);
  return el("label", {}, el("span", { class: required ? "required" : "" }, label),
    el("input", input));
}
// Saved products, read once per screen. Boxes for a product's name offer them as you type, so the same
// product isn't written twice under a new name.
export let savedCache = null;
const savedProducts = () => (savedCache ||= api("/api/products").then((r) => r.filter((p) => p.category !== "deposit")).catch((e) => { if (e.message === "stale") savedCache = null; return []; }));
function typedMatches(list, text, limit = 6) {
  const q = text.trim().toLowerCase();
  if (q.length < 2) return [];
  const names = (p) => [shown(p.name), p.name].map((v) => v.toLowerCase());
  return list.filter((p) => names(p).some((v) => v.includes(q)) && !names(p).includes(q))
    .sort((a, b) => (names(b).some((v) => v.startsWith(q)) - names(a).some((v) => v.startsWith(q))) || shown(a.name).localeCompare(shown(b.name), lang)).slice(0, limit);
}
// Chips under a name box. `extra` adds products found another way, such as nearly the same spelling.
export function suggestions(input, pick, extra = () => []) {
  const box = el("div", { class: "similar" });
  let typed = false;
  const fill = async () => {
    const found = typed ? typedMatches(await savedProducts(), input.value) : [];
    const rows = [...found, ...extra().filter((p) => !found.some((f) => f.id === p.id))].slice(0, 6);
    box.replaceChildren(...(rows.length ? [el("span", { class: "small" }, t("similar_saved")),
      ...rows.map((p) => el("button", { type: "button", class: "chip", onclick: () => pick(p) }, shown(p.name)))] : []));
  };
  input.addEventListener("input", () => { typed = true; fill(); });
  box.refill = fill;
  fill();
  return box;
}
// A plain name box with suggestions: a tap fills in the saved name.
export function productField(label, attrs, onvalue) {
  const wrap = field(label, attrs, onvalue), input = wrap.querySelector("input");
  return [wrap, suggestions(input, (p) => { input.value = shown(p.name); input.dispatchEvent(new Event("input")); })];
}
// A name field that also offers saved products with nearly the same name, so "Banan" joins "Banane" instead of
// becoming a second product. Only a tap joins them; typing on keeps a new product.
export function nameField(item, attrs, pick) {
  let wait, box;
  const label = field(t("name"), attrs, (v) => {
    item.name = v;
    clearTimeout(wait);
    wait = setTimeout(async () => {
      try { item.similar = await api(`/api/products/similar?${new URLSearchParams({ name: v })}`); box.refill(); } catch { /* only a help */ }
    }, 300);
  });
  box = suggestions(label.querySelector("input"), pick, () => item.similar || []);
  return [label, box];
}
// Saving is blocked until every required field has a value, and the first gap is brought into view.
export function allFilled() {
  const gaps = [...document.querySelectorAll("#view [data-required]")].filter((n) => !n.value.trim());
  gaps.forEach((n) => n.classList.add("missing"));
  if (!gaps.length) return true;
  gaps[0].closest("details")?.setAttribute("open", "");
  // A date keeps its value in a hidden input, so the family is sent to the button that says the date instead.
  const seen = gaps[0].type === "hidden" ? gaps[0].parentElement.querySelector(".date-open") || gaps[0] : gaps[0];
  seen.scrollIntoView({ block: "center" });
  seen.focus();
  toast(t("fill_required"));
  return false;
}
// A medicine in stock needs an expiry date. The field becomes required as soon as the category says so.
export function expiryRule(root, item) {
  const input = root.querySelector("[data-expiry]");
  if (!input) return;
  const needed = item.category === "medicine" && item.in_stock !== false;
  input.toggleAttribute("data-required", needed);
  (input.closest(".date-field")?.querySelector("label") || input.previousElementSibling).classList.toggle("required", needed);
  if (needed) { input.closest("details")?.setAttribute("open", ""); } else input.classList.remove("missing");
}
export function barcodeField(item) {
  const box = field(t("barcode"), { value: item.barcode || "", inputmode: "numeric", maxlength: 14 }, (v) => { item.barcode = v || null; });
  const fill = (code) => { if (code) { item.barcode = code; box.querySelector("input").value = code; } };
  return el("div", {}, box, el("div", { class: "row wrap" }, barcodeButton("link", t("scan_barcode"), fill, true), barcodeButton("link", t("choose_barcode"), fill, false)));
}
// A real file input over each button: phone browsers disagree about opening one any other way.
// With `multiple`, onfile gets every chosen file as a list.
export function fileButton(cls, text, { accept, capture, onfile, onclick, look, multiple, displayText = text, needsAi = false }) {
  return el("label", { class: `${cls} filebtn-wrap`, "data-needs-ai": needsAi ? "" : false }, look && icon(look), displayText, el("input", { type: "file", accept, capture: capture || false, multiple: !!multiple, "aria-label": text, onclick,
    onchange: (e) => { const files = [...e.target.files]; e.target.value = ""; if (files.length) onfile(multiple ? files : files[0]); } }));
}
async function readBarcode(file, done) {
  const form = new FormData();
  form.append("file", await shrink(file, 3200), file.name || "barcode.jpg");  // a barcode needs more detail than a receipt
  toast(t("read_barcode"));
  try { done((await api("/api/barcode/read", { method: "POST", body: form })).barcode); }
  catch (err) { if (err.message === "no_barcode") { toast(t("no_barcode_found")); done(null); } else problem(err); }
}
// On a phone the camera app takes one photo. Where the browser allows live video (the computer itself,
// or HTTPS, P2), the camera button reads the picture as it's held up: on the phone itself where the browser can read
// barcodes (Chrome on Android), else a frame at a time on the computer. The file input stays for plain HTTP.
export function barcodeButton(cls, text, done, camera) {
  return fileButton(cls, text, { look: camera ? "barcode" : "file", accept: "image/*", capture: camera ? "environment" : null, onfile: (file) => readBarcode(file, done),
    onclick: camera ? (e) => { if (navigator.mediaDevices?.getUserMedia) { e.preventDefault(); liveScan(done); } } : null });
}
async function liveScan(done) {
  const before = [...$("view").childNodes];
  let stream, timer, busy = false;
  const stop = () => { clearInterval(timer); stream?.getTracks().forEach((x) => x.stop()); };
  try { stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1600 } } }); }
  catch { toast(t("camera_blocked")); return; }
  const video = el("video", { autoplay: true, playsinline: true, muted: true });
  video.srcObject = stream;
  $("view").replaceChildren(el("div", { class: "live" }, el("p", { class: "small" }, t("point_at_barcode")), video,
    el("button", { class: "secondary wide", onclick: () => { stop(); $("view").replaceChildren(...before); } }, t("cancel"))));
  let detector = null;
  try { if ("BarcodeDetector" in window) detector = new BarcodeDetector({ formats: ["ean_13", "ean_8", "upc_a", "upc_e"] }); } catch { detector = null; }
  timer = setInterval(async () => {
    if (busy || !video.videoWidth) return;
    busy = true;
    if (detector) {
      try {
        const [found] = await detector.detect(video);
        if (found?.rawValue) { stop(); $("view").replaceChildren(...before); done(found.rawValue); return; }
        busy = false; return;
      } catch { detector = null; }  // this browser can't after all: the computer reads the frames
    }
    const canvas = el("canvas", { width: video.videoWidth, height: video.videoHeight });
    canvas.getContext("2d").drawImage(video, 0, 0);
    const form = new FormData();
    form.append("file", await new Promise((r) => canvas.toBlob(r, "image/jpeg", 0.85)), "frame.jpg");
    try {
      const { barcode } = await api("/api/barcode/read", { method: "POST", body: form });
      stop(); $("view").replaceChildren(...before); done(barcode);
    } catch { /* no barcode in this picture yet */ }
    busy = false;
  }, 700);
}
// The receipt's language: each line has two name boxes, that one first (Hadi, 10 Dec 2026). It is the home's main
// language, which the country sets; another country's receipts are read as printed and shown in the main language.
export function receiptLanguage() {
  return home.main_language || null;
}
// Product in the receipt's language and in the other one. Typing in one box translates into the other, live, until
// that other box has been typed in by hand: a person's own wording is never overwritten. A box emptied by hand is
// not a wording: it fills again from the other (Hadi, 10 Dec 2026). Nothing is saved until Save.
function twinNames(l) {
  const pick = (p) => {
    const printed = receiptLanguage();
    Object.assign(l, { name: printed ? inLanguage(p.name, printed) : shown(p.name), category: p.category, unit: l.unit || p.unit, brand: l.brand || p.brand,
      barcode: l.barcode || p.barcode, similar: [], known: true, typed: {} });
    if (printed) l.other_name = inLanguage(p.name, otherOf(printed));
    redrawReview();
  };
  const printed = receiptLanguage();
  if (!printed || oneLanguage()) return nameField(l, { value: l.name, maxlength: 200, required: true }, pick);  // one language: one box
  const other = otherOf(printed);
  l.typed ||= {};
  const [main, box] = nameField(l, { value: l.name, maxlength: 200, required: true }, pick);
  main.firstChild.textContent = t("name_in", { l: t("receipt_lang_" + printed) });
  const second = field(t("name_in", { l: t("receipt_lang_" + other) }), { value: l.other_name || "", maxlength: 200 }, (v) => {
    l.other_name = v; l.typed.other = !!v.trim(); followName(l, v, printed, () => l.typed.name, (text) => { l.name = text; main.querySelector("input").value = text; });
  });
  const mainInput = main.querySelector("input"), secondInput = second.querySelector("input");
  mainInput.addEventListener("input", () => {
    l.typed.name = !!mainInput.value.trim();  // emptied to write it again: the other box may fill it (Hadi, 10 Dec 2026)
    followName(l, mainInput.value, other, () => l.typed.other, (text) => { l.other_name = text; secondInput.value = text; });
  });
  const failed = el("p", { class: "small problem", role: "status", hidden: true }, t("translate_failed", { l: t("receipt_lang_" + other) }));
  l.translateFailed = (bad) => { failed.hidden = !bad; };
  l.fillOther = (text) => { if (!l.typed.other && secondInput.isConnected) { l.other_name = text; secondInput.value = text; } };
  return [main, box, second, failed];
}
// One translation at a time, after a short pause in typing; an answer that came too late (more was typed since, or
// the box it's for was typed in by hand) is dropped. With the AI off the box simply stays as it is.
let nameTurn = Promise.resolve();
function followName(l, text, to, handTyped, put) {
  clearTimeout(l.wait);
  const asked = (l.asked = (l.asked || 0) + 1);
  if (!text.trim()) return;
  l.wait = setTimeout(() => {
    nameTurn = nameTurn.then(async () => {
      if (asked !== l.asked || handTyped()) return;
      try {
        const r = await post("/api/scan/translate", { name: text.trim(), to: nameSlot(to) });
        if (asked === l.asked && !handTyped()) { put(r.name); l.translateFailed?.(false); }
      } catch { if (asked === l.asked) l.translateFailed?.(true); /* the AI is off, busy or gave nothing: the box keeps what it had, and the line says so */ }
    });
  }, 700);
}
// The second box of every line still empty when the check screen opens, filled one by one while the person reads.
export function fillOtherNames() {
  const printed = receiptLanguage();
  if (!printed || oneLanguage()) return;
  const to = otherOf(printed);
  for (const l of review.lines.filter((x) => !x.other_name && x.name)) {
    nameTurn = nameTurn.then(async () => {
      if (l.typed?.other || l.other_name || !review?.lines.includes(l)) return;
      try { l.fillOther?.((await post("/api/scan/translate", { name: l.name, to: nameSlot(to) })).name); l.translateFailed?.(false); } catch { l.translateFailed?.(true); /* stays empty, and the line says so */ }
    });
  }
}
function lineCard(l, i) {
  const card = lineBody(l, i);
  expiryRule(card, l);
  return card;
}
function lineBody(l, i) {
  const root = el("div", { class: "line" }), card = () => root;
  root.append(...lineParts(l, i, card).flat().filter(Boolean));
  return root;
}
// The line as printed on the receipt, in its own box above the names (Hadi, 10 Dec 2026). It is what the next receipt
// is matched by and what training learns from, so a misreading ("Sehrkiye" for "Sehriye") can be put right with the
// pencil. The AI's own reading goes along as read_as, so that same misreading still finds the product next time.
function receiptText(l) {
  // One box, locked until the pencil unlocks it: a box drawn on the tap would be wrapped with its clear button just
  // after, and that move drops the caret.
  const input = el("input", { value: l.raw_name || "", maxlength: 200, readonly: true, placeholder: t("on_receipt_none"), "aria-label": t("on_receipt"),
    oninput: (e) => {
      if (l.read_as === undefined) l.read_as = l.raw_name;  // the AI's reading, kept once
      l.raw_name = e.target.value.trim() || null;
    } });
  const pencil = el("button", { class: "mini", type: "button", "aria-label": t("on_receipt_edit"), title: t("on_receipt_edit"), onclick: () => {
    input.readOnly = false; pencil.hidden = true; input.focus(); input.setSelectionRange(input.value.length, input.value.length);
  } }, icon("edit"));
  return el("div", { class: "receipt-text" },
    el("div", { class: "title-row" }, el("span", { class: "grow small dim" }, t("on_receipt")),
      infoTip(t("on_receipt"), () => ["on_receipt_what", "on_receipt_fix"].map((k) => el("p", { class: "small" }, t(k)))), pencil),
    input);
}
function lineParts(l, i, card) {
  const wasDeposit = l.category === "deposit";
  const prices = pricePair(l, true);
  return [
    receiptText(l),
    i === 0 && review.cascade ? el("div", { class: "notice" }, icon("info"), " ", t(review.cascade.kept ? "cascade_kept" : "cascade_not", { m: review.cascade.model })) : null,
    l.doubt ? el("div", { class: "notice bad" }, icon("info"), " ",  // every mark the line has, one after the other
      [l.doubt.line && t("doubt_line"),  // ML5: the second reading saw this differently
        l.doubt.total && t("doubt_total"),  // R3: it costs the whole receipt's total, and the rest doesn't add up without it
        l.doubt.one_article != null && t("doubt_one_article", { p: money(l.doubt.one_article) }),  // the total was taken for the only article read
        l.doubt.price_cents != null && t("doubt_price", { p: money(l.doubt.price_cents) }), l.doubt.name && t("doubt_name", { a: l.doubt.name }),
        l.doubt.quantity != null && t("doubt_quantity", { n: l.doubt.quantity })].filter(Boolean).join(" ")) : null,
    twinNames(l),
    l.learned && !l.known ? el("div", { class: "tag" }, icon("spark"), " ", l.learned.store ? t("learned_from_store", { p: shown(l.learned.product), n: l.learned.count, s: l.learned.store }) : t("learned_from", { p: shown(l.learned.product), n: l.learned.count })) : null,
    l.barcode ? el("div", { class: "tag" }, `${t("barcode")}: ${l.barcode}`) : null,
    l.discount_cents > 0 ? el("div", { class: "tag soon" }, t("coupon_line", { a: money(l.price_cents + l.discount_cents), b: money(l.discount_cents) })) : null,
    l.category === "deposit" ? el("div", { class: "tag soon" }, t("deposit_line")) : null,
    soldAs(l, () => { prices.sync(); if ($("sum")) refreshSum(); }),
    prices.box,
    categoryPicker(l, () => {  // into or out of Bottle deposit changes whether the line is stock
      const deposit = l.category === "deposit";
      if (deposit !== wasDeposit) { l.in_stock = !deposit && l.price_cents >= 0; redrawReview(); return; }
      expiryRule(card(), l);
    }, ["deposit"]),
    el("details", { open: Boolean(l.expires_on || l.produced_on || l.note || l.brand) }, el("summary", {}, t("details")),
      field(t("brand"), { value: l.brand || "", maxlength: 80 }, (v) => { l.brand = v || null; }),
      barcodeField(l),
      el("label", {}, t("terms"), el("select", { onchange: (e) => { l.price_terms = e.target.value; } },
        ["normal", "member", "coupon", "discount"].map((u) => el("option", { value: u, selected: u === (l.price_terms || "normal") }, t("terms_" + u))))),
      el("div", { class: "grid2" },
        field(t("expires"), { type: "date", value: l.expires_on || "", "data-expiry": "1" }, (v) => { l.expires_on = v || null; }),
        field(t("produced"), { type: "date", value: l.produced_on || "" }, (v) => { l.produced_on = v || null; })),
      l.expiry_guess && el("p", { class: "small" }, icon("info"), " ", t("expiry_guess", { n: l.expiry_guess.days, k: l.expiry_guess.from })),
      field(t("note"), { value: l.note || "", maxlength: 500 }, (v) => { l.note = v || null; })),
    el("div", { class: "row between" },
      el("label", { style: "margin:0" }, el("input", { type: "checkbox", checked: l.in_stock, disabled: l.category === "deposit", onchange: (e) => { l.in_stock = e.target.checked; expiryRule(e.target.closest(".line"), l); } }), t("in_stock")),
      el("button", { class: "link", onclick: () => { review.lines.splice(i, 1); redrawReview(); } }, t("remove")))];
}
// Removing or adding a line keeps the screen where it was, so nobody loses their place in a long receipt.
function redrawReview(scrollTo) {
  const y = window.scrollY;
  drawReview();
  markChanged();  // a line added, removed or filled from a saved product: drawn again, still unsaved
  window.scrollTo(0, y);
  if (scrollTo) $("view").querySelectorAll(".line")[scrollTo]?.scrollIntoView({ block: "center" });
}
// The store and its address. Typing in either offers stores from saved receipts, each with its address,
// and a tap fills in both.
function storeFields() {
  const store = field(t("store"), { value: review.store || "", maxlength: 120, required: true }, (v) => { review.store = v || null; });
  const branch = field(t("branch"), { value: review.branch || "", maxlength: 200 }, (v) => { review.branch = v || null; });
  const [storeIn, branchIn] = [store, branch].map((f) => f.querySelector("input"));
  let saved = null;
  const offer = (input) => {
    const box = el("div", { class: "similar" });
    input.addEventListener("input", async () => {
      const q = input.value.trim().toLowerCase();
      saved ||= api("/api/stores").catch(() => []);
      const found = q.length < 2 ? [] : (await saved).filter((s) => [s.store, s.branch].some((v) => v && v.toLowerCase().includes(q))
        && !(s.store.toLowerCase() === storeIn.value.trim().toLowerCase() && (s.branch || "").toLowerCase() === branchIn.value.trim().toLowerCase())).slice(0, 5);
      box.replaceChildren(...(found.length ? [el("span", { class: "small" }, t("stores_saved")), ...found.map((s) => el("button", { type: "button", class: "chip", onclick: () => {
        storeIn.value = s.store; branchIn.value = s.branch || "";
        [storeIn, branchIn].forEach((i) => i.dispatchEvent(new Event("input")));
      } }, s.branch ? `${s.store} · ${s.branch}` : s.store))] : []));
    });
    return box;
  };
  return [store, offer(storeIn), branch, offer(branchIn)];
}
export function drawReview() {
  const [cls, message] = sumNote();
  show(el("h2", {}, t(review.correcting ? "correct_receipt" : "check")),
    !review.correcting && photoUrl && el("img", { class: "photo", src: photoUrl, alt: "", onclick: (e) => e.target.classList.toggle("big") }),
    review.repeat_of && el("div", { class: "notice bad" }, t("repeat", { n: review.repeat_of })),
    ...(review.left_out || []).map((x) => el("div", { class: "notice" }, icon("info"), " ", t("left_out_total", { a: x.name, p: money(x.price_cents) }))),  // R3: said, never silent
    review.ai && (review.ai.fell_back || review.ai.host !== "here") && el("p", { class: "small" }, t(review.ai.fell_back ? "read_fell_back" : review.ai.host === "here" ? "read_by_here" : "read_by_server", { m: review.ai.model })),
    el("p", { class: "small" }, t("required_hint")),
    el("div", { class: "card", "data-keep": "" },
      ...storeFields(),
      el("div", { class: "grid2" },
        field(t("date"), { type: "date", value: review.date || "", required: true }, (v) => { review.date = v || null; }),
        field(t("total"), { value: euros(review.total_cents), inputmode: "decimal" }, (v) => { review.total_cents = toCents(v); }))),
    el("div", { class: "card", "data-keep": "" }, review.lines.map(lineCard),
      el("button", { class: "secondary wide", onclick: () => { review.lines.push({ raw_name: null, name: "", quantity: 1, unit: null, price_cents: null, category: "other", in_stock: true }); redrawReview(review.lines.length - 1); } }, t("add_line"))),
    el("div", { class: "bar stick" }, el("div", { id: "sum", class: cls, "aria-live": "polite" }, message), el("div", { class: "row" },
      el("button", { class: "secondary", "data-leaves": review.correcting ? "" : null, onclick: review.correcting ? () => openReceipt(review.correcting) : discard }, t(review.correcting ? "cancel" : "discard")),
      el("button", { class: "primary grow", onclick: save }, t("save")))));
}
export async function discard() {
  if (!(await sure(t("discard_q"), { yes: t("discard"), danger: true }))) return;
  try { await api(`/api/drafts/${review.id}`, { method: "DELETE" }); go("scan"); } catch (e) { problem(e); }
}
export async function save() {
  if (!allFilled()) return;
  const body = { person_id: person?.id, store: review.store, branch: review.branch, currency: review.currency || "EUR", date: review.date, total_cents: review.total_cents,
    lines: review.lines.map((l) => ({ purchase_id: l.purchase_id || null, raw_name: l.raw_name, read_as: l.read_as && l.read_as !== l.raw_name ? l.read_as : null, name: l.name, other_name: receiptLanguage() && l.other_name?.trim() || null, brand: l.brand || null, barcode: l.barcode || null, quantity: l.quantity, unit: l.unit, pack_amount: l.pack_amount ?? null, discount_cents: l.discount_cents || 0, pack_unit: l.pack_unit || null, price_cents: l.price_cents, price_terms: l.price_terms || "normal", category: l.category,
      expires_on: l.expires_on || null, produced_on: l.produced_on || null, note: l.note || null, in_stock: l.in_stock })) };
  if (review.correcting) {
    try { const r = await api(`/api/receipts/${review.correcting}`, { method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }); toast(t("corrected_done")); setReview(null); openReceipt(r.id); } catch (e) { problem(e); }
    return;
  }
  try { await post(`/api/drafts/${review.id}/confirm`, body); if (photoUrl) URL.revokeObjectURL(photoUrl); setPhotoUrl(null); toast(t("saved")); go("stock"); } catch (e) { problem(e); }
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setSavedCache = (v) => { savedCache = v; };
