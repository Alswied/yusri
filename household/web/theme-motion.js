// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// What moves in a seasonal theme: Snow's falling flakes and the first glow of Lanterns. applyAppearance() says which theme is on.
// The movement itself is CSS (appearance.css, "Falling snow"): transform and opacity only, which the browser slides on its
// own without drawing the page again. Yusri may stand on a tablet on the wall for days, so this file does next to nothing while it runs.
let layer = null, wide = 0, glowEnds = null, themeOn = null;
const anywhere = (low, high) => low + Math.random() * (high - low), asCss = (value, unit) => value.toFixed(2) + unit;

// How many flakes: by the size of the screen, within what a phone or an old tablet carries with ease.
export const flakesFor = (width, height) => Math.max(36, Math.min(72, Math.round(width * height / 16000)));

// One flake. Far ones are small, slow and pale, near ones large and faster; a few come close. Nothing about two flakes is the same, so no pattern repeats.
export function dress(style, near = Math.random() ** 1.3) {
  const size = 5 + near * 21, shape = size < 9 ? (Math.random() < .6 ? 6 : 5) : 1 + Math.floor(Math.random() * 5), seconds = anywhere(24, 31) - near * 14;
  const values = { "--size": asCss(size, "px"), "--at": asCss(anywhere(-2, 100), "%"), "--fall": asCss(seconds, "s"), "--late": asCss(-Math.random() * seconds, "s"),
    "--drift": asCss(anywhere(-34, 58), "px"),
    "--turn": asCss((Math.random() < .5 ? -1 : 1) * anywhere(60, 300), "deg"), "--rest": asCss(anywhere(0, 96), "vh"), "--clear": asCss(.6 + near * .38, ""),
    "--flake": 'url("themes/snow/flake-' + shape + '.svg")' };
  for (const [name, value] of Object.entries(values)) style.setProperty(name, value);
}
function snowfall(on) {
  // Only another width starts the snow anew: a keyboard or a browser bar that takes some height must not make it jump.
  if (on ? layer && wide === innerWidth : !layer) return;
  const many = on ? flakesFor(innerWidth, innerHeight) : 0;
  wide = innerWidth;
  layer?.remove(); layer = null;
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
export function themeMotion(theme) {
  if (!document.body?.prepend) return;
  snowfall(theme === "snow");
  if (theme !== themeOn) lanternGlow(theme === "lanterns");
  themeOn = theme;
}
if (typeof window !== "undefined" && window.addEventListener) {
  let settle = null;
  window.addEventListener("resize", () => { clearTimeout(settle); settle = setTimeout(() => snowfall(themeOn === "snow"), 400); });  // turned to landscape
  // Nothing falls while nobody can see it.
  document.addEventListener?.("visibilitychange", () => layer?.classList.toggle("is-still", document.hidden));
}
