// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// What moves in a seasonal theme: Snow's falling flakes and the first glow of Lanterns. applyAppearance() says which theme is on.
// The movement itself is CSS (appearance.css, "Falling snow"): transform and opacity only, which the browser slides on its
// own without drawing the page again. Yusri may stand on a tablet on the wall for days, so this file does next to nothing while it runs.
let layer = null, front = null, watching = null, wide = 0, glowEnds = null, themeOn = null, night = false;
const anywhere = (low, high) => low + Math.random() * (high - low), asCss = (value, unit) => value.toFixed(2) + unit;

// The shapes (themes/snow/flake-N.svg): the five snowflakes Hadi chose (25 Dec 2026), all white, with a soft shadow, so they show on a white card too.
// No dots and nothing round, and none so small that its arms run together.
const any = (list) => list[Math.floor(Math.random() * list.length)], FLAKES = [1, 2, 3, 4, 5];
const turned = () => asCss((Math.random() < .5 ? -1 : 1) * anywhere(60, 300), "deg");

// How many flakes: by the size of the screen, within what a phone or an old tablet carries with ease.
export const flakesFor = (width, height) => Math.max(36, Math.min(72, Math.round(width * height / 16000)));

// One flake. Far ones are small, slow and pale, near ones large and faster; a few come close. Nothing about two flakes is the same, so no pattern repeats.
export function dress(style, near = Math.random() ** 1.3) {
  const size = 11 + near * 17, shape = any(size < 16 ? [1, 3, 5] : FLAKES), seconds = anywhere(24, 31) - near * 14;
  const values = { "--size": asCss(size, "px"), "--at": asCss(anywhere(-2, 100), "%"), "--fall": asCss(seconds, "s"), "--late": asCss(-Math.random() * seconds, "s"),
    "--drift": asCss(anywhere(-34, 58), "px"),
    "--turn": turned(), "--rest": asCss(anywhere(0, 96), "vh"), "--clear": asCss(.6 + near * .38, ""),
    "--flake": 'url("themes/snow/flake-' + shape + '.svg")' };
  for (const [name, value] of Object.entries(values)) style.setProperty(name, value);
}
// Snow in front (Hadi, 25 Dec 2026): some flakes float over the top of the page and over Home's Next card, and are gone behind the card
// that follows. It is a strip of its own that ends exactly there; it takes no tap, and no word is under it.
export const frontFlakesFor = (width) => Math.max(9, Math.min(22, Math.round(width / 62)));
export function dressFront(style, near = Math.random()) {
  const size = 14 + near * 16, shape = any(size < 17 ? [1, 3, 5] : FLAKES), slow = 1 / (24 + near * 18);  // seconds for a point of the way
  const values = { "--size": asCss(size, "px"), "--at": asCss(anywhere(0, 98), "%"), "--slow": slow.toFixed(4), "--late": (-Math.random()).toFixed(3), "--drift": asCss(anywhere(-26, 40), "px"),
    "--turn": turned(), "--rest": Math.random().toFixed(3), "--clear": asCss(.88 + near * .12, ""), "--flake": 'url("themes/snow/flake-' + shape + '.svg")' };
  for (const [name, value] of Object.entries(values)) style.setProperty(name, value);
}
// Where the strip ends: at the first card after the Next card, on other pages at the first thing under the top bar.
export function frontFoot(doc = document) {
  const view = doc.getElementById("view"), hero = view?.querySelector(".ui-family-hero"), after = hero ? hero.nextElementSibling : view?.firstElementChild;
  const foot = after?.getBoundingClientRect().top ?? doc.querySelector("header")?.getBoundingClientRect().bottom ?? 0;
  return Math.max(0, Math.round(foot + window.scrollY));
}
// By night the flakes are white on dark, and so are the words: where a word stands, the snow in front is as faint as the snow behind (18 %, as on
// the iPhone). The strip is cut out there for as much, a little beyond each line, so the flakes fade as they pass and shine again beside it.
export const FAINT = .18, WORDS = "header.ui-family-header :is(#title,.brand-name,#who,.ui-home-page-title), .greet-hi, .greet-date, .ui-family-roster-label, .ui-home-action-label, .ui-family-hero :is(.ui-next-label,.ui-family-hero-title,.ui-family-hero-assignee,.ui-family-hero-meta,.ui-next-quiet-text)";
export const wordsOut = (boxes) => [["linear-gradient(#000 0 0) 0 0 / 100% 100% no-repeat", "subtract"],
  ...boxes.map((b) => ["linear-gradient(rgb(0 0 0 / " + (1 - FAINT).toFixed(2) + ") 0 0) " + asCss(b.x - 8, "px ") + asCss(b.y - 5, "px") + " / " + asCss(b.w + 16, "px ") + asCss(b.h + 10, "px") + " no-repeat", "add"])];
