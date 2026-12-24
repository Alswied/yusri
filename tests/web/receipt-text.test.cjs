// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// On the receipt (Hadi, 10 Dec 2026): every line on the receipt check shows the text as the AI read it, with an ⓘ
// that says what it is for and a pencil to correct a misreading. The AI's reading goes along as read_as only when a
// person changed it, and every text it uses exists in both languages.
"use strict";
const test = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");

const WEB = path.join(__dirname, "..", "..", "household", "web");
const scan = fs.readFileSync(path.join(WEB, "pages", "scan.js"), "utf8");

test("each line starts with the receipt text, its info and its pencil", () => {
  const body = scan.slice(scan.indexOf("function receiptText"), scan.indexOf("function lineParts"));
  assert.match(body, /readonly: true/);
  assert.match(body, /infoTip\(t\("on_receipt"\)/);
  assert.match(body, /icon\("edit"\)/);
  assert.match(body, /maxlength: 200/);
  assert.match(scan.slice(scan.indexOf("function lineParts")), /^\s*receiptText\(l\),/m);
});

test("the AI's reading is sent only when a person changed it", () => {
  assert.match(scan, /read_as: l\.read_as && l\.read_as !== l\.raw_name \? l\.read_as : null/);
});

test("its words exist in English and German", () => {
  for (const file of ["en.js", "de.js"]) {
    const text = fs.readFileSync(path.join(WEB, "i18n", file), "utf8");
    for (const key of ["on_receipt", "on_receipt_edit", "on_receipt_none", "on_receipt_what", "on_receipt_fix"]) assert.match(text, new RegExp(`\\b${key}:"`), `${key} in ${file}`);
  }
});

test("a line with several doubts shows every one of them", () => {
  const list = scan.match(/\[l\.doubt\.line && [\s\S]*?\.filter\(Boolean\)\.join\(" "\)/)[0];
  const says = new Function("l", "t", "money", `return ${list};`);
  const t = (key) => key, money = (n) => String(n);
  assert.equal(says({ doubt: { total: true, price_cents: 510 } }, t, money), "doubt_total doubt_price");
  assert.equal(says({ doubt: { total: true, line: true } }, t, money), "doubt_line doubt_total");
  assert.equal(says({ doubt: { quantity: 1 } }, t, money), "doubt_quantity");
  assert.equal(says({ doubt: { one_article: 249 } }, t, money), "doubt_one_article");
  for (const lang of ["en", "de", "fr", "es", "ar"]) {
    const words = fs.readFileSync(path.join(WEB, "i18n", `${lang}.js`), "utf8").match(/doubt_one_article:"([^"]+)"/);
    assert.ok(words && words[1].includes("{p}"), lang);
  }
});
