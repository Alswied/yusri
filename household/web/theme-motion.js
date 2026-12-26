// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// What moves in a seasonal theme: Snow's falling flakes and the first glow of Lanterns. applyAppearance() says which theme is on.
// The movement itself is CSS (appearance.css, "Falling snow"): transform and opacity only, which the browser slides on its
// own without drawing the page again. Yusri may stand on a tablet on the wall for days, so this file does next to nothing while it runs.
let layer = null, front = null, watching = null, glowEnds = null, themeOn = null, night = false;
const anywhere = (low, high) => low + Math.random() * (high - low), asCss = (value, unit) => value.toFixed(2) + unit;

// The shapes (themes/snow/flake-N.svg): the five snowflakes Hadi chose (25 Dec 2026), all white, with a soft shadow, so they show on a white card too.
// No dots and nothing round, and none so small that its arms run together.
const any = (list) => list[Math.floor(Math.random() * list.length)], FLAKES = [1, 2, 3, 4, 5];
const turned = () => asCss((Math.random() < .5 ? -1 : 1) * anywhere(60, 300), "deg");

// Nothing that happens on the page may move a flake (Hadi, 26 Dec 2026: "the whole animation flickers at once"). A flake carries its own way, time
// and place in fixed pixels, and none of them is touched while it falls. Everything new, a larger window, another number of flakes, waits until
// the flake is out of sight below and begins again at the top.
// How many flakes: by the size of the screen, within what a phone or an old tablet carries with ease.
export const flakesFor = (width, height) => Math.max(36, Math.min(72, Math.round(width * height / 16000)));

