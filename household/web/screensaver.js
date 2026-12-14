// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
import { nextPage } from "./chrome.js";
import { $, api, el, person, shownKey, store, t, tab, toast } from "./core.js";
import { isChild } from "./pages/models.js";

export function photoSaverConfig() {
  let value; try { value = JSON.parse(store.get("photo-saver") || "{}"); } catch { value = {}; }
  return { on: value?.on === true, idle: [1, 2, 5, 10, 15, 30].includes(value?.idle) ? value.idle : 5,
    interval: [5, 10, 15, 30, 60].includes(value?.interval) ? value.interval : 10,
    shuffle: value?.shuffle === true, albums: Array.isArray(value?.albums) ? value.albums.filter(Number.isInteger) : [] };
}
let photoSaverLast = Date.now(), photoSaverOverlay = null, photoSaverLoading = false, photoSaverTimer = null, photoSaverFocus = null;
let photoSaverActor = null, photoSaverGeneration = 0;
export function photoSaverStop() {
  photoSaverGeneration++;
  clearTimeout(photoSaverTimer);
  photoSaverOverlay?.remove(); photoSaverOverlay = null;
  document.querySelectorAll("[data-photo-inert]").forEach((n) => { n.inert = false; delete n.dataset.photoInert; });
  if (photoSaverFocus?.isConnected) photoSaverFocus.focus();
  photoSaverFocus = null; photoSaverLast = Date.now();
}
export async function photoSaverStart(preview = false) {
  if (photoSaverLoading || photoSaverOverlay || !person || isChild() || document.hidden) return;
  const config = photoSaverConfig(), actor = person.id, generation = ++photoSaverGeneration;
  photoSaverLoading = true;
  let result;
  try { result = await api("/api/photos/slideshow"); } finally { photoSaverLoading = false; }
  if (!person || person.id !== actor || isChild() || document.hidden || generation !== photoSaverGeneration) return;
  let items = result.photos.filter((p) => !config.albums.length || p.albums.some((id) => config.albums.includes(id)));
  if (!items.length) { photoSaverLast = Date.now(); if (preview) toast(t("photo_empty")); return; }
  if (config.shuffle) for (let i = items.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [items[i], items[j]] = [items[j], items[i]]; }
  photoSaverActor = actor; photoSaverFocus = document.activeElement;
  const image = el("img", { alt: "" }), close = el("button", { class: "secondary", onclick: photoSaverStop }, t("photo_exit"));
  photoSaverOverlay = el("div", { class: "photo-screensaver", role: "dialog", "aria-modal": "true", "aria-label": t("photo_saver") }, image, close);
  for (const n of document.querySelectorAll("body > header, body > main, body > nav")) if (!n.inert) { n.inert = true; n.dataset.photoInert = "1"; }
  document.body.append(photoSaverOverlay); close.focus();
  let index = 0;
  const next = async () => {
    if (!photoSaverOverlay || generation !== photoSaverGeneration) return;
    if (!person || person.id !== actor || isChild() || document.hidden) return photoSaverStop();
    // Refresh permissions and membership every slide; a deletion/sign-out never leaves an old frame indefinitely.
    try {
      const fresh = await api("/api/photos/slideshow");
      if (!photoSaverOverlay || generation !== photoSaverGeneration) return;
      const available = fresh.photos.filter((p) => !config.albums.length || p.albums.some((id) => config.albums.includes(id)));
      const allowed = new Set(available.map((p) => p.id)), existing = new Set(items.map((p) => p.id));
      items = config.shuffle ? [...items.filter((p) => allowed.has(p.id)), ...available.filter((p) => !existing.has(p.id))] : available;
      if (!items.length) return photoSaverStop();
      image.src = `/api/photos/${items[index++ % items.length].id}/image`;
      photoSaverTimer = setTimeout(next, config.interval * 1000);
    } catch { photoSaverStop(); }
  };
  image.onerror = photoSaverStop;
  await next();
}
for (const event of ["pointerdown", "pointermove", "keydown", "wheel"]) document.addEventListener(event, (e) => {
  photoSaverLast = Date.now();
  if (photoSaverLoading) photoSaverGeneration++;
  if (photoSaverOverlay) { photoSaverWoke = event === "pointerdown"; setTimeout(() => { photoSaverWoke = false; }, 600); e.preventDefault(); e.stopImmediatePropagation(); photoSaverStop(); }
}, { capture: true, passive: false });
// Consume the release click too, so a wake tap cannot activate the page underneath.
let photoSaverWoke = false;

document.addEventListener("click", (e) => { if (photoSaverWoke) { photoSaverWoke = false; e.preventDefault(); e.stopImmediatePropagation(); } }, true);
document.addEventListener("visibilitychange", () => { if (document.hidden) photoSaverStop(); else photoSaverLast = Date.now(); });
setInterval(() => {
  if (photoSaverOverlay && (!person || isChild() || person.id !== photoSaverActor)) return photoSaverStop();
  const config = photoSaverConfig();
  if (!config.on || !person || isChild() || document.hidden || tab !== "calendar" || shownKey !== "calendar" || nextPage || document.querySelector("dialog, .modal, #view form:not(.ask-form), input:focus, textarea:focus, select:focus") || photoSaverLoading || photoSaverOverlay) return;
  if (Date.now() - photoSaverLast >= config.idle * 60000) photoSaverStart().catch(() => { photoSaverLast = Date.now(); });
}, 1000);
