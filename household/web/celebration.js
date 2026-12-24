// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
import { uiMotionQuery } from "./appearance.js";
import { $, el } from "./core.js";


export const REWARD_EFFECTS = {
  stars:["★","✦"], fireworks:["✦"], balloons:[""], confetti:[""], hearts:["♥","♡"],
  snow:["❄","❅","❆"], bubbles:[""], petals:["✿","❀","✾"], sparkles:["✧","✦","✶"]
};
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
      REWARD_EFFECTS[effect][index % REWARD_EFFECTS[effect].length]);
  });
  const overlay = el("div", {class:"routine-celebration", "data-effect":effect, "aria-hidden":"true"}, particles);
  // A full-screen card is an open modal dialog on the browser's top layer, above the page: celebrate inside it, or it
  // would play hidden behind the card.
  const modals = [...document.querySelectorAll("dialog[open]")].filter((dialog) => dialog.matches(":modal"));
  (modals.at(-1) || document.body).append(overlay);
  setTimeout(() => overlay.remove(), 4300);
}
