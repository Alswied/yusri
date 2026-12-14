// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Stock translation shows, beside each product's two names, how it was printed on receipts (Hadi, 10 Dec 2026),
// read from its own route, with an ⓘ that says where a misreading is corrected; a name that is only a receipt's text
// names the product it belongs to; Not used counts only products' names.
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const page = fs.readFileSync(path.join(WEB, "pages", "names.js"), "utf8");

test("the page reads what each name reaches from its own route", () => {
  assert.match(page, /api\("\/api\/names\/links"\)/);
});

test("each product shows On the receipt with its info, and the receipt text names its product", () => {
  assert.match(page, /infoTip\(t\("on_receipt"\), \(\) => \["names_printed_what", "names_printed_fix"\]/);
  // No "receipt text of" hint any more (Hadi, 11 Dec 2026): it named the product translated, beside the receipt's own text.
  assert.doesNotMatch(page, /names_receipt_of/);
  // A receipt text is shown as printed, never through shown() (which translates), and can be corrected in place.
  assert.match(page, /el\("textarea", \{ class: "printed", rows: 1, maxlength: 200,[^}]*value: p,/);
  assert.match(page, /putJson\("\/api\/names\/printed", \{ old: p, new: v \}\)/);
  assert.match(page, /if \(!v \|\| v === p\) \{ e\.target\.value = p; return; \}/, "an emptied or unchanged text is put back, never sent");
  assert.match(page, /namesFilter === "unused" \? r\.kind === "product" && !r\.used/);
});

test("one header names the columns and stays on top; rows repeat no label (Hadi, 11 Dec 2026)", () => {
  assert.match(page, /el\("div", \{ class: "names-grid names-head"/);
  assert.match(page, /t\("names_col_receipt"\)/);
  assert.doesNotMatch(page, /el\("label", \{\}, label/, "a row must not repeat the column names");
  assert.match(page, /"aria-label": label/, "each box still says which language it is");
  assert.match(page, /"aria-label": t\("names_printed_none"\) \}, "–"\)/, "no receipt text is a dash, not a sentence in every row");
  const css = fs.readFileSync(path.join(WEB, "style.css"), "utf8");
  assert.match(css, /\.names-head \{ position:sticky; top:var\(--names-top, 56px\);/);
  assert.match(page, /\["sticky", "fixed"\]\.includes\(getComputedStyle\(top\)\.position\)/, "the header sits at the very top when the top bar scrolls away");
});

test("its words exist in English and German", () => {
  for (const file of ["en.js", "de.js"]) {
    const text = fs.readFileSync(path.join(WEB, "i18n", file), "utf8");
    for (const key of ["names_f_unused", "err_text_taken", "names_printed_none", "names_printed_what", "names_printed_fix", "leg_names_unused", "leg_names_printed", "names_col_receipt"]) assert.match(text, new RegExp(`\\b${key}:"`), `${key} in ${file}`);
  }
});
