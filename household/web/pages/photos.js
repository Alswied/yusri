// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
import { go, page, loadFailed } from "../chrome.js";
import { $, counted, api, el, filterBar, icon, lang, modal, person, problem, store, sure, t, toast, emptyState } from "../core.js";
import { sizeText } from "./data.js";
import { backTo, isAdmin, isChild, setBackTo, subPage, backLink } from "./models.js";
import { save } from "./scan.js";
import { photoSaverConfig, photoSaverStart } from "../screensaver.js";

// Native disclosure menus retain keyboard and touch support without hidden commands in a select.
function photoActionMenu(label, actions) {
  const menu = el("details", { class: "photo-menu" }), trigger = el("summary", {}, label);
  const close = () => { menu.open = false; trigger.focus(); };
  const box = el("div", { class: "photo-menu-items" }, ...actions.map(([key, run, danger]) => el("button", {
    type: "button", class: danger ? "photo-menu-danger" : "", onclick: async () => { close(); try { await run(); } catch (e) { problem(e); } }
  }, t(key))));
  menu.append(trigger, box);
  menu.addEventListener("toggle", () => { if (menu.open) document.querySelectorAll(".photo-menu[open]").forEach((other) => { if (other !== menu) other.open = false; }); });
  menu.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); close(); } });
  menu.addEventListener("focusout", (e) => { if (!menu.contains(e.relatedTarget)) menu.open = false; });
  return menu;
}
export async function viewPhotos(state = {}) {
  page("photos");
  setBackTo(null);
  if (!isAdmin() || isChild()) return go("more");
  try {
    const data = await api("/api/photos"), selected = new Set();
    let album = state.album || "", sort = state.sort || "manual", reordering = !!state.reordering, busy = false, dragged = null;
    if (!data.albums.some((a) => String(a.id) === album)) album = "";
    const filters = el("div"), grid = el("div", { class: "photo-grid" }), status = el("p", { class: "small photo-status", role: "status", "aria-live": "polite" });
    const selectionBar = el("div", { class: "photo-selection", hidden: true, role: "group", "aria-label": t("photo_selection_actions") });
    const button = (key, run, cls = "secondary") => el("button", { type: "button", class: cls, onclick: async () => { if (busy) return; try { await run(); } catch (e) { problem(e); } } }, t(key));
    const mutate = async (method, path, body) => {
      if (busy) return;
      busy = true;
      try { await api(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        await viewPhotos({ album, sort, reordering });
      } finally { busy = false; }
    };
    const selection = (extra) => selected.size ? mutate("PUT", "/api/photos/selection", { ids: [...selected], ...extra }) : toast(t("photo_choose"));
    const visible = () => {
      const rows = data.photos.filter((p) => !album || p.albums.includes(+album));
      if (sort === "name") rows.sort((a, b) => a.name.localeCompare(b.name, lang) || a.id - b.id);
      if (sort === "newest") rows.sort((a, b) => b.id - a.id);
      return rows;
    };
    const inputName = (save, initial = "") => modal((finish) => {  // it saves while it is open: a name that could not be saved stays in the box
      const input = el("input", { value: initial, maxlength: 80, required: true, autofocus: true, "aria-label": t("photo_album_name") });
      const error = el("p", { class: "form-error", role: "alert", hidden: true }, t("err_photo_album_name"));
      input.addEventListener("input", () => { error.hidden = true; });
      return [el("h3", {}, t("photo_album_name")), el("form", { class: "photo-album-dialog", onsubmit: async (e) => {
        e.preventDefault();
        const name = input.value.trim();
        if (!name) { error.hidden = false; input.focus(); return; }
        try { await save(name); finish(name); } catch (err) { problem(err); }
      } }, input, error, el("div", { class: "photo-actions" },
        el("button", { type: "submit", class: "primary" }, t("save")),
        el("button", { type: "button", class: "secondary", "data-leaves": "", onclick: () => finish(null) }, t("cancel"))))];
    });
    const pickAlbum = async () => {
      if (!data.albums.length) return toast(t("photo_no_albums"));
      const aid = await modal((finish) => [el("h3", {}, t("photo_pick_album")),
        ...data.albums.map((a) => el("button", { class: "secondary wide", onclick: () => finish(a.id) }, a.name)),
        el("button", { class: "link", onclick: () => finish(null) }, t("cancel"))]);
      if (aid) await selection({ album_id: aid });
    };
    const updateSelection = () => {
      status.textContent = counted("photo_count", data.photos.length, { n: data.photos.length, s: selected.size, b: sizeText(data.bytes) });
      selectionBar.hidden = !selected.size;
      if (!selected.size) { selectionBar.replaceChildren(); return; }
      const actions = [["photo_feature", () => selection({ featured: true })], ["photo_unfeature", () => selection({ featured: false })]];
      if (album) actions.push(["photo_remove_album", () => selection({ album_id: +album, remove_album: true })]);
      actions.push(["photo_delete_selected", async () => { if (await sure(t("photo_delete_q"), { yes: t("delete_word"), danger: true })) await mutate("DELETE", "/api/photos/selection", { ids: [...selected] }); }, true]);
      selectionBar.replaceChildren(el("strong", {}, t("photo_selected_count", { n: selected.size })), button("photo_add_album", pickAlbum),
        photoActionMenu(t("photo_more_actions"), actions), button("photo_clear", () => { selected.clear(); paint(); }, "link"));
    };
    const reorder = async (from, to) => {
      if (from === to || busy) return;
      const ids = visible().map((p) => p.id), i = ids.indexOf(from), j = ids.indexOf(to);
      if (i < 0 || j < 0) return;
      ids.splice(i, 1); ids.splice(j, 0, from);
      await mutate("PUT", "/api/photos/order", { ids });
    };
    const paint = () => {
      filters.replaceChildren(filterBar({ groups: [
        { key: "sort", title: t("photo_sort"), value: sort, start: "manual", options: ["manual", "name", "newest"].map((key) => [key, t("photo_sort_" + key)]) }
      ], apply: (picks) => { sort = picks.sort; reordering = false; paint(); } }));
      updateSelection();
      const rows = visible();
      grid.replaceChildren(...rows.map((p, i) => el("article", { class: "photo-tile" + (selected.has(p.id) ? " selected" : ""),
        ondragover: (e) => { if (reordering && dragged !== null) e.preventDefault(); },
        ondrop: async (e) => { e.preventDefault(); const from = dragged; dragged = null; if (reordering && from !== null) { try { await reorder(from, p.id); } catch (err) { problem(err); } } }
      }, el("label", {}, el("input", { type: "checkbox", checked: selected.has(p.id), onchange: (e) => {
        if (e.target.checked) selected.add(p.id); else selected.delete(p.id);
        e.target.closest(".photo-tile").classList.toggle("selected", e.target.checked); updateSelection();
      } }), el("img", { src: `/api/photos/${p.id}/image?thumbnail=true`, alt: "", loading: "lazy", draggable: false }), el("span", {}, p.name)),
      el("p", { class: "small" }, t(p.featured ? "photo_featured" : "photo_hidden")),
      reordering && el("div", { class: "photo-order-controls" }, el("button", { type: "button", class: "photo-drag", draggable: true,
        "aria-label": t("photo_drag", { name: p.name }), ondragstart: (e) => { dragged = p.id; e.dataTransfer.setData("text/plain", String(p.id)); e.dataTransfer.effectAllowed = "move"; }, ondragend: () => { dragged = null; }
      }, "⠿"), el("div", { class: "photo-tile-actions" },
        el("button", { class: "secondary", disabled: i === 0, onclick: () => reorder(p.id, rows[i - 1]?.id).catch(problem) }, t("photo_up")),
        el("button", { class: "secondary", disabled: i === rows.length - 1, onclick: () => reorder(p.id, rows[i + 1]?.id).catch(problem) }, t("photo_down")))))));
      if (!rows.length) grid.append(emptyState("photo", t("photo_empty")));
      orderButton.textContent = t(reordering ? "photo_reorder_done" : "photo_reorder");
      orderButton.setAttribute("aria-pressed", String(reordering));
    };
    const upload = el("input", { type: "file", accept: "image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif", multiple: true, "aria-label": t("photo_upload"), onchange: async (e) => {
      const files = [...e.target.files]; if (!files.length || busy) return;
      busy = true; e.target.disabled = true;
      let done = 0, failed = 0, kept = 0;
      try {
        for (const f of files) {
          status.textContent = t("photo_uploading", { n: ++done, total: files.length });
          if (f.size > 25 * 1024 * 1024) { failed++; continue; }
          try { const form = new FormData(); form.append("file", f); await api("/api/photos", { method: "POST", body: form }); kept++; } catch (err) { failed++; problem(err); if (err.message === "stale") break; }
        }
      } finally { busy = false; e.target.disabled = false; e.target.value = ""; }
      toast(counted("photo_uploaded", kept, { n: kept, f: failed }));
      if (person && isAdmin() && document.contains(grid)) viewPhotos({ album, sort, reordering });
    } });
    const albumPicker = el("select", { "aria-label": t("photo_album"), onchange: (e) => { album = e.target.value; selected.clear(); paint(); } },
      el("option", { value: "" }, t("photo_all_albums")), ...data.albums.map((a) => el("option", { value: a.id, selected: album === String(a.id) }, a.name)));
    const albumMenu = photoActionMenu(t("photo_album_actions"), [
      ["photo_rename_album", async () => { if (!album) return toast(t("photo_pick_album")); await inputName((name) => mutate("PUT", `/api/photo-albums/${album}`, { name }), data.albums.find((a) => a.id === +album).name); }],
      ["photo_delete_album", async () => { if (!album) return toast(t("photo_pick_album")); if (await sure(t("photo_delete_album_q"), { yes: t("delete_word"), danger: true })) { const aid = album; album = ""; await mutate("DELETE", `/api/photo-albums/${aid}`, {}); } }, true]
    ]);
    const orderButton = button("photo_reorder", () => { reordering = !reordering; sort = "manual"; paint(); });
    const deleteAll = button("photo_delete_all", async () => {
      if (data.photos.length && await sure(t("photo_delete_all_q"), { yes: t("delete_word"), danger: true })) await mutate("DELETE", "/api/photos/selection", { ids: data.photos.map((p) => p.id) });
    }, "danger photo-delete-all");
    subPage("photo_title",
      el("section", { class: "card photo-panel photo-library" },
        el("div", { class: "photo-toolbar" }, el("label", { class: "primary filebtn-wrap photo-upload" }, icon("plus"), t("photo_upload"), upload),
          button("photo_new_album", () => inputName((name) => mutate("POST", "/api/photo-albums", { name }))), deleteAll),
        el("div", { class: "photo-browser-bar" }, albumPicker, filters, albumMenu),
        el("div", { class: "photo-library-meta" }, status, button("photo_select_all", () => { visible().forEach((p) => selected.add(p.id)); paint(); }, "link"), orderButton),
        selectionBar, grid,
        el("details", { class: "photo-storage-note" }, el("summary", {}, t("photo_storage_details")), el("p", { class: "small" }, t("photo_hint")))),
      el("details", { class: "photo-playback" }, el("summary", {}, t("photo_playback_settings")), photoSaverSettings(data.albums)));
    paint();
  } catch (e) { loadFailed(e, { title: t("photo_title"), again: () => viewPhotos(state), back: backLink() }); }
}

function photoSaverSettings(albums) {
  const config = photoSaverConfig(), save = () => store.set("photo-saver", JSON.stringify(config));
  const choose = (key, choices) => el("label", {}, t("photo_" + key), el("select", { onchange: (e) => { config[key] = +e.target.value; save(); } }, ...choices.map((n) => el("option", { value: n, selected: config[key] === n }, String(n)))));
  return el("div", { class: "card photo-panel" }, el("h3", {}, t("photo_saver")), el("p", { class: "small" }, t("photo_device")),
    el("label", { class: "photo-check" }, el("input", { type: "checkbox", checked: config.on, onchange: (e) => { config.on = e.target.checked; save(); } }), t("photo_enable")),
    el("div", { class: "photo-settings-fields" }, choose("idle", [1, 2, 5, 10, 15, 30]), choose("interval", [5, 10, 15, 30, 60])),
    el("label", { class: "photo-check" }, el("input", { type: "checkbox", checked: config.shuffle, onchange: (e) => { config.shuffle = e.target.checked; save(); } }), t("photo_shuffle")),
    el("p", { class: "small" }, t("photo_feature_albums")), el("div", { class: "photo-album-checks" }, ...albums.map((a) => el("label", { class: "photo-check" }, el("input", { type: "checkbox", checked: config.albums.includes(a.id), onchange: (e) => { config.albums = e.target.checked ? [...config.albums, a.id] : config.albums.filter((i) => i !== a.id); save(); } }), a.name))),
    el("div", { class: "photo-actions" }, el("button", { class: "secondary", onclick: () => { config.albums = []; save(); viewPhotos(); } }, t("photo_all_featured")),
    el("button", { class: "primary", onclick: () => photoSaverStart(true).catch(problem) }, t("photo_preview"))));
}

// Close an open disclosure when tapping elsewhere; one listener for the whole page lifecycle.
document.addEventListener("pointerdown", (e) => {
  document.querySelectorAll(".photo-menu[open]").forEach((menu) => { if (!menu.contains(e.target)) menu.open = false; });
});
