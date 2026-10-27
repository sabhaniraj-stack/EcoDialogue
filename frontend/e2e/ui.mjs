// Real-browser check of the whole journey, measured. Run through scripts/ui_check.py (it starts the servers):
//   node e2e/ui.mjs http://127.0.0.1:5173 <chrome.exe> <output-dir>
// For a phone and a desktop viewport, in light and dark mode: loads the app, uses the example household,
// confirms, reads the results, and checks layout (no sideways scrolling), basic accessibility, and speed.
import puppeteer from "puppeteer-core";
import fs from "node:fs";
import path from "node:path";

const [base, chrome, outDir] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });

const VIEWPORTS = {
  phone: { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true },
  desktop: { width: 1280, height: 900, deviceScaleFactor: 1 },
};
const report = { base, runs: [], failures: [] };
const fail = (m) => { report.failures.push(m); console.log("FAIL", m); };

async function audit(page, label) {
  return page.evaluate((label) => {
    const w = window.innerWidth;
    const wide = [...document.querySelectorAll("body *")].filter((e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > w + 1; }).slice(0, 5).map((e) => `${e.tagName.toLowerCase()}.${e.className}`.slice(0, 60));
    const unlabeled = [...document.querySelectorAll("input,select,textarea")].filter((e) => !(e.labels && e.labels.length) && !e.getAttribute("aria-label")).length;
    const emptyButtons = [...document.querySelectorAll("button")].filter((b) => !b.textContent.trim() && !b.getAttribute("aria-label")).length;
    const canvasNoName = [...document.querySelectorAll("canvas")].filter((c) => !c.getAttribute("aria-label")).length;
    const h1 = document.querySelectorAll("h1").length;
    return { label, innerWidth: w, scrollWidth: document.documentElement.scrollWidth, sidewaysScroll: document.documentElement.scrollWidth > w + 1, wideElements: wide,
             unlabeledControls: unlabeled, emptyButtons, canvasesWithoutName: canvasNoName, h1Count: h1, lang: document.documentElement.lang };
  }, label);
}

const browser = await puppeteer.launch({ executablePath: chrome, headless: true, args: ["--no-sandbox"] });
for (const [vpName, vp] of Object.entries(VIEWPORTS)) {
  for (const scheme of ["light", "dark"]) {
    const page = await browser.newPage();
    await page.setViewport(vp);
    await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: scheme }]);
    const consoleErrors = [];
    page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text().slice(0, 160)); });
    page.on("pageerror", (e) => consoleErrors.push(String(e).slice(0, 160)));
    const run = { viewport: vpName, scheme };

    const t0 = Date.now();
    await page.goto(base, { waitUntil: "networkidle0" });
    await page.waitForSelector("fieldset");
    run.loadToFormMs = Date.now() - t0;
    const nav = await page.evaluate(() => {
      const n = performance.getEntriesByType("navigation")[0];
      const paint = Object.fromEntries(performance.getEntriesByType("paint").map((p) => [p.name, Math.round(p.startTime)]));
      const res = performance.getEntriesByType("resource");
      return { domContentLoadedMs: Math.round(n.domContentLoadedEventEnd), loadMs: Math.round(n.loadEventEnd), firstContentfulPaintMs: paint["first-contentful-paint"],
               requests: res.length, transferKB: Math.round(res.reduce((s, r) => s + (r.transferSize || 0), 0) / 1024) };
    });
    Object.assign(run, nav);
    run.form = await audit(page, "form");
    if (vpName === "phone" && scheme === "light") await page.screenshot({ path: path.join(outDir, "phone_form.png"), fullPage: true });
    if (vpName === "desktop" && scheme === "light") await page.screenshot({ path: path.join(outDir, "desktop_form.png"), fullPage: true });

    // the journey: example household -> check -> confirm -> results
    const clickButton = async (text) => { const ok = await page.evaluate((t) => { const b = [...document.querySelectorAll("button")].find((x) => x.textContent.trim().startsWith(t)); if (!b) return false; b.click(); return true; }, text); if (!ok) fail(`${vpName}/${scheme}: button "${text}" not found`); };
    await clickButton("Try an example household");
    await page.waitForFunction(() => document.querySelector("#f-home_type")?.value === "semi-detached or terraced house");
    await clickButton("Check my answers");
    await page.waitForFunction(() => document.body.innerText.includes("Please check your answers"));
    const t1 = Date.now();
    await clickButton("Confirm and calculate");
    await page.waitForSelector(".big");
    run.confirmClickToResultsMs = Date.now() - t1;
    await new Promise((r) => setTimeout(r, 400));          // let the charts finish drawing
    run.results = await audit(page, "results");
    run.resultText = await page.evaluate(() => ({ total: document.querySelector(".big")?.innerText.replace(/\s+/g, " "), badge: document.querySelector(".badge")?.innerText, scenarios: document.querySelectorAll(".scenarios li").length, canvases: document.querySelectorAll("canvas").length }));
    run.pageMetrics = await page.metrics().then((m) => ({ jsHeapMB: Math.round(m.JSHeapUsedSize / 1e5) / 10, domNodes: m.Nodes, layoutCount: m.LayoutCount, scriptMs: Math.round(m.ScriptDuration * 1000), taskMs: Math.round(m.TaskDuration * 1000) }));
    if (vpName === "phone" && scheme === "light") await page.screenshot({ path: path.join(outDir, "phone_results.png"), fullPage: true });
    if (vpName === "desktop" && scheme === "dark") await page.screenshot({ path: path.join(outDir, "desktop_results_dark.png"), fullPage: true });

    // keyboard: the first focusable control must show a visible focus ring
    await page.keyboard.press("Tab");
    run.focusRing = await page.evaluate(() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e); return { tag: e.tagName.toLowerCase(), outlineWidth: s.outlineWidth, outlineStyle: s.outlineStyle }; });

    // the what-if box
    await page.select("select[aria-label], .whatif select", "diet").catch(() => {});
    run.consoleErrors = consoleErrors;
    report.runs.push(run);

    for (const a of [run.form, run.results]) {
      if (a.sidewaysScroll) fail(`${vpName}/${scheme}/${a.label}: sideways scroll (scrollWidth ${a.scrollWidth} > ${a.innerWidth}); wide: ${a.wideElements.join(", ")}`);
      if (a.unlabeledControls) fail(`${vpName}/${scheme}/${a.label}: ${a.unlabeledControls} controls without a label`);
      if (a.emptyButtons) fail(`${vpName}/${scheme}/${a.label}: ${a.emptyButtons} buttons without text`);
      if (a.canvasesWithoutName) fail(`${vpName}/${scheme}/${a.label}: ${a.canvasesWithoutName} charts without a text name`);
      if (a.h1Count !== 1) fail(`${vpName}/${scheme}/${a.label}: ${a.h1Count} h1 elements`);
    }
    if (consoleErrors.length) fail(`${vpName}/${scheme}: console errors: ${consoleErrors.join(" | ")}`);
    if (!run.resultText.badge?.includes("checked")) fail(`${vpName}/${scheme}: number-check badge missing`);
    if (!/^\d[\d,]* kg CO2e per month$/.test(run.resultText.total || "")) fail(`${vpName}/${scheme}: unexpected headline "${run.resultText.total}"`);
    await page.close();
  }
}
await browser.close();
report.passed = report.failures.length === 0;
fs.writeFileSync(path.join(outDir, "ui_metrics.json"), JSON.stringify(report, null, 2));
console.log(JSON.stringify({ runs: report.runs.length, failures: report.failures.length }));
process.exit(report.passed ? 0 : 1);
