// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Nothing typed gets lost without a question (UX-01): one look at "was something changed here?" for every form page
// and every pop-up, and one question before it is left: Keep editing or Discard.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { $, counted, el, modal, sure, t, tab } from "./core.js";

// A form page marks its form with data-keep=""; a pop-up is marked by modal(). A box inside with data-keep="off" (the
// Filter sheet, choices that save themselves) never asks. A button that leaves without saving, such as Cancel,
// carries data-leaves; the back arrow, the menu and the name at the top right are known here.
const MARK = '[data-keep]', LEAVES = "#back, #tabs [data-tab], #who, [data-leaves]";
const seen = new WeakMap();  // box -> { start: what it held at the first touch, touched: did the person change anything }

// What a box holds now. Searching is not typing something to save, a PIN is never kept, and a switch that is a
// button (a weekday, a person) counts by its pressed state.
function holds(box) {
  const list = [];
  for (const n of box.querySelectorAll("input, textarea, select, button[aria-pressed]")) {
    if (n.closest('[data-keep="off"], .pin-field') || n.type === "search") continue;
    list.push(n.tagName === "BUTTON" ? n.getAttribute("aria-pressed") : n.type === "checkbox" || n.type === "radio" ? n.checked
      : n.type === "file" ? n.files.length : n.value);
  }
  return JSON.stringify(list);
}
const boxOf = (n) => { const box = n?.closest?.(MARK); return box && box.dataset.keep !== "off" ? box : null; };
// The start is taken at the first touch, not when the page is drawn: a name Yusri fills in by itself is not a change.
function touch(e) {
  const box = boxOf(e.target);
  if (box && !seen.has(box)) seen.set(box, { start: holds(box), touched: false });
}
for (const kind of ["pointerdown", "focusin", "keydown"]) document.addEventListener(kind, touch, true);
function noteChange(e) {
  const box = boxOf(e.target);
  if (!box || (e.type === "click" && !e.target.closest("button"))) return;
  if (!seen.has(box)) seen.set(box, { start: e.type === "click" ? holds(box) : null, touched: true });
  seen.get(box).touched = true;
  holdBack(box);
}
for (const kind of ["input", "change", "click"]) document.addEventListener(kind, noteChange, true);

// Was something changed in this box, and not put back as it was?
export const changedIn = (box) => { const s = seen.get(box); return !!s?.touched && s.start !== holds(box); };
const pageBoxes = () => [...($("view")?.querySelectorAll(MARK) || [])].filter((box) => box.dataset.keep !== "off");
export const pageChanged = () => pageBoxes().some(changedIn);
const openBoxes = () => [...document.querySelectorAll("dialog[open]")];
const forgetPage = () => { for (const box of pageBoxes()) seen.delete(box); };
// A form inside a pop-up was filled in by Yusri for the person to change (Edit): what it holds now is the start.
export const startsHere = (node) => { const box = boxOf(node); if (box) seen.set(box, { start: holds(box), touched: false }); };
// What is on the page came from the person or from a reading that took a minute, and is not saved yet: a form drawn
// again with what was typed, a scanned contract, a waste calendar to check.
export function markChanged() {
  for (const box of pageBoxes()) seen.set(box, { start: null, touched: true });
  holdBack();
}

export const leaveSure = () => sure(t("leave_q"), { yes: t("discard"), no: t("keep_editing"), danger: true });
// Something else wants to open a page (a tapped notification): only when nothing is lost, or the person says so.
export async function mayLeave() {
  if (!pageChanged()) return true;
  if (!(await leaveSure())) return false;
  forgetPage();
  return true;
}

// One place for every way out of a form page. The tap is held, the question asked, and the same tap goes on after Discard.
let through = false, questionOpen = false;
document.addEventListener("click", async (e) => {
  const out = !through && e.target.closest?.(LEAVES);
  if (!out) return;
  const dialog = out.dataset.leaves === "page" ? null : out.closest("dialog");
  if (out.dataset.tab === tab && $("back").hidden) return;  // the tab you are on only scrolls to the top
  if (dialog ? !changedIn(dialog) : !pageChanged()) return;
  e.preventDefault(); e.stopPropagation();
  if (questionOpen) return;
  questionOpen = true;
  try {
    if (!(await leaveSure())) return;
    if (dialog) seen.delete(dialog); else forgetPage();
    through = true;
    out.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
  } finally { through = questionOpen = false; }
}, true);

