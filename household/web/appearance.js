// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
import { stopRoutineCelebration } from "./celebration.js";
import { themeMotion } from "./theme-motion.js";
import { drawChrome } from "./chrome.js";
import { $, applyLook, el, infoTip, logoSvg, person, store, t, toast } from "./core.js";
import { colour } from "./pages/calendar.js";

// Device preferences never write identities, roles or household settings.
const UI_STYLES = {
  family: { accent: "burgundy", radius: 22, serif: true,
    light: { bg:"#F7F0E9", card:"#FFFAF6", ink:"#30252A", soft:"#72565D", line:"#9E7D87", brand:"#7B1E3A", foreground:"#FFFAF6" },
    dark: { bg:"#241B22", card:"#39252F", ink:"#FFF7EE", soft:"#D1AFB8", line:"#9B7684", brand:"#E9A4B5", foreground:"#30252A" } }
};
const UI_APPEARANCE_KEY = "appearance.v1";
const userAppearanceKey = (id) => `${UI_APPEARANCE_KEY}.user.${id}`;
const UI_COLOR_SCHEMES = {
  burgundy:{light:{bg:"#F7F0E9",card:"#FFFAF6",ink:"#30252A",soft:"#72565D",line:"#9E7D87",brand:"#7B1E3A",foreground:"#FFFAF6"},
    dark:{bg:"#241B22",card:"#39252F",ink:"#FFF7EE",soft:"#D1AFB8",line:"#9B7684",brand:"#E9A4B5",foreground:"#30252A"}},
  terracotta:{light:{bg:"#F8EDE3",card:"#FFFAF1",ink:"#422B22",soft:"#765447",line:"#A68272",brand:"#873C27",foreground:"#FFF9EE"},
    dark:{bg:"#2B201B",card:"#403029",ink:"#FFF5E7",soft:"#DCC0AD",line:"#AC8877",brand:"#F4B39B",foreground:"#342218"}},
  olive:{light:{bg:"#F0F0E3",card:"#FAFAEF",ink:"#303724",soft:"#586046",line:"#838A68",brand:"#455631",foreground:"#FBFBF2"},
    dark:{bg:"#22281E",card:"#303A2B",ink:"#F4F7E9",soft:"#BECBB1",line:"#889875",brand:"#B9D098",foreground:"#232D1C"}},
  forest:{light:{bg:"#EDF3EC",card:"#F9FCF7",ink:"#25352A",soft:"#4B6252",line:"#748B79",brand:"#356347",foreground:"#F7FFF8"},
    dark:{bg:"#1B2820",card:"#29382E",ink:"#F2FBF4",soft:"#B8CCBD",line:"#819A89",brand:"#A9D6B2",foreground:"#1D3D2B"}},
  honey:{light:{bg:"#F7F1DF",card:"#FFFCF1",ink:"#392E19",soft:"#6E5B34",line:"#9B8050",brand:"#765000",foreground:"#FFF9E8"},
    dark:{bg:"#2A2418",card:"#3B311E",ink:"#FFF8E6",soft:"#DAC99F",line:"#A89462",brand:"#F4CC78",foreground:"#382600"}},
  rose:{light:{bg:"#F8EEF1",card:"#FFFAFC",ink:"#38262B",soft:"#71515B",line:"#947880",brand:"#7C3448",foreground:"#FFF9FB"},
    dark:{bg:"#291E22",card:"#3D2D34",ink:"#FFF5F6",soft:"#D6BFC5",line:"#A78F98",brand:"#E9ADB9",foreground:"#35222A"}},
  graphite:{light:{bg:"#F0F0EE",card:"#FAFAF9",ink:"#292929",soft:"#585858",line:"#858580",brand:"#454543",foreground:"#F8F8F6"},
    dark:{bg:"#20201F",card:"#30302E",ink:"#F5F5F2",soft:"#C6C6C1",line:"#90908A",brand:"#D2D2CC",foreground:"#292927"}}
};
const UI_PALETTE_NAMES = Object.keys(UI_COLOR_SCHEMES);
// Seasonal themes (HH-UI-THEME-01): one tap sets their own fixed look: colours, board, decoration and routine pictures.
// Each has a night version (VD-04, 25 Dec 2026), with the iPhone's colours: light or dark is the person's own choice, or the device's, as without a
// theme. Font, text size and motion stay free too; everything else waits until the theme is switched off, and comes back as it was. Pictures live in themes/<name>/ (made for Yusri, see NOTICE).
// A theme without its own picture for an activity (missing) shows the usual one.
// Renamed on 9 December 2026: the look a person already chose must survive the new name, because the choice is kept
// in their profile and follows them to every device. Without this they would silently land back on Standard.
const UI_THEMES_RENAMED = { christmas:"snow", ramadan:"lanterns" };
const themeNow = (name) => UI_THEMES_RENAMED[name] || name;
const UI_THEMES = {
  // Snow is built from Hadi's own artwork and mockup (10 December 2026): a bright snowy day, not a dark night,
  // so it is a light theme like the others. Its routine set is the only one with a picture for waking up.
  snow:{ folder:"themes/snow", onBoard:"#14334A",
    colors:{bg:"#CFE2F5",card:"#EDF5FE",ink:"#14334A",soft:"#3F6079",line:"#B9D5EC",brand:"#095AA0",foreground:"#FFFFFF"},
    dark:{bg:"#08131F",card:"#1B2938",ink:"#F2F0ED",soft:"#B6B8BA",line:"#424D59",brand:"#84ACD0",foreground:"#08131F"} },
  lanterns:{ folder:"themes/lanterns", onBoard:"#FFF1D6",
    colors:{bg:"#032F3A",card:"#FCEFDB",ink:"#2E1C13",soft:"#6B4B32",line:"#BB781F",brand:"#0B5C5A",foreground:"#FFF1D6"},
    dark:{bg:"#081315",card:"#1B2A2B",ink:"#F2F0ED",soft:"#B6B8B7",line:"#424D4E",brand:"#85AEAC",foreground:"#081315"} },
  explorers:{ folder:"themes/explorers", onBoard:"#34251F", missing:["wake_up"],
    colors:{bg:"#F1E3CC",card:"#FFFAED",ink:"#34251F",soft:"#6B4B32",line:"#DCC6A8",brand:"#944927",foreground:"#FFFFFF"},
    dark:{bg:"#1B110E",card:"#342622",ink:"#F2F0ED",soft:"#BDB7B4",line:"#564A47",brand:"#CAA493",foreground:"#1B110E"} },
  playground:{ folder:"themes/playground", onBoard:"#34251F", missing:["wake_up"],
    colors:{bg:"#F7EED7",card:"#FFF8E9",ink:"#34251F",soft:"#6B4B32",line:"#ECD6B6",brand:"#AC481B",foreground:"#FFFFFF"},
    dark:{bg:"#1F110D",card:"#382620",ink:"#F2F0ED",soft:"#BEB7B4",line:"#5A4A45",brand:"#D6A38D",foreground:"#1F110D"} },
  garden:{ folder:"themes/garden", onBoard:"#34251F", missing:["wake_up"],
    colors:{bg:"#F6EDD8",card:"#FFF9E9",ink:"#34251F",soft:"#6B4B32",line:"#DED4B6",brand:"#465B26",foreground:"#FFFFFF"},
    dark:{bg:"#10130E",card:"#262922",ink:"#F2F0ED",soft:"#B9B8B4",line:"#4B4D47",brand:"#A2AD92",foreground:"#10130E"} },
  stickers:{ folder:"themes/stickers", onBoard:"#34251F", missing:["wake_up"],
    colors:{bg:"#FBEBE5",card:"#FFF9F5",ink:"#34251F",soft:"#6B4B32",line:"#EED0CB",brand:"#A63249",foreground:"#FFFFFF"},
    dark:{bg:"#1E0E13",card:"#372228",ink:"#F2F0ED",soft:"#BEB6B6",line:"#59474C",brand:"#D298A4",foreground:"#1E0E13"} },
  woodland:{ folder:"themes/woodland", onBoard:"#34251F", missing:["wake_up"],
    colors:{bg:"#EEE7DC",card:"#FFF9F0",ink:"#34251F",soft:"#6B4B32",line:"#D7C8B9",brand:"#314C34",foreground:"#FFFFFF"},
    dark:{bg:"#0D1110",card:"#222725",ink:"#F2F0ED",soft:"#B8B7B5",line:"#474B49",brand:"#98A69A",foreground:"#0D1110"} },
};
export const uiTheme = () => UI_THEMES[document.documentElement.dataset.uiTheme] || null;
// A seasonal theme brings its own routine pictures; any other picture keeps its usual place.
export const themedArt = (src) => {
  const theme = uiTheme();
  if (!theme?.folder || !src.startsWith("routine-icons/")) return src;
  const file = src.slice(src.lastIndexOf("/") + 1);
  return (theme.missing || []).some((activity) => file.startsWith(activity + "_")) ? src : `${theme.folder}/routines/${src.slice(14)}`;
};
const UI_TYPE_STYLES = {
  classic:{heading:'Georgia, "Times New Roman", serif', body:'Georgia, "Times New Roman", serif'},
  sans:{heading:'system-ui, -apple-system, "Segoe UI", sans-serif', body:'system-ui, -apple-system, "Segoe UI", sans-serif'},
  readable:{heading:'Verdana, Geneva, sans-serif', body:'Verdana, Geneva, sans-serif'},
  rounded:{heading:'"Trebuchet MS", "Avenir Next", sans-serif', body:'"Trebuchet MS", "Avenir Next", sans-serif'},
  modern:{heading:'"Avenir Next", "Segoe UI", sans-serif', body:'"Avenir Next", "Segoe UI", sans-serif'},
  humanist:{heading:'"Gill Sans", "Trebuchet MS", sans-serif', body:'"Gill Sans", "Trebuchet MS", sans-serif'},
  book:{heading:'"Palatino Linotype", "Book Antiqua", Palatino, serif', body:'"Palatino Linotype", "Book Antiqua", Palatino, serif'},
  formal:{heading:'Baskerville, "Times New Roman", serif', body:'Baskerville, "Times New Roman", serif'},
  compact:{heading:'Tahoma, "Arial Narrow", sans-serif', body:'Tahoma, "Arial Narrow", sans-serif'},
  friendly_round:{heading:'ui-rounded, "SF Pro Rounded", "Arial Rounded MT Bold", "Trebuchet MS", system-ui, sans-serif', body:'ui-rounded, "SF Pro Rounded", "Arial Rounded MT Bold", "Trebuchet MS", system-ui, sans-serif'},
  playful:{heading:'"Comic Sans MS", "Chalkboard SE", "Comic Neue", "Trebuchet MS", ui-rounded, cursive', body:'"Comic Sans MS", "Chalkboard SE", "Comic Neue", "Trebuchet MS", ui-rounded, cursive'}
};
// A new person starts with the normal look (no seasonal theme), burgundy, light or dark as the device says, and the
// last typeface in the list, the playful one that suits children (Hadi, 19 Dec 2026). Choosing "Default" in the list
// still gives the plain app font, and a saved choice is never touched.
const UI_DEFAULTS = Object.freeze({ version:1, style:"family", appearance:"auto", canvas:"rosewood", typography:"playful", decoration:"botanical", motion:"standard", textSize:100 });
const UI_TEXT_SIZE_MIN = 90, UI_TEXT_SIZE_MAX = 125, UI_TEXT_SIZE_STEP = 5;
export const uiColourQuery = matchMedia("(prefers-color-scheme: dark)"), uiMotionQuery = matchMedia("(prefers-reduced-motion: reduce)");
let uiAppliedTokens = [], uiSessionPreference = null;
function normalizeAppearance(value) {
  if (!value || value.version !== 1 || !["family", "plain"].includes(value.style)) return null;
  return { version:1, style:"family", appearance:["light","dark","auto"].includes(value.appearance) ? value.appearance : "auto",
    canvas:value.canvas === "white" ? "white" : "rosewood",
    ...(Object.hasOwn(UI_COLOR_SCHEMES,value.scheme) && value.scheme !== "burgundy" ? {scheme:value.scheme} : {}),
    ...(Object.hasOwn(UI_TYPE_STYLES,value.typography) ? {typography:value.typography} : {}),
    decoration:["none","atmosphere","botanical"].includes(value.decoration) ? value.decoration : "none",
    motion:value.motion === "reduced" ? "reduced" : "standard",
    ...(Object.hasOwn(UI_THEMES,themeNow(value.theme)) ? {theme:themeNow(value.theme)} : {}),
    textSize:[90,95,100,105,110,115,120,125].includes(value.textSize) ? value.textSize : 100 };
}
// Signed out (the sign-in page), the device shows the look of the last person who signed in here, so the page matches
// their theme (Hadi, 4 Dec 2026). Without one, the device's own choice.
function signedOutAppearanceKey() {
  const last = store.get("lastPerson");
  return last && store.get(userAppearanceKey(last)) ? userAppearanceKey(last) : UI_APPEARANCE_KEY;
}
function appearancePreference() {
  if (uiSessionPreference) return { ...uiSessionPreference };
  const key = person ? userAppearanceKey(person.id) : signedOutAppearanceKey();
  let saved, value; try { saved = JSON.parse(store.get(key)); value = normalizeAppearance(saved); } catch { /* retain existing look */ }
  if (value) {
    // Plain is retired. Keep every saved choice, including palette and Family decoration, and migrate only its style.
    if (saved.style !== value.style) store.set(key, JSON.stringify(value));
    return value;
  }
  // One look for everyone, signed in or not: the family board (Hadi, 4 Dec 2026; the old look is gone).
  return { ...UI_DEFAULTS };
}
export function activateUserAppearance(id, previousId = store.get("person")) {
  uiSessionPreference = null;
  if (id != null) {
    const key = userAppearanceKey(id);
    // The old single-device preference belongs to the account that was last active when we upgraded.
    if (!store.get(key) && String(previousId) === String(id)) {
      const legacy = store.get(UI_APPEARANCE_KEY);
      if (legacy) store.set(key, legacy);
    }
  }
  applyLook();
}
function setAppearance(patch, reset = false) {
  const before = appearancePreference();
  const value = normalizeAppearance(reset ? { ...UI_DEFAULTS } : { ...before, ...patch, version:1 });
  if (!value) return;
  uiSessionPreference = value; // still usable for this tab when browser storage is unavailable
  const key = person ? userAppearanceKey(person.id) : UI_APPEARANCE_KEY;
  if (!person) store.set("lastPerson", "");  // a choice made while signed out wins over the last person's look
  store.set(key, JSON.stringify(value));
  applyLook();
  return store.get(key) === JSON.stringify(value);
}
// The arrow in a drop-down list, in the page's soft colour (VD-09): a picture cannot read a colour of the page itself.
const dropArrow = (hex) => `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 8'><path d='M1.5 1.5 6 6l4.5-4.5' fill='none' stroke='${hex}' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'/></svg>`)}")`;
// One quiet page and plain cards (VD-01): the same sums as the iPhone's onPhone() in Appearance.swift, from the person's palette. A theme keeps its own colours.
const mixed = (colour, share, base) => "#" + base.map((part, i) => Math.round(parseInt(colour.slice(1 + 2 * i, 3 + 2 * i), 16) * share + part * 2.55 * (1 - share)).toString(16).padStart(2, "0")).join("").toUpperCase();
export function calmColours(colors, dark, white = false) {
  const { brand } = colors;
  if (dark) return { ...colors, bg:mixed(brand, .05, [0, 0, 0]), card:mixed(brand, .07, [11, 11, 11.8]) };
  return white ? { ...colors, bg:"#FFFFFF", card:mixed(brand, .03, [96.5, 96.1, 96.5]) } : { ...colors, bg:mixed(brand, .045, [95.7, 95.3, 95.7]), card:"#FFFFFF" };
}
// Where you are (Hadi, 26 Dec 2026: one highlight colour in two strengths). The soft one is worked out here from the palette or theme, by day and by
// night: a tint of its colour on the card (by night of its deep colour, or the pale one turns it grey), and the colour itself for the words and the edge, made firmer until it can be read (4.5 and 3 to 1).
const rgbOf = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
const tint = (colour, base, share) => "#" + rgbOf(colour).map((v, i) => Math.round(v * share + rgbOf(base)[i] * (1 - share)).toString(16).padStart(2, "0")).join("");
const lightOf = (hex) => rgbOf(hex).reduce((sum, v, i) => sum + [.2126, .7152, .0722][i] * (v / 255 <= .03928 ? v / 255 / 12.92 : ((v / 255 + .055) / 1.055) ** 2.4), 0);
const apart = (a, b) => { const [low, high] = [lightOf(a), lightOf(b)].sort((x, y) => x - y); return (high + .05) / (low + .05); };
function hereColours({ brand, card, ink }, deep, dark) {
  const face = dark ? tint(deep, card, .5) : tint(brand, card, .16);
  const firm = (least, ...grounds) => { let tone = brand; for (let i = 0; i < 12 && grounds.some((g) => apart(tone, g) < least); i += 1) tone = tint(ink, tone, .15); return tone; };
  return { "--here-face":face, "--here-ink":firm(4.6, face), "--here-edge":firm(3.1, face, card) };
}
export function applyAppearance() {
  const root = document.documentElement;
  uiAppliedTokens.forEach((key) => root.style.removeProperty(key)); uiAppliedTokens = [];
  const preference = appearancePreference();
  if (preference?.motion === "reduced" || uiMotionQuery.matches) stopRoutineCelebration();
  const preferenceKey = person ? userAppearanceKey(person.id) : UI_APPEARANCE_KEY;
  if (store.get(preferenceKey) === null) store.set(preferenceKey, JSON.stringify(preference));
  const theme = UI_THEMES[preference.theme] || null;  // a seasonal theme fixes the colours, one set for the day and one for the night
  const style = UI_STYLES[preference.style], dark = preference.appearance === "dark" || (preference.appearance === "auto" && uiColourQuery.matches);
  const white = !theme && !dark && preference.canvas === "white";
  const mode = dark ? "dark" : "light", scheme = preference.scheme || "burgundy";
  const colors = theme ? theme[dark ? "dark" : "colors"] : UI_COLOR_SCHEMES[scheme][mode] || style[mode];
  const palette = theme ? colors : calmColours(colors, dark, white);
  const fonts = UI_TYPE_STYLES[preference.typography || (style.serif ? "classic" : "sans")];
  root.dataset.mode = dark ? "dark" : "light";
  root.dataset.uiStyle = preference.style;
  root.dataset.uiScheme = theme ? preference.theme : scheme;  // a theme's own colours, not a palette's tints
  root.dataset.uiCanvas = white ? "white" : "default";
  root.dataset.uiDecoration = theme || white ? "none" : preference.decoration;
  if (theme) root.dataset.uiTheme = preference.theme; else delete root.dataset.uiTheme;
  root.dataset.uiMotion = preference.motion === "reduced" || uiMotionQuery.matches ? "reduced" : "standard";
  const tokens = { "--bg":palette.bg, "--card":palette.card, "--ink":palette.ink, "--soft":palette.soft, "--line":palette.line,
    "--brand":palette.brand, "--brand-ink":palette.foreground, "--brand-2":palette.brand, "--brand-deep":theme ? theme.colors.brand : UI_COLOR_SCHEMES[scheme].light.brand, "--ui-radius":`${style.radius}px`,
    "--soft-plain":palette.soft, "--chev":dropArrow(palette.soft), "--ui-heading-font":fonts.heading, "--ui-body-font":fonts.body,
    "--wash-a":palette.bg, "--wash-b":palette.bg, "--wash-c":palette.card, "--glass":palette.card, "--glass-line":palette.line,
    "--series-1":palette.brand, "--series-2":dark ? "#BDD09F" : "#52643B",
    "--ok":dark ? "#ABD4A5" : "#356345", "--warn":dark ? "#F0CB8F" : "#7A5200", "--warn-bg":dark ? "#49351F" : "#FFF0D5",
    "--bad":dark ? "#FFB6A8" : "#A12D2D", "--bad-bg":dark ? "#4C2727" : "#FCE9E4",
    "--c-home":palette.brand, "--c-stock":dark ? "#F0BA8A" : "#8B4B1E", "--c-shop":dark ? "#E7ADB9" : "#84364B",
    "--c-calendar":palette.brand, "--c-routines":dark ? "#C9CC9F" : "#5B6238", "--c-kids":dark ? "#F0C09E" : "#85472F",
    "--c-bins":dark ? "#E8CB91" : "#755814", "--c-stats":dark ? "#D2BCAC" : "#705546", "--c-receipts":dark ? "#BBD0A5" : "#4C633C",
    "--c-contracts":dark ? "#DDBA9C" : "#805331", "--c-prices":dark ? "#BBD0A5" : "#4C633C" };
  Object.assign(tokens, hereColours(palette, tokens["--brand-deep"], dark));
  tokens["--ui-text-scale"] = String((preference.textSize ?? 100) / 100);
  tokens["--ui-on-board"] = theme && !dark ? theme.onBoard : palette.ink;  // text that sits straight on the page background
  Object.entries(tokens).forEach(([key,value]) => { root.style.setProperty(key,value); uiAppliedTokens.push(key); });
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", palette.bg);
  document.querySelector('link[rel="icon"]')?.setAttribute("href", "data:image/svg+xml," + encodeURIComponent(logoSvg((UI_COLOR_SCHEMES[scheme].light || style.light).brand)));
  document.querySelector('link[rel="apple-touch-icon"]')?.setAttribute("href", `icons/${style.accent}/180.png`);
  document.querySelector('link[rel="manifest"]')?.setAttribute("href", `manifest/${style.accent}.webmanifest`);
  themeMotion(theme ? preference.theme : null, dark);
  const canvasSelect=document.querySelector('[data-appearance-control="canvas"]');
  const canvasDisabled=preference.appearance === "dark" || (preference.appearance === "auto" && dark);
  if(canvasSelect) canvasSelect.disabled=canvasDisabled;
  document.querySelectorAll?.('[data-appearance-control^="canvas-"]').forEach((choice)=>{choice.disabled=canvasDisabled;});
}
export function appearanceCard() {
  const card = el("section", { class:"card appearance-card" });
  const draw = () => {
    const current = appearancePreference();
    const themeOn = Boolean(UI_THEMES[current.theme]);  // a seasonal theme sets these itself
    const themeLocked = (key) => themeOn && ["canvas","decoration","scheme"].includes(key);
    // A menu applies its choice where it stands. Redrawing the whole card threw the menu away and built a new one, so
    // every choice made it vanish and come back (Hadi, 19 Dec 2026); the look itself, and the one control that depends
    // on another (White is off in dark mode), are updated by applyLook.
    const change = (patch, reset = false, inPlace = false) => {
      if (inPlace) { const saved = setAppearance(patch); toast(t(saved ? "saved_auto" : "ui_saved_session")); return; }
      const active = document.activeElement;
      const control = card.contains(active) && active.dataset.appearanceControl;
      const saved = setAppearance(patch, reset); toast(t(saved ? "saved_auto" : "ui_saved_session")); draw();
      if (control) card.querySelector(`[data-appearance-control="${control}"]`)?.focus({preventScroll:true});
      if (reset) drawChrome();
    };
    const explain = (key) => infoTip(t("ui_" + key), () => [el("p", {class:"small"},t("ui_appearance_info_" + key))]);
    const settingLabel = (key) => {
      const label = explain(key);
      label.classList.add("appearance-setting-name", "appearance-setting-label");
      label.prepend(el("span", {class:"appearance-setting-label-text"}, t("ui_" + key)));
      return label;
    };
    const setting = (key, options, fallback = null) => {
      const darkNow=current.appearance === "dark" || (current.appearance === "auto" && uiColourQuery.matches);
      const selected=current[key] === "none" && key === "decoration" ? "atmosphere" : current[key] ?? fallback;
      return el("div",{class:"appearance-setting"},
        settingLabel(key),
        el("select", { disabled:(key === "canvas" && darkNow) || themeLocked(key), "aria-label":t("ui_"+key), "data-appearance-control":key,
          onchange:(e) => change({ [key]:e.target.value }, false, true) }, ...options.map((value) => el("option", { value, selected:selected === value }, t("ui_" + key + "_" + value)))));
    };
    const textSize = current.textSize ?? 100;
    const adjustTextSize = (delta) => change({textSize:Math.max(UI_TEXT_SIZE_MIN,Math.min(UI_TEXT_SIZE_MAX,textSize+delta))});
    const textSizeSetting = el("div",{class:"appearance-setting appearance-text-size-setting"},
      settingLabel("text_size"),
      el("div",{class:"appearance-text-size-controls"},
        el("button",{type:"button",class:"secondary mini",disabled:textSize<=UI_TEXT_SIZE_MIN,"aria-label":t("ui_text_size_decrease"),title:t("ui_text_size_decrease"),"data-appearance-control":"text-size-down",onclick:()=>adjustTextSize(-UI_TEXT_SIZE_STEP)},"−"),
        el("output",{class:"appearance-text-size-value","aria-live":"polite","aria-label":t("ui_text_size")},`${textSize}%`),
        el("button",{type:"button",class:"secondary mini",disabled:textSize>=UI_TEXT_SIZE_MAX,"aria-label":t("ui_text_size_increase"),title:t("ui_text_size_increase"),"data-appearance-control":"text-size-up",onclick:()=>adjustTextSize(UI_TEXT_SIZE_STEP)},"+")));
    const themeChoice = (name) => el("button", { type:"button", class:"appearance-theme" + (name ? " appearance-theme-" + name : ""),
      "aria-pressed":String((current.theme || "") === (name || "")), "data-appearance-control":"theme-" + (name || "none"), disabled:false,
      onclick:() => change({ theme:name || undefined }) },
      el("span", { class:"appearance-theme-preview", "aria-hidden":"true" }), el("span", {}, t("ui_theme_" + (name || "none"))));
    card.replaceChildren(el("div",{class:"appearance-card-heading"},el("h3", {}, t("ui_appearance")),explain("appearance")),
      el("section", { class:"appearance-theme-section", "aria-labelledby":"appearance-theme-heading" },
        el("div",{class:"appearance-setting-title"},el("h4", { id:"appearance-theme-heading" }, t("ui_theme")),explain("theme")),
        el("div", { class:"appearance-theme-grid", role:"group", "aria-label":t("ui_theme") }, themeChoice(null), ...Object.keys(UI_THEMES).map(themeChoice)),
        themeOn && el("p", { class:"small appearance-theme-note" }, t("ui_theme_locked", { t:t("ui_theme_" + current.theme) }))),
      el("section", { class:"appearance-palette-section", "aria-labelledby":"appearance-palette-heading" },
        el("div",{class:"appearance-setting-title"},el("h4", { id:"appearance-palette-heading" }, t("ui_scheme")),explain("scheme")),
        el("div", { class:"appearance-palette-grid", role:"group", "aria-label":t("ui_scheme") }, ...UI_PALETTE_NAMES.map((name) => {
          const palette = UI_COLOR_SCHEMES[name];
          const preview = (mode) => el("span", { class:"appearance-palette-mode", "aria-hidden":"true" },
            ...["bg","card","brand"].map((part) => calmColours(palette[mode], mode === "dark")[part]).map((colour) => el("span", { style:`background:${colour}` })));
          return el("button", { type:"button", class:"appearance-palette", disabled:themeOn, "aria-pressed":String(!themeOn && (current.scheme || "burgundy") === name),
            "aria-label":t("ui_palette_option", { name:t("ui_scheme_" + name) }), "data-appearance-control":"scheme-" + name,
            onclick:() => change({ scheme:name }) }, el("span", { class:"appearance-palette-previews" }, preview("light"), preview("dark")),
            el("span", {}, t("ui_scheme_" + name)));
        }))),
      el("div", { class:"appearance-fields" }, setting("appearance", ["light","dark","auto"]),
        setting("canvas", ["rosewood","white"]),
        setting("typography",["default",...Object.keys(UI_TYPE_STYLES)],"default"),
        setting("decoration", ["atmosphere","botanical"]), setting("motion", ["standard","reduced"]),textSizeSetting),
      el("div",{class:"appearance-reset-actions"},
        el("button",{type:"button",class:"secondary","data-appearance-control":"text-size-default",disabled:textSize===100,onclick:()=>change({textSize:100})},t("ui_text_size_reset")),
        el("button", { type:"button", class:"secondary", "data-appearance-control":"reset", onclick:() => change({},true) }, t("ui_reset"))));
  };
  draw(); return card;
}
uiColourQuery.addEventListener("change", () => applyLook());
uiMotionQuery.addEventListener("change", () => applyLook());
window.addEventListener("storage", (event) => { if ([UI_APPEARANCE_KEY,userAppearanceKey(person?.id),"theme","mode"].includes(event.key) || event.key === null) { uiSessionPreference = null; applyLook(); } });
