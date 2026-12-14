// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { plain } = require("./sources.cjs");
const vm = require("node:vm");
const context = vm.createContext({});
vm.runInContext(plain(fs.readFileSync(path.join(__dirname, "../../household/web/time-picker.js"), "utf8")), context);

test("the two hour rings cover the full 24-hour day", () => {
  for (let n = 0; n < 24; n++) {
    const angle = n * Math.PI / 6;
    const radius = n === 0 || n >= 13 ? 25 : 40;
    assert.equal(context.clockValueAt(Math.sin(angle) * radius, -Math.cos(angle) * radius, "hour"), n);
  }
});

test("each minute is reachable and the dial wraps at the top", () => {
  for (let n = 0; n < 60; n++) {
    const angle = n * Math.PI / 30;
    assert.equal(context.clockValueAt(Math.sin(angle) * 40, -Math.cos(angle) * 40, "minute"), n);
  }
  assert.equal(context.clockValueAt(-1, -40, "minute"), 0);
  assert.equal(context.clockValueAt(-4, -40, "minute"), 59);
});
