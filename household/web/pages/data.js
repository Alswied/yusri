// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The data page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { page, loadFailed } from "../chrome.js";
import { $, counted, api, el, icon, infoTip, modal, niceWhen, person, pinLink, post, problem, putJson, sure, t, titleRow, toast } from "../core.js";
import { locale } from "./calendar.js";
import { viewImports } from "./imports.js";
import { viewMarket } from "./market.js";
import { backTo, isAdmin, menuRow, setBackTo, subPage, via, backLink } from "./models.js";
import { viewOnline } from "./online.js";
import { bytes } from "./settings.js";
import { viewTraining } from "./training.js";

export async function viewData() {
  page("data");
  setBackTo(null);  // a hub: its own back goes to Settings, even after Market data or an import
  try {
    const q = await api("/api/quality"), issues = Object.entries(q.checks).filter(([, n]) => n > 0), b = await api("/api/backup/info"), u = await api("/api/storage");
    const folder = el("input", { type: "text", class: "ltr-field", value: b.copy_folder || "", placeholder: t("backup_copy_place"), disabled: !isAdmin(), autocapitalize: "off", spellcheck: false, "aria-label": t("backup_copy"),
      onchange: () => { if (folder.value.trim() !== (b.copy_folder || "")) setFolder(folder.value.trim()); } });  // saved on leaving the box (#2)
    const setFolder = async (value) => { try { await putJson("/api/backup/copy-folder", { by: person.id, folder: value }); toast(t("saved_auto")); viewData(); } catch (e) { problem(e); } };
    const copied = b.copy && (b.copy.error ? t("backup_copy_" + b.copy.error, { d: niceWhen(b.copy.at) }) : t("backup_copy_ok", { d: niceWhen(b.copy.at) }));
    const row = (...parts) => el("div", { class: "line" }, ...parts);
    subPage("set_data",
      // The backup comes first (FN-15): it is what a family needs on the day something goes wrong.
      el("div", { class: "card" }, el("h3", {}, t("backup_title")),
        el("button", { class: "primary wide", onclick: async () => { try { await post("/api/backup", {}); toast(t("backup_done")); viewData(); } catch (e) { problem(e); } } }, t("backup")),
        isAdmin() && el("button", { class: "secondary wide", onclick: async (e) => {  // a new one first: the last could be a day old (D8)
          const b = e.currentTarget; b.disabled = true;
          try { await post("/api/backup", {}); location.href = "/api/backup"; toast(t("backup_done")); } catch (err) { problem(err); } finally { b.disabled = false; }
        } }, t("download_backup")), isAdmin() && el("p", { class: "small" }, t("backup_fresh")),
        el("p", { class: "small" }, icon("check"), " ", b.last_auto ? t("backup_auto", { d: niceWhen(b.last_auto) }) : t("backup_auto_none")),
        el("p", { class: "small" }, t("backup_auto_hint")),
        el("p", { class: "small" }, icon("info"), " ", t("backup_photos_hint"))),
      el("div", { class: "card" }, el("h3", {}, t("backup_copy")), el("p", { class: "small" }, t("backup_copy_hint")),
        isAdmin() ? folder : [folder, el("p", { class: "small" }, t("backup_copy_admin"))],
        b.copy_folder && el("p", { class: b.copy?.error ? "notice" : "small" }, copied || t("backup_copy_none")),
        isAdmin() && b.copy_folder && el("button", { class: "secondary wide", onclick: () => setFolder("") }, t("backup_copy_off"))),
      moveCard(u),
      storageCard(u),
      el("div", { class: "card" }, el("h3", {}, t("download_title")),
        pinLink("/api/export/purchases.csv", "secondary wide", t("export")),
        pinLink("/api/export/contracts.csv", "secondary wide", t("con_csv")),
        row(el("p", { class: "bold" }, t("routines_file")), el("p", { class: "small" }, t("routines_file_hint")),
          pinLink("/api/export/routines.json", "secondary wide", t("routines_download")),
          pinLink("/api/export/routines.csv", "secondary wide", t("routines_csv")),
          el("label", { class: "secondary wide filebtn" }, t("routines_restore"), el("input", { type: "file", accept: ".json,application/json", hidden: true, onchange: async (e) => {
            const form = new FormData(); form.append("file", e.target.files[0]);
            try { const r = await api("/api/import/routines", { method: "POST", body: form }); toast(t("routines_restored", { a: r.added, b: r.ticks })); } catch (err) { problem(err); }
            e.target.value = "";
          } }))),
        row(el("p", { class: "bold" }, t("calendar_files")),
          pinLink("/api/calendar.ics", "secondary wide", t("download_calendar")),
          el("button", { class: "secondary wide", onclick: () => viewImports({ back: () => viewData(), backLabel: t("set_data") }) }, t("import_calendar")))),
      el("div", { class: "card tight" }, menuRow("data", "market_title", "menu_market", via(viewData, "set_data", viewMarket), "stats"),
        menuRow("spark", "training_title", "menu_training", via(viewData, "set_data", viewTraining), "stats")),
      el("div", { class: "card" }, el("h3", {}, t("quality")),
        !q.reads ? el("p", { class: "small" }, t("q_none")) : el("div", {},
          el("div", { class: "item" }, t("q_reads"), el("span", { class: "bold" }, String(q.reads))),
          el("div", { class: "item" }, t("q_confirmed"), el("span", { class: "bold" }, String(q.confirmed))),
          q.line_accuracy != null && el("div", { class: "item" }, t("q_accuracy"), el("span", { class: "bold" }, Math.round(q.line_accuracy * 100) + " %")),
          q.corrected_after_saving > 0 && el("div", { class: "item" }, t("q_corrected"), el("span", { class: "bold" }, String(q.corrected_after_saving)))),
        q.reads > 0 && (issues.length ? el("div", {}, el("p", { class: "bold" }, t("q_issues")), issues.map(([k, n]) => el("div", { class: "item" }, t("issue_" + k), el("span", { class: "bold" }, String(n))))) : el("p", { class: "small" }, t("q_clean")))));
  } catch (e) { loadFailed(e, { title: t("set_data"), again: viewData, back: backLink() }); }
}
// Take your home elsewhere (FN-11): a home stays where it was started, so moving is one backup and a new start, on another computer
// or on the family's iPhones. What a backup can't bring along is said here, before anybody starts.
function moveCard(u) {
  const steps = (title, keys) => el("details", { class: "move-way" }, el("summary", {}, el("span", { class: "grow" }, t(title)), icon("unfold")), el("ol", { class: "small move-steps" }, ...keys.map((k) => el("li", {}, t(k)))));
  return el("div", { class: "card" }, el("h3", {}, t("move_title")), el("p", { class: "small" }, t("move_intro")),
    steps("move_to_computer", ["move_step1", "move_step2", "move_step3", "move_step4"]),
    steps("move_to_iphones", ["move_step1", "move_phone2", "move_phone3", "move_phone4"]),
    el("p", { class: "small" }, icon("info"), " ", t("move_stays")),
    u.parts.some((p) => p.key === "training" && p.bytes > 0) && el("p", { class: "small" }, icon("info"), " ", t("move_training")),  // ML8: kept photos aren't in the backup
    isAdmin() ? el("button", { class: "secondary wide", onclick: async () => {
      if (!(await sure(t("move_q"), { yes: t("move_yes") }))) return;
      try { await post("/api/move/out", { by: person.id }); location.href = "/api/backup"; toast(t("move_done")); } catch (e) { problem(e); }
    } }, t("move_backup")) : el("p", { class: "small" }, t("move_admin")));
}
// Sizes as people read them: 41 MB, 1.2 GB (1,2 GB in German).
export const sizeText = (n) => {
  for (const [unit, size] of [["GB", 1e9], ["MB", 1e6], ["KB", 1e3]]) if (n >= size) return (n / size).toLocaleString(locale(), { maximumFractionDigits: n < size * 10 ? 1 : 0 }) + " " + unit;
  return n + " B";
};
// Storage (#8): how much room Yusri takes, part by part, the disk's free space, and how many backups to keep. Where
// each part is sits in the ⓘ (storagePlaces), read from the running app, so it's right on any computer.
function storageCard(u) {
  const part = Object.fromEntries(u.parts.map((p) => [p.key, p]));
  const row = (label, bytes) => el("div", { class: "item" }, el("span", {}, label), el("span", { class: "bold nowrap" }, sizeText(bytes)));
  const keep = el("select", { "aria-label": t("keep_backups"), disabled: !isAdmin(), onchange: async (e) => {
    const n = +e.target.value, gone = Math.max(0, part.backups.count - n);
    if (gone && !(await sure(counted("keep_q", gone), { yes: t("delete_word"), danger: true }))) { e.target.value = u.keep; return; }
    try { const r = await putJson("/api/settings/backup-keep", { by: person.id, keep: n }); toast(r.removed ? counted("keep_removed", r.removed) : t("saved_auto")); viewData(); } catch (err) { problem(err); }
  } }, u.keep_choices.map((n) => el("option", { value: n, selected: n === u.keep }, String(n))));
  return el("div", { class: "card storage" }, el("h3", {}, t("storage")),
    el("p", { class: "hero storage-total" }, sizeText(u.total)),
    u.disk && el("p", { class: "small" }, t("storage_free", { a: sizeText(u.disk.free), b: sizeText(u.disk.total) })),
    u.parts.filter((p) => p.bytes > 0 || p.key === "backups").map((p) => row(t("about_p_" + p.key) + (p.count != null ? ` (${p.count})` : ""), p.bytes)),
    isAdmin() && u.clean.count > 0 && el("button", { class: "secondary wide storage-clean", onclick: async () => {
      if (!(await sure(counted("clean_q", u.clean.count, { n: u.clean.count, s: sizeText(u.clean.bytes) }), { yes: t("delete_word"), danger: true }))) return;
      try { const r = await post("/api/backup/clean", { by: person.id }); toast(counted("clean_done", r.removed, { n: r.removed, s: sizeText(r.freed) })); viewData(); } catch (err) { problem(err); }
    } }, icon("x"), t("clean_backups", { s: sizeText(u.clean.bytes) })),
    el("label", { class: "storage-keep" }, t("keep_backups"), keep),
    el("p", { class: "small" }, t("keep_hint")),
    el("p", { class: "small" }, t("storage_where")));
}
// The ⓘ of Data and backup: where each part lives on this computer, with a button to copy the path.
export async function storagePlaces() {
  const u = await api("/api/storage"), part = Object.fromEntries(u.parts.map((p) => [p.key, p]));
  const copy = async (text) => { try { await navigator.clipboard.writeText(text); toast(t("phone_copied")); } catch { prompt(t("phone_copy_by_hand"), text); } };
  const place = (label, path) => path && el("div", { class: "place" }, el("span", { class: "bold block" }, label),
    el("div", { class: "row between" }, el("code", { class: "place-path" }, path), el("button", { class: "mini", "aria-label": t("phone_copy"), title: t("phone_copy"), onclick: () => copy(path) }, icon("copy"))));
  return el("div", { class: "info-tips places" }, el("h4", {}, t("places_title")),
    place(t("storage_folder"), u.folder), place(t("about_p_database"), part.database.path), place(t("places_backups"), part.backups.path),
    place(t("storage_copy"), u.copy_folder),
    part.training && place(t("places_training"), part.training.path),  // ML8: only once something was kept
    u.in_docker && el("p", { class: "small" }, t(u.inside ? "places_docker" : "places_docker_unknown", { a: u.inside || "/data" })),
    el("p", { class: "small" }, t("places_models")));
}
export async function viewPhone() {
  page("phone");
  try {
    const status = await api("/api/status"), h = await api("/api/https");
    // Where the family's data lives (FN-06): on this server, and it stays there. Then the addresses for the other devices.
    subPage("open_on", el("div", { class: "card" }, el("h3", { class: "with-icon" }, icon("server"), " ", t("place_here")), el("p", { class: "small" }, t("place_stays")),
      el("div", { class: "item" }, t("place_address"), el("span", { class: "bold right addr" }, location.host)),
      el("div", { class: "item" }, t("place_connection"), el("span", { class: "bold right" }, t(location.protocol === "https:" ? "place_encrypted" : "place_plain")))),
      addressesCard(status, h));
  } catch (e) { loadFailed(e, { title: t("open_on"), again: viewPhone, back: backLink() }); }
}
// Every address that works, best first, instead of a choice (P2, D1): Anywhere (Tailscale, while Remote access is on),
// At home secure (Caddy), At home simple (plain HTTP, always). "Use this one" marks the first that works.
export const needsNet = () => el("span", { class: "needs-net" }, t("needs_internet"));
function addressesCard(status, h) {
  const admin = isAdmin(), secureAt = `https://${h.address}:${h.port}`, simpleAt = `http://${status.address}:${h.http_port}`;
  const small = (key, vars) => el("p", { class: "small" }, t(key, vars));
  const copy = async (text) => {
    try { await navigator.clipboard.writeText(text); toast(t("phone_copied")); } catch { prompt(t("phone_copy_by_hand"), text); }  // plain HTTP has no clipboard
  };
  const anywhere = h.tailscale_on && h.tailnet_name ? `https://${h.tailnet_name}` : null;
  const secureOn = h.in_docker ? h.root_ready : h.mode === "caddy";
  const best = anywhere ? "anywhere" : secureOn ? "secure" : "simple";
  const head = (key, extra) => [best === key && el("p", { class: "small bold use-this" }, icon("check"), " ", t("phone_use_this")),
    titleRow("p", t("phone_" + key), extra)];
  const addr = (text) => el("div", { class: "row between phone-addr" }, el("span", { class: "bold addr" }, text),
    el("button", { class: "secondary", onclick: () => copy(text) }, t("phone_copy")));
  const steps = (k, n) => [el("p", { class: "bold" }, t("https_steps_" + k)),
    el("ol", { class: "small move-steps" }, ...Array.from({ length: n }, (_, i) => el("li", {}, t(`https_${k}_${i + 1}`, { a: secureAt }))))];
  const switchSecure = async (on) => {
    try { await putJson("/api/https", { by: person.id, mode: on ? "caddy" : "off" }); toast(t("https_saved")); viewPhone(); } catch (e) { problem(e); }
  };
  const rows = [
    anywhere ? el("div", { class: "line" }, ...head("anywhere", needsNet()), addr(anywhere), small("phone_anywhere_hint"))
      : el("div", { class: "line" }, el("button", { class: "link", onclick: viewOnline }, t("phone_anywhere_off"), icon("forward"))),
    el("div", { class: "line" }, ...head("secure"),
      secureOn ? [addr(secureAt), small("phone_secure_hint"),
        h.root_ready ? el("a", { class: "secondary wide", href: "/api/https/root.crt", download: "yusri-root.crt" }, t("https_cert")) : small("https_cert_later"),
        el("button", { class: "link", onclick: () => modal((finish) => [el("h3", {}, t("https_trust")), ...steps("iphone", 4), ...steps("android", 3),
          el("button", { class: "secondary wide", onclick: () => finish(null) }, t("close"))]) }, icon("phone"), t("https_trust")),
        !h.in_docker && admin && el("button", { class: "link", onclick: () => switchSecure(false) }, t("phone_secure_off_btn"))]
      : [small("phone_secure_hint"), small(h.in_docker ? "phone_secure_docker" : "phone_secure_is_off"),
        !h.in_docker && !h.caddy_found && small("https_no_caddy_how"),
        !h.in_docker && admin && el("button", { class: "secondary wide", onclick: () => switchSecure(true) }, t("phone_secure_on_btn"))]),
    el("div", { class: "line" }, ...head("simple"), addr(simpleAt), small("phone_simple_hint")),
  ];
  return el("div", { class: "card" },
    titleRow("h3", t("phone_title"), infoTip(t("phone_title"), () => ["anywhere", "secure", "simple"].map((k) => el("p", { class: "small" }, el("span", { class: "bold block" }, t("phone_" + k)), t("phone_" + k + "_why"))))),
    location.protocol === "https:" && el("p", { class: "notice good" }, icon("lock"), " ", t("https_now")),
    ...rows, !admin && !h.in_docker && small("https_admin"));
}
