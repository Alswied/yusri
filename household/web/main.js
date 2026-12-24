// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The one file index.html loads. Each page file says for itself which names it takes from which other file (import),
// instead of every file sharing one scope and hoping the order in index.html is right (T-7).
// The order below is the order the scripts used to be listed in; what really decides it now is what each file
// imports. A page is here for the side it leaves behind - the listeners it sets up - not for a name.
import "./i18n/en.js";
import "./i18n/de.js";
import "./i18n/fr.js";
import "./i18n/es.js";
import "./i18n/ar.js";
import "./core.js";
import "./time-picker.js";
import "./date-picker.js";
import "./celebration.js";
import "./appearance.js";
import "./theme-motion.js";
import "./chrome.js";
import "./unsaved.js";
import "./pages/names.js";
import "./pages/home.js";
import "./pages/scan.js";
import "./pages/stock.js";
import "./pages/shop.js";
import "./pages/calendar.js";
import "./schedule-ui.js";
import "./pages/charts.js";
import "./pages/routines.js";
import "./pages/stats.js";
import "./pages/purchases.js";
import "./pages/models.js";
import "./pages/settings.js";
import "./pages/market.js";
import "./pages/data.js";
import "./pages/training.js";
import "./pages/kids.js";
import "./pages/waste.js";
import "./pages/contracts.js";
import "./pages/imports.js";
import "./pages/online.js";
import "./pages/extras.js";
import "./pages/photos.js";
import "./screensaver.js";
import { boot } from "./start.js";

// Everything above is loaded; now the page is drawn.
boot();
