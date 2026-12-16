// usage: node shot-home.cjs <width> <out-prefix> [--fixture] [--path=/en]
// Screenshots the home page behind Caddy (:8740), fold and full page, and prints the horizontal
// overflow and any console errors. Without --fixture the page talks to the real API.
// --fixture answers /api/v1 with the values the approved reference shows (design/reference-*-fold.png),
// for layout comparison only: they are not live data and the shots must be labelled as fixtures.
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const FIXTURE = {
  '/handover/points': [{ id: 'ath-airport', name: 'Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»', name_en: 'Athens International Airport' }],
  '/vehicles': [{ id: 'f971d26b-2207-45d1-869b-6721d0b38a9b', brand: 'Tesla', model: 'Model Y', variant: 'Long Range AWD' }],
  '/stations/summary': { total: 4591 },
};

(async () => {
  const args = process.argv.slice(2);
  const width = Number(args[0] || 1440);
  const out = args[1] || 'home';
  const fixture = args.includes('--fixture');
  const path = (args.find((a) => a.startsWith('--path=')) || '--path=/').slice('--path='.length);

  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const ctx = await b.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: 1 });
  if (fixture) {
    await ctx.route('**/api/v1/**', (route) => {
      const { pathname } = new URL(route.request().url());
      const body = FIXTURE[pathname.replace('/api/v1', '')];
      if (body) return route.fulfill({ json: body });
      return route.fulfill({ status: 404, contentType: 'application/problem+json', body: JSON.stringify({ status: 404, code: 'not_found' }) });
    });
  }
  const p = await ctx.newPage();
  const logs = [];
  p.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') logs.push(`${m.type()}: ${m.text()}`); });
  p.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
  p.on('requestfailed', (r) => logs.push(`reqfail: ${r.url()} ${r.failure() && r.failure().errorText}`));
  p.on('response', (r) => { if (r.url().includes('/api/')) logs.push(`api: ${r.status()} ${new URL(r.url()).pathname}`); });

  await p.goto(`http://localhost:8740${path}`, { waitUntil: 'networkidle' });
  await p.waitForTimeout(2500);
  // Scroll through so lazy images and observers fire, then back to the top.
  const h = await p.evaluate(() => document.body.scrollHeight);
  for (let y = 0; y < h; y += 700) { await p.evaluate((yy) => window.scrollTo(0, yy), y); await p.waitForTimeout(120); }
  await p.waitForTimeout(1000);
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(400);
  await p.screenshot({ path: `${out}-full.png`, fullPage: true });
  await p.screenshot({ path: `${out}-fold.png` });
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  console.log(JSON.stringify({ width, path, fixture, height: h, overflow, logs }, null, 1));
  await b.close();
})();
