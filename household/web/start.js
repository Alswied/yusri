// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Starting the app: clear buttons in text boxes, the look, and the first page.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { activateUserAppearance } from "./appearance.js";
import { cantReach, choosePerson, drawChrome, go, newerAnswer } from "./chrome.js";
import { $, counted, api, applyLook, checkAi, el, fillNames, forgetKeptData, icon, lang, loadCurrency, loadNames, loadPersonPrefs, modal, navSeq, niceDate, niceWhen, offlineSince, person, pinBox, post, problem, pushBack, pushHere, setAway, sendWaiting, setLang, setPerson, show, stillMe, store, sure, t, toast, waitingTicks } from "./core.js";
import { people } from "./pages/calendar.js";
import { contractPage } from "./pages/contracts.js";
import { asked } from "./pages/home.js";
import { viewImports } from "./pages/imports.js";
import { isAdmin, pageAllowed } from "./pages/models.js";
import { scan } from "./pages/scan.js";
import { stay } from "./pages/stock.js";
import { mayLeave, pageChanged } from "./unsaved.js";

// Every text box gets a grey x that empties it. It shows only while there's something to clear.
const CLEARABLE = new Set(["", "text", "search", "email", "tel", "url"]);
function clearable(input) {
  const textLike = input.tagName === "TEXTAREA" || CLEARABLE.has((input.getAttribute("type") || "").toLowerCase());
  if (input.dataset.clear || !textLike || input.readOnly || !input.isConnected) return;
  input.dataset.clear = "1";
  const look = getComputedStyle(input), wrap = el("span", { class: "clearable" });
  wrap.style.margin = look.margin; wrap.style.flex = look.flex;
  if (input.style.width) { wrap.style.width = input.style.width; input.style.width = "100%"; }
  input.style.margin = "0";
  const x = el("button", { type: "button", class: "clear-x", tabindex: "-1", "aria-label": t("clear_text"), title: t("clear_text"), onclick: (e) => {
    e.preventDefault();
    input.value = "";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    input.focus();
  } }, icon("x"));
  const show = () => { x.hidden = !input.value || input.disabled; };
  ["input", "change", "focus", "blur"].forEach((n) => input.addEventListener(n, show));
  // Moving a box takes the focus out of it. Somebody who was just put into it, or is typing already, stays there with the caret.
  const here = document.activeElement === input, caret = here ? [input.selectionStart, input.selectionEnd] : null;
  input.replaceWith(wrap);
  wrap.append(input, x);
  if (here) { input.focus({ preventScroll: true }); if (caret[0] != null) input.setSelectionRange(...caret); }
  show();
}
new MutationObserver((changes) => {
  for (const c of changes) for (const n of c.addedNodes) {
    if (n.nodeType !== 1) continue;
    if (n.tagName === "INPUT" || n.tagName === "TEXTAREA") clearable(n); else n.querySelectorAll?.("input, textarea").forEach(clearable);
  }
}).observe(document.body, { childList: true, subtree: true });

const START_TRIES = 2, START_PAUSE = 1500, LATER_EVERY = 3000, LATER_FOR = 60000;
// Opened from the home screen, a phone's first request often comes back too late or fails while its Wi-Fi wakes up,
// and the service worker then answers from its saved copy, as if the phone were away: at home, Yusri opened on the
// shop alone (Hadi, 10 Dec 2026). Ask home again a few times before believing it; away from home this adds about
// START_TRIES × START_PAUSE before the saved shopping list shows.
async function askHomeAgain(people) {
  for (let i = 0; offlineSince && i < START_TRIES; i++) {
    show(el("p", { class: "small muted" }, t("finding_home")));
    await new Promise((r) => setTimeout(r, START_PAUSE));
    try { const again = await api("/api/people"); if (!offlineSince) return again; } catch { /* still nothing: the saved copy stands */ }
  }
  return people;
}
// Opened on the shop because home didn't answer: when home answers within the next minute and the person is still on
// that first shop page, Home opens by itself. Once they have gone anywhere else, nothing moves under them.
function homeLater() {
  const opened = navSeq, until = Date.now() + LATER_FOR;
  const look = async () => {
    if (navSeq !== opened || Date.now() > until) return;
    try { await api("/api/status"); } catch { /* not yet */ }
    if (navSeq !== opened) return;
    if (!offlineSince) { drawChrome(); go("scan"); return; }
    setTimeout(look, LATER_EVERY);
  };
  setTimeout(look, LATER_EVERY);
}

// The person as the home knows them now, with what they may do: the list of people may be a kept one, from before a right was given or taken away.
const signedInAs = (family, me) => ({ ...family.find((p) => p.id === me.id), ...me });

