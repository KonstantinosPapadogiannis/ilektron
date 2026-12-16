// usage: node shot2.cjs <width> <outprefix> [lang]
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
(async () => {
  const width = Number(process.argv[2] || 1440);
  const out = process.argv[3] || 'desk';
  const lang = process.argv[4];
  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const ctx = await b.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: 1 });
  const p = await ctx.newPage();
  const logs = [];
  p.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') logs.push(`${m.type()}: ${m.text()}`); });
  p.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
  p.on('requestfailed', (r) => logs.push(`reqfail: ${r.url()} ${r.failure() && r.failure().errorText}`));
  await p.goto('http://localhost:5173/', { waitUntil: 'networkidle' });
  if (lang) { await p.click(`.lang button[data-lang="${lang}"]`); }
  await p.waitForTimeout(2500);
  // scroll through so lazy images and observers fire
  const h = await p.evaluate(() => document.body.scrollHeight);
  for (let y = 0; y < h; y += 700) { await p.evaluate((yy) => window.scrollTo(0, yy), y); await p.waitForTimeout(120); }
  await p.waitForTimeout(2500);
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(400);
  await p.screenshot({ path: `${__dirname}/${out}-full.png`, fullPage: true });
  await p.screenshot({ path: `${__dirname}/${out}-fold.png` });
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  console.log(JSON.stringify({ height: h, overflow, logs }, null, 1));
  await b.close();
})();
