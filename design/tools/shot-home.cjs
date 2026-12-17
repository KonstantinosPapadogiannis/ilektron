// usage: node shot-home.cjs <width> <out-prefix> [--fixture] [--path=/en] [--hold=/a,/b] [--fail=/a,/b]
// Screenshots the home page behind Caddy (:8740), fold and full page, and prints the horizontal
// overflow and any console errors. Also crops the charging slip (#plan) to <out-prefix>-slip.png and the
// handover points board (#points, under its photo) to <out-prefix>-points.png. Without --fixture the page
// talks to the real API.
// --fixture answers /api/v1 with the values the approved reference shows (design/reference-*.png),
// for layout comparison only: they are not live data and the shots must be labelled as fixtures.
// --hold never answers the given /api/v1 paths (their loading states); --fail answers them with 500.
// Chromium runs with SwiftShader, so the slip's MapLibre basemap draws without a GPU.
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const FIXTURE = {
  // The reference board's points and counts (design/reference-desktop-full.png), read off the image.
  '/handover/points': [
    { id: 'ath-airport', name: 'Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»', name_en: 'Athens International Airport', stations: 116, dc_stations: 28, dc_50kw_plus: 17 },
    { id: 'piraeus-port', name: 'Λιμάνι Πειραιά', name_en: 'Port of Piraeus', stations: 333, dc_stations: 97, dc_50kw_plus: 54 },
    { id: 'rafina-port', name: 'Λιμάνι Ραφήνας', name_en: 'Port of Rafina', stations: 52, dc_stations: 11, dc_50kw_plus: 5 },
    { id: 'larissis', name: 'Σταθμός Λαρίσης', name_en: 'Larissa Station', stations: 607, dc_stations: 169, dc_50kw_plus: 98 },
    { id: 'syntagma', name: 'Σύνταγμα', name_en: 'Syntagma', stations: 590, dc_stations: 164, dc_50kw_plus: 101 },
    { id: 'glyfada', name: 'Γλυφάδα', name_en: 'Glyfada', stations: 231, dc_stations: 58, dc_50kw_plus: 42 },
    { id: 'skg-airport', name: 'Αεροδρόμιο Θεσσαλονίκης «Μακεδονία»', name_en: 'Thessaloniki Airport', stations: 124, dc_stations: 41, dc_50kw_plus: 30 },
    { id: 'her-airport', name: 'Αεροδρόμιο Ηρακλείου', name_en: 'Heraklion Airport', stations: 81, dc_stations: 23, dc_50kw_plus: 17 },
    { id: 'cha-airport', name: 'Αεροδρόμιο Χανίων', name_en: 'Chania Airport', stations: 20, dc_stations: 5, dc_50kw_plus: 4 },
    { id: 'rho-airport', name: 'Αεροδρόμιο Ρόδου', name_en: 'Rhodes Airport', stations: 15, dc_stations: 4, dc_50kw_plus: 3 },
  ],
  '/vehicles': [{ id: 'f971d26b-2207-45d1-869b-6721d0b38a9b', brand: 'Tesla', model: 'Model Y', variant: 'Long Range AWD Launch Series' }],
  '/stations/summary': { total: 4591 },
  // The reference slip; station coordinates are read off the reference map, not surveyed.
  '/handover/plan': {
    origin: { id: 'ath-airport', lat: 37.9364, lon: 23.9445 },
    soc_from: 20, soc_to: 80, energy_kwh: 45, range_added_km: 269, stations_considered: 213,
    options: [
      { station: { name: 'DEI blue - ΔΑΑ Στάθμευση μικρής διάρκειας Β', brand: 'DEI Blue', location: { coordinates: [23.945, 37.9378] }, opening_hours: '24/7', address: { city: 'Σπάτα' }, access: null },
        distance_m: 168, current: 'DC', socket: 'T2_COMBO', station_kw: 180, minutes: 16 },
      { station: { name: 'DEI blue - ΔΑΑ Στάθμευση μικρής διάρκειας 1', brand: 'DEI Blue', location: { coordinates: [23.944, 37.9352] }, opening_hours: '24/7', address: { city: 'Σπάτα' }, access: null },
        distance_m: 140, current: 'DC', socket: 'T2_COMBO', station_kw: 160, minutes: 18 },
      { station: { name: 'nrg - Shell 118 Αεροδρόμιο', brand: 'nrg incharge', location: { coordinates: [23.9298, 37.9278] }, opening_hours: '24/7', address: { city: 'Σπάτα' }, access: null },
        distance_m: 1600, current: 'DC', socket: 'T2_COMBO', station_kw: 180, minutes: 16 },
      { station: { name: 'nrg - AVIN Μαρκόπουλο', brand: 'nrg incharge', location: { coordinates: [23.94, 37.8933] }, opening_hours: '24/7', address: { city: 'Μαρκόπουλο' }, access: null },
        distance_m: 5420, current: 'DC', socket: 'T2_COMBO', station_kw: 180, minutes: 16 },
      { station: { name: 'nrg - My market Σπάτα', brand: 'nrg incharge', location: { coordinates: [23.9063, 37.966] }, opening_hours: '24/7', address: { city: 'Σπάτα' }, access: null },
        distance_m: 4800, current: 'DC', socket: 'T2_COMBO', station_kw: 150, minutes: 19 },
      { station: { name: 'nrg - Shell 483', brand: 'nrg incharge', location: { coordinates: [23.8791, 37.8886] }, opening_hours: '24/7', address: { city: 'Κορωπί' }, access: null },
        distance_m: 8400, current: 'DC', socket: 'T2_COMBO', station_kw: 180, minutes: 16 },
    ],
  },
};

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
  await p.screenshot({ path: `${out}-full.png`, fullPage: true });
  await p.screenshot({ path: `${out}-fold.png` });
  // The charging slip and the board on their own, for side-by-side comparison with the reference crops.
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
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  console.log(JSON.stringify({ width, path, fixture, hold, fail, map, height: h, overflow, logs }, null, 1));
  await b.close();
})();
