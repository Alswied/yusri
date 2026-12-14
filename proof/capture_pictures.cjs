// SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
// SPDX-License-Identifier: AGPL-3.0-or-later
// Takes the pictures of the README, the guides and the story pages from the demo household (proof/demo.py) with a headless Chrome, at full quality.
//
//   .venv/bin/python proof/demo.py /tmp/yusri-demo 8093 &
//   node proof/capture_pictures.cjs http://127.0.0.1:8093 docs/images [name ...]
//
// Wide pictures are a 1440 x 900 desktop saved at that size; phone pictures are 375 x 812 at twice the pixels.
// Nothing here talks to a real household: it only reads what the demo serves. Needs Node 22+ (built-in WebSocket)
// and Google Chrome.
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const BASE = process.argv[2] || "http://127.0.0.1:8093";
const OUT = process.argv[3] || "docs/images";
const ONLY = process.argv.slice(4);
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const PORT = 9333;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Looks: the grown-ups use Snow, the children Explorers with the playful, kid-friendly font.
const SNOW = { version: 1, style: "family", appearance: "light", canvas: "rosewood", decoration: "botanical", motion: "reduced", textSize: 100, theme: "snow" };
const KIDS = { version: 1, style: "family", appearance: "light", canvas: "rosewood", decoration: "botanical", motion: "reduced", textSize: 100, theme: "explorers", typography: "playful" };

const WIDE = { w: 1440, h: 900, dpr: 1, mobile: false };
const PHONE = { w: 375, h: 812, dpr: 2, mobile: true };

// JS helpers that run inside the page.
const HELPERS = `
  window.__go = async (n) => { const m = await import('/chrome.js'); m.go(n); };
  window.__label = (label) => { const el = [...document.querySelectorAll('button')].find((b) => b.offsetParent !== null && b.getAttribute('aria-label') === label); if (!el) throw new Error('no button: ' + label); el.click(); };
  window.__click = (text, root = document) => {
    const want = text.toLowerCase();
    const all = [...root.querySelectorAll('button, a, [role=tab], [role=button], label, summary')].filter((e) => e.offsetParent !== null);
    const el = all.find((e) => e.textContent.trim().toLowerCase() === want) || all.find((e) => e.textContent.trim().toLowerCase().startsWith(want));
    if (!el) throw new Error('no control: ' + text);
    el.click();
  };
`;

// Each picture: file, size, who, look, and the page-side steps that bring it on screen.
const SHOTS = [
  // --- wide, Lena, Snow
  { f: "home.jpg", ...WIDE, who: "Lena", look: SNOW, steps: [] },
  { f: "statistics.jpg", ...WIDE, who: "Lena", look: SNOW, steps: ["await __go('statistics')"] },
  { f: "purchases.jpg", ...WIDE, who: "Lena", look: SNOW, steps: ["await __go('purchases')"] },
  { f: "prices.jpg", ...WIDE, who: "Lena", look: SNOW, steps: ["await __go('purchases')", "__click('Prices')"] },
    // --- phone
  { f: "home-phone.jpg", ...PHONE, who: "Lena", look: SNOW, steps: [] },
  { f: "children.jpg", ...PHONE, who: "Lena", look: SNOW, steps: ["await __go('kids')"] },
];

class Cdp {
  constructor(ws) { this.ws = ws; this.id = 0; this.pending = new Map(); ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && this.pending.has(d.id)) { const { ok, bad } = this.pending.get(d.id); this.pending.delete(d.id); d.error ? bad(new Error(JSON.stringify(d.error))) : ok(d.result); } }; }
  send(method, params = {}) { const id = ++this.id; this.ws.send(JSON.stringify({ id, method, params })); return new Promise((ok, bad) => this.pending.set(id, { ok, bad })); }
  async eval(expression) {
    const r = await this.send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  }
}

async function main() {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "yusri-pics-"));
  const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, "--hide-scrollbars",
    "--no-first-run", "--disable-gpu", "--font-render-hinting=none", "about:blank"], { stdio: "ignore" });
  try {
    let target;
    for (let i = 0; i < 50 && !target; i++) {
      await sleep(300);
      try { target = (await (await fetch(`http://127.0.0.1:${PORT}/json`)).json()).find((t) => t.type === "page"); } catch { /* not up yet */ }
    }
    if (!target) throw new Error("Chrome did not start");
    const ws = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((ok, bad) => { ws.onopen = ok; ws.onerror = bad; });
    const cdp = new Cdp(ws);
    await cdp.send("Page.enable");
    await cdp.send("Network.enable");
    const people = await (await fetch(`${BASE}/api/people`)).json();
    const idOf = (name) => String(people.find((p) => p.name === name).id);
    fs.mkdirSync(OUT, { recursive: true });
    for (const s of SHOTS) {
      if (ONLY.length && !ONLY.includes(s.f) && !ONLY.includes(s.f.replace(/\.jpg$/, ""))) continue;
      await cdp.send("Emulation.setDeviceMetricsOverride", { width: s.w, height: s.h, deviceScaleFactor: s.dpr, mobile: s.mobile });
      await cdp.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "light" }, { name: "prefers-reduced-motion", value: "reduce" }] });
      const id = idOf(s.who);
      // A person's look lives on the server and replaces the browser's copy at sign-in, so it is set there.
      const put = await fetch(`${BASE}/api/people/${id}/prefs`, { method: "PUT", headers: { "content-type": "application/json" },
        body: JSON.stringify({ values: { appearance: JSON.stringify(s.look) } }) });
      if (!put.ok) throw new Error(`could not set the look for ${s.who}: ${put.status}`);
      await cdp.send("Page.navigate", { url: BASE + "/" });
      await sleep(1200);
      await cdp.send("Network.clearBrowserCookies");
      await cdp.eval(`(async () => { await fetch('/api/session', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ person_id: ${id} }) });
        localStorage.clear();
        localStorage.setItem('lang','en'); localStorage.setItem('person','${id}'); localStorage.setItem('lastPerson','${id}');
        localStorage.setItem('appearance.v1.user.${id}', ${JSON.stringify(JSON.stringify(s.look))});
        localStorage.setItem('appearance.v1', ${JSON.stringify(JSON.stringify(s.look))}); return true; })()`);
      await cdp.send("Page.navigate", { url: BASE + "/" });
      await sleep(2500);
      await cdp.eval(HELPERS);
      for (const step of s.steps) { await cdp.eval(`(async () => { ${step}; return true; })()`); await sleep(1500); }
      // Snow's flakes are drawn over the page; held still in a picture one can sit on a word, so they are left out.
      await cdp.eval(`(() => { const st = document.createElement('style'); st.textContent = 'body::after, header::after { display: none !important; }'; document.head.appendChild(st); return true; })()`);
      await sleep(1500);
      const shot = await cdp.send("Page.captureScreenshot", { format: "jpeg", quality: 90, captureBeyondViewport: false });
      const file = path.join(OUT, s.f);
      fs.writeFileSync(file, Buffer.from(shot.data, "base64"));
      console.log(`${s.f.padEnd(24)} ${s.w}x${s.h} @${s.dpr}  ${(fs.statSync(file).size / 1024).toFixed(0)} KB`);
    }
    ws.close();
  } finally {
    chrome.kill();
    await sleep(800);
    try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* the temporary profile is left for the system to clear */ }
  }
}
main().catch((e) => { console.error(e); process.exit(1); });
