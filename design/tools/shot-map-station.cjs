// Renders design/mockup-map-station in every state, el and en, at 1440 and 390 px, and checks overflow,
// console errors and failed requests.
//   python3 -m http.server 8751 --bind 127.0.0.1          (from the repo's root: the map's glyphs are in apps/web)
//   pmtiles serve data/tiles --port=8750 --cors='*'
//   node design/tools/shot-map-station.cjs docs/evidence/f5-t1 [base]
const { chromium, STATES, BASE, open, pool } = require('./map-station-states.cjs');
const out = process.argv[2];
const base = process.argv[3] || BASE;
const only = process.env.ONLY; // e.g. ONLY=map-ready

// What a state's address cannot show: the map view with a station chosen, and the filters open.
const EXTRA = [
  { page: 'map', name: 'selected', query: 'state=ready&view=map', act: async (p) => { await p.locator('[data-show]').first().evaluate((b) => b.click()); } },
  { page: 'map', name: 'filters-open', query: 'state=filtered', act: async (p, width) => {
    if (width <= 860) await p.click('.fc--all');
    await p.click('[data-filter="plug"] summary');
  } },
  { page: 'station', name: 'chargers-open', query: 'state=ready', act: async (p) => { await p.locator('.kind details summary').first().click(); await p.locator('input[name="kwh"][value="50"]').check({ force: true }); } },
];
(async () => {
  const browser = await chromium.launch();
  const jobs = [];
  for (const lang of ['el', 'en']) for (const width of [1440, 390]) {
    for (const job of [...Object.entries(STATES).flatMap(([page, states]) => states.map((s) => ({ page, name: s, query: `state=${s}` }))), ...EXTRA]) {
      if (!only || `${job.page}-${job.name}`.startsWith(only)) jobs.push({ ...job, lang, width });
    }
  }
  const results = await pool(jobs, async (job) => {
    const { page, errs } = await open(browser, base, `${job.page}.html?${job.query}&lang=${job.lang}`, job.width, job.width > 500 ? 1 : 2);
    if (job.act) { await job.act(page, job.width); await page.waitForTimeout(600); }
    const file = `${out}/${job.page}-${job.name}-${job.lang}-${job.width}.png`;
    await page.screenshot({ path: file, fullPage: true });
    const ov = await page.evaluate(() => ({
      page: document.documentElement.scrollWidth - innerWidth,
      inner: [...document.querySelectorAll('main *')].filter((el) => el.clientWidth > 1 && el.scrollWidth > el.clientWidth + 1 && ['hidden', 'clip'].includes(getComputedStyle(el).overflowX) && !el.closest('.canvas, .sr-only') && !el.matches('.sr-only, .sslip, .around, .split__map, select')).map((el) => el.className).slice(0, 5),
    }));
    await page.close();
    return { ok: ov.page <= 0 && !ov.inner.length && !errs.length, line: `${file} overflow ${JSON.stringify(ov)} ${errs.join(' | ')}` };
  });
  const shots = results.length;
  const bad = results.filter((r) => !r.ok).length;
  results.forEach((r) => console.log(r.line));
  await browser.close();
  console.log(`${shots} shots, ${bad ? `${bad} with problems` : 'all clean'}`);
  process.exit(bad ? 1 : 0);
})();
