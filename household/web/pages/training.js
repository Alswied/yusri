// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// More → Settings → Data and backup → Training data (ML8): collecting checked questions and receipt photos for a family that
// fine-tunes its own model by hand later (docs/FINE_TUNING.md). Off until an admin switches it on. Also Ask's ✓ / ✗.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { page, loadFailed } from "../chrome.js";
import { $, api, el, icon, infoTip, niceWhen, person, post, problem, putJson, sure, t, titleRow, toast } from "../core.js";
import { put } from "./calendar.js";
import { sizeText } from "./data.js";
import { paintAsk, pick } from "./home.js";
import { isAdmin, subPage, backLink } from "./models.js";

export async function viewTraining() {
  page("training");
  // Each card says one short line; the long explanation sits behind its own ⓘ, as on Home extras.
  const why = (title, ...keys) => infoTip(title, () => keys.map((k) => el("p", { class: "small" }, t(k))));
  if (!isAdmin()) return subPage("training_title", el("div", { class: "card" }, el("p", { class: "small" }, t("training_intro")), el("p", { class: "small" }, t("training_admin"))));
  try {
    const v = await api(`/api/training?by=${person.id}`), n = v.counts;
    const put = async (on, photos, done) => {
      try { await putJson("/api/training", { by: person.id, on, photos }); toast(t(done)); viewTraining(); } catch (e) { problem(e); }
    };
    const row = (label, value) => el("div", { class: "item" }, el("span", { class: "grow" }, label), el("span", { class: "bold nowrap" }, value));
    subPage("training_title",
      el("div", { class: "card" }, el("p", { class: "small" }, t("training_intro"))),
      el("div", { class: "card online-extra" + (v.on ? " on" : "") },
        titleRow("h3", t("training_collect"), why(t("training_collect"), "training_collect_hint", "training_collect_how")),
        el("p", { class: "small bold" }, v.on ? t("extra_is_on", { d: niceWhen(v.at) }) : t("extra_is_off")),
        el("p", { class: "small" }, t("training_collect_short")),
        el("button", { class: v.on ? "secondary wide" : "primary wide", onclick: () => put(!v.on, false, v.on ? "extra_off_done" : "extra_on_done") }, t(v.on ? "extra_off_btn" : "extra_on_btn"))),
      v.on && el("div", { class: "card online-extra" + (v.photos ? " on" : "") },
        titleRow("h3", t("training_photos"), why(t("training_photos"), "training_photos_hint", "training_photos_private", "training_photos_move")),
        el("p", { class: "small bold" }, v.photos ? t("extra_is_on", { d: niceWhen(v.at) }) : t("extra_is_off")),
        el("p", { class: "small" }, t("training_photos_short")),
        el("button", { class: v.photos ? "secondary wide" : "primary wide", onclick: async () => {
          if (!v.photos && !(await sure(t("training_photos_q"), { yes: t("training_photos_yes") }))) return;
          put(true, !v.photos, v.photos ? "extra_off_done" : "extra_on_done");
        } }, t(v.photos ? "extra_off_btn" : "extra_on_btn"))),
      el("div", { class: "card" }, titleRow("h3", t("training_so_far"), why(t("training_so_far"), "training_worth", "training_next", "training_delete_what")),
        row(t("training_questions"), t("training_of", { a: n.questions, b: n.worth.ask })),
        row(t("training_receipts"), t("training_of_range", { a: n.receipts, b: n.worth.receipts, d: n.worth.receipts_most })),
        row(t("training_room"), sizeText(n.bytes)),
        n.unsure > 0 && el("p", { class: "small" }, t("training_unsure", { n: n.unsure })),
        n.receipts > 0 && el("p", { class: "small" }, icon("info"), " ", t("training_not_in_backup")),
        (n.questions > 0 || n.unsure > 0 || n.receipts > 0 || n.bytes > 0) && el("button", { class: "danger wide", onclick: async () => {
          if (!(await sure(t("training_delete_q", { a: n.questions + n.unsure, b: n.receipts }), { yes: t("delete_word"), danger: true }))) return;
          try { await post("/api/training/delete", { by: person.id }); toast(t("training_deleted")); viewTraining(); } catch (e) { problem(e); }
        } }, icon("trash"), t("training_delete"))));
  } catch (e) { loadFailed(e, { title: t("training_title"), again: viewTraining, back: backLink() }); }
}
// Under an answer, when collecting is on: ✓ the question was understood right, ✗ choose what you meant.
// What was chosen stays on the answer (r.checked), so Home drawn again shows it.
export function checkRow(r) {
  if (!r.check || !r.request_id) return null;
  const send = async (right, meant = null) => {
    try { await post("/api/ask/check", { request_id: r.request_id, person_id: person.id, right, meant }); r.checked = right ? "right" : "wrong"; r.meant = meant; r.choosing = false; paintAsk(); } catch (e) { problem(e); }
  };
  if (r.checked) return el("p", { class: "small ask-check" }, icon(r.checked === "right" ? "check" : "x"), " ", r.checked === "right" ? t("check_right_done") : r.meant ? t("check_meant_done", { a: t("meant_" + r.meant) }) : t("check_unsure_done"));
  if (r.choosing) {
    const pick = el("select", { "aria-label": t("check_what") }, el("option", { value: "" }, t("meant_unsure")),
      ...TRAINING_CHOICES.map((a) => el("option", { value: a }, t("meant_" + a))));
    return el("div", { class: "line ask-check" }, el("label", { class: "small bold block" }, t("check_what"), pick),
      el("div", { class: "row" }, el("button", { class: "primary", type: "button", onclick: () => send(false, pick.value || null) }, t("save")),
        el("button", { class: "secondary", type: "button", onclick: () => { r.choosing = false; paintAsk(); } }, t("cancel"))));
  }
  return el("div", { class: "row ask-check" }, el("span", { class: "grow small" }, t("check_q")),
    el("button", { class: "mini", type: "button", "aria-label": t("check_right"), title: t("check_right"), onclick: () => send(true) }, icon("check")),
    el("button", { class: "mini", type: "button", "aria-label": t("check_wrong"), title: t("check_wrong"), onclick: () => { r.choosing = true; paintAsk(); } }, icon("x")));
}
// The actions the AI picks from, in the order of household/training.py CHOICES (a test checks they agree).
const TRAINING_CHOICES = ["pantry_add", "pantry_use", "pantry_note", "pantry_query", "medicine_add", "medicine_dispose", "medicine_query",
  "shopping_add", "shopping_query", "task_add", "task_query", "event_add", "calendar_query", "report",
  "routine_query", "waste_query", "kids_query", "app_help", "advise", "chat"];