// The page is loaded now, not drawn: main.js calls this once every file is in. As plain scripts this ran as
// start.js itself was read, which under ES modules would run it while the files it uses were still being made.
export async function boot() {
  applyLook();
  try {
    let family = await askHomeAgain(await api("/api/people"));  // home asked again first
    const saved = store.get("person"), knew = !!offlineSince;
    // Who this device is (P1): the server's sign-in first. A phone from before sign-ins existed signs in by itself
    // when its person has no PIN; with no connection the shop's kept list still knows the person this phone chose.
    let session = null;
    // A kept list of people means no connection (or none that answers, away from home): don't wait for the sign-in.
    if (!offlineSince) { try { session = await api("/api/session"); } catch { /* no connection: the saved choice, for the shop */ } }
    if (!session && offlineSince && !knew) {  // found out only now: the kept list of people had come first
      family = await askHomeAgain(family);
      if (!offlineSince) { try { session = await api("/api/session"); } catch { /* the saved choice */ } }
    }
    if (session?.person) { setPerson(signedInAs(family, session.person)); stillMe(session.person.id); if (person) store.set("person", String(person.id)); }
    else if (session) {
      const before = family.find((p) => String(p.id) === saved);
      setPerson(null);
      // Never when the session was ended, or a reload would let the last person straight back in (T19).
      if (session.ended) { store.set("person", ""); forgetKeptData(); }
      else if (before && !before.has_pin) { try { await post("/api/session", { person_id: before.id, endpoint: (await pushHere())?.endpoint }); setPerson(before); } catch { /* choose again */ } }
    } else setPerson(family.find((p) => String(p.id) === saved) || null);
    if (person) store.set("lastPerson", String(person.id));  // the sign-in page shows this person's look later
    if (person && typeof activateUserAppearance === "function") activateUserAppearance(person.id, saved);
    await Promise.all([loadCurrency(), loadNames(), offlineSince ? false : loadPersonPrefs()]);  // the person's settings from any device (Q8)
    checkAi();  // so a button that needs the AI can say at once when it is off
    if (person) setLang(person.language);
    applyLook();
    drawChrome();
    const asked = new URLSearchParams(location.search);
    if (asked.has("open") || asked.has("shared")) history.replaceState(null, "", "/");  // a reload doesn't do it again
    if (person && offlineSince) { go("shop"); homeLater(); }  // no connection, the shop's kept list (P3): the other pages need Yusri
    else if (person && asked.get("open")) openFromLink(asked.get("open"));
    else if (person) go("scan"); else choosePerson();
    if (person && asked.get("shared")) takeShared(asked.get("shared"));
    pushBack();
    fillNames();
    movedNotice();
    installable();
  } catch (e) { cantReach(e, boot); }
}
// The installable app (P3). Only over HTTPS (P2) or on the computer itself; on plain HTTP the page works as always.
function installable() {
  if (!("serviceWorker" in navigator) || !window.isSecureContext) return;
  navigator.serviceWorker.register("/sw.js").catch(() => { /* the page works without it */ });
  navigator.serviceWorker.addEventListener("message", (e) => {
    if (e.data?.open) openFromLink(e.data.open);
    if (e.data?.refreshed) newerAnswer(e.data.refreshed);  // a kept copy was shown, and the answer says something else
    if (e.data?.away) setAway(offlineSince || "1");
    if (e.data?.home) setAway(null);
    if (e.data?.updated) newVersion = true;  // fetched whole in the background; used when Yusri comes back to the front
  });
  // The pictures of this page may have come before the service worker did.
  navigator.serviceWorker.ready.then((reg) => setTimeout(() => {
    const shown = performance.getEntriesByType("resource").map((r) => new URL(r.name)).filter((u) => u.origin === location.origin && /\.(webp|png|svg)$/.test(u.pathname)).map((u) => u.pathname);
    reg.active?.postMessage({ shown: [...new Set(shown)] });
  }, 5000)).catch(() => { /* the page works without it */ });
  sendWaiting();
}
// A new version waits until Yusri is opened again (back to the front), never in the middle of typing.
let newVersion = false;
document.addEventListener("visibilitychange", () => {
  if (newVersion && !document.hidden && !pageChanged() && !document.querySelector("dialog[open]") && !document.activeElement?.matches("input, select, textarea")) location.reload();
});
window.addEventListener("online", () => sendWaiting());
setInterval(() => { if (waitingTicks().length && !document.hidden) sendWaiting(); }, 30000);
// "Open in Yusri" from a phone calendar entry (F4, D2) or a notification: the page for it, and a task to tick off.
async function openFromLink(what) {
  if (!(await mayLeave())) return;  // a form with something typed is on the screen
  const task = /^task-(\d+)$/.exec(what), deal = /^contract-(\d+)$/.exec(what);
  if (what === "waste") return go("waste");
  if (deal) return pageAllowed("contracts") ? (go("contracts"), contractPage(+deal[1])) : go("scan");  // never for a child
  if (!task) return what === "today" ? go("scan") : go("calendar");
  await go("calendar");
  let row;
  try { row = await api(`/api/tasks/${task[1]}`); } catch (e) { return problem(e); }
  if (row.status !== "open") return toast(t("task_already_done"));
  const done = await modal((finish) => [el("h3", {}, row.title), row.due_on && el("p", { class: "small" }, niceDate(row.due_on)), row.note && el("p", { class: "small" }, row.note),
    el("div", { class: "row gap" }, el("button", { class: "secondary grow", onclick: () => finish(false) }, t("close")), el("button", { class: "primary grow", onclick: () => finish(true) }, icon("check"), t("task_tick")))]);
  if (!done) return;
  try { await post(`/api/tasks/${row.id}/done`, { person_id: person?.id }); toast(t("task_ticked")); go("calendar"); } catch (e) { problem(e); }
}
// Share → Yusri (P3): the service worker kept the files on this phone; they become a receipt or a plan, then go.
async function takeShared(count) {
  if (count === "no") return toast(t("share_needs_app"));
  if (!("caches" in window)) return;
  const box = await caches.open("yusri-shared"), files = [];
  for (const key of await box.keys()) {
    const res = await box.match(key);
    files.push(new File([await res.blob()], decodeURIComponent(res.headers.get("x-name") || "shared"), { type: res.headers.get("content-type") || "" }));
    await box.delete(key);
  }
  if (!files.length) return;
  const plan = files.every((f) => /\.(csv|tsv|txt|ics|zip)$/i.test(f.name) || /^text\//.test(f.type));
  const kind = plan ? "plan" : await modal((finish) => [el("h3", {}, t("share_what")), el("p", { class: "small" }, files.map((f) => f.name).join(", ")),
    el("button", { class: "primary wide", onclick: () => finish("receipt") }, icon("receipt"), t("share_receipt")),
    el("button", { class: "secondary wide", onclick: () => finish("plan") }, icon("calendar"), t("share_plan")),
    el("button", { class: "link", onclick: () => finish(null) }, t("cancel"))]);
  if (kind === "receipt") { await go("scan"); scan(files[0]); }
  else if (kind === "plan") viewImports({ shared: files });
}
// The family made a moving backup on this computer: it is the old copy now, read only (FN-12). Said every time Yusri
// opens here, so there are never two live copies by mistake (I3). Only an admin is offered to keep using it, with
// the warning that the two copies then drift apart; everyone else just closes it.
async function movedNotice() {
  let status;
  try { status = await api("/api/status"); } catch { return; }
  if (!status.moved_out_at) return;
  const admin = isAdmin();
  const stay = await modal((finish) => [el("h3", {}, t("moved_title")), el("p", {}, t("moved_text", { d: niceWhen(status.moved_out_at) })),
    admin ? el("p", { class: "small" }, t("moved_stay_warn")) : null,
    el("div", { class: "row gap" }, el("button", { class: "secondary grow", onclick: () => finish(false) }, t("close")),
      admin ? el("button", { class: "primary grow", onclick: () => finish(true) }, t("moved_stay")) : null)]);
  if (stay && admin) { try { await post("/api/move/stay", { by: person.id }); toast(t("ai_saved")); } catch (e) { problem(e); } }
}
// A backup the iPhone app locked with a password (FN-10) says so in its first eight letters, so the password is asked
// for before anything is sent.
export const isLockedBackup = async (file) => new TextDecoder().decode(await file.slice(0, 8).arrayBuffer()) === "YUSRIBOX";
const askBackupPassword = (wrong) => modal((finish) => {
  const box = pinBox(t("lock_password"), { inputmode: "text", pattern: false, maxlength: 1024, autocapitalize: "off", spellcheck: "false" }, "lock_show");
  setTimeout(() => box.input.focus());
  return [el("form", { onsubmit: (e) => { e.preventDefault(); if (box.input.value) finish(box.input.value); } }, el("h3", { class: "row" }, icon("lock"), t("lock_title")),
    el("p", { class: "small", role: "status" }, t(wrong ? "err_backup_password" : "lock_text")), box.field,
    el("div", { class: "row gap" }, el("button", { class: "secondary grow", type: "button", onclick: () => finish(null) }, t("cancel")), el("button", { class: "primary grow" }, t("lock_open"))))];
});
export async function restoreBackup(e) {  // the first page of a new home: start from the old computer's backup
  const file = e.target.files[0];
  e.target.value = "";
  if (!file || !(await sure(t("restore_q", { f: file.name }), { yes: t("restore_yes") }))) return;
  let locked = await isLockedBackup(file), wrong = false;
  for (;;) {  // a wrong password asks again, with the same file; Cancel leaves the home as it is
    const form = new FormData(); form.append("file", file);
    if (locked) {
      const password = await askBackupPassword(wrong);
      if (!password) break;
      form.append("password", password);
    }
    show(el("div", { class: "busy", role: "status" }, el("div", { class: "spin" }), el("div", { class: "bold" }, t("restoring"))));
    try { const r = await api("/api/restore", { method: "POST", body: form }); toast(t("restored", { n: counted("people", r.counts.people), m: counted("receipts", r.counts.receipts) })); break; }
    catch (err) {
      if (!["backup_password", "backup_locked"].includes(err.message)) { problem(err); break; }
      wrong = err.message === "backup_password"; locked = true;
    }
  }
  await loadCurrency();
  choosePerson();
}
