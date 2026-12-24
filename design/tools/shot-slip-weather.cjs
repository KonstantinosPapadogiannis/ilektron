// usage: node design/tools/shot-slip-weather.cjs <outdir> [state,state...]
// The forecast badge (M19, Φ4β-T3) on the live slip behind Caddy (:8740), next to the approved mockup
// (design/mockup-weather; `cd design && python3 -m http.server 8751 --bind 127.0.0.1`, or MOCKUP=<url>),
// in el and en, at 1440 and 390 px. The states are weather-states.cjs's, served as the plan's answer, and
//   live   the real API and the real MET Norway: the plan made on load, untouched
// Writes <outdir>/slip-<state>-<lang>-<width>.png, the slip clipped as shot-slip.cjs clips it, and, for
// the mockup's states, <outdir>/badge-<state>-<lang>-<width>.png: the mockup's badge on the left and the
// live one on the right, each cut from its page at the same scale. Prints one JSON line per shot: the
// badge's text, both boxes, the computed styles that differ from the mockup's (element by element), the
// page's horizontal overflow and any console error. Ends with a non-zero code if a shot has a problem.
const fs = require('fs');
const { execFileSync } = require('child_process');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const { STATES, planFor } = require('./weather-states.cjs');

const out = process.argv[2] || '.';
const only = (process.argv[3] || '').split(',').filter(Boolean);
const MOCKUP = process.env.MOCKUP || 'http://127.0.0.1:8751/mockup-weather/';
const BADGE = 'section[aria-labelledby="slip-weather-label"]';

// The same parts in both: the mockup's class, and the CSS module's name inside the live badge.
const PARTS = {
  label: ['.wx__label', '#slip-weather-label'],
  read: ['.wx__read', '[class*="_read_"]'],
  temp: ['.wx__temp', '[class*="_temp_"]'],
  when: ['.wx__when', '[class*="_when_"]'],
  src: ['.wx__src', '[class*="_src_"]'],
  srcLink: ['.wx__src a', '[class*="_src_"] a'],
  panel: ['.wx__panel', '[class*="_panel_"]'],
  top: ['.wx__top', '[class*="_top_"]'],
  icon: ['.wx__icon', '[class*="_icon_"]'],
  slower: ['.wx__slower', '[class*="_slower_"]'],
  advice: ['.wx__advice', '[class*="_advice_"]'],
  adviceItem: ['.wx__advice li', '[class*="_advice_"] li'],
  blank: ['.wx__blank', '[class*="_blank_"]'],
  blankTitle: ['.wx__blank-title', '[class*="_blankTitle_"]'],
};
const PROPS = [
  'display', 'font-family', 'font-size', 'font-weight', 'line-height', 'letter-spacing', 'text-transform',
  'color', 'background-color', 'margin-top', 'margin-bottom', 'padding-top', 'padding-right', 'padding-bottom',
  'padding-left', 'border-top', 'border-right', 'border-bottom', 'border-left', 'gap', 'text-decoration-line',
];

/** In the page: the badge's text, its box, and the styles of each part it has. */
function read([rootSelector, parts, props]) {
  const root = document.querySelector(rootSelector);
  if (!root) return null;
  const box = (el) => { const r = el.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height) }; };
  const styles = {};
  for (const [name, selector] of Object.entries(parts)) {
    const el = root.querySelector(selector);
    if (!el) continue;
    const cs = getComputedStyle(el);
    styles[name] = Object.fromEntries(props.map((p) => [p, cs.getPropertyValue(p)]));
  }
  return {
    text: root.innerText.replace(/\s+/g, ' ').trim(),
    box: box(root),
    styles,
    inner: [...root.querySelectorAll('*')].filter((el) => el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflow !== 'visible').length,
  };
}

