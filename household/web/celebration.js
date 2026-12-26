// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
import { uiMotionQuery } from "./appearance.js";
import { $, el } from "./core.js";


// Drawn, not typed (VD-26): a typed star or heart looks different on every device. Each is one path on 24 by 24. A blossom has round petals and an open middle.
const SHAPES = {
  star:"M12 .8l3.4 7 7.7 1.1-5.6 5.4 1.4 7.7L12 18.3 5.1 22l1.4-7.7L.9 8.9l7.7-1.1z",
  spark:"M12 .5C12.9 8 16 11.1 23.5 12 16 12.9 12.9 16 12 23.5 11.1 16 8 12.9.5 12 8 11.1 11.1 8 12 .5z",
  heart:"M12 22C4.7 16.2 1 12.3 1 7.9 1 4.6 3.5 2.2 6.6 2.2c2.2 0 4.2 1.2 5.4 3.2 1.2-2 3.2-3.2 5.4-3.2C20.5 2.2 23 4.6 23 7.9 23 12.3 19.3 16.2 12 22z",
  flake:"M12 12L12 1.4M9.2 3L12 5.8L14.8 3M12 12L21.2 6.7M18.4 5.1L17.4 8.9L21.2 9.9M12 12L21.2 17.3M21.2 14.1L17.4 15.1L18.4 18.9M12 12L12 22.6M14.8 21L12 18.2L9.2 21M12 12L2.8 17.3M5.6 18.9L6.6 15.1L2.8 14.1M12 12L2.8 6.7M2.8 9.9L6.6 8.9L5.6 5.1",
  blossom5:"M7.9 6.3A4.3 4.3 0 1 1 16.1 6.3A4.3 4.3 0 1 1 18.7 14.2A4.3 4.3 0 1 1 12 19A4.3 4.3 0 1 1 5.3 14.2A4.3 4.3 0 1 1 7.9 6.3ZM12 9.4A2.6 2.6 0 1 0 12 14.6A2.6 2.6 0 1 0 12 9.4Z",
  blossom6:"M8.2 5.4A3.9 3.9 0 1 1 15.8 5.4A3.9 3.9 0 1 1 19.6 12A3.9 3.9 0 1 1 15.8 18.6A3.9 3.9 0 1 1 8.2 18.6A3.9 3.9 0 1 1 4.4 12A3.9 3.9 0 1 1 8.2 5.4ZM12 9.2A2.8 2.8 0 1 0 12 14.8A2.8 2.8 0 1 0 12 9.2Z",
  blossom8:"M8.7 4.1A3.3 3.3 0 1 1 15.3 4.1A3.3 3.3 0 1 1 19.9 8.7A3.3 3.3 0 1 1 19.9 15.3A3.3 3.3 0 1 1 15.3 19.9A3.3 3.3 0 1 1 8.7 19.9A3.3 3.3 0 1 1 4.1 15.3A3.3 3.3 0 1 1 4.1 8.7A3.3 3.3 0 1 1 8.7 4.1ZM12 9A3 3 0 1 0 12 15A3 3 0 1 0 12 9Z",
};
// Which shapes an effect throws; none: the style sheet draws the pieces themselves.
export const REWARD_EFFECTS = {
  stars:["star","spark"], fireworks:["spark"], balloons:[""], confetti:[""], hearts:["heart"],
  snow:["flake"], bubbles:[""], petals:["blossom5","blossom6","blossom8"], sparkles:["spark"]
};
function drawShape(name) {
  if (!name) return null;
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg"), path = document.createElementNS(ns, "path");
  svg.setAttribute("viewBox", "0 0 24 24"); if (name === "flake") svg.setAttribute("class", "is-line");
  path.setAttribute("d", SHAPES[name]); svg.append(path);
  return svg;
}
const CELEBRATION_COLORS = ["#ffc34f","#fa8299","#76c9dc","#b6a4ed","#97d69f"];

export function stopRoutineCelebration() {
  document.querySelectorAll(".routine-celebration").forEach((one) => one.remove());
}

export function celebrateRoutine(effect) {
  if (!Object.hasOwn(REWARD_EFFECTS,effect) || uiMotionQuery.matches ||
      document.documentElement.dataset.uiMotion === "reduced") return;
  // One that is still running plays to its end beside the new one (D9): a child who ticks fast sees every celebration whole.
  const bursts = [[22,40],[70,30],[48,61],[82,56]];
  const counts = {stars:30, fireworks:64, balloons:14, confetti:90, hearts:28,
    snow:54, bubbles:26, petals:40, sparkles:36};
  const particles = Array.from({length:counts[effect]}, (_,index) => {
    const fireworks = effect === "fireworks", still = effect === "sparkles";
    const float = effect === "balloons" || effect === "hearts" || effect === "bubbles";
    const group = fireworks ? index % bursts.length : 0;
    const groupIndex = fireworks ? Math.floor(index / bursts.length) : index;
    const angle = fireworks ? (groupIndex % 16) * Math.PI * 2 / 16 + Math.random() * .12 : 0;
    const [x,y] = fireworks ? bursts[group] : [4 + Math.random() * 92, float ? 88 + Math.random() * 18 : 5 + Math.random() * 80];
    const distance = 15 + Math.random() * 29;
    const dx = still ? 0 : fireworks ? Math.cos(angle) * distance : Math.random() * 32 - 16;
    const dy = still ? 0 : fireworks ? Math.sin(angle) * distance
      : (float ? -1 : 1) * (30 + Math.random() * 58);
    const size = effect === "snow" ? 12 + Math.random() * 22
      : effect === "bubbles" ? 20 + Math.random() * 34
      : effect === "petals" ? 20 + Math.random() * 20
      : effect === "sparkles" ? 14 + Math.random() * 18
      : effect === "stars" ? 25 + Math.random() * 40
      : effect === "balloons" ? 42 + Math.random() * 31
      : effect === "hearts" ? 28 + Math.random() * 27
      : effect === "fireworks" ? 15 + Math.random() * 13 : 7 + Math.random() * 11;
    const color = effect === "snow" ? (index % 3 ? "#ffffff" : "#d8ecf8")
      : effect === "bubbles" ? "#bfe3f2"
      : effect === "sparkles" ? (index % 2 ? "#ffd98a" : "#fff3cf")
      : effect === "stars" ? (index % 3 ? "#ffc34f" : "#fff0a8") : CELEBRATION_COLORS[index % CELEBRATION_COLORS.length];
    return el("span", {class:"routine-celebration-piece",
      style:`--x:${x}%;--y:${y}%;--dx:${dx}vw;--dy:${dy}vh;--size:${size}px;--color:${color};--delay:${fireworks ? group * 120 : Math.random() * 500}ms;--spin:${Math.round(Math.random() * 720 - 360)}deg`},
      drawShape(REWARD_EFFECTS[effect][index % REWARD_EFFECTS[effect].length]));
  });
  const overlay = el("div", {class:"routine-celebration", "data-effect":effect, "aria-hidden":"true"}, particles);
  // A full-screen card is an open modal dialog on the browser's top layer, above the page: celebrate inside it, or it
  // would play hidden behind the card.
  const modals = [...document.querySelectorAll("dialog[open]")].filter((dialog) => dialog.matches(":modal"));
  (modals.at(-1) || document.body).append(overlay);
  setTimeout(() => overlay.remove(), 4300);
}
