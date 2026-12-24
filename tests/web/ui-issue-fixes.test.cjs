// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
const { test } = require("node:test");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const { plain } = require("./sources.cjs");
const vm = require("node:vm");

const web = path.join(__dirname, "../../household/web");
const read = (file) => plain(fs.readFileSync(path.join(web, file), "utf8"));

test("sign-in keeps a compact header and Home back navigation replaces stale content", () => {
  const chrome = read("chrome.js"), css = read("appearance.css");
  assert.match(chrome, /classList\.toggle\("ui-login-header", key === "who"\)/);
  assert.match(chrome, /if \(name === "scan" && shownKey !== "home"\) setHomeGlintOnEntry\(true\);/);
  assert.doesNotMatch(chrome, /homeLoadingCard/);  // taken out in 0.1.168: it showed the wait instead of shortening it
  assert.match(css, /header\.ui-login-header #title[\s\S]*?font:500 calc\(22px \* var\(--ui-text-scale, 1\)\)\/1\.2/);
  assert.match(css,/#view \.login-band \.login-name \{ font-size:calc\(\(28px\)/);
  assert.match(css,/button#who:hover \{ text-decoration:none; \}/);
  assert.match(css,/header\.ui-login-header #back \{ top:0; \}/);
});

test("Home greeting and page title share the readable responsive heading scale", () => {
  const css = read("appearance.css");
  assert.match(css, /\.ui-family-header #title, \.ui-family-home-header #title, \.ui-family-home \.greet-hi\)[\s\S]*?clamp\(calc\(24px \* var\(--ui-text-scale, 1\)\),calc\(2\.4vw \* var\(--ui-text-scale, 1\)\),calc\(34px \* var\(--ui-text-scale, 1\)\)\)\/1\.25/);
  // The playful and modern fonts hang lower than the line-height allows: the clip box needs room for the tails
  // of g, y and j, or "Good evening" loses them (Hadi, 5 Dec 2026).
  assert.match(css, /\.ui-family-home \.greet-hi \{[^}]*margin-bottom:3px; padding-block-end:5px;/);
});

test("Home greets compactly when long account names exceed the header width", () => {
  const home=read("pages/home.js"),schedule=read("schedule-ui.js"),css=read("appearance.css"),en=read("i18n/en.js"),de=read("i18n/de.js");
  const settings=read("pages/settings.js"),chrome=read("chrome.js"),schemas=plain(fs.readFileSync(path.join(__dirname,"../../household/schemas.py"), "utf8"));
  assert.match(home,/data-greeting-full":fullGreeting, "data-greeting-short":shortGreeting/);
  assert.match(schedule,/visibleGreeting\.scrollWidth > visibleGreeting\.clientWidth \+ 1[\s\S]*?dataset\.greetingShort/);
  assert.match(css,/\.ui-family-home \.greet-hi \{[^}]*text-overflow:ellipsis; white-space:nowrap/);
  assert.ok(en.includes('greet_short:"Hi, {name}"')&&de.includes('greet_short:"Hallo, {name}"'));
  assert.match(settings,/maxlength: 40/); assert.match(chrome,/maxlength: 40/);
  assert.match(schemas,/class PersonIn\(BaseModel\):[\s\S]*?name: str = Field\(min_length=1, max_length=40\)/);
  assert.match(schemas,/class PersonEdit\(BaseModel\):[\s\S]*?name: str \| None = Field\(default=None, max_length=40\)/);
});

test("Family typography provides eleven consistent font families and a circular login help control", () => {
  const appearance = read("appearance.js"), css = read("appearance.css");
  const fontStyles = appearance.match(/\w+\s*:\{heading:/g) || [];
  assert.equal(fontStyles.length, 11);
  assert.match(appearance, /"--ui-heading-font":fonts\.heading, "--ui-body-font":fonts\.body/);
  assert.match(css, /#help \{ flex:0 0 44px; width:44px; height:44px; padding:0; border-radius:50%; \}/);
});

test("Home routine board shows per-person columns, hides scrollbar chrome, and expands into a dialog", () => {
  const routines = read("pages/routines.js"), css = read("appearance.css"), home = read("pages/home.js");
  assert.match(home, /routine_columns:pageAllowed\("routines"\)\s*&&\s*family\.length\s*>\s*0/);
  assert.match(routines, /function routineColumnsCard\(list, members, redraw\)/);
  assert.match(routines, /members\.map\(\(member\)\s*=>\s*\(\{member, routines:/);
  assert.doesNotMatch(routines.slice(routines.indexOf("function routineColumnsCard"), routines.indexOf("// Stars and rewards")), /type:"checkbox"/);
  assert.match(css, /\.ui-home-routine-item\.is-done/);
  assert.match(css, /\.ui-home-routine-icon \{ width:clamp\(56px,min\(5\.2vw,calc\(100% - 48px\)\),80px\); min-width:56px; height:auto; aspect-ratio:1/);
  assert.match(css,/\.ui-home-routine-name \{ display:block; min-width:min-content; font-size:calc\(\(14px\) \* var\(--ui-text-scale, 1\)\); line-height:1\.25/);
  assert.doesNotMatch(css,/\.ui-home-routine-name[^}]*-webkit-line-clamp/);
  assert.match(routines,/ui-home-routine-done-mark[\s\S]*?replaceChildren/);
  assert.doesNotMatch(routines,/class:"ui-home-routine-done"/);
  assert.match(css,/\.ui-home-routine-done-mark \{ position:absolute; z-index:1; top:6px; inset-inline-start:6px/);
  assert.match(css,/\.ui-home-routine-item\.is-done \.ui-home-routine-done-mark \{ display:grid; \}/);
  assert.match(css, /\.ui-home-routine-list[^}]*scrollbar-width:none/);
  assert.match(css,/\.ui-home-routine-columns \{ display:flex; width:100%; min-width:0; max-width:100%; gap:9px; overflow-x:auto/);
  // Columns size to what they hold (Hadi, 4 Dec 2026): natural width, shrinking to the longest word or picture, no fixed widths.
  assert.match(css,/\.ui-home-routine-column \{ box-sizing:border-box; flex:1 1 0; width:auto; min-width:min-content;/);  // even split, never below content (Hadi, 4 Dec 2026)
  assert.doesNotMatch(css,/is-compact|ui-home-routine-column \{ flex-basis/);
  assert.match(css,/\.ui-home-routine-icon \{[^}]*min-width:56px/);
  assert.match(css,/\.ui-home-routine-name \{[^}]*overflow-wrap:normal; hyphens:manual/);  // a word is never split
  assert.match(css,/\.ui-home-routine-list \{ display:grid; grid-template-columns:minmax\(min-content,1fr\); align-content:start; min-width:min-content;/);  // the column is as wide as its longest word
  assert.match(css,/\.ui-home-routine-item \{[^}]*min-width:min-content/);
  assert.doesNotMatch(routines,/fitRoutineColumns|routineColumnNeedsRoom/);
  assert.match(routines, /function expandRoutineBoard\(board, trigger\)/);
  assert.match(routines, /if \(board\.classList\.contains\("is-fullscreen"\)\)[\s\S]*?activeDialog\?\.open\) activeDialog\.close\(\)/);
  assert.match(css, /dialog\.ui-routine-full-dialog/);
});

test("Home routines use a compact title and an everyday icon filter beside the account icons", () => {
  const routines = read("pages/routines.js"), en = read("i18n/en.js"), de = read("i18n/de.js"), css = read("appearance.css"), core=read("core.js");
  const home=read("pages/home.js");
  const homeCard=routines.slice(routines.indexOf("function routineColumnsCard"),routines.indexOf("// Stars and rewards"));
  assert.match(homeCard,/ui-section-title"\}, el\("a",\{href:"#routines",class:"ui-home-routine-title"/);
  assert.match(routines,/let homeRoutineSelectedIds = null/);
  assert.match(routines,/homeRoutineShowEveryday = false/);
  assert.match(homeCard,/class:"ui-home-routine-kind-toggle"\+\(homeRoutineShowEveryday\?/);
  assert.match(homeCard,/homeRoutineShowEveryday=!homeRoutineShowEveryday/);
  assert.match(homeCard,/selected\.add\(id\)/);
  assert.match(homeCard,/routineHomeVisible\(routine,homeRoutineShowEveryday\)/);
  assert.match(routines,/function routineHomeVisible\(routine,includeEveryday\) \{ return includeEveryday \|\| routineKind\(routine\) !== "everyday"; \}/);
  assert.match(homeCard,/icon\("sun"\)/);
  assert.doesNotMatch(homeCard,/kindFilter|createElement\("select"/);
  assert.match(core,/sun:/);
  assert.match(home,/routine_columns:pageAllowed[\s\S]*?family\.length\s*>\s*0/);
  assert.doesNotMatch(home,/homeItem\("routines_today"|home-routine-card/);
  assert.match(en, /home_card_routine_columns:"Routines by person"/);
  assert.match(de, /home_card_routine_columns:"Routinen nach Person"/);
  assert.match(en, /ui_expand_routine_card:"Expand routines"/);
  assert.match(de, /ui_expand_routine_card:"Routinen vergrößern"/);
  assert.match(css, /\.ui-home-routine-board\.is-fullscreen \{ display:flex; flex:1 1 auto; width:100%; height:100%; min-height:0; margin:0; overflow:hidden/);
  assert.match(css, /\.ui-home-routine-board\.is-fullscreen \.ui-home-routine-list \{ flex:1 1 auto; min-height:0; max-height:none; overflow-y:auto/);
  assert.match(css,/\.ui-home-routine-board\.is-fullscreen \.ui-home-routine-columns \{ flex:1 1 auto; height:auto; min-height:0; overflow-x:auto; overflow-y:hidden/);
  assert.match(css,/\.ui-home-routine-board\.is-fullscreen \.ui-home-routine-item \{ gap:12px; padding:14px 10px; \}/);  // height follows the content (Hadi, 4 Dec 2026)
  assert.doesNotMatch(css,/\.ui-home-routine-item[^}]*min-height:(250|136|112)px/);
  assert.match(css,/is-fullscreen \.ui-home-routine-list \{[^}]*align-content:start/);
  assert.match(css, /\.ui-home-routine-board\.is-fullscreen \.ui-home-routine-icon \{ width:clamp\(72px,min\(12vw,calc\(100% - 48px\)\),160px\)/);
  assert.match(css,/\.ui-home-routine-board\.is-fullscreen \.ui-home-routine-name \{ font-size:calc\(\(18px\) \* var\(--ui-text-scale, 1\)\); line-height:1\.3; \}/);
  assert.match(css,/\.ui-home-routine-filters \{ display:flex; flex:0 1 auto;[\s\S]*?overflow-x:auto/);
  assert.match(css,/\.ui-home-routine-kind-toggle\.is-selected/);
  assert.match(en,/routine_home_show_everyday:"Show Yusri's routines"/);
  assert.match(de,/routine_home_show_everyday:"Yusris Routinen anzeigen"/);
  assert.match(en,/routine_home_hide_everyday:"Hide Yusri's routines"/);
  assert.match(de,/routine_home_hide_everyday:"Yusris Routinen ausblenden"/);
});

test("routine picker offers every activity to every account and keeps icon color independent", () => {
  const routines = read("pages/routines.js"),en=read("i18n/en.js");
  for (const activity of ["make_bed", "brush_teeth", "wash_face", "get_dressed", "breakfast", "pack_bag", "fill_bottle", "go_to_school", "hang_coat", "snack", "homework", "play_outside", "feed_pet", "tidy_toys", "pajamas", "read", "bedtime"]) assert.match(routines, new RegExp(`activity:"${activity}"`));
  assert.match(routines, /function routinePresetPicker\(members, existing, returnTo=viewRoutines\)/);
  assert.doesNotMatch(routines, /ROUTINE_PRESETS\.filter\(\(preset\)\s*=>\s*preset\.ages/);
  assert.match(routines, /routine_icon_set/);
  assert.match(en, /ui_routine_style_neutral:"Green"/);
  assert.match(en, /ui_routine_style_pink:"Pink"/);
  assert.match(en, /ui_routine_style_blue:"Blue"/);
  assert.match(routines, /key:"clean_bathroom"/);
  assert.match(routines,/\{key:"tidy_home", activity:"tidy_home"\}/);
  assert.match(routines,/\{key:"laundry", activity:"laundry"\}/);
  assert.match(routines,/\{key:"wash_dishes", activity:"wash_dishes"\}/);
  assert.match(routines,/\{key:"clean_bathroom", activity:"clean_bathroom"\}/);
  assert.match(routines, /person_id:member\.id/);
  assert.match(routines, /return[\s\S]*?null;/);
  assert.match(routines, /post\("\/api\/routines"/);
});

test("person routine cards open editing and custom PNGs stay size-limited and separate from presets", () => {
  const routines=read("pages/routines.js"),css=read("appearance.css"),icons=plain(fs.readFileSync(path.join(__dirname,"../../household/routine_icons.py"), "utf8"));
  const item=routines.slice(routines.indexOf('const actions=allowed?['),routines.indexOf('const order=el("div",{class:"ui-routine-person-order"'));
  assert.doesNotMatch(item,/icon\("edit"\)/);
  assert.match(routines,/role:selecting\?"checkbox":allowed\?"button"/);
  assert.match(routines,/else if\(allowed\)routineForm\(routine,\(\)=>viewPersonRoutines\(pid\),\{shortAll:true\}\)/);
  assert.match(routines,/routineForm\(\{name:"",days:"",weeks:"all",person_id:pid,stars:0\},\(\)=>viewPersonRoutines\(pid\),\{shortAll:true\}\)/);
  assert.match(routines,/function routineIconKey\(name\) \{\s*if \(typeof name !== "string"\) return null;/);
  assert.match(routines,/accept:"image\/png,\.png"/);
  assert.match(routines,/file\.size>10\*1024\*1024/);  // a bigger PNG is scaled down by the server
  assert.match(routines,/const locked=!!routineActivity\(r\.name\);[\s\S]*?iconSection\.hidden=locked&&!r\.has_custom_icon/);
  assert.match(icons,/MAX_ICON_BYTES = 312 \* 1024/);
  assert.match(icons,/MAX_ICON_SIDE = 312 /);
  assert.match(icons,/routine_preset_/);
  assert.match(css,/\.ui-routine-custom-icon-preview \{ width:56px; height:56px/);
});

test("routine page filters select one person, toggle everyday activities, and search", () => {
  const routines=read("pages/routines.js"), en=read("i18n/en.js"), de=read("i18n/de.js"), css=read("appearance.css"), core=read("core.js");
  assert.match(routines,/routinePersonFilter=id;viewRoutines\(\)/);
  assert.doesNotMatch(routines,/routinePeopleFilter|selectedPeople\.add\(id\)/);
  assert.match(routines,/routineShowEveryday=!routineShowEveryday;viewRoutines\(\)/);
  assert.match(routines,/routineHomeVisible\(routine,routineShowEveryday\)/);
  assert.match(routines,/routineSearchText=event\.target\.value/);
  assert.match(routines,/routineLabel\(routine\.name\)\.toLocaleLowerCase\(\)\.includes\(routineSearchText/);
  assert.match(routines,/routine_filter_people/);
  assert.match(routines,/routine_home_show_everyday/);
  assert.match(routines,/personShowEveryday\|\|routineKind\(routine\)!=="everyday"/);
  assert.doesNotMatch(routines,/personKinds\.has\(kind\)\?personKinds\.delete\(kind\):personKinds\.add\(kind\)/);
  assert.match(routines,/routine-person-order:\$\{pid\}/);
  assert.match(routines,/moveOwned\(routine,personOrderIndex-1\)/);
  assert.match(routines,/moveOwned\(routine,personOrderIndex\+1\)/);
  assert.match(routines,/routine_move_top/);
  assert.match(routines,/routine_move_bottom/);
  assert.match(routines,/saveRoutineDayOrder\(planned,orderedDay,routineDay,index,0\)/);
  assert.match(routines,/saveRoutineDayOrder\(planned,orderedDay,routineDay,index,orderedDay\.length-1\)/);
  assert.match(core,/top: "M4 5h16/);
  assert.match(core,/bottom: "M4 19h16/);
  assert.match(routines,/allowed&&routineAddRow\(/);
  assert.match(en,/routine_home_show_everyday:"Show Yusri's routines"/);
  assert.match(de,/routine_home_show_everyday:"Yusris Routinen anzeigen"/);
  assert.match(css,/\.ui-routine-filter-bar/);
  assert.match(css,/\.ui-routine-filter-bar \{ display:flex; height:44px; min-height:44px;[^}]*margin-block-end:16px/);
  assert.match(css,/\.ui-routine-filter-people \{ display:flex; box-sizing:border-box; min-width:0; min-height:34px/);
  assert.match(css,/@media \(max-width:600px\) \{\s*\.ui-routine-filter-bar \{ display:grid; height:auto; min-height:0; grid-template-columns/);
  assert.match(css,/\.ui-routine-order-controls \{ display:flex/);
  assert.match(css,/\.ui-routine-person-actions \{[^}]*justify-content:flex-end/);
});

test("person routine pages use centered color icons and an equal-width fixed search and selection toolbar", () => {
  const routines=read("pages/routines.js"),css=read("appearance.css");
  const personPage=routines.slice(routines.indexOf("async function viewPersonRoutines"),routines.indexOf("async function viewRoutine("));
  assert.match(personPage,/class:"ui-routine-style-choice"/);
  assert.match(personPage,/aria-label":t\("ui_routine_style_"\+set\)/);
  assert.match(personPage,/ui-routine-style-choices[\s\S]*?routineAddRow/);
  assert.match(personPage,/const searchBox=el\("input",\{type:"search",class:"ui-routine-search"/);
  assert.doesNotMatch(personPage,/openSearch|routine-search-title/);
  assert.match(personPage,/toolbarRow=el\("div",\{class:"ui-routine-person-toolbar-row"\},selectionActions,kindButtons\)/);
  assert.match(personPage,/disabled:selectedRoutines\.size<2/);
  assert.match(personPage,/setRoutineSelected\(routine\.id,!selectedRoutines\.has\(String\(routine\.id\)\)\)/);
  assert.match(personPage,/onchange:\(event\)=>setRoutineSelected\(routine\.id,event\.target\.checked\)/);
  assert.match(css,/html\[data-ui-style\] \.ui-routine-style-choice \{ display:grid;[^}]*place-items:center;[^}]*border-radius:50%/);
  assert.match(css,/\.ui-routine-person-toolbar \{ display:flex; flex-wrap:wrap;[^}]*justify-content:space-between/);
  assert.match(css,/\.ui-routine-person-toolbar-row \{ display:grid; grid-template-columns:repeat\(3,minmax\(0,1fr\)\)/);
  assert.match(css,/\.ui-routine-kind-short \{ display:none/);
  assert.match(css,/\.ui-routine-person-routines \{ position:relative; display:grid; gap:8px; margin-block-start:8px/);
  assert.match(css,/@media \(max-width:999px\) \{\s*html\[data-ui-style\] header\.ui-family-header #title \{ flex:1 1 0; min-width:0; align-self:center; margin-inline:0; text-align:start/);
});

test("routine artwork uses isolated transparent WebP pictures and readable icon-led activity tiles", () => {
  const routines=read("pages/routines.js"),css=read("appearance.css");
  assert.match(routines,/src:`routine-icons\/\$\{iconSet\}\/\$\{activity\}_\$\{color\}\.webp`/);
  assert.match(routines,/new Set\(ROUTINE_PRESETS\.map\(\(preset\)=>preset\.activity\)\)\.size !== ROUTINE_PRESETS\.length/);
  assert.match(routines,/key:"clean", activity:"clean"/);
  assert.match(routines,/key:"shower", activity:"shower"/);
  assert.match(routines,/function routineLabel\(name\)[\s\S]*?routine_preset_/);
  assert.match(css,/\.ui-routine-preset-label \{ min-width:0; overflow-wrap:anywhere; font-size:calc\(\(15px\) \* var\(--ui-text-scale, 1\)\)/);
  assert.match(css,/\.ui-home-routine-icon \{ width:clamp\(56px,min\(5\.2vw,calc\(100% - 48px\)\),80px\); min-width:56px; height:auto; aspect-ratio:1/);
  assert.doesNotMatch(css,/background-image:url\("routine-icons\.png"\)/);
  const presets=[...routines.matchAll(/\{key:"([a-z_]+)", activity:"([a-z_]+)"\}/g)].map(([,key,activity])=>({key,activity}));
  const ids=presets.map(({activity})=>activity);
  assert.equal(presets.length,24);
  assert.equal(new Set(ids).size,ids.length,"each activity must own one icon ID");
  assert.match(routines,/Each routine preset must have a unique icon activity ID/);
  const colors=[{set:"neutral",suffix:"green"},{set:"blue",suffix:"blue"},{set:"pink",suffix:"pink"}];
  for(const {set,suffix} of colors) {
    const imageHashes=new Set();
    for(const {activity} of presets) {
    const asset=`${activity}_${suffix}.webp`;
    const png=fs.readFileSync(path.join(web,"routine-icons",set,asset));
    assert.equal(png.toString("ascii",0,4)+png.toString("ascii",8,16),"RIFFWEBPVP8X",`${set}/${asset} should be an extended WebP`);
    assert.ok(png.readUInt8(20)&0x10,`${set}/${asset} should keep transparency`);
    const width=png.readUIntLE(24,3)+1,height=png.readUIntLE(27,3)+1;
    assert.ok(width===320&&height===320,`${set}/${asset} should be 320 px: sharp at the 160 px full-screen size on 2x screens`);
    assert.ok(png.length<=60000,`${set}/${asset} should stay small for phones`);
      const digest=crypto.createHash("sha256").update(png).digest("hex");
      assert.ok(!imageHashes.has(digest),`${set}/${asset} must not reuse another activity's image`);
      imageHashes.add(digest);
    }
    assert.equal(imageHashes.size,presets.length,`${set} must have one unique PNG per activity`);
  }
  assert.match(routines,/function routineIconKey\(name\)[\s\S]*?"tidy_home"[\s\S]*?"laundry"[\s\S]*?"wash_dishes"[\s\S]*?"clean_bathroom"/);
  assert.match(read("i18n/de.js"),/routine_preset_tidy_home:"Wohnung aufräumen"/);
  assert.match(read("i18n/de.js"),/routine_preset_laundry:"Wäsche waschen"/);
  assert.match(read("i18n/de.js"),/routine_preset_wash_dishes:"Geschirr spülen"/);
  assert.match(read("i18n/de.js"),/routine_preset_clean_bathroom:"Bad putzen"/);
  assert.match(read("i18n/en.js"),/routine_preset_pack_bag:"Pack bag"/);
  assert.match(read("i18n/de.js"),/routine_preset_pack_bag:"Schultasche packen"/);
  const context=vm.createContext({el:(tag,attrs)=>attrs});
  vm.runInContext(read("i18n/en.js"),context);
  vm.runInContext(read("i18n/de.js"),context);
  vm.runInContext(read("pages/routines.js"),context);
  vm.runInContext('t=(key)=>TEXT.de[key]||key',context);
  assert.equal(vm.runInContext('routineHomeVisible({name:"Pay bills"},false)',context),true,"other routines stay visible by default");
  assert.equal(vm.runInContext('routineHomeVisible({name:TEXT.en.routine_preset_bedtime},false)',context),false,"everyday routines are hidden until requested");
  assert.equal(vm.runInContext('routineHomeVisible({name:TEXT.en.routine_preset_bedtime},true)',context),true,"showing everyday routines adds them alongside other routines");
  for(const {key,activity} of presets) {
    for(const locale of ["en","de"]) {
      const label=vm.runInContext(`TEXT.${locale}["routine_preset_${key}"]`,context);
      assert.equal(vm.runInContext(`routineActivity(${JSON.stringify(label)})`,context),activity,`${locale} label ${label} should map to ${activity}`);
    }
  }
  assert.equal(vm.runInContext('routineActivity("routine_preset_bedtime")',context),"bedtime");
  assert.equal(vm.runInContext('routineActivity("Bedtime")',context),"bedtime");
  assert.equal(vm.runInContext('routineActivity("Bett machen")',context),"make_bed");
  assert.equal(vm.runInContext('routineArt(routineActivity("Bedtime"),"blue").src',context),"routine-icons/blue/bedtime_blue.webp");
  assert.equal(vm.runInContext('routineLabel("Bedtime")',context),"Abendroutine");
});

test("routine filters, day ordering, and everyday presets start with one star", () => {
  const routines=read("pages/routines.js"),css=read("appearance.css"),core=read("core.js"),en=read("i18n/en.js"),de=read("i18n/de.js");
  assert.match(routines,/routineDayOrder\(rows, day\)/);
  assert.match(routines,/saveRoutineDayOrder\(planned,orderedDay,routineDay,index,index\+1\)/);
  assert.match(routines,/routine_filter_people/);
  assert.match(routines,/routineColumnsCard[\s\S]*?ui-routine-expand/);
  assert.match(routines,/ui-home-routine-head[\s\S]*?ui-section-title[\s\S]*?ui-home-routine-controls[\s\S]*?filters, kindToggle, expand/);
  assert.match(css,/\.ui-home-routine-head \{ display:flex; align-items:center; justify-content:space-between/);
  assert.match(css,/\.ui-home-routine-controls \{ display:flex; flex:1 1 0; align-items:center; justify-content:flex-end/);
  assert.match(css,/\.ui-routine-filter-bar \{ display:flex; height:44px; min-height:44px;[^}]*margin-block-end:16px/);
  assert.match(css,/\.ui-routine-filter-people \{ display:flex; box-sizing:border-box; min-width:0; min-height:34px/);
  assert.match(css,/\.ui-routine-page-kind-toggle \{ flex:0 0 34px; \}/);
  assert.match(css,/\.ui-routine-preset-person \{ position:relative; z-index:1; margin:10px 0 16px/);
  assert.match(css,/\.ui-routine-preset-list \{ position:relative; z-index:0; display:grid; gap:6px; margin-block-start:4px/);
  assert.match(core,/\["up", "leg_rt_move_up", "routine_move_up"\]/);
  assert.match(en,/routine_order_hint:/); assert.match(de,/routine_order_hint:/);
  assert.match(routines,/stars:1, created_by:person\?\.id/);
  assert.match(routines,/selected: n === \(r\.stars \?\? 0\)/);
});

test("Home capture shine runs once on Home entry", () => {
  // The shine is a hard requirement (the house rules): taking the loading card out in 0.1.168 must not cost it.
  const home=read("pages/home.js"),css=read("appearance.css");
  assert.match(home,/const enteringHome = homeGlintOnEntry \|\| shownKey !== "home";[\s\S]*?homeGlintOnEntry = false;/);
  assert.match(read("chrome.js"),/if \(name === "scan" && shownKey !== "home"\) setHomeGlintOnEntry\(true\);/);
  assert.match(home,/if \(capture && enteringHome\) capture\.classList\.add\("ui-receipt-glint"\)/);
  assert.match(css,/\.ui-receipt-action-group > \.filebtn-wrap\.primary \{[\s\S]*?linear-gradient\(180deg,#ffffff70/);
  assert.match(css,/\.ui-receipt-action-group > \.filebtn-wrap\.primary \{[^}]*box-shadow:inset 0 -2px 6px/);
  assert.match(css,/html\[data-ui-style\] \.ui-receipt-action-group > \.filebtn-wrap\.primary \{\s*min-height:44px;/);
  assert.doesNotMatch(css,/\.ui-receipt-action-group > \.filebtn-wrap\.primary \{[^}]*inset 0 1px 3px #ffffff/);
  assert.match(css,/html\[data-ui-style\] \.ui-receipt-glint::before \{[\s\S]*?inset:-8% -20%;[\s\S]*?opacity:\.22; transform:translateX\(0\)/);
  assert.match(css,/animation:ui-receipt-glint 1050ms 160ms/);
  assert.match(css,/0% \{ opacity:0; transform:translateX\(-110%\); \}[\s\S]*?100% \{ opacity:0; transform:translateX\(110%\); \}/);
});

test("Profile separates device appearance from calendar board colors and explains controls", () => {
  const models=read("pages/models.js"),appearance=read("appearance.js"),schedule=read("schedule-ui.js"),css=read("appearance.css"),en=read("i18n/en.js");
  assert.match(models,/countryLine\(\)/);
  assert.match(models,/function viewProfile\(\)[\s\S]*?profile-section-grid[\s\S]*?lookCard\(\), iconCard\(\)/);
  assert.match(models,/function viewLook\(\)[\s\S]*?countryLine\(\)[\s\S]*?appearanceCard\(\)/);
  assert.match(models,/appearanceCard\(\)/);
  assert.doesNotMatch(models,/pickFamilyColor\(\)/);
  assert.doesNotMatch(appearance,/familyBoardColorSection\(\)/);
  assert.doesNotMatch(appearance,/ui_canvas_scope_note/);
  assert.doesNotMatch(schedule,/function familyBoardColorSection\(\)/);
  assert.match(schedule,/class:"ui-everyone-color"[\s\S]*?pickFamilyColor\(null\)/);
  assert.match(css,/\.appearance-setting \{ display:grid; grid-template-columns:minmax\(0,1fr\) minmax\(0,1\.35fr\)/);
  assert.match(appearance,/setting\("motion"/);
  assert.match(css,/\.profile-section-grid/);
  for(const key of ["appearance","scheme","canvas","typography","decoration","motion","text_size"]) assert.match(en,new RegExp(`ui_appearance_info_${key}:`));
  assert.match(appearance,/UI_TEXT_SIZE_MIN = 90, UI_TEXT_SIZE_MAX = 125, UI_TEXT_SIZE_STEP = 5/);
  assert.match(appearance,/data-appearance-control":"text-size-default"/);
  assert.doesNotMatch(css,/\.appearance-text-size-setting \{ grid-column:1 \/ -1; \}/);
  assert.match(appearance,/setting\("decoration", \["atmosphere","botanical"\]\)/);
  assert.match(appearance,/settingLabel\("text_size"\)/);
});

test("Home routine columns are independently shown and Home loading has a placeholder", () => {
  const home = read("pages/home.js"), chrome = read("chrome.js"), css = read("appearance.css");
  assert.doesNotMatch(home,/type:routineChoice|home-routine-card|routinesToday\(/);
  assert.match(home, /type:"checkbox", checked:!hidden\.has\(key\)/);
  assert.match(home, /routine_columns:pageAllowed/);
  assert.match(chrome, /if \(name === "scan" && shownKey !== "home"\) setHomeGlintOnEntry\(true\);/);
  const routines=read("pages/routines.js");
  assert.match(routines,/let homeRoutineSelectedIds = null[\s\S]*?homeRoutineShowEveryday = false/);
  assert.match(routines,/homeRoutineSelectedIds\.add\(id\)/);
  assert.match(routines,/class:"ui-home-routine-title"/);
  assert.match(css,/html\[data-ui-style\] \.ui-home-routine-title \{[^}]*color:var\(--family-label\)/);
  assert.match(css,/\.ui-family-hero-icon,\.ui-section-title > \.ico:first-child,\.ui-home-routine-title > \.ico:first-child/);
  assert.match(css,/@media \(hover:hover\) \{\s*html\[data-ui-style\] :is\(a,button\.link,label\.link\):hover \{ text-decoration:underline; \}/);
  assert.match(css,/header\.ui-login-header #back \{ top:0; \}/);
  assert.match(read("style.css"),/#back \{ position:relative; top:0; \}/);
  // Changed on purpose (Hadi, 11 December 2026, 0.1.247): the picker offered Germany alone from 0.1.127; he tried the
  // countries on a demo and kept them, so it now takes the server's whole list. tests/test_country.py holds the rule.
  assert.match(read("chrome.js"),/const all = home\.countries \|\| \[\];\n[^\n]*\n  const offered = \(home\.fixed \?/);  // 19 Dec 2026: a line sits between, and a fixed home also keeps its main language
  assert.match(css,/\.ui-routine-filter-tools \{ display:flex; box-sizing:border-box; flex:0 0 auto;[^}]*height:44px/);
  assert.match(css,/\.ui-routine-page-kind-toggle \{ flex:0 0 34px; \}/);
  assert.doesNotMatch(css, /\.ui-home-loading/);  // the loading card went in 0.1.168, and its styles with it
});

test("Home places Next above Receipts and Home/Calendar card copy uses the same calmer scale", () => {
  const schedule = read("schedule-ui.js"), css = read("appearance.css");
  assert.match(schedule, /class:"ui-family-home"\}, heading, next, start/);
  assert.match(css, /\.ui-section-title[^}]*21px[^}]*\/1\.2/);
  assert.match(css, /\.ui-task-details \.bold[^}]*font-size:calc\(\(14px\) \* var\(--ui-text-scale, 1\)\); font-weight:500/);
});

test("Next details use a centered popup while other event details retain normal behavior", () => {
  const schedule = read("schedule-ui.js"), css = read("appearance.css");
  assert.match(schedule, /ui-family-hero-button[^\n]*eventDetails\(event, true\)/);
  assert.match(schedule,/ui-family-hero-title-row[\s\S]*?ui-family-hero-assignee[\s\S]*?owners/);
  assert.doesNotMatch(schedule,/ui-next-detail/);
  assert.match(schedule,/ui-wins-head[\s\S]*?icon\("medal"\), t\("ui_little_wins"\)/);
  assert.match(css,/\.ui-family-hero-assignee \{ display:inline-flex; align-items:center/);
  assert.match(css,/\.ui-calendar-week-top \.ui-family-hero-meta \{ grid-row:2; grid-column:2/);
  assert.match(css,/\.ui-wins-head \.ui-section-title > a > \.ico:first-child/);
  assert.match(schedule, /ui-event-details" \+ \(compact \? " ui-next-event-details" : ""\)/);
  assert.match(css, /dialog:has\(\.ui-next-event-details\)\s*\{[^}]*inset:50% auto auto 50%[^}]*transform:translate\(-50%,-50%\)/s);
  assert.match(css,/\.ui-family-hero-button \{[^}]*align-items:start/);
  assert.match(css,/\.ui-calendar-week-top \.ui-family-hero-icon \{ grid-row:1; align-self:start; \}/);
});

test("Home account filters use a pointer and the receipt icon opens the filtered receipt list", () => {
  const home=read("pages/home.js"),css=read("appearance.css");
  assert.match(home,/ui-receipt-title-button[\s\S]*?source:"receipt", view:"receipts"[\s\S]*?viewPurchases\(\)/);
  assert.match(home,/ui-receipt-title-button", "aria-label":t\("ui_receipts_title"\)/);
  assert.match(css,/\.ui-home-controls \.ui-family-roster > button \{ cursor:pointer; \}/);
  assert.match(css,/\.ui-calendar-account-filters > button \{[^}]*cursor:pointer/);
  assert.match(css,/\.ui-receipt-title-button \{[^}]*display:inline-flex/);
  assert.match(css,/\.ui-receipt-title-icon[\s\S]*?border-radius:50%/);
});

test("Calendar keeps every account icon scrollable before the Home-style Add action", () => {
  const calendar=read("pages/calendar.js"),schedule=read("schedule-ui.js"),css=read("appearance.css");
  assert.match(schedule,/class:"ui-calendar-account-filters"[\s\S]*?button\(null, t\("everyone"\)[\s\S]*?\.\.\.members\.map/);
  assert.match(calendar,/scheduleAdd\(calDay, calPerson, \{iconOnly:true\}\)/);
  assert.match(calendar,/calendarActions = calendarAdd && el\("div", \{class:"ui-home-header-actions"\}, calendarAdd\)/);
  assert.match(calendar,/accountRow = el\("div", \{class:"ui-calendar-profiles-row ui-home-controls"\}, accountFilters, calendarActions\)/);
  assert.match(css,/\.ui-calendar-profiles-row > \.ui-calendar-account-filters[\s\S]*?overflow-x:auto/);
  assert.match(css,/ui-calendar-account-filters > button \{[\s\S]*?width:44px; min-width:44px; height:44px; min-height:44px; aspect-ratio:1; padding:0;\s*border:0; border-radius:0; background:transparent/);
  assert.match(css,/\.ui-calendar-profiles-row \.ui-home-action-label \{ display:none; \}/);
  assert.match(css,/\.ui-calendar-profiles-row > \.ui-home-header-actions[\s\S]*?align-items:center;[^}]*height:44px/);
  assert.match(css,/\.ui-calendar-profiles-row \.ui-home-add[\s\S]*?height:44px; min-height:44px/);
  assert.match(calendar,/help\.before\(accountRow\)/);
  assert.doesNotMatch(calendar,/help\.before\(calendarAdd\)|help\.before\(accountFilters\)/);
  assert.match(read("chrome.js"),/querySelectorAll\("\.ui-schedule-add,\.ui-calendar-account-filters,\.ui-home-controls,\.ui-home-add"\)/);
});

test("Narrow Family Home keeps its date and compacts summaries while hiding account and action labels", () => {
  const home=read("pages/home.js"),schedule=read("schedule-ui.js"),css=read("appearance.css"),en=read("i18n/en.js"),de=read("i18n/de.js");
  assert.match(home,/class:"greet-date"/);
  assert.match(schedule,/class:"ui-family-roster-label"/);
  assert.match(css,/@media \(max-width:777px\)[\s\S]*?ui-family-roster-label,\.ui-home-action-label[\s\S]*?clip:rect\(0,0,0,0\)/);
  assert.match(home,/class:"ui-home-action-label"\}, t\("edit"\)/);
  assert.match(schedule,/class:"ui-home-action-label"\}, label\)/);
  assert.match(css,/@media \(max-width:540px\)[\s\S]*?ui-home-summaries \.today-card[\s\S]*?flex-direction:row/);
  assert.match(home,/ui_home_summary_tasks/);
  assert.match(home,/ui_home_summary_bins_none/);
  assert.match(home,/ui_home_summary_list/);
  for (const [locale, text] of [[en,"Tasks · {n}"],[de,"Aufgaben · {n}"]]) assert.ok(locale.includes(text));
  assert.ok(en.includes("Bins · None") && en.includes("List · {n}"));
  assert.ok(de.includes("Tonnen · Keine") && de.includes("Liste · {n}"));
});

test("Home Receipts and Next leading icons align with the other Home cards", () => {
  const css=read("appearance.css");
  assert.match(css,/\.ui-receipt-card \{[^}]*padding:12px/);
  assert.match(css,/\.ui-family-home \.ui-family-hero-button \{ min-height:109px; padding:12px; \}/);
});

test("Home receipt actions use a primary Capture and quiet Upload with a compact mobile row", () => {
  const css=read("appearance.css");
  assert.match(css,/\.ui-receipt-action-group > \.filebtn-wrap \{[^}]*min-height:44px;[^}]*border-radius:12px/);
  assert.match(css,/\.ui-receipt-action-group > \.filebtn-wrap:not\(\.primary\)[\s\S]*?background:color-mix/);
  assert.match(css,/@media \(max-width:600px\)[\s\S]*?\.ui-receipt-heading \{ display:grid; grid-template-columns:minmax\(0,1fr\)/);
  assert.match(css,/\.ui-receipt-action-group \{ grid-row:2; width:100%; gap:8px; \}/);
  assert.match(css,/\.ui-receipt-glint::before/);
});

test("Appearance uses separate text and full reset actions below the text-size controls", () => {
  const appearance=read("appearance.js"),css=read("appearance.css"),en=read("i18n/en.js"),de=read("i18n/de.js");
  assert.doesNotMatch(appearance,/data-appearance-control":"text-size-default"[^}]*class:"secondary mini"/);
  assert.match(appearance,/class:"appearance-reset-actions"[\s\S]*?data-appearance-control":"text-size-default"[\s\S]*?change\(\{textSize:100\}\)[\s\S]*?data-appearance-control":"reset"[\s\S]*?change\(\{\},true\)/);
  assert.match(css,/\.appearance-text-size-controls \{[^}]*grid-template-columns:minmax\(32px,\.8fr\) minmax\(46px,1fr\) minmax\(32px,\.8fr\)/);
  assert.match(css,/\.appearance-reset-actions \{ display:grid; grid-template-columns:repeat\(2,minmax\(0,1fr\)\)/);
  assert.ok(en.includes('ui_text_size_reset:"Reset text"')&&en.includes('ui_reset:"Reset all"'));
  assert.ok(de.includes('ui_text_size_reset:"Text zurücksetzen"')&&de.includes('ui_reset:"Alles zurücksetzen"'));
});

test("Month day tiles select on blank-area click or keyboard without consuming inner item clicks", () => {
  const schedule = read("schedule-ui.js");
  assert.match(schedule, /const selectedCell = \(event\) => \{\s*if \(event\.target !== event\.currentTarget\) return;\s*select\(d\.date/);
  assert.match(schedule, /const selectCellKey = \(event\) => \{[\s\S]*?\["Enter"," "\][\s\S]*?select\(d\.date/);
  assert.match(schedule, /"data-selected":selected, tabindex:0, "aria-label":dayName\(d\.date\), onclick:selectedCell, onkeydown:selectCellKey/);
});

test("a person's routine order shows on Home and moving keeps the page's choices", () => {
  const routines = read("pages/routines.js"), css = read("appearance.css");
  // Home's Routines card lists each person's routines in the order set on their Routines page.
  assert.match(routines, /routines:personRoutineOrder\(member\.id, /);
  // One order for the family, saved with the routines on the server (Q8), so every device shows the same.
  assert.match(routines, /const routinePlace=\(routine,rank\)=>routine\.position \?\?/);
  assert.match(routines, /const saveOrder=\(ordered\)=>post\("\/api\/routines\/order",\{person_id:pid,ids:/);
  // Moving a routine redraws only the list: no reload, so search and Everyday activities stay as chosen.
  assert.match(routines, /const moveOwned=[^\n]*item\.position=place;\}\);drawItems\(\);saveOrder\(ordered\)\.catch\(problem\);\};/);
  assert.doesNotMatch(routines, /const moveOwned=[^\n]*viewPersonRoutines\(pid\)/);
  assert.match(routines, /personShowEveryday=personRoutineShowEveryday\.has\(pid\)/);
  // Select, Edit and Everyday use the same text size as other chips.
  assert.match(css, /\.ui-routine-person-toolbar-row \.chip \{[^}]*font-size:calc\(14px \* var\(--ui-text-scale, 1\)\)/);
});


test("a person's settings follow them to every device, and device-only things stay", () => {
  const core = read("core.js"), home = read("pages/home.js"), start = read("start.js");
  assert.match(core, /set\(k, v\) \{ try \{ localStorage\.setItem\(k, v\); \} catch \{[^}]*\} keepPersonPref\(k, v\); \}/);
  assert.match(core, /const SHARED_PREF_KEYS = \["tabs", "order", "stockSort", "shopMarket"\];/);
  for (const own of ["photo-saver", "\"person\"", "ticks"]) assert.doesNotMatch(core.match(/const PERSON_PREF_KEYS[^\n]*\n[^\n]*\n/)[0], new RegExp(own));
  assert.match(home, /await sendPersonPrefs\(\); setPrefsWaiting\(\{\}\);[^\n]*\n  try \{ await post\("\/api\/session"/);
  assert.match(home, /if \(await loadPersonPrefs\(\)\) applyLook\(\);/);
  assert.match(start, /loadPersonPrefs\(\)\]\);/);
});

test("a new device's startup defaults never overwrite the person's saved settings", async () => {
  // Found on the demo (4 Dec 2026): a wiped browser saved its default look before Lena's Forest arrived, and replaced it.
  const core = read("core.js");
  const code = core.slice(core.indexOf("const PERSON_PREF_KEYS"), core.indexOf("let home = {"));
  const local = new Map(), sent = [], timers = [];
  const ctx = {
    person: { id: 1 }, sent, timers,
    store: { get: (k) => (local.has(k) ? local.get(k) : null), set: (k, v) => { local.set(k, v); ctx.keepPersonPref(k, v); } },
    api: async () => ({ appearance: "forest" }), putJson: async (url, body) => { sent.push(body.values); },
    setTimeout: (f) => { timers.push(f); return timers.length; }, clearTimeout: (id) => { if (id) timers[id - 1] = null; },
    localStorage: { length: 0, key: () => null },
  };
  vm.createContext(ctx);
  vm.runInContext(code + "\nthis.keepPersonPref = keepPersonPref; this.loadPersonPrefs = loadPersonPrefs;", ctx);
  ctx.store.set("appearance.v1.user.1", "default");  // the page starting up
  ctx.store.set("tabs", "home,shop");                   // something the person never saved
  assert.equal(await ctx.loadPersonPrefs(), true);
  for (const f of timers.splice(0)) if (f) await f();
  assert.equal(local.get("appearance.v1.user.1"), "forest");
  assert.equal(JSON.stringify(sent), JSON.stringify([{ tabs: "home,shop" }]));
});

test("rewards are one table: Reward, Stars, Celebration, an ✕ per row, one Edit and one Save", () => {
  const routines = read("pages/routines.js");
  assert.match(routines, /el\("th", \{\}, t\("stars_reward"\)\), el\("th", \{\}, t\("stars_needed"\)\), el\("th", \{\}, t\("ui_reward_effect"\)\)/);
  assert.match(routines, /"aria-label": t\("ui_reward_remove", \{ r: w\.name \}\), title: t\("remove"\), onclick: \(\) => drop\(w\) \}, icon\("x"\)/);
  assert.equal((routines.match(/onclick: saveAll/g) || []).length, 1, "one Save for the whole table");
  assert.match(routines, /onclick: \(\) => \{ editing = true; drawTable\(\); \} \}, icon\("edit"\), t\("edit"\)/);
  assert.match(routines, /method: "PATCH"[^\n]*JSON\.stringify\(\{ name: r\.name, stars: r\.stars, effect: r\.effect \}\)/);
  assert.doesNotMatch(routines, /changeEffect|rewardForm|reward-open/);
});

test("Statistics' Routines and tasks filter by person, type, how often and stars, and sort and search", () => {
  const stats = read("pages/stats.js");
  assert.match(stats, /people_tasks: \["period", "person", "rkind", "often", "rstars", "rsort"\]/);
  assert.match(stats, /const family = stats\.section === "people_tasks" \? await api\("\/api\/people"\)/);  // every person, not only receipts'
  const context = vm.createContext({});
  vm.runInContext(stats.match(/const routineOften = [^\n]*\n/)[0] + "this.routineOften = routineOften;", context);
  assert.equal(context.routineOften({ days: "0,1,2,3,4,5,6", weeks: "all" }), "daily");
  assert.equal(context.routineOften({ days: "0,2", weeks: "all" }), "some");
  assert.equal(context.routineOften({ days: "0,1,2,3,4,5,6", weeks: "other" }), "weeks");
  for (const key of ["rs_often", "rs_often_daily", "rs_often_some", "rs_often_weeks", "rs_stars_with", "rs_stars_without", "rs_sort", "rs_sort_most", "rs_sort_least", "rs_search", "rs_none"])
    for (const file of ["i18n/en.js", "i18n/de.js"]) assert.match(read(file), new RegExp(`\\b${key}:"`), `${key} in ${file}`);
});

test("a button that needs the AI shows a pop-up when the model is off, and Home shows no notice", () => {
  const core = read("core.js"), home = read("pages/home.js");
  assert.match(core, /document\.addEventListener\("click", \(e\) => \{\n  if \(!aiOff \|\| !e\.target\.closest\?\.\("\[data-needs-ai\]"\)\) return;\n  e\.preventDefault\(\); e\.stopPropagation\(\); aiOffNotice\(\);/);
  assert.match(core, /if \(e\.message === "model_unavailable"\) \{ aiOff = true; aiOffNotice\(\); return; \}/);
  assert.doesNotMatch(home, /model_status|t\("model_off"\)/);
  assert.equal((home.match(/needsAi:true/g) || []).length, 2, "Capture and Upload");
  assert.doesNotMatch(home, /data-needs-ai/, "Ask opens and sends with the AI off (Hadi, 23 Dec 2026, replacing 4 Dec)");
  assert.match(read("pages/kids.js"), /filebtn-wrap", "data-needs-ai": ""/);
  assert.match(read("pages/kids.js"), /type: "file", accept: "image\/\*,application\/pdf", "data-needs-ai": ""/);
  assert.match(read("pages/contracts.js"), /onfile: conScan, needsAi: true/);
  assert.match(read("pages/waste.js"), /readWaste\(w, f\), needsAi: true/);
});

// askAndShow itself, run with a server that answers or refuses.
async function asking(refusal, { topic = null, typedMeanwhile = "" } = {}) {
  const home = read("pages/home.js");
  const body = home.slice(home.indexOf("async function askAndShow("), home.indexOf("// Draws the kept question into Home"));
  const state = { problems: [], draft: { text: "" } };
  const make = new Function("askOnce", "problem", "askDraft", "paintAsk", "newAskId", "lang", "person", "loadCategories", "setPeople", "api",
    `let asked = null; ${body} return { askAndShow, asked: () => asked };`);
  const page = make(async () => { state.draft.text = typedMeanwhile; if (refusal) throw new Error(refusal); return { kind: "answer", text: "Yes", rows: [], proposals: [] }; },
    (e) => state.problems.push(e.message), state.draft, () => {}, () => "id-00001", "de", null);
  await page.askAndShow("Was steht heute an?", topic);
  return { ...state, asked: page.asked() };
}

test("with the AI off a question that needs it brings the pop-up and stays in the box", async () => {
  const r = await asking("model_unavailable");
  assert.deepEqual(r.problems, ["model_unavailable"]);  // problem() shows the pop-up for it
  assert.equal(r.draft.text, "Was steht heute an?");
  assert.equal(r.asked, null);
});

test("an answered question leaves the draft empty, and newer typing is never replaced", async () => {
  const ok = await asking(null);
  assert.deepEqual([ok.problems, ok.draft.text, ok.asked.r.text], [[], "", "Yes"]);
  assert.equal((await asking("model_unavailable", { typedMeanwhile: "neu" })).draft.text, "neu");
  assert.equal((await asking("model_unavailable", { topic: "stock" })).draft.text, "");  // a help button's question was not typed
});

test("an answer about Yusri itself has a button to the AI model page and to Where your data lives", () => {
  const home = read("pages/home.js");
  assert.match(home, /r\.open === "models"\) \{ go\("more"\); viewModels\(\); \}/);
  assert.match(home, /r\.open === "phone"\) \{ go\("more"\); viewPhone\(\); \}/);
  assert.match(home, /r\.open === "models" \? "ai_model" : r\.open === "phone" \? "open_on"/);
});

// restoreBackup itself, run with a file, the passwords typed and a server that answers by the password.
async function restoring(head, typed, answers) {
  const start = read("start.js");
  const body = start.slice(start.indexOf("const isLockedBackup"), start.indexOf("async function restoreBackup")).replace(/const askBackupPassword[\s\S]*$/, "")
    + start.slice(start.indexOf("async function restoreBackup")).replace(/\n}\n[\s\S]*$/, "\n}\n");
  const log = { asked: [], sent: [], problems: [], toasts: 0, people: 0 };
  const run = new Function("askBackupPassword", "api", "sure", "t", "show", "el", "toast", "problem", "loadCurrency", "choosePerson", "FormData", `${body} return restoreBackup;`)(
    async (wrong) => { log.asked.push(wrong); return typed.shift() ?? null; },
    async (path, { body: form }) => { log.sent.push(form.get("password")); const why = answers.shift(); if (why) throw new Error(why); return { counts: { people: 2, receipts: 3 } }; },
    async () => true, (key) => key, () => {}, () => null, () => { log.toasts++; }, (e) => log.problems.push(e.message), async () => {}, () => { log.people++; }, FormData);
  await run({ target: { files: [new File([head, "rest"], "yusri.yusribox")], value: "x" } });
  return log;
}

test("a locked backup asks for its password, again after a wrong one, and Cancel leaves the home alone", async () => {
  assert.deepEqual(await restoring("YUSRIBOX", ["falsch", "richtig"], ["backup_password", null]),
    { asked: [false, true], sent: ["falsch", "richtig"], problems: [], toasts: 1, people: 1 });
  assert.deepEqual(await restoring("YUSRIBOX", [], []), { asked: [false], sent: [], problems: [], toasts: 0, people: 1 });
  assert.deepEqual(await restoring("YUSRIBOX", ["x"], ["backup_newer"]), { asked: [false], sent: ["x"], problems: ["backup_newer"], toasts: 0, people: 1 });
  assert.deepEqual(await restoring("SQLite format 3\0", [], [null]), { asked: [], sent: [null], problems: [], toasts: 1, people: 1 });  // a plain backup: as before
  assert.match(read("chrome.js"), /accept: "\.db,\.yusribox,application\/octet-stream"/);
});

test("Price check names the shop, lets a grown-up type a pack size with a unit, and Cheapest can be your own shop", () => {
  const market = read("pages/market.js"), en = read("i18n/en.js"), de = read("i18n/de.js");
  assert.match(market, /t\("pc_r_you", \{ s: r\.paid\.store \|\| t\("pc_by_hand"\), y: money\(r\.paid\.item\) \}\)/);
  assert.match(en, /pc_r_you:"\{s\} \{y\}"/);
  assert.match(de, /pc_r_you:"\{s\} \{y\}"/);
  assert.match(market, /const PACK_UNITS = \["ml", "l", "g", "kg", "piece"\];/);
  assert.match(market, /putJson\(`\/api\/market\/pack\/\$\{product\.id\}`, \{ person_id: person\?\.id, pack_amount: d\.amount, pack_unit: d\.unit \}\)/);
  assert.match(market, /k\.why === "size_unknown" && el\("button", \{[^}]*onclick: packOpen \}, icon\("edit"\), t\("pc_pack_add"\)\)/);
  assert.match(market, /body\.pack = `\$\{size\.amount\} \$\{size\.unit\}`/);  // the pencil form sends number and unit
  assert.doesNotMatch(market, /\["name", "brand", "pack", "category"\]\.map\(box\)/);  // no free-text pack size
  assert.match(market, /cheap\?\.own \? dotted\(\[cheap\.market \|\| t\("pc_by_hand"\), t\("pc_cheapest_own"\)\]\)/);
  for (const key of ["pc_pack", "pc_pack_unit", "pc_pack_add", "pc_pack_title", "pc_pack_hint", "pc_pack_market", "pc_pack_saved", "pc_cheapest_own"]) {
    assert.match(en, new RegExp(key + ':"'), key);
    assert.match(de, new RegExp(key + ':"'), key);
  }
});

test("every Little wins bar is drawn alike: no marker at the bar's end, only for rewards on the way", () => {
  const ui = read("schedule-ui.js");
  assert.match(ui, /milestones\.filter\(\(reward\) => reward\.stars < goal\)\.map\(\(reward\) => el\("span", \{class:"ui-reward-marker"/);
});

test("Overdue on Home filters by person like Routines, with an avatar only for people who have something overdue", () => {
  const ui = read("schedule-ui.js");
  assert.match(ui, /const owners = \(people \|\| \[\]\)\.filter\(\(member\) => overdue\.some\(\(item\) => entryIds\(item\)\.includes\(member\.id\)\)\);/);
  assert.match(ui, /class:"ui-home-routine-filter" \+ \(on \? " is-selected" : ""\)/);  // the Routines style
  assert.match(ui, /owners\.length > 0 && filters/);
  assert.match(read("pages/calendar.js"), /el\("section", \{class:"card ui-family-overdue-card"\}, \.\.\.familyOverdue\(a\.overdue, viewCalendar\)\)/);  // Calendar: the same card
  for (const lang of ["en", "de"]) for (const key of ["overdue_filter_people", "overdue_none_shown"]) assert.match(read(`i18n/${lang}.js`), new RegExp(key + ':"'), key);
});

test("Family routines open beside Everyday activities as a searchable list and share one picture", () => {
  const page = read("pages/routines.js");
  assert.match(page, /routineAddRow\(\(\) => routineForm\(\{ days: "", weeks: "all" \}\), \(\) => routinePresetPicker\(people, list\), \(\) => familyRoutinePicker\(people, list\)\)/);  // Routines page
  assert.match(page, /\(\)=>familyRoutinePicker\(\[member\],list,\(\)=>viewPersonRoutines\(pid\)\)\)\)/);  // a person's page
  assert.match(page, /personSelect, searchBox, list, newButton, form, status, actions/);  // search on top of the list
  assert.match(page, /family_routine_id:item\.id/);  // the routine points at the family picture, no copy
  assert.match(page, /src:`\/api\/routines\/family\/\$\{item\.id\}\/icon`/);
  for (const lang of ["en", "de"]) for (const key of ["family_routines", "family_routines_info", "family_routines_none", "family_routine_new", "family_routine_remove", "family_routine_remove_q"])
    assert.match(read(`i18n/${lang}.js`), new RegExp(key + ':"'), key);
});

test("Add, Yusri's routines and Family routines share one line; folds on Routines stay as left", () => {
  const page = read("pages/routines.js"), css = read("appearance.css");
  assert.match(css, /\.ui-routine-add-row \{ container-type:inline-size; display:flex; flex-wrap:nowrap;/);
  assert.match(css, /@container \(max-width:540px\) \{ \.ui-routine-add-row \.ui-add-long \{ display:none; \}/);  // Add, Yusri's, Family
  assert.match(css, /@container \(max-width:330px\) \{[\s\S]*?\.ui-add-text \{ display:none; \}/);  // only +
  assert.match(page, /"aria-label":t\("add_routine"\)/);  // + alone still has a name
  assert.match(page, /store\.get\("routinesOpen:" \+ key\) === "1"/);
  assert.match(page, /starred\.length > 0 && routineFold\("stars", t\("routine_stars_progress"\), starCards\(starred\)\)/);
  assert.match(css, /\.ui-family-routine-new-btn \{[^}]*margin:12px 0 4px/);  // New no longer touches the list
  for (const lang of ["en", "de"]) for (const key of ["add_routine_short", "family_routines_short", "routine_stars_progress"]) assert.match(read(`i18n/${lang}.js`), new RegExp(key + ':"'), key);
  assert.match(read("i18n/en.js"), /routine_presets:"Yusri's routines"/);
  assert.match(read("i18n/de.js"), /routine_presets:"Yusris Routinen"/);
});

test("a family routine can be edited by a grown-up from the Family list, in both languages", () => {
  const routines=read("pages/routines.js");
  assert.match(routines,/grownUp && el\("button", \{type:"button", class:"mini secondary", "aria-label":t\("family_routine_edit"/);
  assert.match(routines,/api\(`\/api\/routines\/family\/\$\{editing\.id\}`, \{method:"PATCH"/);
  assert.match(routines,/\.then\(\(value\) => \{ if \(changedAny && value == null\) returnTo\(\); return value; \}\)/);
  for (const lang of ["en","de"]) for (const key of ["family_routine_edit","family_routine_edit_hint"])
    assert.match(read(`i18n/${lang}.js`),new RegExp(`\\b${key}:"`),`${lang} ${key}`);
});

test("the celebration plays inside a full-screen routines card, and on the page otherwise", () => {
  const run = (dialogOpen) => {
    const appended = [];
    const host = (name) => ({ name, append: (node) => appended.push([name, node]) });
    const dialog = { ...host("dialog"), matches: (q) => q === ":modal" && dialogOpen };
    const ctx = {
      uiMotionQuery: { matches: false }, setTimeout: () => 0, Math,
      el: (tag, attrs, ...kids) => ({ tag, attrs, kids }),
      document: { documentElement: { dataset: {} }, body: host("body"),
        querySelector: () => null, querySelectorAll: (q) => (q === "dialog[open]" && dialogOpen ? [dialog] : []) },
    };
    vm.createContext(ctx);
    vm.runInContext(read("celebration.js") + "\ncelebrateRoutine('stars');", ctx);
    return appended.map(([name]) => name);
  };
  assert.deepEqual(run(true), ["dialog"]);
  assert.deepEqual(run(false), ["body"]);
});

test("a quick second tick leaves the running celebration alone; leaving the page and less motion end them all", () => {
  const page = [], ctx = { uiMotionQuery: { matches: false }, setTimeout: () => 0, Math, el: () => { const n = { remove: () => page.splice(page.indexOf(n), 1) }; return n; },
    document: { documentElement: { dataset: {} }, body: { append: (n) => page.push(n) }, querySelectorAll: (q) => (q === ".routine-celebration" ? [...page] : []) } };
  vm.createContext(ctx); vm.runInContext(read("celebration.js"), ctx);
  vm.runInContext("celebrateRoutine('stars'); celebrateRoutine('hearts'); celebrateRoutine('snow')", ctx);
  assert.equal(page.length, 3);
  vm.runInContext("stopRoutineCelebration()", ctx); assert.equal(page.length, 0);
  assert.match(read("core.js"), /if \(key !== "home" && \(key === null \|\| key !== shownKey\)\) stopRoutineCelebration\(\);/);
});

test("Home has no loading card, and no once-only flag either", () => {
  // The card was added on 4 Dec to cover Home's wait and taken out on 5 Dec: it announced the wait without
  // shortening it, and Home still took longer than every other tab (Hanna). Home draws once, when it has its data.
  const home = read("pages/home.js"), chrome = read("chrome.js");
  assert.doesNotMatch(home, /homeHasDrawn/);
  assert.doesNotMatch(chrome, /homeHasDrawn/);
  assert.doesNotMatch(home, /homeLoadingCard/);
  assert.doesNotMatch(home, /ui_home_loading/);
});

test("Home's minute look only draws again when something changed", () => {
  const schedule = read("schedule-ui.js"), home = read("pages/home.js");
  assert.match(home, /const greetingPart = \(hour = new Date\(\)\.getHours\(\)\)/);
  assert.match(schedule, /const drawnDay = isoDay\(new Date\(\)\), drawnPart = greetingPart\(\);/);
  assert.match(schedule, /at = \(await api\("\/api\/changes"\)\)\.at/);
  // A change this device made itself is already on screen: only somebody else's is worth drawing again, or Home
  // came back at the top while a person was scrolled down it (Hadi, 5 Dec 2026).
  assert.match(schedule, /const theirs = at !== changesSeen && !ownChange;/);
  assert.match(schedule, /if \(!theirs && isoDay\(new Date\(\)\) === drawnDay && greetingPart\(\) === drawnPart\) \{[\s\S]*?setTimeout\(refresh,60000\); return;/);
  assert.match(schedule, /setChangesSeen\(at\);\s*\n\s*if \(!theirs/);
  assert.match(read("chrome.js"), /if \(ownChange\) \{ changesSeen = at; ownChange = false; return; \}/);
  assert.match(read("core.js"), /else setOwnChange\(true\);/);
});

test("an opened routines list keeps clear of the bar above it", () => {
  assert.match(read("appearance.css"), /\.ui-routine-people-details\[open\] > summary \{ margin-block-end:10px; \}/);
});

test("the iPhone and iPad home-screen app has no blur anywhere, at any screen size", () => {
  const css = read("appearance.css");
  assert.match(css, /html\[data-app=ios-home\] :is\(header,nav,\.card,\.today-card,\.legend-box,\.bulk,\.bar\.stick,\.toast,\.secondary,\.login-person,dialog,\.modal\) \{[\s\S]*?backdrop-filter:none !important;/);
});

test("every light theme's top picture is measured into the free space and keeps off the top edge", () => {
  const css = read("appearance.css");
  assert.match(css, /var\(--th-top\) var\(--th-top-pos,[\s\S]*?\) var\(--th-top-y,0\) \//);
  for (const theme of ["explorers", "playground", "garden", "stickers", "woodland"]) {
    const line = new RegExp(`--th-top:url\\("themes/${theme}/top\\.webp"\\); --th-top-keep:0; --th-top-x:\\.45; --th-top-f:\\.5; --th-top-w:min\\(\\d+px,\\d+vw\\);`);
    assert.match(css, line, theme);
    assert.match(css, new RegExp(`themes/${theme}/top\\.webp[\\s\\S]{0,160}--th-top-y:10px;`), `${theme} gap`);
  }
  // Snow's board picture already holds the branches in the top corners, so it sets no top picture at all.
  assert.match(css, /\[data-ui-theme=snow\] \{[\s\S]*?--th-top:none; --th-top-w:0px;/);
  assert.doesNotMatch(css, /themes\/snow\/top\./);
  assert.match(css, /--th-top:url\("themes\/lanterns\/top\.webp"\); --th-top-x:\.4; --th-top-f:\.55; --th-top-w:min\(430px,34vw\); --th-top-phone:50% 0 \/ 72vw auto;/);
});

test("access rights list the grown-up pages and say whose entries a person sees", () => {
  const models = read("pages/models.js"), settings = read("pages/settings.js");
  assert.match(models, /contracts: \["hidden", "see", "all"\], statistics: \["hidden", "see"\], pricecheck: \["hidden", "see"\]/);
  assert.match(models, /const GROWN_UP_PAGES = \["contracts", "statistics", "pricecheck"\]/);
  assert.match(models, /const MAY_ADULT_DEFAULT = \{ pricecheck: "hidden" \}/);
  assert.match(models, /if \(k === "photos"\) return isAdmin\(\);/);
  assert.match(settings, /function mayPeopleSeen\(p, everybody = \[\]\)/);
  assert.match(settings, /return p\.child \? \[self\] : \[self, \.\.\.everybody\.filter\(\(x\) => x\.child && x\.id !== p\.id\)\]/);
  assert.match(settings, /mayCard\(p, everybody\)/);
  assert.match(settings, /class: "may-people-list"/);
  for (const lang of ["en", "de"]) for (const key of ["may_page_contracts", "may_page_statistics", "may_page_pricecheck",
    "may_people_title", "may_people_adult", "may_people_child", "may_people_self"])
    assert.match(read(`i18n/${lang}.js`), new RegExp(`\\b${key}:"`), `${lang} ${key}`);
});

test("an admin taps the people on the access card to say whose data an account may see", () => {
  // Heidi's card listed only her and the children while her calendar showed Hanna's tasks. The card was right and the
  // server was not, so the server was fixed; and whose data an account may see is now an admin's choice rather than a
  // rule nobody can change (Hadi, 5 Dec 2026).
  const settings = read("pages/settings.js"), css = read("style.css");
  // the stored list wins over the starting rule, and the person's own is always in it
  assert.match(settings, /if \(Array\.isArray\(p\.may_see\)\)/);
  assert.match(settings, /const allowed = new Set\(\[\.\.\.p\.may_see, p\.id\]\)/);
  // one tappable icon per person, saved through the admin-only route, and redrawn from the server's answer
  assert.match(settings, /function mayPeopleRow\(p, everybody = \[\]\)/);
  assert.match(settings, /putJson\(`\/api\/people\/\$\{p\.id\}\/may-see`, \{ by: person\.id, people: \[\.\.\.next\] \}\)/);
  assert.match(settings, /"aria-pressed": String\(on\)/);
  assert.match(settings, /disabled: self/);  // nobody can be locked out of their own entries
  assert.match(settings, /next\.add\(p\.id\)/);
  assert.match(settings, /mayPeopleRow\(p, everybody\)/);
  // the icons must stay tappable on a phone
  assert.match(css, /\.may-person \{[^}]*min-height:44px/);
  assert.match(css, /\.may-person\.on \{/);
  for (const lang of ["en", "de"]) for (const key of ["may_people_on", "may_people_off", "may_people_self_of", "may_people_shared"])
    assert.match(read(`i18n/${lang}.js`), new RegExp(`\\b${key}:"`), `${lang} ${key}`);
});

test("a day column puts whose entry it is under the words, at every screen width", () => {
  // On a wide screen the day view shows four or more columns, so a column is narrow there too. Beside the words the
  // name pills left the title a sliver of space and the title ran on underneath them (Hadi, 6 Dec 2026). The rule
  // used to live in the phone-only block; the week view has stacked them all along.
  const css = read("appearance.css");
  assert.match(css, /\.ui-day-person-column \.ui-task-owned \{ grid-template-columns:minmax\(0,1fr\); \}/);
  assert.match(css, /\.ui-day-person-column \.ui-task-owned > \.ui-task-owners \{ grid-area:auto; justify-self:start; max-width:100%; \}/);
  assert.match(css, /\.ui-day-person-column \.ui-task-details \{ min-width:0; white-space:normal; overflow-wrap:break-word; \}/);
  const phoneOnly = css.slice(css.indexOf("@media (max-width:767px)"));
  assert.doesNotMatch(phoneOnly.slice(0, phoneOnly.indexOf("\n}")), /\.ui-day-person-column \.ui-task-owned/);
});

test("Market data copies the list address, and still works where there is no clipboard", () => {
  // 0.1.175: the address of the published lists is copied, not opened (Hadi, 9 Dec 2026). A phone on plain HTTP has
  // no navigator.clipboard, so the fallback that offers the text to copy by hand must never be dropped — the same
  // pair the phone address and the storage paths already use.
  const market = read("pages/market.js"), en = read("i18n/en.js"), de = read("i18n/de.js");
  assert.match(market, /navigator\.clipboard\.writeText\(o\.data_url\)/);
  assert.match(market, /catch \{ prompt\(t\("phone_copy_by_hand"\), o\.data_url\); \}/);
  assert.match(market, /toast\(t\("phone_copied"\)\)/);
  assert.doesNotMatch(market, /mk_get_open/);  // the Open the list page button is gone
  for (const text of [en, de]) {
    assert.match(text, /mk_get_hint:"/);
    assert.doesNotMatch(text, /mk_get_open:"/);
    assert.doesNotMatch(text, /mk_builtin/);  // nothing promises a shipped list any more
  }
  // The hint stays short: one line on a phone (Hanna: long text makes the page bad).
  for (const text of [en, de]) assert.ok(text.match(/mk_get_hint:"([^"]*)"/)[1].length < 80);
});

test("Lanterns keeps small boxes light, and My profile's rows share edges and heights (Hadi, 11 Dec 2026)", () => {
  const css=read("appearance.css");
  // Lanterns' page is dark teal under cream cards: anything that borrows the page colour (ⓘ icons, steppers, setting rows)
  // must get a cream one inside the page and sheets, or dark icons sit on dark teal.
  assert.match(css,/\[data-ui-theme=lanterns\] :is\(#view,dialog\) \{ --bg:#F6E2BF; \}/);
  // My profile: every row as wide as the others, and the cards in one row equally tall.
  assert.match(css,/\.profile-section-grid \{[^}]*align-items:stretch;/);
  assert.doesNotMatch(css,/\.appearance-card \{ max-width:1100px; \}/);
  assert.doesNotMatch(css,/\.profile-section-heading \{[^}]*max-width:1100px/);
  assert.doesNotMatch(css,/\.appearance-reset-actions \{[^}]*max-width:1100px/);
});

test("a small Home tile wraps onto two lines on a phone instead of cutting its count or day off", () => {
  const css = fs.readFileSync(path.join(__dirname, "../../household/web/appearance.css"), "utf8");
  const rule = css.match(/\.ui-family-home \.ui-home-summaries \.today-big \{([^}]*)\}/)[1];
  assert.match(rule, /-webkit-line-clamp:2/);
  assert.doesNotMatch(rule, /nowrap/);
});
