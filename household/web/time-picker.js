// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
import { $, amount, el, icon, modal, t } from "./core.js";
import { hours } from "./pages/routines.js";


const clockDigits = (n) => String(n).padStart(2, "0");
const clockWrap = (n, count) => ((n % count) + count) % count;
const CLOCK_OUTER = 40, CLOCK_INNER = 25;

function clockValueAt(x, y, part) {
  const turn = Math.atan2(x, -y) / (2 * Math.PI);
  if (part === "minute") return clockWrap(Math.round(turn * 60), 60);
  const number = clockWrap(Math.round(turn * 12), 12);
  const inner = Math.hypot(x, y) < (CLOCK_OUTER + CLOCK_INNER) / 2;
  return inner ? (number && number + 12) : (number || 12);
}

function clockDial(label, value, optional) {
  const now = new Date();
  const [hour, minute] = value ? value.split(":").map(Number) : [now.getHours(), now.getMinutes()];
  const time = {hour, minute};
  let part = "hour", pointer = null;
  return modal((finish) => {
    const points = el("div", {class:"time-dial-points", "aria-hidden":"true"});
    const hand = el("span", {class:"time-dial-hand", "aria-hidden":"true"});
    const choose = (key) => { part = key; draw(); dial.focus({preventScroll:true}); };
    const hours = el("button", {type:"button", class:"chip is-place", onclick:() => choose("hour")});
    const minutes = el("button", {type:"button", class:"chip is-place", onclick:() => choose("minute")});
    const updatePointer = (event) => {
      const box = dial.getBoundingClientRect();
      const x = (event.clientX - box.left) * 100 / box.width - 50;
      const y = (event.clientY - box.top) * 100 / box.height - 50;
      if (Math.hypot(x, y) < 10) return false;
      const current = clockValueAt(x, y, part);
      if (current !== time[part]) {
        time[part] = current;
        draw();
      }
      return true;
    };
    const step = (amount) => {
      time[part] = clockWrap(time[part] + amount, part === "hour" ? 24 : 60);
      draw();
    };
    const dial = el("div", {class:"time-dial", role:"slider", tabindex:"0", autofocus:true, "aria-valuemin":"0",
      onpointerdown:(event) => {
        if (pointer !== null || event.button !== 0 || !updatePointer(event)) return;
        pointer = event.pointerId;
        dial.setPointerCapture(pointer);
        dial.focus({preventScroll:true});
      },
      onpointermove:(event) => { if (pointer === event.pointerId) updatePointer(event); },
      onpointerup:(event) => {
        if (pointer !== event.pointerId) return;
        updatePointer(event);
        pointer = null;
        if (part === "hour") choose("minute");
      },
      onlostpointercapture:() => { pointer = null; },
      onkeydown:(event) => {
        const offsets = {ArrowUp:1, ArrowRight:1, ArrowDown:-1, ArrowLeft:-1};
        if (Object.hasOwn(offsets,event.key)) step(offsets[event.key]);
        else if (event.key === "Home" || event.key === "End") {
          time[part] = event.key === "Home" ? 0 : part === "hour" ? 23 : 59;
          draw();
        } else if (part === "hour" && ["Enter"," "].includes(event.key)) choose("minute");
        else return;
        event.preventDefault();
      }
    }, hand, points);
    dial.addEventListener("wheel", (event) => {
      event.preventDefault();
      step(Math.sign(event.deltaY || event.deltaX));
    }, {passive:false});
    const isInner = (n) => n === 0 || n >= 13;
    const draw = () => {
      const hourMode = part === "hour", chosen = time[part];
      hours.textContent = clockDigits(time.hour);
      minutes.textContent = clockDigits(time.minute);
      for (const [key, button] of [["hour",hours],["minute",minutes]]) {
        button.classList.toggle("on", part === key);
        button.setAttribute("aria-label", t(`ui_clock_${key}`) + " " + button.textContent);
        button.setAttribute("aria-pressed", String(part === key));
      }
      dial.setAttribute("aria-label", t(`ui_clock_${part}`));
      dial.setAttribute("aria-valuemax", hourMode ? "23" : "59");
      dial.setAttribute("aria-valuenow", chosen);
      dial.setAttribute("aria-valuetext", clockDigits(chosen));
      hand.style.setProperty("--clock-angle", `${chosen * (hourMode ? 30 : 6)}deg`);
      hand.style.setProperty("--clock-length", `${hourMode && isInner(chosen) ? CLOCK_INNER : CLOCK_OUTER}%`);
      const numbers = Array.from({length:hourMode ? 24 : 12}, (_, n) => hourMode ? n : n * 5);
      points.replaceChildren(...numbers.map((n) => {
        const angle = n * Math.PI / (hourMode ? 6 : 30);
        const radius = hourMode && isInner(n) ? CLOCK_INNER : CLOCK_OUTER;
        return el("span", {class:n === chosen ? "time-dial-selected" : "",
          style:`left:${50 + Math.sin(angle) * radius}%;top:${50 - Math.cos(angle) * radius}%`},
          hourMode && n !== 0 ? n : clockDigits(n));
      }));
    };
    draw();
    return [el("div", {class:"time-picker"},
      el("h3", {id:"time-picker-title"}, label),
      el("div", {class:"time-picker-modes"}, hours, ":", minutes),
      dial,
      el("p", {class:"small"}, t("ui_clock_hint")),
      el("div", {class:"time-picker-actions"},
        optional && el("button", {type:"button", class:"link", onclick:() => finish("")}, t("ui_clock_clear")),
        el("button", {type:"button", class:"secondary", onclick:() => finish(null)}, t("cancel")),
        el("button", {type:"button", class:"primary", onclick:() => finish(`${clockDigits(time.hour)}:${clockDigits(time.minute)}`)}, t("ui_clock_apply"))))];
  }, "time-picker-title");
}

let timeControlId = 0;
// `first`: the time the clock opens on while the box is empty; without it, now.
export function timeField(label, {class: layout = "", first = null, ...attrs}, showLabel = true) {
  const id = attrs.id || `time-control-${++timeControlId}`;
  const input = el("input", {...attrs, type:"time", id, "aria-label":label});
  const open = async () => {
      const picked = await clockDial(label, input.value || (first ? first() : ""), !attrs["data-required"] && !attrs.required);
      if (picked === null || picked === input.value || !input.isConnected) return;
      input.value = picked;
      input.dispatchEvent(new Event("input", {bubbles:true}));
      input.dispatchEvent(new Event("change", {bubbles:true}));
    };
  const button = el("button", {type:"button", class:"secondary time-control-open", disabled:attrs.disabled,
    "aria-label":t("ui_clock_open", {label}), "aria-haspopup":"dialog", onclick:open}, icon("clock"));
  // An iPhone writes 12:30 into an empty time box, in grey, and it was taken for the time (Hadi, 26 Dec 2026). While there is none, the box says so
  // in words, as the date box does, and a tap on them opens the clock. Whoever comes in by keyboard gets the browser's own box and types.
  const none = el("button", {type:"button", class:"time-none", disabled:attrs.disabled, tabindex:"-1", "aria-label":`${label}: ${t("ui_time_none")}`, "aria-haspopup":"dialog", onclick:open}, t("ui_time_none"));
  const say = () => { control.classList.toggle("is-empty", !input.value); none.hidden = !!input.value; };
  const control = el("div", {class:"time-control"}, input, none, button);
  for (const kind of ["input", "change"]) input.addEventListener(kind, say);
  say();
  return el("div", {class:`time-field ${layout}`},
    showLabel && el("label", {for:id, class:attrs["data-required"] ? "required" : ""}, label),
    control);
}
