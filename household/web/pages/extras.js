// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings → Home extras (H1–H5): small features a family may switch on, each off until an admin does. None needs the internet.
// Also the parts they add elsewhere: Home's Use first, Sunday and kids' cards, and the cheapest shop under Statistics.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { cardTitle, page, loadFailed } from "../chrome.js";
import { $, counted, api, el, icon, infoTip, lang, money, niceDate, niceWhen, person, post, problem, putJson, sure, switchRow, t, titleRow, toast, nameKey } from "../core.js";
import { isoDay } from "./calendar.js";
import { chartTable } from "./charts.js";
import { reminderText } from "./home.js";
import { isAdmin, subPage, backLink } from "./models.js";
import { routineDayRow } from "./routines.js";
import { copyText } from "./shop.js";

export async function viewExtras() {
  page("extras");
  try {
    const v = await api(`/api/extras${person ? "?by=" + person.id : ""}`), admin = isAdmin();
    const flip = async (x, on) => {
      try { await putJson("/api/extras/" + x.key, { by: person.id, on }); toast(t(on ? "extra_on_done" : "extra_off_done")); viewExtras(); } catch (e) { problem(e); return false; }
    };
    subPage("extras_title",
      el("div", { class: "card" }, el("p", { class: "small" }, t("extras_intro")), !admin && el("p", { class: "small" }, t("extras_admin"))),
      ...v.extras.map((x) => el("div", { class: "card online-extra" + (x.on ? " on" : "") },
        titleRow("h3", t("extra_" + x.key), infoTip(t("extra_" + x.key), () => [el("p", { class: "small" }, t("extra_" + x.key + "_what"))])),
        el("p", { class: "small" }, t("extra_" + x.key + "_short")),
        switchRow(x.on ? t("extra_is_on", { d: niceWhen(x.at) }) : t("extra_is_off"), x.on, (on) => flip(x, on), { disabled: !admin }),
        x.key === "ha" && x.on && v.ha && haPart(v.ha, admin))));
  } catch (e) { loadFailed(e, { title: t("extras_title"), again: viewExtras, back: backLink() }); }
}
// H1: what Home Assistant needs. HA reads Yusri with the token; Yusri never calls HA.
function haYaml(token, url) {
  return ["rest:", `  - resource: ${url}`, "    scan_interval: 300", "    headers:", `      Authorization: Bearer ${token}`, "    sensor:", "      - name: Yusri bins tonight", "        unique_id: yusri_bins_tonight",
    '        value_template: "{{ value_json.state }}"', "        json_attributes: [bins_tonight, bins_tomorrow, expiring_3_days, expiring_items, tasks_today, next_checkup, plans_tomorrow, on_list, digest]",
    "", "automation yusri:", "  - alias: Yusri bins tonight", "    triggers:", "      - trigger: time", '        at: "19:00:00"', "    conditions:", "      - condition: numeric_state",
    "        entity_id: sensor.yusri_bins_tonight", "        above: 0", "    actions:", "      - action: notify.notify", "        data:",
    "          message: \"Bins tonight: {{ state_attr('sensor.yusri_bins_tonight', 'bins_tonight')['en'] | join(', ') }}\""].join("\n");
}
// A Markdown card for the dashboard that shows every part of the summary, in the reader's language. The sensor's own
// value is only the bins tonight; the rest are attributes, which a plain entity card doesn't show.
const HA_WORDS = {
  en: { bins: "Bins out tonight", bins2: "Tomorrow evening", none: "none", food: "Expires within 3 days", nothing: "nothing", tasks: "Tasks today",
    late: "overdue", all: "Everyone", check: "Next check-up", open: "none open", plans: "Tomorrow from plans", list: "On the shopping list" },
  de: { bins: "Tonnen heute Abend", bins2: "Morgen Abend", none: "keine", food: "Läuft in 3 Tagen ab", nothing: "nichts", tasks: "Aufgaben heute",
    late: "überfällig", all: "Alle", check: "Nächste Vorsorge", open: "keine offen", plans: "Morgen aus Plänen", list: "Auf der Einkaufsliste" },
  fr: { bins: "Poubelles à sortir ce soir", bins2: "Demain soir", none: "aucune", food: "Périme dans les 3 jours", nothing: "rien", tasks: "Tâches du jour",
    late: "en retard", all: "Tout le monde", check: "Prochain examen", open: "aucun en attente", plans: "Demain, d’après les plannings", list: "Sur la liste de courses" },
  es: { bins: "Basura para sacar esta noche", bins2: "Mañana por la noche", none: "ninguna", food: "Caduca en 3 días", nothing: "nada", tasks: "Tareas de hoy",
    late: "atrasadas", all: "Todos", check: "Próxima revisión", open: "ninguna pendiente", plans: "Mañana, según los planes", list: "En la lista de la compra" },
  ar: { bins: "حاويات تُخرج الليلة", bins2: "مساء الغد", none: "لا شيء", food: "تنتهي صلاحيته خلال 3 أيام", nothing: "لا شيء", tasks: "مهام اليوم",
    late: "متأخرة", all: "الجميع", check: "الفحص القادم", open: "لا يوجد", plans: "غداً من الخطط", list: "في قائمة التسوق" },
};
function haCardYaml() {
  const w = HA_WORDS[lang] || HA_WORDS.en;
  const l = lang === "en" ? "en" : "de"; // which of the two stored name slots the reader reads
  return ["type: markdown", "title: Yusri", "content: |",
    "  {% set s = 'sensor.yusri_bins_tonight' %}",
    "  {% set bins = state_attr(s, 'bins_tonight') %}{% set bins2 = state_attr(s, 'bins_tomorrow') %}",
    "  {% set food = state_attr(s, 'expiring_items') %}{% set tasks = state_attr(s, 'tasks_today') %}",
    "  {% set check = state_attr(s, 'next_checkup') %}{% set plans = state_attr(s, 'plans_tomorrow') %}",
    `  **🗑️ ${w.bins}:** {{ bins.${l} | join(', ') if bins and bins.${l} else '${w.none}' }}`, "",
    `  **🗑️ ${w.bins2}:** {{ bins2.${l} | join(', ') if bins2 and bins2.${l} else '${w.none}' }}`, "",
    `  **🥛 ${w.food}:** {{ food | join(', ') if food else '${w.nothing}' }}`, "",
    `  **✅ ${w.tasks}:**{% if tasks %}{% for who, t in tasks.items() %}`,
    `  - {{ '${w.all}' if who == 'family' else who }}: {{ t.today | join(', ') if t.today else '–' }}{% if t.overdue %} ({{ t.overdue }} ${w.late}){% endif %}{% endfor %}{% else %} ${w.none}{% endif %}`, "",
    `  **👶 ${w.check}:** {{ check.child ~ ': ' ~ check.name_${l} if check else '${w.open}' }}`, "",
    `  **📅 ${w.plans}:** {{ plans | map(attribute='title') | join(', ') if plans else '${w.nothing}' }}`, "",
    `  **🛒 ${w.list}:** {{ state_attr(s, 'on_list') }}`].join("\n");
}
function haPart(ha, admin) {
  const copyRow = (box) => el("button", { class: "secondary wide", type: "button", onclick: () => toast(t(copyText(box) ? "setup_copied" : "setup_select")) }, icon("copy"), t("setup_copy"));
  const renew = async () => {
    if (!(await sure(t("ha_new_q"), { yes: t("ha_new_token"), danger: true }))) return;
    try { await post("/api/extras/ha/token", { by: person.id }); viewExtras(); } catch (e) { problem(e); }
  };
  const parts = [el("p", { class: "small" }, ha.read ? t("ha_read", { d: niceWhen(ha.read) }) : t("ha_never"))];
  if (admin && ha.token) {
    const yaml = el("textarea", { readonly: true, rows: 10, class: "wide mono", "aria-label": t("ha_yaml"), spellcheck: false });
    yaml.value = haYaml(ha.token, ha.url);
    const card = el("textarea", { readonly: true, rows: 8, class: "wide mono", "aria-label": t("ha_card"), spellcheck: false });
    card.value = haCardYaml();
    parts.push(el("p", { class: "small" }, t("ha_gets")),
      el("p", { class: "small bold" }, "1. " + t("ha_yaml")), yaml, copyRow(yaml), el("p", { class: "small" }, t("ha_where")),
      el("p", { class: "small bold" }, "2. " + t("ha_card")), card, copyRow(card), el("p", { class: "small" }, t("ha_card_where")),
      el("button", { class: "secondary wide", onclick: renew }, t("ha_new_token")));
  }
  return el("div", { class: "push-part" }, parts);
}
// H2: food that expires within 3 days, picked by code. The AI's two dish ideas come only on a tap.
export function useFirstCard(u) {
  if (!u || !u.items.length) return null;
  const out = el("div", { class: "ask-answer" });
  const ideas = async (e) => {
    const b = e.currentTarget;
    b.disabled = true;
    out.replaceChildren(el("p", { class: "small" }, t("ask_wait")));
    try {
      const r = await post("/api/use-first/ideas", { language: lang });
      out.replaceChildren(r.text ? el("div", {}, el("p", { class: "gap pre" }, r.text), el("p", { class: "tag" }, t("use_first_note"))) : el("p", { class: "small" }, t("use_first_unsure")));
    } catch (err) { out.replaceChildren(); problem(err); }
    b.disabled = false;
  };
  return el("div", { class: "card" }, cardTitle("stock", "stock", t("use_first_title")),
    ...u.items.map((i) => el("div", { class: "item" }, el("span", { class: "grow" }, i.name), el("span", { class: "tag" }, reminderText(i)))),
    el("button", { class: "secondary wide", onclick: ideas }, icon("spark"), t("use_first_ideas")), out);
}
// H4: the Sunday digest, every number from code.
export function digestCard(d) {
  if (!d || !d.sunday) return null;
  const bin = (b) => (b[nameKey()]);
  const line = (label, value) => el("div", { class: "item" }, el("span", { class: "grow" }, label), el("span", { class: "bold" }, value));
  return el("div", { class: "card" }, cardTitle("calendar", "stats", t("digest_title")),
    line(t("spent"), money(d.spent_cents)), line(t("stat_waste"), money(d.waste_cents)),
    d.routines_planned > 0 && line(t("routines"), t("digest_routines", { a: d.routines_done, b: d.routines_planned })),
    d.checkups.length > 0 && el("h3", { class: "gap" }, t("digest_checkups")),
    ...d.checkups.map((k) => el("div", { class: "item" }, el("span", { class: "grow" }, `${k.child}: ${k[nameKey()]}`), k.from && el("span", { class: "tag" }, niceDate(k.from)))),
    el("h3", { class: "gap" }, t("digest_next")),
    d.bins.length || d.plans.length ? [...d.bins.map((b) => el("div", { class: "item" }, el("span", { class: "grow" }, bin(b)), el("span", { class: "tag" }, niceDate(b.day)))),
      ...d.plans.map((p) => el("div", { class: "item" }, el("span", { class: "grow" }, p.title), el("span", { class: "tag" }, niceDate(p.starts_on))))]
      : el("p", { class: "small" }, t("nothing_planned")));
}
// H5: a child's routines as stickers, one per planned day of the last week, with the streak. No money, no medicine.
export function stickersCard(k, redraw) {
  return el("div", { class: "card" }, cardTitle("repeat", "routines", t("stickers_title")),
    k.routines.length ? k.routines.map((r) => el("div", { class: "line" }, routineDayRow(r, isoDay(new Date()), redraw),
      el("div", { class: "row wrap stickers", "aria-label": counted("stickers_streak", r.streak) }, r.stickers.map((s) => el("span", { class: "sticker" + (s.done ? " done" : ""), title: niceDate(s.day) }, s.done ? icon("check") : ""))),
      r.streak > 0 && el("p", { class: "small bold" }, counted("stickers_streak", r.streak))))
      : el("p", { class: "small" }, t("stickers_none")));
}
// H3: under Statistics → Prices, from the family's own receipts of 90 days.
export function cheapestCard(x) {
  if (!x) return null;
  if (!x.cheapest) return el("div", { class: "card" }, el("h3", {}, t("cheapest_title")), el("p", { class: "small" }, t("cheapest_none")));
  return el("div", { class: "card" }, el("h3", {}, t("cheapest_title")), el("p", { class: "small" }, counted("cheapest_sub", x.compared, { n: x.compared, d: x.days })),
    el("p", { class: "bold" }, t("cheapest_best", { s: x.cheapest })),
    ...x.shops.map((s) => el("div", { class: "item" }, el("span", { class: "grow" }, s.store), el("span", { class: "bold" }, money(s.cents)), s.more_cents > 0 && el("span", { class: "tag" }, "+" + money(s.more_cents)))),
    el("details", {}, el("summary", {}, t("cheapest_items")), chartTable([t("name"), ...x.shops.map((s) => s.store)], x.items.map((i) => [`${i.name} (${t("per_" + i.unit)})`, ...x.shops.map((s) => money(i.prices[s.store]))]))));
}
