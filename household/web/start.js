// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Starting the app: clear buttons in text boxes, the look, and the first page.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { activateUserAppearance } from "./appearance.js";
import { cantReach, choosePerson, drawChrome, go } from "./chrome.js";
import { $, api, applyLook, checkAi, el, fillNames, icon, lang, loadCurrency, loadNames, loadPersonPrefs, modal, navSeq, niceDate, niceWhen, offlineSince, person, post, problem, sendWaiting, setLang, setPerson, show, store, sure, t, toast, waitingTicks } from "./core.js";
import { people } from "./pages/calendar.js";
import { contractPage } from "./pages/contracts.js";
import { asked } from "./pages/home.js";
import { viewImports } from "./pages/imports.js";
import { pageAllowed } from "./pages/models.js";
import { scan } from "./pages/scan.js";
import { stay } from "./pages/stock.js";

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
  input.replaceWith(wrap);
  wrap.append(input, x);
  show();
}
new MutationObserver((changes) => {
  for (const c of changes) for (const n of c.addedNodes) {
    if (n.nodeType !== 1) continue;
    if (n.tagName === "INPUT" || n.tagName === "TEXTAREA") clearable(n); else n.querySelectorAll?.("input, textarea").forEach(clearable);
  }
}).observe(document.body, { childList: true, subtree: true });

const START_TRIES = 3, START_PAUSE = 1500, LATER_EVERY = 3000, LATER_FOR = 60000;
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

// The page is loaded now, not drawn: main.js calls this once every file is in. As plain scripts this ran as
// start.js itself was read, which under ES modules would run it while the files it uses were still being made.
export async function boot() {
  applyLook();
  try {
    const people = await askHomeAgain(await api("/api/people")), saved = store.get("person");  // home asked again first
    // Who this device is (P1): the server's sign-in first. A phone from before sign-ins existed signs in by itself
    // when its person has no PIN; with no connection the shop's kept list still knows the person this phone chose.
    let session = null;
    // A kept list of people means no connection (or none that answers, away from home): don't wait for the sign-in.
    if (!offlineSince) { try { session = await api("/api/session"); } catch { /* no connection: the saved choice, for the shop */ } }
    if (session?.person) setPerson(people.find((p) => p.id === session.person.id) || null);
    else if (session) {
      const before = people.find((p) => String(p.id) === saved);
      setPerson(null);
      if (before && !before.has_pin) { try { await post("/api/session", { person_id: before.id }); setPerson(before); } catch { /* choose again */ } }
    } else setPerson(people.find((p) => String(p.id) === saved) || null);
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
    if (e.data?.updated) newVersion = true;  // fetched whole in the background; used when Yusri comes back to the front
  });
  sendWaiting();
}
// A new version waits until Yusri is opened again (back to the front), never in the middle of typing.
let newVersion = false;
document.addEventListener("visibilitychange", () => {
  if (newVersion && !document.hidden && !document.activeElement?.matches("input, select, textarea")) location.reload();
});
window.addEventListener("online", () => sendWaiting());
setInterval(() => { if (waitingTicks().length && !document.hidden) sendWaiting(); }, 30000);
// "Open in Yusri" from a phone calendar entry (F4, D2) or a notification: the page for it, and a task to tick off.
async function openFromLink(what) {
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
// The family made a moving backup on this computer: it is the old copy now. Said every time Yusri opens here, until
// someone chooses to keep using it, so there are never two live copies by mistake (I3).
async function movedNotice() {
  let status;
  try { status = await api("/api/status"); } catch { return; }
  if (!status.moved_out_at) return;
  const stay = await modal((finish) => [el("h3", {}, t("moved_title")), el("p", {}, t("moved_text", { d: niceWhen(status.moved_out_at) })),
    el("div", { class: "row gap" }, el("button", { class: "secondary grow", onclick: () => finish(false) }, t("close")), el("button", { class: "primary grow", onclick: () => finish(true) }, t("moved_stay")))]);
  if (stay) { try { await post("/api/move/stay", {}); toast(t("ai_saved")); } catch (e) { problem(e); } }
}
export async function restoreBackup(e) {  // the first page of a new home: start from the old computer's backup
  const file = e.target.files[0];
  e.target.value = "";
  if (!file || !(await sure(t("restore_q", { f: file.name })))) return;
  const form = new FormData(); form.append("file", file);
  show(el("div", { class: "busy", role: "status" }, el("div", { class: "spin" }), el("div", { class: "bold" }, t("restoring"))));
  try { const r = await api("/api/restore", { method: "POST", body: form }); toast(t("restored", { n: r.counts.people, m: r.counts.receipts })); }
  catch (err) { problem(err); }
  await loadCurrency();
  choosePerson();
}
