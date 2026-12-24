// usage: node design/tools/shot-slip.cjs <outdir> [state,state...]
// The charging slip (#plan) in the states of Φ4-T4, at 1440 and 390 px, in Greek and English,
// behind Caddy (:8740). Writes <outdir>/slip-<state>-<lang>-<width>.png and prints, per shot, the
// slip's status text, its rows and any console error.
//   live      the real API: the plan made on load (the default model from Athens Airport)
//   hours     the real API: the plan from the port of Piraeus, whose rows carry weekly hours
//             also at 360 and 320 px, with the lines each hours tag took
//   routing   the plan request answered 503 routing_unavailable by this script
//   server    the plan request answered 500 internal_error by this script
//   empty     the real plan with its options removed by this script
//   emptyYou  the same from the device's position (Syntagma, OSM node 5374534510)
//   hard      the real plan made on load, with the hours of rows 1 and 2 replaced by the two
//             hardest weeks of the registry, to see how their tags break (those are not the hours
//             of these stations); at the same widths as hours
// Only live and hours are live data; the others are rendered states of the real page. Every shot
// also prints, per hours tag, its lines as drawn and whether any part ran out of the row.
// Chromium runs with SwiftShader, so the slip's MapLibre basemap draws without a GPU.
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const out = process.argv[2] || '.';
const only = (process.argv[3] || '').split(',').filter(Boolean);
const STATES = ['live', 'hours', 'routing', 'server', 'empty', 'emptyYou', 'hard'];
const LABEL = {
  el: { point: 'Σημείο παράδοσης', go: 'Βρες φορτιστή' },
  en: { point: 'Handover point', go: 'Find a charger' },
};
// The hardest weeks of the registry, as docs/evidence/f4-t4/hours.txt reads them: the longest tag
// (GR-PPC-Scs42726-L) and the longest group of days (GR-HEC-SE003).
const days = (from, to, ...periods) =>
  Array.from({ length: to - from + 1 }, (_, i) => periods.map(([begin, end]) => ({ weekday: from + i, begin, end }))).flat();
const HARD = [
  [
    ...days(1, 1, ['08:30', '16:30']),
    ...days(2, 2, ['08:30', '14:30'], ['16:30', '18:00']),
    ...days(3, 3, ['08:30', '16:30']),
    ...days(4, 5, ['08:30', '14:30'], ['16:30', '18:00']),
    ...days(6, 6, ['10:30', '13:00']),
  ],
  [
    ...days(1, 5, ['00:00', '01:59'], ['06:00', '23:59']),
    ...days(6, 6, ['00:00', '23:59']),
    ...days(7, 7, ['00:00', '01:59'], ['06:00', '23:59']),
  ],
];
const problem = (status, code) => ({
  status,
  contentType: 'application/problem+json',
  body: JSON.stringify({ type: 'about:blank', title: 'Test answer', status, code }),
});

(async () => {
  const browser = await chromium.launch({
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  for (const state of STATES.filter((s) => !only.length || only.includes(s))) {
    for (const lang of ['el', 'en']) {
      for (const width of state === 'hours' || state === 'hard' ? [1440, 390, 360, 320] : [1440, 390]) {
        const ctx = await browser.newContext({
          viewport: { width, height: width < 600 ? 844 : 900 },
          deviceScaleFactor: width < 600 ? 2 : 1,
          geolocation: { latitude: 37.9755, longitude: 23.73567 },
          permissions: ['geolocation'],
        });
        await ctx.route('**/api/v1/handover/plan', async (route) => {
          if (state === 'routing') return route.fulfill(problem(503, 'routing_unavailable'));
          if (state === 'server') return route.fulfill(problem(500, 'internal_error'));
          if (state === 'empty' || state === 'emptyYou') {
            const real = await route.fetch();
            return route.fulfill({ response: real, json: { ...(await real.json()), options: [] } });
          }
          if (state === 'hard') {
            const real = await route.fetch();
            const plan = await real.json();
            HARD.forEach((regular, i) => { plan.options[i].station.hours = { always: false, regular }; });
            return route.fulfill({ response: real, json: plan });
          }
          return route.continue();
        });
        const page = await ctx.newPage();
        const logs = [];
        page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') logs.push(`${m.type()}: ${m.text().slice(0, 160)}`); });
        page.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
        await page.goto(`http://localhost:8740${lang === 'en' ? '/en' : '/'}`, { waitUntil: 'networkidle' });
        const settled = () => page.waitForFunction(() => document.querySelector('#plan article')?.getAttribute('aria-busy') === 'false', null, { timeout: 20000 });
        await settled();
        if (state === 'hours' || state === 'emptyYou') {
          await page.getByLabel(LABEL[lang].point, { exact: true }).selectOption(state === 'hours' ? 'piraeus-port' : '__geo');
          await page.getByRole('button', { name: LABEL[lang].go }).click();
          await page.waitForTimeout(300);
          await settled();
        }
        await page.waitForFunction(() => document.querySelector('#plan [class*="canvasReady"]'), null, { timeout: 20000 }).catch(() => logs.push('map not drawn'));
        await page.evaluate(() => document.fonts.ready);
        // Rows slide in one after another; let them land, and the map's flight end.
        await page.waitForTimeout(1800);
        await page.locator('#plan').scrollIntoViewIfNeeded();
        const file = `${out}/slip-${state}-${lang}-${width}.png`;
        // Clipped from the page at the top, as shot-home.cjs does, so the sticky header does not land on the slip.
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(300);
        const box = await page.evaluate(() => {
          const r = document.querySelector('#plan').getBoundingClientRect();
          return { x: r.x, y: r.y + window.scrollY, width: r.width, height: r.height };
        });
        await page.screenshot({ path: file, fullPage: true, clip: box });
        const seen = await page.evaluate(() => {
          // An hours tag as drawn: its label and unbroken pieces put together by the line they sit on.
          const lines = (tag) => {
            const label = document.createRange();
            label.selectNodeContents(tag.firstChild);
            const parts = [{ text: tag.firstChild.textContent.trim(), box: label.getBoundingClientRect() }];
            for (const piece of tag.querySelectorAll('[class*="unbroken"]')) parts.push({ text: piece.textContent, box: piece.getBoundingClientRect() });
            const rows = [];
            for (const part of parts) {
              const row = rows.find((r) => Math.abs(r.top - part.box.top) < part.box.height / 2);
              if (row) row.text += ` ${part.text}`;
              else rows.push({ top: part.box.top, text: part.text });
            }
            const room = tag.closest('p').getBoundingClientRect().right + 0.5;
            return { lines: rows.map((r) => r.text), inside: parts.every((part) => part.box.right <= room) };
          };
          return {
            status: document.querySelector('#plan [aria-live]')?.innerText.replace(/\s+/g, ' ').trim(),
            note: document.querySelector('#plan [class*="note"]')?.innerText.trim(),
            rows: [...document.querySelectorAll('#plan ol:not([aria-hidden]) > li')].map((li) => li.innerText.replace(/\s+/g, ' ').trim()),
            overflow: document.documentElement.scrollWidth - innerWidth,
            hours: [...new Set([...document.querySelectorAll('#plan [class*="hoursGroup"]')].map((g) => g.parentElement))].map(lines),
          };
        });
        console.log(JSON.stringify({ file, ...seen, logs }));
        await ctx.close();
      }
    }
  }
  await browser.close();
})();