// One flake. Far ones are small, slow and pale, near ones large and faster; a few come close. Nothing about two flakes is the same, so no pattern repeats.
// `begun`: how much of its way it has behind it (0: it starts at the top).
// Its way ends well below the window's foot: the bar of a phone's browser may fold away while it falls.
export function dress(style, near = Math.random() ** 1.3, begun = Math.random()) {
  const size = 11 + near * 17, shape = any(size < 16 ? [1, 3, 5] : FLAKES), seconds = (anywhere(24, 31) - near * 14) * (innerHeight + 180) / (innerHeight + 80);  // the way is longer, not the fall faster
  setAll(style, { "--size": asCss(size, "px"), "--at": asCss(anywhere(-.02, 1) * innerWidth, "px"), "--way": asCss(innerHeight + 140, "px"), "--fall": asCss(seconds, "s"), "--late": asCss(-begun * seconds, "s"),
    "--drift": asCss(anywhere(-34, 58), "px"), "--turn": turned(), "--rest": asCss(anywhere(0, 96), "vh"), "--clear": asCss(.6 + near * .38, ""), "--flake": 'url("themes/snow/flake-' + shape + '.svg")' });
}
const setAll = (style, values) => { for (const [name, value] of Object.entries(values)) style.setProperty(name, value); };
// Snow in front (Hadi, 25 Dec 2026): some flakes float over the top of the page and over Home's Next card, and are gone behind the card
// that follows. They fall a fixed way, longer than that strip is on any page; the strip only cuts them off where it ends.
export const FRONT_WAY = 560;
export const frontFlakesFor = (width) => Math.max(15, Math.min(34, Math.round(width / 40)));
export function dressFront(style, near = Math.random(), begun = Math.random()) {
  const size = 14 + near * 16, shape = any(size < 17 ? [1, 3, 5] : FLAKES), seconds = (FRONT_WAY + 30) / (24 + near * 18);
  setAll(style, { "--size": asCss(size, "px"), "--at": asCss(anywhere(0, .98) * (front?.clientWidth || innerWidth), "px"), "--way": asCss(FRONT_WAY, "px"), "--fall": asCss(seconds, "s"), "--late": asCss(-begun * seconds, "s"),
    "--drift": asCss(anywhere(-26, 40), "px"), "--turn": turned(), "--rest": asCss(anywhere(0, 300), "px"), "--clear": asCss(.88 + near * .12, ""), "--flake": 'url("themes/snow/flake-' + shape + '.svg")' });
}
// Where the strip ends: at the first card after the Next card, on other pages at the first thing under the top bar.
export function frontFoot(doc = document) {
  const view = doc.getElementById("view"), hero = view?.querySelector(".ui-family-hero"), after = hero ? hero.nextElementSibling : view?.firstElementChild;
  const foot = after?.getBoundingClientRect().top ?? doc.querySelector("header")?.getBoundingClientRect().bottom ?? 0;
  return Math.max(0, Math.round(foot + window.scrollY));
}
// By night the flakes are white on dark, and so are the words. So the snow in front is as faint as the snow behind (18 %, as on the iPhone), and
// shines only over the picture of the Next card, where no word stands. Two of the three winds blow in a frame that stands still (.snow-shine) and is
// cut to a plain rectangle there. No mask lies over moving flakes: a browser paints a masked layer anew at every step, and Safari flickers there.
const HERO_WORDS = ".ui-family-hero :is(.ui-family-hero-icon,.ui-next-label,.ui-family-hero-title,.ui-family-hero-assignee,.ui-family-hero-meta,.ui-next-quiet-text)";
export function shining(strip, hero, words, rtl) {  // the sides of the rectangle, or nothing at all
  if (!hero) return "inset(0 0 100% 0)";
  const edge = rtl ? Math.min(hero.right, ...words.map((b) => b.left)) - 14 : Math.max(hero.left, ...words.map((b) => b.right)) + 14;
  const [left, right] = rtl ? [hero.left, edge] : [edge, hero.right];
  if (right - left < 40) return "inset(0 0 100% 0)";
  return "inset(" + [hero.top - strip.top, strip.right - right, strip.bottom - hero.bottom, left - strip.left].map((n) => Math.max(0, Math.round(n)) + "px").join(" ") + ")";
}
const setChanged = (node, name, value) => { if (node.style.getPropertyValue(name) !== value) node.style.setProperty(name, value); };  // only a real change reaches the browser
let placing = 0;
function placeFront() {
  cancelAnimationFrame(placing);
  placing = requestAnimationFrame(() => {
    if (!front) return;
    setChanged(front, "--deep", String(Math.min(FRONT_WAY, frontFoot())));
    const hero = night && document.querySelector(".ui-family-hero"), range = document.createRange();
    const words = hero ? [...document.querySelectorAll(HERO_WORDS)].filter((n) => n.offsetParent).map((n) => { range.selectNodeContents(n); return range.getBoundingClientRect(); }).filter((b) => b.width > 0) : [];
    setChanged(shine, "clip-path", night ? shining(front.getBoundingClientRect(), hero && hero.getBoundingClientRect(), words, document.documentElement.dir === "rtl") : "none");
  });
}
const windOf = (sway, wide) => { const b = document.createElement("b"); setAll(b.style, { "--sway": asCss(sway, "s"), "--wide": asCss(wide, "px"), "--late": asCss(-Math.random() * sway * 2, "s") }); return b; };
const flakeOf = (dressed, begun) => { const flake = document.createElement("i"); dressed(flake.style, undefined, begun); return flake; };
const flakesIn = (winds) => winds.reduce((n, b) => n + b.children.length, 0);
const letFall = ({ winds, dressed, wanted }, begun) => { for (let n = flakesIn(winds); n < wanted(); n += 1) winds[n % winds.length].append(flakeOf(dressed, begun)); };
// Out of sight below and about to start again at the top: another flake takes its place, so none falls the same way twice, and it is made for the
// window as it is now.
const fromTheTop = ({ winds, dressed, wanted }) => (e) => {
  if (e.animationName !== "snow-fall") return;
  if (flakesIn(winds) > wanted()) e.target.remove(); else e.target.replaceWith(flakeOf(dressed, 0));
};
let shine = null, backSnow = null, frontSnow = null;
function snowInFront(on) {
  front?.remove(); front = shine = frontSnow = null; watching?.forEach((w) => w.disconnect()); watching = null;
  if (!on || typeof ResizeObserver === "undefined") return;
  front = document.createElement("div"); front.className = "snowfall snowfront"; front.setAttribute("aria-hidden", "true");
  shine = document.createElement("div"); shine.className = "snow-shine";
  const winds = [0, 1, 2].map((i) => windOf(anywhere(4, 5.5) + i, 8 + i * 5));
  front.append(winds[0], shine); shine.append(winds[1], winds[2]);
  document.body.append(front);  // first in the page, so it knows how wide it is
  frontSnow = { winds, dressed: dressFront, wanted: () => frontFlakesFor(innerWidth) };
  letFall(frontSnow); front.addEventListener("animationiteration", fromTheTop(frontSnow));
  const view = document.getElementById("view"), size = new ResizeObserver(placeFront), drawn = new MutationObserver(placeFront);
  size.observe(view); size.observe(document.querySelector("header")); drawn.observe(view, { childList: true });
  watching = [size, drawn]; placeFront();
}
function snowfall(on) {
  if (on ? layer : !layer) return;  // falling already, or no snow at all: nothing starts it anew
  layer?.remove(); layer = backSnow = null; snowInFront(on);
  if (!on) return;
  layer = document.createElement("div");
  layer.className = "snowfall"; layer.setAttribute("aria-hidden", "true");
  const winds = [0, 1, 2, 3, 4, 5].map((i) => windOf(anywhere(3.6, 5) + i * .7, 9 + i * 4.5));  // six breaths of wind, not one for each flake: that halves what a tablet has to work out
  layer.append(...winds);
  backSnow = { winds, dressed: dress, wanted: () => flakesFor(innerWidth, innerHeight) };
  letFall(backSnow); layer.addEventListener("animationiteration", fromTheTop(backSnow));
  document.body.prepend(layer);
}
// A larger window gets more flakes, from the top; those in the air fall on as they are. A smaller one loses its surplus as they reach the ground.
function windowGrown() {
  if (backSnow) letFall(backSnow, 0);
  if (frontSnow) { letFall(frontSnow, 0); placeFront(); }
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
  window.addEventListener("resize", () => { clearTimeout(settle); settle = setTimeout(windowGrown, 400); });
  // Nothing falls while nobody can see it.
  document.addEventListener?.("visibilitychange", () => [layer, front].forEach((snow) => snow?.classList.toggle("is-still", document.hidden)));
}
