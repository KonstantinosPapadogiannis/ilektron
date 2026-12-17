// usage: node shot-home.cjs <width> <out-prefix> [--fixture] [--path=/en] [--hold=/a,/b] [--fail=/a,/b]
// Screenshots the home page behind Caddy (:8740), fold and full page, and prints the horizontal
// overflow and any console errors. Also crops the charging slip (#plan) to <out-prefix>-slip.png, the
// handover points board (#points, under its photo) to <out-prefix>-points.png, the fleet section
// (#fleet) to <out-prefix>-fleet.png, and the networks (#networks) and drivers (#drivers) sections to
// <out-prefix>-networks.png and <out-prefix>-drivers.png, and the contact form (#contact) to <out-prefix>-contact.png. Without --fixture the page talks to the real API.
// --fixture answers /api/v1 with the values the approved reference shows (design/reference-*.png),
// for layout comparison only: they are not live data and the shots must be labelled as fixtures.
// --hold never answers the given /api/v1 paths (their loading states); --fail answers them with 500.
// Chromium runs with SwiftShader, so the slip's MapLibre basemap draws without a GPU.
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const { execFileSync } = require('child_process');
const { FIXTURE } = require('./fixture.cjs');

(async () => {
  const args = process.argv.slice(2);
  const width = Number(args[0] || 1440);
  const out = args[1] || 'home';
  const fixture = args.includes('--fixture');
  const path = (args.find((a) => a.startsWith('--path=')) || '--path=/').slice('--path='.length);
  const list = (name) => ((args.find((a) => a.startsWith(`--${name}=`)) || '').split('=')[1] || '').split(',').filter(Boolean);
  const hold = list('hold');
  const fail = list('fail');

  const b = await chromium.launch({
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  const ctx = await b.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: 1 });
  if (fixture || hold.length || fail.length) {
    await ctx.route('**/api/v1/**', (route) => {
      const name = new URL(route.request().url()).pathname.replace('/api/v1', '');
      if (hold.includes(name)) return; // left pending
      if (fail.includes(name)) {
        return route.fulfill({ status: 500, contentType: 'application/problem+json', body: JSON.stringify({ status: 500, code: 'internal' }) });
      }
      if (!fixture) return route.continue();
      const body = FIXTURE[name];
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

  await p.goto(`http://localhost:8740${path}`, { waitUntil: hold.length ? 'load' : 'networkidle' });
  await p.waitForTimeout(2500);
  // The basemap fades in once it has drawn; tiles stream in by range request.
  const map = await p.waitForFunction(() => document.querySelector('#plan .maplibregl-canvas') && document.querySelector('#plan [class*="canvasReady"]'), null, { timeout: 20000 })
    .then(() => 'drawn', () => 'not drawn');
  await p.waitForTimeout(1500);
  // Scroll through so lazy images and observers fire, then back to the top.
  const h = await p.evaluate(() => document.body.scrollHeight);
  for (let y = 0; y < h; y += 700) { await p.evaluate((yy) => window.scrollTo(0, yy), y); await p.waitForTimeout(120); }
  // The board's split-flap counters start turning once it is in view; ten rows settle within about 2 s.
  await p.waitForTimeout(2500);
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(400);
  // One fullPage shot taller than about 8192 px repeats the top of the page below that line, so the
  // page is taken in 4000 px slices and stacked with ImageMagick.
  const fullH = await p.evaluate(() => document.documentElement.scrollHeight);
  const slices = [];
  for (let y = 0; y < fullH; y += 4000) {
    const f = `${out}-full-${slices.length}.tmp.png`;
    await p.screenshot({ path: f, fullPage: true, clip: { x: 0, y, width, height: Math.min(4000, fullH - y) } });
    slices.push(f);
  }
  execFileSync('convert', [...slices, '-append', `${out}-full.png`]);
  for (const f of slices) require('fs').unlinkSync(f);
  await p.screenshot({ path: `${out}-fold.png` });
  // The charging slip, the board, the fleet list, the networks and the drivers on their own, for side-by-side comparison with the reference crops.
  // Clipped from the page at the top, so the sticky header does not land on top of it. A crop can start
  // under another element: the board's starts under the section photo, which the full page shows.
  const crop = async (file, selector, under) => {
    const box = await p.evaluate(([sel, cut]) => {
      const r = document.querySelector(sel)?.getBoundingClientRect();
      if (!r) return null;
      const top = cut ? document.querySelector(cut).getBoundingClientRect().bottom : r.top;
      return { x: r.x, y: top + window.scrollY, width: r.width, height: r.bottom - top };
    }, [selector, under]);
    if (box) await p.screenshot({ path: `${out}-${file}.png`, fullPage: true, clip: box });
  };
  await crop('slip', '#plan');
  await crop('points', '#points', '#points > figure');
  await crop('fleet', '#fleet');
  await crop('networks', '#networks');
  await crop('drivers', '#drivers');
  await crop('contact', '#contact');
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  console.log(JSON.stringify({ width, path, fixture, hold, fail, map, height: h, overflow, logs }, null, 1));
  await b.close();
})();
