// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// The line to call the emergency number while Ask Yusri still thinks: after 5 seconds, only where it belongs, gone with the answer.
"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { WEB, node } = require("./drawn.cjs");
const { plain } = require("./sources.cjs");

const home = plain(fs.readFileSync(path.join(WEB, "pages/home.js"), "utf8")), cut = (a, b) => home.slice(home.indexOf(a), home.indexOf(b, home.indexOf(a)));
const settled = () => new Promise((r) => setImmediate(r));
function page({ line = "LINE", ok = true, slow = 0, stays } = {}) {
  const box = node("div", {}), sent = [], timers = []; let now = 1000, give, fail;
  const ctx = vm.createContext({ el: node, t: (k) => k, icon: () => node("i", {}), lang: "de", person: { id: 4 }, askDraft: { text: "" }, newAskId: () => "id" + Math.random(), problem() {}, api: async () => [], setPeople() {}, loadCategories() {}, drawAnswer: (b, r) => b.append(r.text),
    document: { querySelector: (q) => (q.includes(".ask-answer") ? box : null) }, Date: { now: () => now }, setTimeout: (run, ms) => { timers.push([run, ms]); }, askOnce: () => new Promise((a, b) => { give = a; fail = b; }),
    fetch: async (url, o) => { sent.push([url, o]); now += slow; if (ok === null) throw new Error("no connection"); return { ok, json: async () => ({ line, stays }) }; } });
  vm.runInContext("let asked = null;" + cut("const LINE_AFTER", "// Asks and keeps the question") + cut("async function askAndShow(", "function drawAnswer(") + ";Object.assign(globalThis, { askAndShow });", ctx);
  return { ctx, box, sent, timers, answer: (r) => give(r), refuse: () => fail(new Error("other")), line: () => box.one("ask-line") };
}

test("no answer after 5 seconds: the line stands beside Thinking, and goes when the answer comes", async () => {
  const p = page({ slow: 300 }); const done = p.ctx.askAndShow("Mia bewegt sich nicht mehr"); await settled();
  const [url, o] = p.sent[0]; assert.equal(url, "/api/ask/line"); assert.equal(o.method, "POST"); assert.deepEqual(JSON.parse(o.body), { text: "Mia bewegt sich nicht mehr", language: "de", person_id: 4 });
  assert.equal(p.line(), undefined, "not at once"); assert.equal(p.timers[0][1], 4700, "5 seconds from sending");
  p.timers[0][0](); assert.equal(p.line().words, "LINE"); assert.equal(p.line().attrs.role, "alert"); assert.match(p.box.words, /ask_wait/, "Thinking goes on");
  p.answer({ text: "ANSWER", proposals: [] }); await done; assert.equal(p.line(), undefined); assert.match(p.box.words, /ANSWER/);
});

test("the question before goes along, so \"What now?\" behind an emergency gets the line too", async () => {
  const p = page(); let done = p.ctx.askAndShow("Emil has fallen down the stairs"); await settled(); assert.equal("follows" in JSON.parse(p.sent[0][1].body), false);
  p.answer({ text: "ANSWER", proposals: [] }); await done; p.ctx.askAndShow("What now?"); await settled();
  assert.match(JSON.parse(p.sent[1][1].body).follows, /^id/);
});

test("an answer within 5 seconds, a newer question or an error: no line afterwards", async () => {
  let p = page(); let done = p.ctx.askAndShow("Mia bewegt sich nicht mehr"); await settled(); p.answer({ text: "ANSWER", proposals: [] }); await done; p.timers[0][0](); assert.equal(p.line(), undefined);
  p = page(); p.ctx.askAndShow("Mia bewegt sich nicht mehr"); await settled(); p.ctx.askAndShow("Was gibt es?"); await settled(); p.timers[0][0](); assert.equal(p.line(), undefined);
  p = page(); done = p.ctx.askAndShow("Mia bewegt sich nicht mehr"); await settled(); p.refuse(); await done; p.timers[0][0](); assert.equal(p.line(), undefined);
});

test("a sentence it does not belong to, a refusal, no connection and a page's own help get none", async () => {
  for (const how of [{ line: null }, { ok: false }, { ok: null }]) { const p = page(how); p.ctx.askAndShow("Milch kaufen"); await settled(); assert.equal(p.timers.length, 0); }
  const p = page(); p.ctx.askAndShow("Wie sichere ich alles?", "backup"); await settled(); assert.equal(p.sent.length, 0);
});

test("behind a call for help the line stands at once, and a lost connection brings the call back", async () => {
  const p = page({ slow: 300, stays: true }); let done = p.ctx.askAndShow("Grandpa collapsed"); await settled();
  p.answer({ text: "CALL", rows: [], proposals: [], call: true }); await done;
  done = p.ctx.askAndShow("Is he cold?"); await settled(); assert.equal(p.timers.at(-1)[1], 0, "no waiting");
  p.timers.at(-1)[0](); assert.equal(p.line().words, "LINE");
  p.refuse(); await done; assert.match(p.box.words, /CALL/, "the call is there again"); assert.equal(p.ctx.askDraft.text, "Is he cold?");
});

test("an answer about something else, given while a call counts on, comes back too: the next question still leads to the call", async () => {
  const p = page(); let done = p.ctx.askAndShow("Do we have milk?"); await settled(); p.answer({ text: "MILK", rows: [], proposals: [], after_call: true }); await done;
  done = p.ctx.askAndShow("What should I do?"); await settled(); p.refuse(); await done; assert.match(p.box.words, /MILK/);
});

test("any other answer goes when the next question fails", async () => {
  const p = page({ line: null }); let done = p.ctx.askAndShow("Was gibt es?"); await settled(); p.answer({ text: "ANSWER", rows: [], proposals: [] }); await done;
  done = p.ctx.askAndShow("Und morgen?"); await settled(); p.refuse(); await done; assert.doesNotMatch(p.box.words, /ANSWER/);
});