// The phone's own back gesture and the browser's back button. Yusri has one address, so back would close it. While
// something is unsaved, one step is added to the history: back then takes that step and asks.
let held = false;
// The browser would put the page back where that step was taken, at the top. Every page here puts itself where it was.
try { history.scrollRestoration = "manual"; } catch { /* an old browser: as before */ }
function holdBack(box) {
  if (held || (box ? !boxOf(box) : !pageChanged())) return;
  held = true;
  try { history.pushState({ unsaved: true }, ""); } catch { held = false; }
}
window.addEventListener("popstate", async () => {
  if (!held) return;
  held = false;
  const over = openBoxes().at(-1);
  if (over && boxOf(over) && changedIn(over)) {  // a pop-up with something typed: back asks as a tap outside does
    holdBack(over);
    over.dispatchEvent(new Event("cancel", { cancelable: true }));
    return;
  }
  if (!pageChanged()) { if (openBoxes().some(changedIn)) holdBack(openBoxes()[0]); return; }  // the question over a pop-up is open
  if (document.querySelector("dialog[open]")) { holdBack(); return; }  // the question, or a pop-up over the form, is open
  holdBack();
  if (!(await leaveSure())) return;
  forgetPage();
  const back = $("back");
  if (!back.hidden) back.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
  else history.go(-2);  // a page without its own way back: do what the person asked the browser for
});
// Another page is on the screen and nothing is unsaved: the added step goes away again. Looked at a moment later: a form drawn again
// with what was typed is marked as changed just after it is shown, and taking the step away meanwhile asked to leave at once.
export function letBack() {
  setTimeout(() => {
    if (!held || pageChanged() || openBoxes().some(changedIn)) return;
    held = false;
    history.back();
  });
}
// The sign-in is about to end by itself: after that nothing of this person stays on the device, so whoever has something unsaved is asked once,
// while there is time (Hadi's security rule, 27 Dec 2026). The home says how long it lasts with every look at the changes (chrome.js), and
// says nothing where using Yusri renews it.
const WARN_BEFORE = 600;  // seconds
let askEndFrom = Infinity, endAsked = false, savedBox = null, savedAt = 0;  // askEndFrom: ask again only once less than this is left
const unsavedBox = () => openBoxes().filter(changedIn).at(-1) || pageBoxes().find(changedIn);
// What saves it: the form itself, else the page's own Save (data-saves); in a pop-up its one main button.
const saverOf = (box) => (box.matches("form") ? box : box.querySelector("form") || (box.tagName === "DIALOG" ? box.querySelector("button.primary") : $("view").querySelector("[data-saves]")));
export async function signInEnds(seconds) {
  if (seconds == null || seconds > WARN_BEFORE) { askEndFrom = Infinity; return; }
  // What was saved is gone from the page: look afresh. A pop-up may only have handed its values over (a receipt's discount), or something new is typed.
  // A page drawn anew while somebody puts it right looks the same (a receipt with a price missing), so there never within a minute of the Save.
  if (savedBox && !savedBox.isConnected) { askEndFrom = savedBox.tagName === "DIALOG" ? Infinity : savedAt - 60; savedBox = null; }
  const box = !endAsked && seconds > 0 && seconds <= askEndFrom && unsavedBox();
  if (!box) return;
  endAsked = true;
  try {
    const saver = saverOf(box), minutes = Math.max(1, Math.round(seconds / 60));
    if (!saver) { askEndFrom = 0; await modal((finish) => [el("h3", {}, counted("sign_ends", minutes)), el("p", {}, t("sign_ends_save")), el("button", { class: "primary wide", type: "button", onclick: () => finish(null) }, t("close"))]); return; }
    const now = await sure(`${counted("sign_ends", minutes)} ${t("sign_ends_q")}`, { yes: t("save"), no: t("sign_ends_later") });
    askEndFrom = now ? seconds - 180 : 0;  // Save may find something missing: once more in 3 minutes. After Later never again for this sign-in.
    savedBox = null;
    if (!now || !saver.isConnected) return;
    savedBox = box; savedAt = seconds;
    if (saver.tagName === "FORM") saver.requestSubmit(); else saver.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
  } finally { endAsked = false; }
}
// Closing the tab or reloading: the browser asks in its own words. Safari on the iPhone does not ask.
window.addEventListener("beforeunload", (e) => {
  if (pageChanged() || openBoxes().some(changedIn)) { e.preventDefault(); e.returnValue = ""; }
});