function cutWords() {
  for (const name of ["mask", "mask-composite"]) front.style.removeProperty(name);
  if (!night) return;
  const strip = front.getBoundingClientRect(), range = document.createRange();
  const boxes = [...document.querySelectorAll(WORDS)].filter((n) => n.offsetParent && n.textContent.trim()).map((n) => { range.selectNodeContents(n); const b = range.getBoundingClientRect(); return { x: b.left - strip.left, y: b.top - strip.top, w: b.width, h: b.height }; }).filter((b) => b.w > 0 && b.h > 0);
  if (!boxes.length) return;
  const layers = wordsOut(boxes);
  front.style.setProperty("mask", layers.map(([picture]) => picture).join(",")); front.style.setProperty("mask-composite", layers.map(([, way]) => way).join(","));
}
let placing = 0;
function placeFront() {
  cancelAnimationFrame(placing);
  placing = requestAnimationFrame(() => {
    if (!front) return;
    const deep = frontFoot();
    front.style.setProperty("--deep", String(deep)); front.classList.toggle("is-low", deep < 170);  // only a title: fewer flakes
    cutWords();
  });
}
function snowInFront(on) {
  front?.remove(); front = null; watching?.forEach((w) => w.disconnect()); watching = null;
  if (!on || typeof ResizeObserver === "undefined") return;
  front = document.createElement("div"); front.className = "snowfall snowfront"; front.setAttribute("aria-hidden", "true");
  const winds = Array.from({ length: 3 }, (_, i) => { const wind = document.createElement("b"); wind.style.setProperty("--sway", asCss(anywhere(4, 5.5) + i, "s")); wind.style.setProperty("--wide", asCss(8 + i * 5, "px")); wind.style.setProperty("--late", asCss(-Math.random() * 8, "s")); front.append(wind); return wind; });
  for (let i = 0, many = frontFlakesFor(innerWidth); i < many; i += 1) { const flake = document.createElement("i"); dressFront(flake.style); winds[i % 3].append(flake); }
  front.addEventListener("animationiteration", (e) => { if (e.animationName === "snow-front") e.target.style.setProperty("--at", asCss(anywhere(0, 98), "%")); });
  document.body.append(front);
  const view = document.getElementById("view"), size = new ResizeObserver(placeFront), drawn = new MutationObserver(placeFront);
  size.observe(view); size.observe(document.querySelector("header")); drawn.observe(view, { childList: true });
  watching = [size, drawn]; placeFront();
}
function snowfall(on) {
  // Only another width starts the snow anew: a keyboard or a browser bar that takes some height must not make it jump.
  if (on ? layer && wide === innerWidth : !layer) return;
  const many = on ? flakesFor(innerWidth, innerHeight) : 0;
  wide = innerWidth;
  layer?.remove(); layer = null; snowInFront(on);
  if (!many) return;
  layer = document.createElement("div");
  layer.className = "snowfall"; layer.setAttribute("aria-hidden", "true");
  const winds = Array.from({ length: 6 }, (_, i) => {  // the flakes sway in six breaths of wind, not each by itself: that halves what a tablet has to work out
    const wind = document.createElement("b"), seconds = anywhere(3.6, 5) + i * .7;
    wind.style.setProperty("--sway", asCss(seconds, "s")); wind.style.setProperty("--wide", asCss(9 + i * 4.5, "px")); wind.style.setProperty("--late", asCss(-Math.random() * seconds * 2, "s"));
    layer.append(wind);
    return wind;
  });
  for (let i = 0; i < many; i += 1) { const flake = document.createElement("i"); dress(flake.style); winds[i % 6].append(flake); }
  // Below the window's foot and about to start again at the top: from another place, so it never falls the same way twice.
  layer.addEventListener("animationiteration", (e) => { if (e.animationName === "snow-fall") e.target.style.setProperty("--at", asCss(anywhere(-2, 100), "%")); });
  document.body.prepend(layer);
}
// Lanterns glow for about 20 seconds when the theme comes on or Yusri opens, and then stay softly lit. A Home drawn again later does not start it anew.
export const GLOW = 21000;
function lanternGlow(on) {
  clearTimeout(glowEnds);
  if (!on) { delete document.documentElement.dataset.uiGlow; return; }
  document.documentElement.dataset.uiGlow = "on";
  glowEnds = setTimeout(() => { delete document.documentElement.dataset.uiGlow; }, GLOW);
}
export function themeMotion(theme, dark = false) {
  if (!document.body?.prepend) return;
  night = dark;
  snowfall(theme === "snow"); if (front) placeFront();
  if (theme !== themeOn) lanternGlow(theme === "lanterns");
  themeOn = theme;
}
if (typeof window !== "undefined" && window.addEventListener) {
  let settle = null;
  window.addEventListener("resize", () => { clearTimeout(settle); settle = setTimeout(() => snowfall(themeOn === "snow"), 400); });  // turned to landscape
  // Nothing falls while nobody can see it.
  document.addEventListener?.("visibilitychange", () => [layer, front].forEach((snow) => snow?.classList.toggle("is-still", document.hidden)));
}
