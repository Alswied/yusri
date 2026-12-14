// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { plain } = require("./sources.cjs");
const vm = require("node:vm");

const context = vm.createContext({
  entryIds: (task) => task.people || [],
  icon: (name) => name,
  el: (tag, attrs, ...children) => ({tag, attrs, children:children.flat().filter(Boolean)}),
  t: (key, values) => ({key, ...values})
});
const source = plain(fs.readFileSync(path.join(__dirname, "../../household/web/schedule-ui.js"), "utf8"));
vm.runInContext(source, context);
const { familyTaskTotals } = context;

test("Family progress counts actual tasks once and applies the selected assignee", () => {
  const days = [
    {tasks:[{people:[1, 2]}, {people:[1], later:true}, {}], done:[{people:[1, 2]}]},
    {tasks:[{people:[2]}]}
  ];
  assert.equal(familyTaskTotals(days).total, 4);
  assert.equal(familyTaskTotals(days).completed, 1);
  assert.equal(familyTaskTotals(days, 1).total, 2);
  assert.equal(familyTaskTotals(days, 2).total, 3);
});

test("reward milestones show the next two thresholds and retain the nearest reached goal", () => {
  const rewards = [{id:1, stars:3, name:"Read"}, {id:2, stars:4, name:"Park"}, {id:3, stars:7, name:"Film"}];
  const milestones = (stars) => Array.from(context.familyRewardMilestones({stars, rewards}), (reward) => reward.stars);
  assert.deepEqual(milestones(0), [3,4]);
  assert.deepEqual(milestones(3), [4,7]);
  assert.deepEqual(milestones(4), [4,7]);
  assert.deepEqual(milestones(7), [4,7]);
});

test("Family calendar uses day columns and has no hour-grid controls", () => {
  assert.match(source, /class:"ui-week-day-column"/);
  assert.match(source, /class:"card ui-day-person-column"/);
  const calendar = plain(fs.readFileSync(path.join(__dirname, "../../household/web/pages/calendar.js"), "utf8"));
  assert.doesNotMatch(source + calendar, /familyTimeGrid|familyHourSlots|ui_expand_hours|ui-calendar-hours/);
  assert.doesNotMatch(calendar, /familyLittleWins/);
});

test("Little wins includes only profiles with an assigned, current star-awarding routine", () => {
  const members = [1,2,3].map((id) => ({id, child:true, name:`Demo ${id}`}));
  const routines = [
    {person_id:1, stars:0},
    {person_id:2, stars:1, name:"Reading"},
    {person_id:2, stars:0},
    {person_id:3, stars:3, ends_on:"2026-11-29"},
    {person_id:null, stars:4}
  ];
  const balances = [{person_id:1, stars:10}, {person_id:2, stars:0}];
  const eligible = context.familyStarMembers(members, routines, balances, "2026-11-30");
  assert.equal(eligible.length, 1);
  assert.equal(eligible[0].member.id, 2);
  assert.equal(eligible[0].eligible.length, 1);
  assert.equal(eligible[0].balance.stars, 0);
  assert.equal(context.familyLittleWins([]), null);
  const adults = context.familyStarMembers([{id:4, name:"Grown-up", child:false}], [{person_id:4, stars:1}], [], "2026-11-30");
  assert.deepEqual(adults, []);
});

test("Home order keeps sections separate and appends newly available cards", () => {
  const homeSource = plain(fs.readFileSync(path.join(__dirname, "../../household/web/pages/home.js"), "utf8"));
  const home = vm.createContext({matchMedia:() => ({})});
  vm.runInContext(homeSource, home);
  assert.deepEqual(Array.from(home.homeSectionOrder("summary", {
    summary:["running", "wins", "running", "tasks"]
  })), ["running", "tasks", "bins"]);
  assert.deepEqual(Array.from(home.homeSectionOrder("today", {
    today:["wins", "next_up", "overdue"]
  })), ["wins", "overdue", "agenda", "stickers", "task_list", "routine_columns"]);
});

test("every account has the same Home layout; a child only has less access", () => {
  const homeSource = plain(fs.readFileSync(path.join(__dirname, "../../household/web/pages/home.js"), "utf8"));
  const schedule = plain(fs.readFileSync(path.join(__dirname, "../../household/web/schedule-ui.js"), "utf8"));
  assert.doesNotMatch(homeSource + schedule, /familyBoardOn\(\) && !kid\?\.on/, "kids' mode never turns the family board off");
  assert.doesNotMatch(homeSource, /const rest = kid\?\.on \?/, "a child's Home has the same cards, each by its own access");
  assert.match(schedule, /const ask = childMay\("ask","on"\) && askBox\(true\);/, "Ask floats for a child too");
  assert.match(homeSource, /if \(!nextPage\) setNextPage\("home"\);/, "Home keeps its name and ⓘ for every account");
  assert.match(homeSource, /homeItem\("stickers", kid\?\.on && homeCardOn\("stickers"\) && stickersCard\(kid, viewScan\)\)/);
});

// Hadi, 11 Dec 2026: a child with no timed appointment saw a bare Next card with no icon and no picture.
test("Next card keeps its hero frame, icon and picture when nothing is coming up", () => {
  for (const [info, message] of [[{today:"2026-12-11", event:null}, "ui_next_empty"], [null, "ui_schedule_unavailable"]]) {
    const card = context.nextUpCard(info);
    assert.match(card.attrs.class, /\bui-family-hero\b/, "the theme picture hangs on .ui-family-hero");
    assert.match(card.attrs.class, /\bui-next-up\b/);
    const frame = card.children[0];
    assert.equal(frame.tag, "div", "nothing to open, so no button");
    assert.equal(frame.children[0].children[0], "calendar");
    const copy = frame.children[1].children;
    assert.equal(copy[0].children[0].key, "ui_next_up");
    assert.equal(copy[1].children[0].key, message);
  }
});
