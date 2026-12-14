// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// More → Online extras (P4): every feature that needs the internet, each off until an admin switches it on here.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { page } from "../chrome.js";
import { $, api, el, icon, infoTip, niceWhen, person, post, problem, putJson, sure, t, titleRow, toast } from "../core.js";
import { needsNet } from "./data.js";
import { isAdmin, subPage } from "./models.js";

// What each extra adds on its own card, below its security note (Web Push: this phone's notifications, P3).
const ONLINE_PARTS = {};
export async function viewOnline() {
  page("online");
  try {
    const v = await api("/api/online"), admin = isAdmin();
    const flip = async (x) => {
      if (!x.on && !(await sure(t("online_on_q", { n: t("online_" + x.key) })))) return;
      try { await putJson("/api/online/" + x.key, { by: person.id, on: !x.on }); toast(t(x.on ? "online_off_done" : "online_on_done")); viewOnline(); } catch (e) { problem(e); }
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
        el("p", { class: "small bold" }, x.on ? t("online_is_on", { d: niceWhen(x.at) }) : t("online_is_off")),
        el("p", { class: "small" }, t("online_" + x.key + "_short")),
        x.on && ONLINE_PARTS[x.key] && ONLINE_PARTS[x.key](x),
        admin && el("button", { class: x.on ? "secondary wide" : "primary wide", onclick: () => flip(x) }, t(x.on ? "online_off_btn" : "online_on_btn")))));
  } catch (e) { problem(e); }
}
// Web Push (P3, D2), once an admin switched it on: what a message carries, and this phone's notifications.
const keyBytes = (b64) => Uint8Array.from(atob(b64.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (b64.length % 4)) % 4)), (ch) => ch.charCodeAt(0));
ONLINE_PARTS.webpush = () => {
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
    const mode = (m) => el("button", { class: (s.mode === m ? "primary" : "secondary") + " grow", disabled: !isAdmin(), "aria-pressed": s.mode === m,
      onclick: async () => { try { await putJson("/api/push/mode", { by: person.id, mode: m }); viewOnline(); } catch (e) { problem(e); } } }, t("push_mode_" + m));
    const turnOn = async () => {
      try {
        if ((await Notification.requestPermission()) !== "granted") { viewOnline(); return toast(t("push_denied")); }
        if (sub) await sub.unsubscribe().catch(() => null);  // a left-over the server forgot: start clean, with this home's key
        const made = (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(s.key) })).toJSON();
        await post("/api/push/subscribe", { person_id: person.id, endpoint: made.endpoint, p256dh: made.keys.p256dh, auth: made.keys.auth });
        toast(t("push_phone_done")); viewOnline();
      } catch (e) { problem(e.message ? e : new Error("other")); }
    };
    const turnOff = async () => {
      try { await post("/api/push/unsubscribe", { endpoint: sub.endpoint }); await sub.unsubscribe(); toast(t("push_phone_stopped")); viewOnline(); } catch (e) { problem(e); }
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
        try { await putJson("/api/push/kinds", { endpoint: sub.endpoint, kinds: [...kinds] }); } catch (e) { problem(e); viewOnline(); }
      } }, t("push_kind_" + k))));
    drawKinds();
    const kindTip = () => [...["day", "tasks", "events", "bins"].map((k) => el("p", { class: "small" }, el("span", { class: "bold block" }, t("push_kind_" + k)), t("push_kind_" + k + "_hint"))),
      el("p", { class: "small" }, t("push_kinds_twice")), el("p", { class: "small" }, t("push_away")), el("p", { class: "small" }, t("push_phone_off_hint"))];
    const test = async () => {
      try { await post("/api/push/test", { endpoint: sub.endpoint }); toast(t("push_test_sent")); }
      catch (e) { problem(e); if (e.message === "push_gone" || e.message === "not_found") viewOnline(); }
    };
    box.replaceChildren(titleRow("p", t("push_mode"), infoTip(t("push_mode"), () => ["plain", "text"].map((m) => el("p", { class: "small" }, el("span", { class: "bold block" }, t("push_mode_" + m)), t("push_mode_" + m + "_hint"))))),
      el("div", { class: "row gap" }, mode("plain"), mode("text")),
      el("div", { class: "push-phone" }, ...(!can || !reg ? [el("p", { class: "notice" }, t("push_needs_https"))]
        : denied ? [el("p", { class: "notice" }, t("push_denied"))]
        : phoneOn ? [el("p", { class: "small bold" }, icon("check"), " ", t("push_phone_on")),
          titleRow("p", t("push_kinds"), infoTip(t("push_kinds"), kindTip)), kindRow, el("div", { class: "row gap" },
          el("button", { class: "secondary grow", onclick: test }, t("push_test")), el("button", { class: "secondary grow", onclick: turnOff }, t("push_phone_off")))]
          : [el("button", { class: "primary wide", onclick: turnOn }, icon("bell"), t("push_phone_btn"))])));
  })();
  return box;
};
