// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The names page, and what only it uses.
// An ES module: what it takes from other files is in the imports at the top, and what other files may take
// from it is marked export. See docs/dev/README.md.
import { page, loadFailed } from "../chrome.js";
import { $, CATEGORIES, api, catWords, el, filterBar, icon, infoTip, loadCategories, loadNames, post, problem, putJson, show, sure, t, toast, emptyState } from "../core.js";
import { TEXT } from "../i18n/en.js";
import { placeBack, placeTabs, placeTitle } from "./models.js";
import { save } from "./scan.js";
import { stay } from "./stock.js";

// Names written the same in both languages come first. Each name's translate button asks for a suggestion: first a near
// twin among the saved names, else the AI. ✓ takes it, ✕ turns it down. Nothing about that is stored: asking again
// gives a new suggestion that avoids the ones turned down, as often as wanted.
// The family's own categories are in the same list, tagged, and work the same way (Hadi, 4 Dec 2026). The one
// difference: a category's stored word is what products and receipt lines point at, so only what is read changes and
// there is no bin.
// Every category the family can meet is listed, whichever way it came (Hadi, 4 Dec 2026): Yusri's own six as well,
// read from its texts and shown as they are, so nobody wonders why a category of theirs is missing. Those six are the
// app's own words in both languages, so their boxes are read-only and have no translate button.
let namesFilter = "all", namesQuery = "";
// Yusri's own categories, from its own texts, as rows of the same shape as the family's own.
const builtInCategoryRows = () => CATEGORIES.map((c) => ({
  name: c, kind: "builtin", id: `b:${c}`, used: true,
  en: TEXT.en["cat_" + c], de: TEXT.de["cat_" + c],
  same: TEXT.en["cat_" + c].toLowerCase() === TEXT.de["cat_" + c].toLowerCase(),
}));
export async function viewNames() {
  page("names");
  try {
    // What each name reaches, read for this page only (Hadi, 10 Dec 2026): used counts a receipt's own text too, and
    // every way its products were printed is shown, as stored, beside the two names.
    const [saved, own, reach] = await Promise.all([loadNames(), loadCategories(), api("/api/names/links")]);
    const rows = [...saved.map((r) => ({ ...r, kind: "product", ...(reach[r.id] || { products: [], printed: [] }) })),
      ...own.map((r) => ({ ...r, kind: "category", id: `c:${r.name}` })),
      ...builtInCategoryRows()].sort((a, b) => b.same - a.same);
    const ideas = new Map(), turnedDown = new Map(), asking = new Set(), tries = new Map();
    const list = el("div"), bar = el("div");
    // Saving changes only that row, so the search, the filter and the place on the page stay as they are.
    const save = async (r, en, de) => {
      try {
        if (r.kind === "category") {
          await putJson("/api/categories", { name: r.name, en, de });
          catWords.set(r.name.toLowerCase(), { ...r, en, de });  // every other list reads the new word at once
        } else await putJson(`/api/names/${r.id}`, { en, de });
        Object.assign(r, { en, de, source: "person", same: en.trim().toLowerCase() === de.trim().toLowerCase() });
        ideas.delete(r.id); turnedDown.delete(r.id); tries.delete(r.id);
        toast(t("saved")); redraw(r);
      } catch (e) { problem(e); }
    };
    const remove = async (r) => { if (!(await sure(t("name_remove_q"), { yes: t("remove"), danger: true }))) return; try { await api(`/api/names/${r.id}`, { method: "DELETE" }); toast(t("deleted_done")); await stay(viewNames); } catch (e) { problem(e); } };
    // Each tap translates what is in the boxes now, typed but unsaved included. After the first tap, the AI is asked
    // for another wording, so tapping again always gives a fresh answer.
    const suggest = async (r) => {
      const line = list.querySelector(`[data-name="${r.id}"]`), [en, de] = [...line.querySelectorAll("input")].map((i) => i.value.trim() || null);
      asking.add(r.id); ideas.delete(r.id); redraw(r);
      try {
        const n = tries.get(r.id) || 0;
        tries.set(r.id, n + 1);
        const body = { en: en || r.en, de: de || r.de, avoid: turnedDown.get(r.id) || [], again: n > 0 };
        const found = r.kind === "category"
          ? await post("/api/categories/suggest", { ...body, name: r.name })
          : await post(`/api/names/${r.id}/suggest`, body);
        ideas.set(r.id, found);
      } catch (e) { problem(e); }
      asking.delete(r.id); redraw(r);
    };
    const turnDown = (r) => {
      const idea = ideas.get(r.id);
      turnedDown.set(r.id, [...(turnedDown.get(r.id) || []), `${idea.en}|${idea.de}`]);
      ideas.delete(r.id); redraw(r);
    };
    const row = (r) => {
      const idea = ideas.get(r.id);
      const own = r.kind !== "builtin";  // Yusri's own six are its words in both languages: read them, don't change them
      // The column names stand once, in the header that stays on top (Hadi, 11 Dec 2026), so each box carries its own.
      const box = (label, key) => own
        ? el("input", { "aria-label": label, value: r[key], maxlength: r.kind === "category" ? 40 : 200, onchange: (e) => { const v = e.target.value.trim(); if (v) save(r, key === "en" ? v : r.en, key === "de" ? v : r.de); else e.target.value = r[key]; } })
        : el("input", { "aria-label": label, value: r[key], readonly: true, "aria-readonly": "true" });
      // A category keeps the word products and receipt lines point at, so it has no bin. No "receipt text of" hint
      // (Hadi, 11 Dec 2026): the receipt column beside the names already shows it, in the receipt's own words.
      const mark = r.kind === "builtin" ? t("names_is_builtin") : r.kind === "category" ? t("names_is_category")
        : !r.used ? t("names_unused") : r.same ? t("names_same_short") : r.source === "model" ? t("names_by_ai") : "";
      // A receipt text as it was printed, never translated, and corrected in place (Hadi, 11 Dec 2026). The receipt
      // lines keep what was read; the correction is what this page shows, and either spelling finds the product.
      // A box that grows with its text, so a long receipt line stays whole in the narrow column; Enter saves.
      const printedBox = (p) => el("textarea", { class: "printed", rows: 1, maxlength: 200, "aria-label": t("names_col_receipt"), spellcheck: "false", value: p,
        oninput: (e) => grow(e.target), onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); e.target.blur(); } },
        onchange: async (e) => {
          const v = e.target.value.trim();
          if (!v || v === p) { e.target.value = p; return; }
          try { await putJson("/api/names/printed", { old: p, new: v }); toast(t("saved")); await stay(viewNames); }
          catch (err) { e.target.value = p; problem(err); }
        } });
      return el("div", { class: "line", "data-name": r.id }, el("div", { class: "names-grid" }, box("English", "en"), box("Deutsch", "de"),
          // No receipt text yet is a dash, not a sentence in every row; a category has no receipt column at all.
          el("div", { class: "names-printed" }, r.kind !== "product" ? null
            : r.printed.length ? el("div", { class: "printed-list" }, ...r.printed.map(printedBox))
            : el("span", { class: "dim", title: t("names_printed_none"), "aria-label": t("names_printed_none") }, "–"))),
        el("div", { class: "row name-foot" },
          el("span", { class: "tag grow " + (!r.used || r.same || !own ? "soon" : "") }, mark),
          own && el("button", { class: "mini", type: "button", "aria-label": t("names_suggest"), title: t("names_suggest"), disabled: asking.has(r.id), onclick: () => suggest(r) }, asking.has(r.id) ? el("span", { class: "spin small-spin" }) : icon("translate")),
          r.kind === "product" && el("button", { class: "mini", type: "button", "aria-label": t("name_remove"), title: t("name_remove"), onclick: () => remove(r) }, icon("trash"))),
        idea && idea.fine && el("div", { class: "name-idea fine" }, icon("check"), el("span", { class: "grow" }, t("names_fine"), " ", el("b", {}, `${idea.en} · ${idea.de}`)),
          el("button", { class: "idea-btn", type: "button", "aria-label": t("close"), title: t("close"), onclick: () => { ideas.delete(r.id); redraw(r); } }, icon("x"))),
        idea && !idea.fine && el("div", { class: "name-idea" }, icon(idea.by === "ai" ? "cpu" : "check"),
          el("span", { class: "grow" }, t(idea.by === "ai" ? "names_idea_ai" : "names_idea_like"), " ", el("b", {}, `${idea.en} · ${idea.de}`)),
          el("div", { class: "idea-buttons" },
            el("button", { class: "idea-btn take", type: "button", "aria-label": t("names_take"), title: t("names_take"), onclick: () => save(r, idea.en, idea.de) }, icon("check")),
            el("button", { class: "idea-btn", type: "button", "aria-label": t("names_turn_down"), title: t("names_turn_down"), onclick: () => turnDown(r) }, icon("x")))));
    };
    const grow = (box) => { box.style.height = "auto"; box.style.height = `${box.scrollHeight}px`; };
    const growAll = () => requestAnimationFrame(() => list.querySelectorAll("textarea.printed").forEach(grow));
    const redraw = (r) => { const old = list.querySelector(`[data-name="${r.id}"]`); if (old) old.replaceWith(row(r)); growAll(); };
    const fits = (r) => namesFilter === "all" || (namesFilter === "same" ? r.same
      : namesFilter === "categories" ? r.kind !== "product" : namesFilter === "unused" ? r.kind === "product" && !r.used : r.kind === "product");
    const visible = () => rows.filter((r) => fits(r) && (!namesQuery || `${r.en} ${r.de} ${r.name || ""}`.toLowerCase().includes(namesQuery)));
    const search = el("input", { type: "search", placeholder: t("names_search"), "aria-label": t("names_search"), value: namesQuery, oninput: (e) => { namesQuery = e.target.value.trim().toLowerCase(); draw(); } });
    const FILTERS = ["all", "products", "categories", "same", "unused"];
    const draw = () => {
      const counts = { all: rows.length, same: rows.filter((r) => r.same).length,
        products: rows.filter((r) => r.kind === "product").length, categories: rows.filter((r) => r.kind !== "product").length,
        unused: rows.filter((r) => r.kind === "product" && !r.used).length };
      // The same filter bar as every list (#1): search, and the choices (with how many) in the Filter sheet.
      const mark = FILTERS.map((f) => counts[f]).join(" ");
      if (!search.isConnected || bar.dataset.counts !== `${namesFilter} ${mark}`) {
        bar.dataset.counts = `${namesFilter} ${mark}`;
        bar.replaceChildren(filterBar({ search, groups: [{ key: "show", title: t("filter_show"), options: FILTERS.map((f) => [f, `${t("names_f_" + f)} (${counts[f]})`]), value: namesFilter, start: "all" }],
          apply: (p) => { namesFilter = p.show; draw(); } }));
      }
      const found = visible();
      // The three column names, once, in a header that stays under the top bar while the list scrolls.
      const head = el("div", { class: "names-grid names-head", role: "presentation" }, el("span", {}, "English"), el("span", {}, "Deutsch"),
        el("span", { class: "title-row" }, el("span", { class: "grow" }, t("names_col_receipt")),
          infoTip(t("on_receipt"), () => ["names_printed_what", "names_printed_fix"].map((k) => el("p", { class: "small" }, t(k))))));
      // Below the top bar where it stays on screen; at the very top where a look lets it scroll away.
      const top = document.querySelector("body > header"), pinned = top && ["sticky", "fixed"].includes(getComputedStyle(top).position);
      document.documentElement.style.setProperty("--names-top", `${pinned ? Math.round(top.getBoundingClientRect().height) : 0}px`);
      requestAnimationFrame(growAll);
      list.replaceChildren(found.length ? el("div", { class: "card names-card" }, head, found.map(row)) : rows.length ? emptyState("search", t("filter_none")) : emptyState("translate", t("names_none")));
    };
    show(placeBack("names"), el("h2", {}, placeTitle("names", "names_title")), placeTabs("names"),
      rows.length > 0 && bar,
      list);
    draw();
  } catch (e) { loadFailed(e, { title: placeTitle("names", "names_title"), again: viewNames, back: placeBack("names") }); }
}
