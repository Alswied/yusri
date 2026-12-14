// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { plain } = require("./sources.cjs");
const vm = require("node:vm");
const web = (...bits) => path.join(__dirname, "../../household/web", ...bits);
const context = vm.createContext({});
vm.runInContext(plain(fs.readFileSync(web("date-picker.js"), "utf8")), context);
// The page's own names are read the way the browser reads them, from inside the same scope: a top-level const in a
// plain script is not a property of the window object.
const of = (name) => vm.runInContext(name, context);
const dateDays = of("dateDays"), dateJoin = of("dateJoin"), dateSplit = of("dateSplit");
const dateLimit = of("dateLimit"), dateYears = of("dateYears"), DATE_ROW = of("DATE_ROW");

test("every month gets its real length, February included, leap years and all", () => {
  const lengths = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  lengths.forEach((days, i) => assert.equal(dateDays(2026, i + 1), days));
  assert.equal(dateDays(2024, 2), 29);   // a leap year
  assert.equal(dateDays(2100, 2), 28);   // a century that is not one
  assert.equal(dateDays(2000, 2), 29);   // a century that is
});

test("a day past the end of the month is pulled back instead of making a date that is not real", () => {
  assert.equal(dateJoin(2026, 2, 31), "2026-02-28");
  assert.equal(dateJoin(2024, 2, 30), "2024-02-29");
  assert.equal(dateJoin(2026, 4, 31), "2026-04-30");
  assert.equal(dateJoin(2026, 12, 9), "2026-12-09");  // single digits keep their nought
});

test("only a real YYYY-MM-DD is read as a date", () => {
  assert.deepEqual({...dateSplit("2026-12-09")}, {year:2026, month:12, day:9});
  for (const bad of ["", null, undefined, "2026-13-01", "2026-00-10", "2026-02-30", "9.12.2026", "2026-12-9", "today"])
    assert.equal(dateSplit(bad), null, `${bad} is not a date`);
});

test("a date is kept inside the box's own earliest and latest day", () => {
  assert.equal(dateLimit("2027-01-01", null, "2026-12-09"), "2026-12-09");
  assert.equal(dateLimit("1990-01-01", "2020-01-01", null), "2020-01-01");
  assert.equal(dateLimit("2026-06-01", "2020-01-01", "2026-12-09"), "2026-06-01");
  assert.equal(dateLimit("2026-06-01", "rubbish", "also rubbish"), "2026-06-01");
});

test("the year wheel always offers the year the box already holds", () => {
  const born = [...dateYears("1948-03-02", null, "2026-12-09")];
  assert.ok(born.includes(1948), "a grandparent's year of birth is on the wheel");
  assert.equal(born.at(-1), 2026, "and it stops at the latest day the box allows");
  const far = [...dateYears("2099-01-01", null, null)];
  assert.ok(far.includes(2099), "a year past the usual end is still offered");
  // A date already saved outside the box's limits must still be on the wheel, or opening the sheet would quietly
  // change it to another day.
  assert.ok([...dateYears("2030-01-01", null, "2026-12-09")].includes(2030), "a year past the latest day is kept");
  assert.ok([...dateYears("1900-01-01", "2020-01-01", null)].includes(1900), "a year before the earliest day is kept");
  const years = [...dateYears("2026-12-09", null, null)];
  assert.deepEqual(years, [...years].sort((a, b) => a - b), "the years run in order");
  assert.equal(new Set(years).size, years.length, "and none is listed twice");
});

test("every date box in the app is Yusri's own: no browser date popup is left anywhere", () => {
  const files = fs.readdirSync(web("pages")).map((f) => web("pages", f))
    .concat([web("core.js"), web("chrome.js"), web("index.html"), web("schedule-ui.js")]);
  let boxes = 0;
  for (const file of files) {
    const text = plain(fs.readFileSync(file, "utf8"));
    // field({type:"date"}) is the right way now - it hands the box to dateField. A raw input is the browser's own.
    const raw = text.match(/el\(\s*"input"\s*,\s*\{[^}]*type:\s*"date"|<input[^>]*type="date"/g) || [];
    assert.deepEqual(raw, [], `${path.basename(file)} still builds a browser date box`);
    boxes += (text.match(/type:\s*"date"/g) || []).length;
  }
  assert.ok(boxes > 20, `every date box goes through field(): found ${boxes}`);
});

test("the sheet's wheel rows and the style sheet agree on one row's height", () => {
  const css = plain(fs.readFileSync(web("style.css"), "utf8"));
  const row = /\.date-wheel li \{[^}]*height:(\d+)px/.exec(css);
  const band = /\.date-band \{[^}]*height:(\d+)px/.exec(css);
  const pad = /\.date-wheel > ul \{[^}]*padding:(\d+)px/.exec(css);
  const tall = /\.date-wheel \{[^}]*height:(\d+)px/.exec(css);
  assert.ok(row && band && pad && tall, "the wheel's sizes are all in the style sheet");
  assert.equal(Number(row[1]), DATE_ROW, "a row is as tall as the code scrolls by");
  assert.equal(Number(band[1]), DATE_ROW, "the band in the middle covers exactly one row");
  assert.equal(Number(pad[1]) * 2 + DATE_ROW, Number(tall[1]),
    "the padding above and below lets the first and last row reach the middle");
});
