// Renders design/mockup-states at the given widths and states.
// node design/tools/shot-states.cjs <outdir> [flavor]; needs the servers in design/mockup-states/README.md
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
const out = process.argv[2];
const flavor = process.argv[3] ? '&flavor=' + process.argv[3] : '';
(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  for (const width of [1440, 390]) {
    for (const state of ['lists', 'plan', 'failed']) {
      const page = await browser.newPage({ viewport: { width, height: width > 500 ? 900 : 844 }, deviceScaleFactor: width > 500 ? 1 : 2 });
      const errs = [];
      page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') errs.push(m.text().slice(0, 200)); });
      page.on('pageerror', (e) => errs.push('pageerror ' + e.message));
      await page.goto(`http://127.0.0.1:8751/mockup-states/?state=${state}${flavor}`);
      await page.waitForFunction(() => document.documentElement.dataset.mapIdle === '1', null, { timeout: 30000 }).catch(() => errs.push('map never idle'));
      await page.evaluate(() => document.fonts.ready);
      // Freeze the sweeps at a mid frame so the still shows them.
      await page.addStyleTag({ content: '*{animation-play-state:paused!important;animation-delay:-0.55s!important}' });
      await page.waitForTimeout(300);
      const file = `${out}/states-${state}-${width}.png`;
      await page.screenshot({ path: file, fullPage: true });
      const ov = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      console.log(file, 'overflow', ov, errs.length ? errs.join(' | ') : '');
      await page.close();
    }
  }
  await browser.close();
})();