(async () => {
  const browser = await chromium.launch({
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  let problems = 0;
  for (const state of [...STATES, 'live'].filter((s) => !only.length || only.includes(s))) {
    for (const lang of ['el', 'en']) {
      for (const width of [1440, 390]) {
        const view = { viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: width < 600 ? 2 : 1 };
        const ctx = await browser.newContext(view);
        if (state !== 'live') await ctx.route('**/api/v1/handover/plan', (route) => route.fulfill({ json: planFor(state) }));
        const page = await ctx.newPage();
        const logs = [];
        page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') logs.push(`${m.type()}: ${m.text().slice(0, 160)}`); });
        page.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
        await page.goto(`http://localhost:8740${lang === 'en' ? '/en' : '/'}`, { waitUntil: 'networkidle' });
        await page.waitForFunction(() => document.querySelector('#plan article')?.getAttribute('aria-busy') === 'false', null, { timeout: 20000 });
        await page.waitForFunction(() => document.querySelector('#plan [class*="canvasReady"]'), null, { timeout: 20000 }).catch(() => logs.push('map not drawn'));
        await page.evaluate(() => document.fonts.ready);
        // Rows slide in one after another; let them land, and the map's flight end.
        await page.waitForTimeout(1800);
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(300);
        const clip = await page.evaluate(() => {
          const r = document.querySelector('#plan').getBoundingClientRect();
          return { x: r.x, y: r.y + window.scrollY, width: r.width, height: r.height };
        });
        const slip = `${out}/slip-${state}-${lang}-${width}.png`;
        await page.screenshot({ path: slip, fullPage: true, clip });
        const live = await page.evaluate(read, [BADGE, Object.fromEntries(Object.entries(PARTS).map(([k, [, s]]) => [k, s])), PROPS]);
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
        const shot = { file: slip, live: live && { text: live.text, box: live.box }, overflow, logs };

        if (state !== 'live' && live) {
          const liveCut = `${out}/.live.png`;
          await page.locator(BADGE).screenshot({ path: liveCut });
          const mock = await ctx.newPage();
          await mock.goto(`${MOCKUP}?state=${state}&lang=${lang}`);
          await mock.waitForFunction(() => document.documentElement.dataset.ready === '1');
          await mock.evaluate(() => document.fonts.ready);
          await mock.addStyleTag({ content: '*{animation:none!important;transition:none!important}' });
          const mockup = await mock.evaluate(read, ['#wx-slip', Object.fromEntries(Object.entries(PARTS).map(([k, [s]]) => [k, s])), PROPS]);
          const mockCut = `${out}/.mockup.png`;
          await mock.locator('#wx-slip').screenshot({ path: mockCut });
          const badge = `${out}/badge-${state}-${lang}-${width}.png`;
          // Side by side on white, 32 px apart (64 at 2x), tops aligned.
          execFileSync('convert', ['-background', 'white', mockCut, '-size', `${32 * view.deviceScaleFactor}x1`, 'xc:white', liveCut, '+append', badge]);
          fs.rmSync(liveCut);
          fs.rmSync(mockCut);
          // Every difference, "property: mockup → live", with the parts it is found in; and the parts only
          // one of them has.
          const differ = {};
          for (const part of new Set([...Object.keys(mockup.styles), ...Object.keys(live.styles)])) {
            const [a, b] = [mockup.styles[part], live.styles[part]];
            const found = !a || !b ? [a ? 'only in the mockup' : 'only live'] : PROPS.filter((p) => a[p] !== b[p]).map((p) => `${p}: ${a[p]} → ${b[p]}`);
            for (const key of found) (differ[key] ||= []).push(part);
          }
          Object.assign(shot, { badge, mockup: { text: mockup.text, box: mockup.box }, sameText: mockup.text === live.text, differ, inner: live.inner });
          await mock.close();
        }
        // A missing badge, overflow, a console error or an inner overflow is a problem; a difference
        // from the mockup is printed to be judged, since the live slip is not the mockup's page.
        const bad = !live || overflow > 0 || logs.length > 0 || shot.inner > 0;
        if (bad) problems++;
        console.log(JSON.stringify(shot));
        await ctx.close();
      }
    }
  }
  await browser.close();
  console.log(problems ? `${problems} shot(s) with problems` : 'all shots clean');
  process.exit(problems ? 1 : 0);
})();
