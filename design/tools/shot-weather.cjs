// Renders design/mockup-weather in its four states, el and en, at 1440 and 390 px, and checks overflow.
// cd design && python3 -m http.server 8751 --bind 127.0.0.1
// node design/tools/shot-weather.cjs <outdir> [base]
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
const out = process.argv[2];
const base = process.argv[3] || 'http://127.0.0.1:8751/mockup-weather/';
(async () => {
  const browser = await chromium.launch();
  let bad = 0;
  for (const lang of ['el', 'en']) {
    for (const width of [1440, 390]) {
      for (const state of ['cold', 'hot', 'mild', 'unavailable']) {
        const page = await browser.newPage({ viewport: { width, height: width > 500 ? 900 : 844 }, deviceScaleFactor: width > 500 ? 1 : 2 });
        const errs = [];
        page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.text().slice(0, 200)); });
        page.on('pageerror', (e) => errs.push('pageerror ' + e.message));
        page.on('requestfailed', (r) => errs.push('failed ' + r.url()));
        await page.goto(`${base}?state=${state}&lang=${lang}`);
        await page.waitForFunction(() => document.documentElement.dataset.ready === '1');
        await page.evaluate(() => document.fonts.ready);
        await page.addStyleTag({ content: '*{animation:none!important;transition:none!important}' });
        const file = `${out}/weather-${state}-${lang}-${width}.png`;
        await page.screenshot({ path: file, fullPage: true });
        // Overflow of the page, and of any element of the forecast block past its box.
        const ov = await page.evaluate(() => {
          const page = document.documentElement.scrollWidth - innerWidth;
          const inner = [...document.querySelectorAll('.wx *')].filter((el) => el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflow !== 'visible').length;
          return { page, inner };
        });
        if (ov.page > 0 || ov.inner > 0 || errs.length) bad++;
        console.log(file, 'overflow', JSON.stringify(ov), errs.length ? errs.join(' | ') : '');
        await page.close();
      }
    }
  }
  await browser.close();
  console.log(bad ? `${bad} shot(s) with problems` : 'all shots clean');
  process.exit(bad ? 1 : 0);
})();
