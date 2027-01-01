// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The scan page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { go } from "../chrome.js";
import { $, counted, aiJob, api, categoryPicker, el, euros, home, icon, inLanguage, keepPrinted, nameSlot, oneLanguage, otherOf, infoTip, lang, leftToRight, loadCategories, modal, money, oneSeparator, person, photoUrl, post, pricePair, problem, review, setPhotoUrl, setReview, show, shown, soldAs, store, sure, t, toCents, toast, catName, countText, dotted, packMissing, packSize, plainUnit, soldMode, holdPlace } from "../core.js";
import { dateField } from "../date-picker.js";
import { TEXT } from "../i18n/en.js";
import { pick } from "./home.js";
import { openReceipt } from "./purchases.js";
import { familySectionTitle } from "../schedule-ui.js";
import { timeField } from "../time-picker.js";
import { markChanged, pageChanged, startsHere } from "../unsaved.js";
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
  const n = reading?.seconds, time = !n ? t("reading_hint") : n < 90 ? counted("reading_secs", Math.round(n / 5) * 5) : counted("reading_mins", Math.round(n / 60));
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
  setReview(draft); openLine = null;
  review.lines.forEach(keepPrinted);
  review.lines.forEach((l) => { l.in_stock = l.price_cents >= 0 && l.category !== "deposit"; });
  drawReview();
  fillOtherNames();
}
function sumNote() {
  const sum = review.lines.reduce((a, l) => a + (l.price_cents || 0), 0);
  if (review.total_cents == null) return ["notice", t("no_total")];
  return sum === review.total_cents ? ["notice good", [icon("check"), " ", t("adds_up", { a: money(sum) })]] : ["notice bad", t("no_match", { a: money(sum), b: money(review.total_cents) })];
}
function refreshSum() { const [c, m] = sumNote(), n = $("sum"); n.className = c; n.replaceChildren(...[m].flat()); }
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
  goToGap(gaps[0]);
  return false;
}
// Into the box that is empty, or holds nothing that can be used, such as 0 pieces; and it is said.
function goToGap(gap) {
  gap.classList.add("missing");
  gap.closest("details")?.setAttribute("open", "");
  // A date keeps its value in a hidden input, so the family is sent to the button that says the date instead.
  const seen = gap.type === "hidden" ? gap.parentElement.querySelector(".date-open") || gap : gap;
  seen.scrollIntoView({ block: "center" });
  seen.focus();
  toast(t("fill_required"));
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
  const state = translateState(l, other, () => followName(l, mainInput.value, other, () => l.typed.other, (text) => l.fillOther(text), 0));
  l.fillOther = (text) => { if (!l.typed.other) { l.other_name = text; secondInput.value = text; } };  // the line may be closed by now: its data counts
  return [main, box, second, state];
}
// Under a name's second box: that it is being translated, or that it could not be, with Try again (FN-20). What it says is kept
// on the line, so it still stands when the form is drawn again.
export function translateState(l, to, again) {
  const box = el("div", { class: "small translate-state", role: "status" });
  l.translated = (now) => {
    l.translating = now;
    l.redrawHead?.();
    box.hidden = !now;
    box.replaceChildren(...(now === "asking" ? [el("span", { class: "spin small-spin", "aria-hidden": "true" }), t("translating")]
      : now === "failed" ? [el("span", { class: "problem grow" }, t("translate_failed", { l: t("receipt_lang_" + to) })), el("button", { class: "link", type: "button", onclick: again }, t("try_again"))] : []));
  };
  l.translated(l.translating || "");
  return box;
}
// One translation at a time, after a short pause in typing; an answer that came too late (more was typed since, or
// the box it's for was typed in by hand) is dropped. With the AI off the box simply stays as it is.
let nameTurn = Promise.resolve();
export function followName(l, text, to, handTyped, put, pause = 700) {
  clearTimeout(l.wait);
  const asked = (l.asked = (l.asked || 0) + 1);
  if (!text.trim() || handTyped()) { l.translated?.(""); return; }
  l.wait = setTimeout(() => {
    l.translated?.("asking");
    nameTurn = nameTurn.then(async () => {
      if (asked !== l.asked) return;
      if (handTyped()) { l.translated?.(""); return; }
      try {
        const r = await post("/api/scan/translate", { name: text.trim(), to: nameSlot(to) });
        if (asked === l.asked) { if (!handTyped()) put(r.name); l.translated?.(""); }
      } catch { if (asked === l.asked) l.translated?.("failed"); /* the AI is off, busy or gave nothing: the box keeps what it had, and the line says so */ }
    });
  }, pause);
}
// The second box of every line still empty when the check screen opens, filled one by one while the person reads.
export function fillOtherNames() {
  const printed = receiptLanguage();
  if (!printed || oneLanguage()) return;
  const to = otherOf(printed);
  let missed = 0;  // two in a row: the AI is away, and every further name would only make the wait longer
  for (const l of review.lines.filter((x) => !x.other_name && x.name)) {
    // A line that was never opened has no boxes yet: its data is filled, and its row says when that failed.
    l.translated ||= (now) => { l.translating = now; l.redrawHead?.(); };
    l.fillOther ||= (text) => { if (!l.typed?.other) l.other_name = text; };
    l.translated("asking");
    nameTurn = nameTurn.then(async () => {
      if (l.typed?.other || l.other_name || !review?.lines.includes(l)) return l.translated?.("");
      if (missed > 1) return l.translated?.("failed");
      try { l.fillOther?.((await post("/api/scan/translate", { name: l.name, to: nameSlot(to) })).name); missed = 0; l.translated?.(""); } catch { missed += 1; l.translated?.("failed"); /* stays empty, and the line says so */ }
    });
  }
}
// Checking a receipt is a short list (UX-35): each line in one row, marked when the reading is doubtful or something is missing, and a tap
// opens it in its place. Only the open line has input boxes, so a receipt with 60 lines stays quick. What is typed stands in the line itself.
let openLine = null;
export const openReviewLine = (l) => { openLine = l; };
export const lineMissing = (l) => !l.name?.trim() || !(l.quantity > 0) || packMissing(l) || l.price_cents == null || (l.category === "medicine" && l.in_stock !== false && !l.expires_on);
const lineRoots = new WeakMap();  // line -> { root, draw }
function lineRow(l) {
  const root = el("div", {}), head = el("button", { type: "button", onclick: () => toggleLine(l) }), body = el("div", { class: "receipt-body" });
  const drawHead = () => {
    const open = openLine === l, gap = lineMissing(l), ask = !gap && !!l.doubt && !l.looked, many = soldMode(l) !== "piece" || l.quantity !== 1;
    root.className = "receipt-line" + (open ? " open" : "") + (gap ? " is-gap" : ask ? " is-ask" : "");
    head.className = "row-open receipt-head"; head.setAttribute("aria-expanded", String(open));
    head.replaceChildren(...[(gap || ask) && el("span", { class: "line-mark", "aria-hidden": "true" }, gap ? "!" : "?"),
      el("span", { class: "grow receipt-words" }, el("span", { class: "bold block" }, l.name?.trim() || l.raw_name || t("line_unnamed")),
        el("span", { class: "tag block" }, dotted([catName(l.category), many && l.quantity > 0 && countText(l), packSize(l), l.deal && t("disc_was", { a: money(fullPrice(l)) }), l.category === "deposit" && l.price_cents > 0 && t("disc_never")])),
        (gap || ask) && el("span", { class: "line-says block" }, t(gap ? "line_gap" : "line_ask")),
        l.translating === "failed" && !l.other_name && el("span", { class: "tag block" }, t("line_no_translation"))),
      el("span", { class: "nowrap receipt-price" }, l.price_cents == null ? "–" : money(l.price_cents)), icon(open ? "fold" : "unfold")].filter(Boolean));
  };
  const draw = () => { drawHead(); body.replaceChildren(...(openLine === l ? [lineCard(l)] : [])); body.hidden = openLine !== l; };
  for (const kind of ["input", "change"]) body.addEventListener(kind, drawHead);  // the row says what is typed below it
  l.redrawHead = drawHead;
  root.append(head, body);
  draw();
  lineRoots.set(l, { root, draw });
  return root;
}
// Opens a line and closes the one that was open. The tapped row stays under the finger; closed from its far end, it comes back into sight.
function toggleLine(l) {
  const changed = pageChanged(), { root } = lineRoots.get(l), was = openLine;
  if (was) was.looked = true;  // somebody had it open: its doubt is no longer news
  openLine = was === l ? null : l;
  holdPlace(root, () => {
    if (was) lineRoots.get(was)?.draw();
    if (openLine) lineRoots.get(l).draw();
  });
  if (changed) markChanged(); else startsHere(root);  // boxes that came or went are nobody's change
}
function lineCard(l) {
  const card = lineBody(l);
  expiryRule(card, l);
  return card;
}
function lineBody(l) {
  const root = el("div", { class: "line" }), card = () => root;
  root.append(...lineParts(l, card).flat().filter(Boolean));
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
function lineParts(l, card) {
  const wasDeposit = l.category === "deposit";
  const prices = pricePair(l, true);
  return [
    receiptText(l),
    l.doubt ? el("div", { class: "notice bad" }, icon("info"), " ",  // every mark the line has, one after the other
      [l.doubt.line && t("doubt_line"),  // ML5: the second reading saw this differently
        l.doubt.total && t("doubt_total"),  // R3: it costs the whole receipt's total, and the rest doesn't add up without it
        l.doubt.one_article != null && t("doubt_one_article", { p: money(l.doubt.one_article) }),  // the total was taken for the only article read
        l.doubt.price_cents != null && t("doubt_price", { p: money(l.doubt.price_cents) }), l.doubt.name && t("doubt_name", { a: l.doubt.name }),
        l.doubt.quantity != null && t("doubt_quantity", { n: l.doubt.quantity })].filter(Boolean).join(" ")) : null,
    twinNames(l),
    l.learned && !l.known ? el("div", { class: "tag" }, icon("spark"), " ", l.learned.store ? counted("learned_from_store", l.learned.count, { p: shown(l.learned.product), n: l.learned.count, s: l.learned.store }) : counted("learned_from", l.learned.count, { p: shown(l.learned.product), n: l.learned.count })) : null,
    l.barcode ? el("div", { class: "tag" }, `${t("barcode")}: ${l.barcode}`) : null,
    l.discount_cents > 0 ? el("div", { class: "tag soon" }, t(l.price_terms === "discount" ? "disc_line" : "coupon_line", { a: money(l.price_cents + l.discount_cents), b: money(l.discount_cents) })) : null,
    l.category === "deposit" ? el("div", { class: "tag soon" }, t("deposit_line")) : null,
    soldAs(l, () => { prices.sync(); if ($("sum")) refreshSum(); }),
    prices.box,
    categoryPicker(l, () => {  // into or out of Bottle deposit changes whether the line is stock
      const deposit = l.category === "deposit";
      if (deposit !== wasDeposit) { undiscount(l); l.in_stock = !deposit && l.price_cents >= 0; redrawReview(); return; }
      expiryRule(card(), l);
    }, ["deposit"]),
    el("details", { open: Boolean(l.expires_on || l.produced_on || l.note || l.brand) }, el("summary", {}, t("details")),
      field(t("brand"), { value: l.brand || "", maxlength: 80 }, (v) => { l.brand = v || null; }),
      barcodeField(l),
      el("label", {}, t("terms"), el("select", { disabled: !!l.deal, onchange: (e) => { l.price_terms = e.target.value; } },
        ["normal", "member", "coupon", "discount"].map((u) => el("option", { value: u, selected: u === (l.price_terms || "normal") }, t("terms_" + u))))),
      el("div", { class: "grid2" },
        field(t("expires"), { type: "date", value: l.expires_on || "", "data-expiry": "1" }, (v) => { l.expires_on = v || null; }),
        field(t("produced"), { type: "date", value: l.produced_on || "" }, (v) => { l.produced_on = v || null; })),
      l.expiry_guess && el("p", { class: "small" }, icon("info"), " ", t("expiry_guess", { n: l.expiry_guess.days, k: l.expiry_guess.from })),
      field(t("note"), { value: l.note || "", maxlength: 500 }, (v) => { l.note = v || null; })),
    el("div", { class: "row between" },
      el("label", { style: "margin:0" }, el("input", { type: "checkbox", checked: l.in_stock, disabled: l.category === "deposit", onchange: (e) => { l.in_stock = e.target.checked; expiryRule(e.target.closest(".line"), l); } }), t("in_stock")),
      el("button", { class: "link", type: "button", onclick: () => removeLine(l) }, t("remove"))),
    el("button", { class: "secondary wide", type: "button", onclick: () => toggleLine(l) }, icon("fold"), t("line_close"))];
}
// A line taken away by mistake comes back in its place, with all that was typed in it (UX-36).
function removeLine(l) {
  const from = review, at = from.lines.indexOf(l);
  if (at < 0) return;
  from.lines.splice(at, 1);
  if (openLine === l) openLine = null;
  redrawReview();
  toast(t("line_removed", { x: l.name || t("line_unnamed") }), { label: t("task_undo"), run: () => {
    if (review !== from || from.lines.includes(l)) return;  // saved or put away meanwhile: nothing to bring it back to
    from.lines.splice(Math.min(at, from.lines.length), 0, l);
    redrawReview(at);
  } });
}
// Removing or adding a line keeps the screen where it was, so nobody loses their place in a long receipt.
function redrawReview(scrollTo) {
  const y = window.scrollY;
  drawReview();
  markChanged();  // a line added, removed or filled from a saved product: drawn again, still unsaved
  window.scrollTo(0, y);
  if (scrollTo) $("view").querySelectorAll(".receipt-line")[scrollTo]?.scrollIntoView({ block: "center" });
}
// ---- A discount written by hand (Hadi, 26 Dec 2026). Nothing about it is automatic: when the lines and the total differ, it may as well be a reading
// mistake, so Yusri never guesses one, fills nothing in and says nothing. It comes off the lines the person chose and is saved with each of them
// (discount_cents, price_terms), as a coupon is. Bottle deposit and money back are never discounted.
// Shares by price, as whole cents: together exactly `cents`, none below nothing and none above its price.
export function shareOut(prices, cents) {
  const all = prices.reduce((a, p) => a + p, 0);
  let sum = 0, given = 0;
  return prices.map((p) => { sum += p; const upTo = all ? Math.round(cents * sum / all) : 0, share = upTo - given; given = upTo; return share; });
}
const fullPrice = (l) => (l.price_cents || 0) + (l.deal ? l.deal_cents : 0);  // before its discount
// An item with a coupon keeps it and gets no second discount: saved together they are one number, and nobody could tell them apart again.
const hasCoupon = (l) => (l.discount_cents || 0) > (l.deal ? l.deal_cents : 0);
const canDiscount = (l, deal) => l.category !== "deposit" && !hasCoupon(l) && fullPrice(l) > 0 && (!l.deal || l.deal === deal);
const dealLines = (deal) => review.lines.filter((l) => l.deal === deal);
const dealsNow = () => [...new Set(review.lines.map((l) => l.deal).filter(Boolean))];
function undiscount(l) {
  if (!l.deal) return;
  if (l.price_cents != null) l.price_cents += l.deal_cents;
  l.discount_cents -= l.deal_cents; l.price_terms = l.deal_terms;
  delete l.deal; delete l.deal_cents; delete l.deal_terms;
}
function discountOn(deal, lines, cents) {
  shareOut(lines.map(fullPrice), cents).forEach((share, i) => {
    const l = lines[i];
    if (!share) return;  // a cent on ten items: nothing came off this one, so it is not part of the discount
    l.price_cents -= share; l.discount_cents = (l.discount_cents || 0) + share;
    Object.assign(l, { deal, deal_cents: share, deal_terms: l.price_terms || "normal", price_terms: "discount" });
  });
}
// A saved receipt that is corrected: its lines say what was taken off, so they are one discount again.
function savedDiscount() {
  const lines = review.lines.filter((l) => !l.deal && l.price_terms === "discount" && l.discount_cents > 0), deal = { kind: "amount" };
  if (!lines.length) return;
  for (const l of lines) Object.assign(l, { deal, deal_cents: l.discount_cents, deal_terms: "normal" });
  deal.much = euros(lines.reduce((a, l) => a + l.deal_cents, 0)); deal.all = review.lines.every((l) => l.deal === deal || !canDiscount(l, deal));
}
async function discountWindow(deal = null) {
  const goods = review.lines.filter((l) => canDiscount(l, deal)), now = { kind: "amount", much: "", all: true, ...deal };
  const chosen = new Set(deal ? dealLines(deal) : []), took = goods.reduce((a, l) => a + (l.deal ? l.deal_cents : 0), 0);
  const lines = () => (now.all ? goods : goods.filter((l) => chosen.has(l)));
  // What was written as whole cents, or the reason why it can't be.
  const read = () => {
    const base = lines().reduce((a, l) => a + fullPrice(l), 0), n = now.kind === "percent" ? parseFloat(now.much.replace(",", ".")) : toCents(now.much);
    if (!now.much.trim() || !(n > 0)) return { why: t("disc_write") };
    if (now.kind === "percent" && n > 100) return { why: t("disc_most") };
    if (!lines().length) return { why: t("disc_pick") };
    const cents = now.kind === "percent" ? Math.round(base * n / 100) : n;
    return cents > base ? { why: t("disc_too_much", { a: money(base) }) } : cents > 0 ? { cents } : { why: t("disc_write") };
  };
  const answer = await modal((finish) => {
    const list = el("div", { class: "discount-list" }), says = el("p", { class: "discount-says", role: "status" }), kinds = el("div", { class: "discount-ways" }), ways = el("div", { class: "discount-ways" });
    const much = el("input", { name: "much", inputmode: "decimal", autocomplete: "off", value: now.much, "aria-label": t("disc_how"), oninput: (e) => { oneSeparator(e.target); now.much = e.target.value; result(); } });
    const choice = (words, on, run) => el("button", { type: "button", class: "chip" + (on ? " on" : ""), "aria-pressed": String(on), onclick: () => { run(); draw(); } }, words);
    const prices = new Map();
    function result(tried = false) {
      const { cents, why } = read(), on = lines(), shares = cents == null ? [] : shareOut(on.map(fullPrice), cents);
      for (const l of goods) {
        const at = on.indexOf(l), share = at < 0 ? 0 : shares[at] || 0;
        prices.get(l).replaceChildren(...(share ? [el("span", { class: "tag" }, money(fullPrice(l))), icon("forward"), el("b", {}, money(fullPrice(l) - share))] : [el("span", {}, money(fullPrice(l)))]));
      }
      const sum = cents == null ? 0 : review.lines.reduce((a, l) => a + (l.price_cents || 0), 0) + took - cents, fits = sum === review.total_cents, bad = cents == null && (tried || (now.much.trim() && toCents(now.much) > 0));
      says.className = "discount-says" + (bad ? " problem" : fits && cents != null ? " fits" : "");
      says.replaceChildren(...(cents == null ? (bad ? [why] : []) : review.total_cents == null ? [] : fits ? [icon("check"), " ", t("disc_adds", { a: money(sum) })] : [t("disc_sum", { a: money(sum), b: money(review.total_cents) })]));
      return cents;
    }
    function draw() {
      kinds.replaceChildren(choice(t("disc_percent"), now.kind === "percent", () => { now.kind = "percent"; }), choice(t("disc_amount"), now.kind === "amount", () => { now.kind = "amount"; }));
      ways.replaceChildren(choice(t("disc_all"), now.all, () => { now.all = true; }), choice(t("disc_some"), !now.all, () => { now.all = false; }));
      list.replaceChildren(...goods.map((l) => {
        const price = el("span", { class: "nowrap discount-price" }), name = el("span", { class: "grow" }, l.name?.trim() || l.raw_name || t("line_unnamed"));
        prices.set(l, price);
        return now.all ? el("div", { class: "discount-item" }, name, price)
          : el("label", { class: "discount-item" }, el("input", { type: "checkbox", checked: chosen.has(l), onchange: (e) => { if (e.target.checked) chosen.add(l); else chosen.delete(l); result(); } }), name, price);
      }));
      result();
    }
    if (!goods.length) return [el("h3", {}, t("disc_title")), el("p", {}, t("disc_none")), review.lines.some(hasCoupon) && el("p", { class: "small" }, t("disc_coupon")), el("button", { type: "button", class: "primary wide", onclick: () => finish(null) }, t("close"))];
    draw();
    return [el("h3", {}, t("disc_title")), el("form", { onsubmit: (e) => { e.preventDefault(); const cents = result(true); if (cents != null) finish({ cents }); else much.focus(); } },
      el("p", { class: "small" }, t("disc_how")), kinds, much, el("p", { class: "small" }, t("disc_on")), ways, list, review.lines.some(hasCoupon) && el("p", { class: "small" }, t("disc_coupon")), says,
      el("div", { class: "row gap discount-do" }, el("button", { type: "button", class: "secondary grow", "data-leaves": "", onclick: () => finish(null) }, t("cancel")), el("button", { class: "primary grow" }, t(deal ? "save" : "add"))),
      deal && el("button", { type: "button", class: "link danger-link wide", onclick: () => finish({ remove: true }) }, t("remove")))];
  });
  if (!answer) return;
  const on = lines();
  if (deal) dealLines(deal).forEach(undiscount);
  if (answer.cents) discountOn({ kind: now.kind, much: now.much, all: now.all }, on, answer.cents);
  redrawReview();
}
const discountRow = (deal) => {
  const lines = dealLines(deal), off = lines.reduce((a, l) => a + l.deal_cents, 0);
  return el("div", { class: "receipt-line" }, el("button", { type: "button", class: "row-open receipt-head discount-row", onclick: () => discountWindow(deal) },
    el("span", { class: "grow receipt-words" }, el("span", { class: "bold block" }, counted("disc_row", lines.length)), el("span", { class: "tag block" }, t("disc_change"))),
    el("span", { class: "nowrap receipt-price discount-off" }, leftToRight("−" + money(off)))));
};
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
  savedDiscount();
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
    review.cascade && el("div", { class: "notice" }, icon("info"), " ", t(review.cascade.kept ? "cascade_kept" : "cascade_not", { m: review.cascade.model })),
    review.lines.length > 0 && el("p", { class: "small" }, t("lines_hint")),
    el("div", { class: "card receipt-lines", "data-keep": "" }, review.lines.map(lineRow), dealsNow().map(discountRow),
      el("div", { class: "discount-ways receipt-adds" }, el("button", { type: "button", class: "secondary", onclick: () => { const line = { raw_name: null, name: "", quantity: 1, unit: null, price_cents: null, category: "other", in_stock: true }; review.lines.push(line); openLine = line; redrawReview(review.lines.length - 1); } }, t("add_line")),
        el("button", { type: "button", class: "secondary", onclick: () => discountWindow() }, el("span", { "aria-hidden": "true" }, "% "), t("disc_title")))),
    el("div", { class: "bar stick" }, el("div", { id: "sum", class: cls, "aria-live": "polite" }, message), el("div", { class: "row" },
      el("button", { class: "secondary", "data-leaves": review.correcting ? "" : null, onclick: review.correcting ? () => openReceipt(review.correcting) : discard }, t(review.correcting ? "cancel" : "discard")),
      el("button", { class: "primary grow", "data-saves": "", onclick: save }, t("save")))));
}
export async function discard() {
  if (!(await sure(t("discard_q"), { yes: t("discard"), danger: true }))) return;
  try { await api(`/api/drafts/${review.id}`, { method: "DELETE" }); go("scan"); } catch (e) { problem(e); }
}
export async function save() {
  if (!allFilled()) return;
  const gap = review.lines.find(lineMissing);  // a closed line has no boxes to look at: open the first that misses something
  if (gap) {
    if (openLine !== gap) toggleLine(gap);
    if (!allFilled()) return;
    // No box is empty, so one holds something that is no amount or no price (0, letters): that one is shown and said.
    const part = !(gap.quantity > 0) ? "quantity" : packMissing(gap) ? "pack" : "price", box = document.querySelector(`#view .receipt-line.open [data-part="${part}"]`);
    if (box) goToGap(box); else toast(t("fill_required"));
    return;
  }
  const body = { person_id: person?.id, store: review.store, branch: review.branch, currency: review.currency || "EUR", date: review.date, total_cents: review.total_cents,
    lines: review.lines.map((l) => ({ purchase_id: l.purchase_id || null, raw_name: l.raw_name, read_as: l.read_as && l.read_as !== l.raw_name ? l.read_as : null, name: l.name, other_name: receiptLanguage() && l.other_name?.trim() || null, brand: l.brand || null, barcode: l.barcode || null, quantity: l.quantity, unit: plainUnit(l.unit), pack_amount: l.pack_amount ?? null, discount_cents: l.discount_cents || 0, pack_unit: l.pack_unit || null, price_cents: l.price_cents, price_terms: l.price_terms || "normal", category: l.category,
      expires_on: l.expires_on || null, produced_on: l.produced_on || null, note: l.note || null, in_stock: l.in_stock })) };
  if (review.correcting) {
    try { const r = await api(`/api/receipts/${review.correcting}`, { method: "PUT", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }); toast(t("corrected_done")); setReview(null); openReceipt(r.id); } catch (e) { problem(e); }
    return;
  }
  try { await post(`/api/drafts/${review.id}/confirm`, body); if (photoUrl) URL.revokeObjectURL(photoUrl); setPhotoUrl(null); toast(t("saved")); go("stock"); } catch (e) { problem(e); }
}

// An imported name cannot be assigned, so the file that owns these says how they change (T-7, ES modules).
export const setSavedCache = (v) => { savedCache = v; };
