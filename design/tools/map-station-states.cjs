// The states of design/mockup-map-station, shared by its shots and its audit.
let playwright;
try { playwright = require('playwright'); } catch { playwright = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright'); }
const STATES = {
  map: ['ready', 'filtered', 'loading', 'empty', 'nowhere', 'error'],
  station: ['ready', 'parking', 'noprice', 'novat', 'stale', 'loading', 'missing', 'error'],
  point: ['cold', 'hot', 'mild', 'unavailable', 'loading', 'empty', 'missing', 'error'],
};
const BASE = 'http://127.0.0.1:8751/design/mockup-map-station/';
/** Opens a page and waits until its map has drawn; collects console errors and failed requests. */
async function open(browser, base, path, width, dpr = 1) {
  const page = await browser.newPage({ viewport: { width, height: width > 500 ? 900 : 844 }, deviceScaleFactor: dpr, reducedMotion: 'reduce' });
  const errs = [];
  // The app's own glyphs cover Latin, Greek and Cyrillic; MapLibre draws the few other letters itself.
  page.on('console', (m) => { if (m.type() === 'error' && !m.location().url.includes('/public/map/fonts/')) errs.push(m.text().slice(0, 200)); });
  page.on('pageerror', (e) => errs.push(`pageerror ${e.message}`));
  page.on('requestfailed', (r) => { if (r.failure()?.errorText !== 'net::ERR_ABORTED') errs.push(`failed ${r.url()}`); });
  await page.goto(base + path);
  await page.waitForFunction(() => document.documentElement.dataset.ready === '1', null, { timeout: 30000 });
  await page.evaluate(() => document.fonts.ready);
  return { page, errs };
}
/** Runs the jobs `at` at a time, each in its own page, and returns their results in order. */
async function pool(jobs, run, at = Number(process.env.AT) || 4) {
  const results = [];
  let next = 0;
  await Promise.all(Array.from({ length: at }, async () => {
    while (next < jobs.length) { const i = next++; results[i] = await run(jobs[i]); }
  }));
  return results;
}
module.exports = { chromium: playwright.chromium, STATES, BASE, open, pool };
