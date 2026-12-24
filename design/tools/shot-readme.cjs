// README screenshots: node design/tools/shot-readme.cjs <out-dir>, against the running stack on :8740.
// Every section of the home page as one full-width band, in Greek at 1440 px, the folds and the slip
// in English, the phone at 390 px (dpr 2), the whole page in one strip, and the API reference.
// Live data only: the slip is the plan the page makes on load (the default model from Athens Airport),
// and the device's position, when asked, is Syntagma (OSM node 5374534510).
// It writes PNGs and prints, per page, the console errors and the slip's rows; docs/screenshots/README.md
// has the ImageMagick commands that turn them into the files the README shows.
// Chromium runs with SwiftShader, so the slip's MapLibre basemap draws without a GPU.
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const out = process.argv[2] || '.';
const BASE = 'http://localhost:8740';
const SECTIONS = ['hero', 'plan', 'points', 'fleet', 'networks', 'drivers', 'contact', 'footer'];
const PICK = {
  hero: 'section:has(#hero-title)',
  footer: 'footer',
};
const unstick = () => {
  for (const el of document.querySelectorAll('*')) {
    if (getComputedStyle(el).position === 'sticky') el.style.position = 'static';
  }
};

async function load(browser, { width, lang, mobile }) {
  const ctx = await browser.newContext({
    viewport: { width, height: mobile ? 844 : 900 },
    deviceScaleFactor: mobile ? 2 : 1,
    isMobile: !!mobile,
    hasTouch: !!mobile,
    geolocation: { latitude: 37.9755, longitude: 23.73567 },
    permissions: ['geolocation'],
    reducedMotion: 'reduce',
  });
  const page = await ctx.newPage();
  const logs = [];
  page.on('console', (m) => { if (m.type() === 'error') logs.push(`${m.text().slice(0, 200)} @ ${m.location().url}`); });
  page.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
  await page.goto(`${BASE}${lang === 'en' ? '/en' : '/'}`, { waitUntil: 'networkidle' });
  await page.waitForFunction(() => document.querySelector('#plan article')?.getAttribute('aria-busy') === 'false', null, { timeout: 20000 });
  await page.waitForFunction(() => document.querySelector('#plan [class*="canvasReady"]'), null, { timeout: 20000 }).catch(() => logs.push('map not drawn'));
  // Walk the page so lazy sections and their queries run.
  const h = await page.evaluate(() => document.body.scrollHeight);
  for (let y = 0; y < h; y += 500) { await page.evaluate((yy) => window.scrollTo(0, yy), y); await page.waitForTimeout(150); }
  await page.waitForLoadState('networkidle');
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(2000);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(500);
  return { ctx, page, logs };
}

// A section as a band across the whole viewport, from its top to its bottom. The slip ends at its
// card's edge, so it takes the white of the page below it as well.
const BELOW = { plan: 56 };
async function band(page, name, file) {
  const sel = PICK[name] || `#${name}`;
  const box = await page.evaluate(([s, below]) => {
    const r = document.querySelector(s).getBoundingClientRect();
    return { x: 0, y: r.top + window.scrollY, width: document.documentElement.clientWidth, height: r.height + below };
  }, [sel, BELOW[name] || 0]);
  await page.screenshot({ path: file, fullPage: true, clip: box });
  return box;
}

(async () => {
  const browser = await chromium.launch({
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });

  const el = await load(browser, { width: 1440, lang: 'el' });
  await el.page.screenshot({ path: `${out}/el-1440-fold.png` });
  await el.page.evaluate(unstick);
  await el.page.waitForTimeout(300);
  for (const name of SECTIONS) {
    const box = await band(el.page, name, `${out}/el-1440-${name}.png`);
    console.log(JSON.stringify({ shot: `el-1440-${name}`, height: Math.round(box.height) }));
  }
  // The whole page in pieces of 4000 px: past 8192 px SwiftShader's texture wraps and the top of the page
  // is drawn again where the footer should be. `convert el-1440-full-*.png -append` joins them.
  const total = await el.page.evaluate(() => document.documentElement.scrollHeight);
  for (let y = 0, i = 0; y < total; y += 4000, i += 1) {
    await el.page.screenshot({ path: `${out}/el-1440-full-${i}.png`, fullPage: true, clip: { x: 0, y, width: 1440, height: Math.min(4000, total - y) } });
  }
  const plan = await el.page.evaluate(() => ({
    status: document.querySelector('#plan [aria-live]')?.innerText.replace(/\s+/g, ' ').trim(),
    rows: [...document.querySelectorAll('#plan ol:not([aria-hidden]) > li')].map((li) => li.innerText.replace(/\s+/g, ' ').trim()),
  }));
  console.log(JSON.stringify({ page: 'el-1440', plan, logs: el.logs }));
  await el.ctx.close();

  const en = await load(browser, { width: 1440, lang: 'en' });
  await en.page.screenshot({ path: `${out}/en-1440-fold.png` });
  await en.page.evaluate(unstick);
  await en.page.waitForTimeout(300);
  for (const name of ['plan', 'networks']) await band(en.page, name, `${out}/en-1440-${name}.png`);
  console.log(JSON.stringify({ page: 'en-1440', logs: en.logs }));
  await en.ctx.close();

  // The phone as it is held: one screen at a time, scrolled to the top of a section or to the slip's map.
  const mob = await load(browser, { width: 390, lang: 'el', mobile: true });
  await mob.page.screenshot({ path: `${out}/el-390-fold.png` });
  await mob.page.evaluate(unstick);
  await mob.page.waitForTimeout(300);
  const FRAMES = [
    ['plan', '#plan article', 16],
    ['map', '#plan [class*="canvasReady"]', 260],
    ['points', '#points h2', 16],
    ['fleet', '#fleet [role="table"]', 16],
    ['networks', '#networks', 0],
  ];
  for (const [name, sel, above] of FRAMES) {
    await mob.page.evaluate(([s, a]) => { const el = document.querySelector(s); window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - a); }, [sel, above]);
    await mob.page.waitForTimeout(700);
    await mob.page.screenshot({ path: `${out}/el-390-${name}.png` });
  }
  console.log(JSON.stringify({ page: 'el-390', overflow: await mob.page.evaluate(() => document.documentElement.scrollWidth - innerWidth), logs: mob.logs }));
  await mob.ctx.close();

  const api = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const docs = await api.newPage();
  await docs.goto(`${BASE}/api/v1/docs`, { waitUntil: 'networkidle' });
  await docs.waitForSelector('.opblock', { timeout: 20000 });
  await docs.waitForTimeout(800);
  // The product's own endpoints: from the vehicles tag to the itineraries tag.
  const clip = await docs.evaluate(() => {
    const tags = [...document.querySelectorAll('.opblock-tag-section')];
    const pick = (name) => tags.find((t) => t.querySelector('.opblock-tag')?.dataset.tag === name).getBoundingClientRect();
    const top = pick('vehicles').top + window.scrollY - 8;
    const bottom = pick('itineraries').bottom + window.scrollY + 16;
    return { x: 0, y: top, width: document.documentElement.clientWidth, height: bottom - top };
  });
  await docs.screenshot({ path: `${out}/api-docs.png`, fullPage: true, clip });
  await api.close();

  await browser.close();
})();
