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

/** A fixture model in the API's shape; the curve as [soc, kW] pairs. */
const vehicle = (id, brand, model, variant, usable, consumption, maxKw, curve, estimate) => ({
  id, brand, model, variant, usable_kwh: usable, consumption_kwh_100km: consumption, dc_max_kw: maxKw,
  dc_curve: curve.map(([soc, kw]) => ({ soc, kw })), dc_curve_is_default: estimate,
});

/** A fixture network and a fixture charger in the API's shape. */
const network = (slug, name, stations, dc_stations, max_dc_kw) => ({ slug, name, stations, dc_stations, max_dc_kw, website: null });
const powerful = (id, name, brand, max_dc_kw, city) => ({ id, name, brand, max_dc_kw, address: { city } });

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
  // The reference fleet list's twelve rows and the Dacia its comparison names. Battery, DC power and
  // range are read off the image; the curves follow its sparklines and are set so that the app's
  // charging maths gives its minutes and order. The reference lists 23 models, so its button reads (23).
  '/vehicles': [
    vehicle('fx-smart-1', 'smart', '#1', 'Pure', 47, 18.8, 130, [[0, 124], [75, 130], [100, 10]], true),
    vehicle('fx-volkswagen-id-3', 'Volkswagen', 'ID.3', 'Pure', 52, 16.34, 145, [[0, 145], [50, 145], [100, 38]], false),
    vehicle('fx-mg-mg4-ev', 'MG', 'MG4 EV', 'Long Range', 61.7, 16.9, 135, [[0, 128], [75, 135], [100, 10]], true),
    vehicle('fx-volvo-ex30', 'Volvo', 'EX30', 'Single Motor ER', 64, 17.53, 153, [[0, 124], [75, 130], [100, 10]], true),
    vehicle('fx-kia-ev6', 'Kia', 'EV6', 'Long Range 2WD', 77.4, 18.5, 250, [[0, 238], [75, 250], [100, 10]], true),
    vehicle('f971d26b-2207-45d1-869b-6721d0b38a9b', 'Tesla', 'Model Y', 'Long Range AWD Launch Series', 75, 16.73, 250, [[0, 250], [50, 250], [80, 98], [100, 22]], false),
    vehicle('fx-tesla-model-3', 'Tesla', 'Model 3', 'Long Range RWD', 75, 13.8, 250, [[0, 250], [50, 250], [80, 98], [100, 22]], false),
    vehicle('fx-hyundai-ioniq-5', 'Hyundai', 'IONIQ 5', 'Long Range 2WD', 74, 18.5, 233, [[0, 206], [47, 228], [48, 174], [60, 174], [70, 165], [72, 109], [84, 109], [100, 5]], false),
    vehicle('fx-citroen-e-c4', 'Citroën', 'e-C4', null, 46.3, 15.97, 100, [[0, 100], [50, 100], [100, 27]], false),
    vehicle('fx-bmw-i4', 'BMW', 'i4', 'eDrive40', 80.7, 17.17, 207, [[0, 197], [75, 207], [100, 10]], true),
    vehicle('fx-peugeot-e-208', 'Peugeot', 'e-208', '51 kWh', 48.1, 15.52, 100, [[0, 100], [50, 100], [100, 30]], false),
    vehicle('fx-renault-megane-e-tech', 'Renault', 'Megane E-Tech', 'EV60 130hp', 60, 15.79, 129, [[0, 129], [50, 129], [100, 20]], false),
    vehicle('005874fa-8049-4ee7-925c-d46134d024d4', 'Dacia', 'Spring Electric 45', null, 25, 14.56, 34, [[0, 34], [30, 34], [50, 31], [80, 25], [100, 12]], false),
  ],
  // The reference's summary: the total, the drivers' three figures and the strongest chargers.
  '/stations/summary': {
    total: 4591, dc_150kw_plus: 195, dc_50kw_plus: 883,
    sockets: [{ socket: 'T2_COMBO', count: 2260 }],
    most_powerful: [
      powerful('fx-s1', 'nrg - Detox mobile Engaia Πλατύκαμπος', 'nrg incharge', 500, 'Λάρισα'),
      powerful('fx-s2', 'nrg - AVIN Άγιος Κωνσταντίνος', 'nrg incharge', 500, 'Άγιος Κωνσταντίνος'),
      powerful('fx-s3', 'Chargespot - Alesco EKO Λιτόχωρο DC', 'Chargespot', 480, 'Λιτόχωρο'),
      powerful('fx-s4', 'nrg - Optima bank Marousi', 'nrg incharge', 480, 'Μαρούσι'),
      powerful('fx-s5', 'Chargespot - Alesco EKO Κομοτηνή DC', 'Chargespot', 480, 'Κομοτηνή'),
    ],
  },
  // The reference table's twelve networks and the 21 on its last line. The reference prints no
  // update time, so the stamp's time is made up for the fixture.
  '/networks': [
    network('nrg', 'nrg incharge', 1082, 239, 500), network('deiblue', 'ΔΕΗ blue', 1073, 338, 360),
    network('chargespot', 'Chargespot', 511, 54, 480), network('joltie', 'Joltie', 436, 90, 160),
    network('eko', 'EKO Charge&Go', 329, 249, 360), network('blink', 'Blink', 312, 4, 50),
    network('evloader', 'EV Loader', 236, 9, 240), network('lidl', 'Lidl', 93, 93, 50),
    network('electrip', 'electrip', 90, 68, 400), network('evziiin', 'EVziiin', 66, 3, 75),
    network('fortizo', 'Fortizo', 63, 7, 180), network('chargeplus', 'ChargePlus', 35, 0, null),
    ...[
      ['PlugQ', 26], ['AthensCharge', 20], ['eVplus', 19], ['Open Mobility', 13], ['EcoCharge Greece', 11],
      ['TotalEnergies', 10], ['AcroVolt', 9], ['Tesla Supercharger', 8], ['HPΩN Pulse', 4], ['Zap Taxi Club', 4],
      ['Procredit Bank', 3], ['CEV', 2], ['EVPoint', 2], ['Fysiko Aerio', 1], ['ChargePoint', 1], ['ΔΕΗ blue', 1],
      ['Incharge', 1], ['ΟΑΣΘ', 1], ['Spark EV', 1], ['WATT AND VOLT', 1], ['SOLAR EV CHARGING STATION', 1],
    ].map(([name, stations], i) => network(`fx-other-${i + 1}`, name, stations, 0, null)),
  ],
  '/meta': { myfah: { updated_at: '2026-12-16T12:32:00Z', stations: 4591 } },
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
