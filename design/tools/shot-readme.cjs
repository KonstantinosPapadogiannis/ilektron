// README screenshots: node design/tools/shot-readme.cjs <out-dir>, against the running stack on :8740.
// The PNGs it writes were cropped and converted into docs/screenshots/ (photo-heavy ones as JPEG q88).
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
const out = process.argv[2];
const unstick = () => {
  for (const el of document.querySelectorAll('*')) {
    if (getComputedStyle(el).position === 'sticky') el.style.position = 'static';
  }
};
async function load(ctx, url) {
  const p = await ctx.newPage();
  await p.goto(url, { waitUntil: 'networkidle' });
  await p.waitForTimeout(1200);
  // Walk the page so lazy sections and their queries run.
  const h = await p.evaluate(() => document.body.scrollHeight);
  for (let y = 0; y < h; y += 600) { await p.evaluate((yy) => window.scrollTo(0, yy), y); await p.waitForTimeout(120); }
  await p.waitForLoadState('networkidle');
  await p.waitForTimeout(1500);
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(400);
  return p;
}
(async () => {
  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const desk = await b.newContext({ viewport: { width: 1440, height: 900 } });
  const pd = await load(desk, 'http://127.0.0.1:8740/');
  await pd.screenshot({ path: `${out}/r-fold.png` });
  await pd.evaluate(unstick);
  for (const id of ['networks', 'drivers', 'contact']) await pd.locator(`#${id}`).screenshot({ path: `${out}/r-${id}.png` });

  const en = await b.newContext({ viewport: { width: 1440, height: 900 } });
  const pe = await load(en, 'http://127.0.0.1:8740/en');
  await pe.screenshot({ path: `${out}/r-en-fold.png` });

  const mob = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const pm = await load(mob, 'http://127.0.0.1:8740/');
  await pm.screenshot({ path: `${out}/r-mobile-fold.png` });
  await pm.evaluate(unstick);
  await pm.locator('#networks').screenshot({ path: `${out}/r-mobile-networks.png` });
  await b.close();
})();
