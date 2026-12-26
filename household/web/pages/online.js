// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings → Connected features (P4): every feature that needs the internet, each off until an admin switches it on here.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { page, loadFailed } from "../chrome.js";
import { $, api, catName, deviceKind, el, forgetPush, icon, infoTip, keyBytes, niceWhen, onIphone, person, post, problem, putJson, rememberPush, sure, switchRow, t, titleRow, toast } from "../core.js";
import { needsNet } from "./data.js";
import { isAdmin, subPage, backLink } from "./models.js";

export async function viewOnline() {
  page("online");
  try {
    const v = await api("/api/online"), admin = isAdmin();
    const flip = async (x, on) => {
      if (on && !(await sure(t("online_on_q", { n: t("online_" + x.key) }), { yes: t("online_on_btn") }))) return false;
      try { await putJson("/api/online/" + x.key, { by: person.id, on }); toast(t(on ? "online_on_done" : "online_off_done")); viewOnline(); } catch (e) { problem(e); return false; }
    };
    const check = async () => {
      try { await post("/api/online/check", { by: person.id }); viewOnline(); } catch (e) { problem(e); }
    };
    const net = v.internet;
    subPage("online_title",
      el("div", { class: "card" },
        titleRow("p", t("online_offline_first"), infoTip(t("online_title"), () => [el("p", { class: "small" }, t("online_intro")), el("p", { class: "small" }, t("online_check_hint"))])),
        net && el("p", { class: net.ok ? "notice good" : "notice" }, net.ok ? t("online_net_ok", { d: niceWhen(net.at) }) : t("online_net_no", { d: niceWhen(net.at) })),
        admin ? el("button", { class: "secondary wide", onclick: check }, t("online_check")) : el("p", { class: "small" }, t("online_admin"))),
      ...v.extras.map((x) => el("div", { class: "card online-extra" + (x.on ? " on" : "") },
        titleRow("h3", t("online_" + x.key), needsNet(), infoTip(t("online_" + x.key), () => [el("p", { class: "small" }, t("online_" + x.key + "_what")),
          ...["sends", "sees", "reads", "off"].map((k) => el("p", { class: "small" }, el("span", { class: "bold block" }, t("online_q_" + k)), t(`online_${x.key}_${k}`)))])),
        el("p", { class: "small" }, t("online_" + x.key + "_short")),
        switchRow(x.on ? t("online_is_on", { d: niceWhen(x.at) }) : t("online_is_off"), x.on, (on) => flip(x, on), { disabled: !admin }),
        x.on && x.key === "webpush" && el("button", { class: "link", onclick: viewNotifications }, t("notify_title"), icon("forward")))));  // what each device gets is set there
  } catch (e) { loadFailed(e, { title: t("online_title"), again: viewOnline, back: backLink() }); }
}
// Notifications (FN-05): what this device gets while Yusri is closed, for every grown-up; how early Yusri reminds everyone is an admin's.
export async function viewNotifications() {
  page("reminders");
  try {
    const admin = isAdmin(), [push, days] = await Promise.all([api("/api/push"), admin && api("/api/settings/warning-days")]);
    subPage("notify_title",
      el("div", { class: "card" }, titleRow("h3", t("notify_here"), needsNet(), infoTip(t("notify_here"), () => ["online_webpush_what", "push_signed_out", "online_webpush_off"].map((k) => el("p", { class: "small" }, t(k))))),
        push.on ? pushPart() : [el("p", { class: "small" }, t("notify_off")), !admin ? el("p", { class: "small" }, t("notify_admin_on")) : el("button", { class: "secondary wide", onclick: viewOnline }, t("online_title"), icon("forward"))]),
      admin && el("div", { class: "card" }, el("h3", {}, t("notify_early")), el("p", { class: "small" }, t("reminder_days")),
        el("div", { class: "grid3" }, Object.keys(days).map((c) => el("label", {}, catName(c), el("input", { value: days[c], inputmode: "numeric", onchange: async (e) => {
          const n = parseInt(e.target.value, 10);
          if (!(n >= 0 && n <= 365)) { e.target.value = days[c]; return; }
          days[c] = n;
          try { await putJson("/api/settings/warning-days", days); toast(t("days_saved")); } catch (err) { problem(err); }
        } }))))));
  } catch (e) { loadFailed(e, { title: t("notify_title"), again: viewNotifications, back: backLink() }); }
}
// Why this device can't get notifications: one line, and behind the ⓘ the steps for the device in the hand, never for another one.
const pushMissing = () => (!window.isSecureContext ? "push_needs_https" : onIphone() && navigator.standalone !== true ? "push_needs_home" : "push_no_browser");
const pushNote = (key, how) => el("div", { class: "notice row" }, el("span", { class: "grow" }, t(key)), infoTip(t("notify_title"), () => [el("p", { class: "small" }, t(how))]));
// Web Push (P3, D2), once an admin switched it on: what a message carries, and this phone's notifications.
function pushPart() {
  const box = el("div", { class: "push-part" });
  (async () => {
    const can = window.isSecureContext && "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
    let reg = null, sub = null;
    if (can) { try { reg = await navigator.serviceWorker.ready; sub = await reg.pushManager.getSubscription(); } catch { reg = null; } }
    let s;
    try { s = await api(`/api/push?person_id=${person.id}` + (sub ? `&endpoint=${encodeURIComponent(sub.endpoint)}` : "")); } catch (e) { return problem(e); }
    // "On" needs all three: the phone's subscription, Yusri still knowing it, and the phone still allowing notifications.
    const denied = can && Notification.permission === "denied";
    const phoneOn = sub && s.this_phone && can && Notification.permission === "granted";
    if (phoneOn) rememberPush(s.kinds, s.since);
    const mode = (m) => el("button", { class: (s.mode === m ? "primary" : "secondary") + " grow", "aria-pressed": s.mode === m,
      onclick: async () => { try { await putJson("/api/push/mode", { by: person.id, mode: m }); viewNotifications(); } catch (e) { problem(e); } } }, t("push_mode_" + m));
    const turnOn = async () => {
      try {
        if ((await Notification.requestPermission()) !== "granted") { viewNotifications(); return toast(t("push_denied")); }
        if (sub) await sub.unsubscribe().catch(() => null);  // a left-over the server forgot: start clean, with this home's key
        const made = (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(s.key) })).toJSON();
        await post("/api/push/subscribe", { person_id: person.id, endpoint: made.endpoint, p256dh: made.keys.p256dh, auth: made.keys.auth });
        toast(t("push_phone_done")); viewNotifications();
      } catch (e) { problem(e.message ? e : new Error("other")); }
    };
    const turnOff = async () => {
      try { await post("/api/push/unsubscribe", { endpoint: sub.endpoint }); forgetPush(); await sub.unsubscribe(); toast(t("push_phone_stopped")); viewNotifications(); } catch (e) { problem(e); }
    };
    // What sends this phone a push: chips, at least one stays on (to stop them all: Stop on this phone).
    const kinds = new Set(s.kinds || []);
    const kindRow = el("div", { class: "row wrap who-chips" });
    const drawKinds = () => kindRow.replaceChildren(...["day", "tasks", "events", "bins"].map((k) => el("button", {
      type: "button", class: "chip" + (kinds.has(k) ? " on" : ""), "aria-pressed": String(kinds.has(k)),
      onclick: async () => {
        if (kinds.has(k) && kinds.size === 1) return toast(t("push_keep_one"));
        kinds.has(k) ? kinds.delete(k) : kinds.add(k);
        drawKinds();
        try { await putJson("/api/push/kinds", { endpoint: sub.endpoint, kinds: [...kinds] }); rememberPush([...kinds], s.since); } catch (e) { problem(e); viewNotifications(); }
      } }, t("push_kind_" + k))));
    drawKinds();
    const kindTip = () => [...["day", "tasks", "events", "bins"].map((k) => el("p", { class: "small" }, el("span", { class: "bold block" }, t("push_kind_" + k)), t("push_kind_" + k + "_hint"))),
      el("p", { class: "small" }, t("push_kinds_twice")), el("p", { class: "small" }, t("push_away")), el("p", { class: "small" }, t("push_phone_off_hint"))];
    const test = async () => {
      try { await post("/api/push/test", { endpoint: sub.endpoint }); toast(t("push_test_sent")); }
      catch (e) { problem(e); if (e.message === "push_gone" || e.message === "not_found") viewNotifications(); }
    };
    box.replaceChildren(titleRow("p", t("push_mode"), infoTip(t("push_mode"), () => ["plain", "text"].map((m) => el("p", { class: "small" }, el("span", { class: "bold block" }, t("push_mode_" + m)), t("push_mode_" + m + "_hint"))))),
      isAdmin() ? el("div", { class: "row gap" }, mode("plain"), mode("text")) : el("p", { class: "small" }, t("push_mode_" + s.mode)),
      el("div", { class: "push-phone" }, ...(!can || !reg ? [pushNote(pushMissing(), pushMissing() + "_how")]
        : denied ? [pushNote("push_denied", "push_allow_" + deviceKind())]
        : phoneOn ? [el("p", { class: "small bold" }, icon("check"), " ", t("push_phone_on")),
          titleRow("p", t("push_kinds"), infoTip(t("push_kinds"), kindTip)), kindRow, el("div", { class: "row gap" },
          el("button", { class: "secondary grow", onclick: test }, t("push_test")), el("button", { class: "secondary grow", onclick: turnOff }, t("push_phone_off")))]
          : [el("button", { class: "primary wide", onclick: turnOn }, icon("bell"), t("push_phone_btn"))]),
        can && reg && !denied && el("p", { class: "small" }, t("push_shared"))));
  })();
  return box;
}
