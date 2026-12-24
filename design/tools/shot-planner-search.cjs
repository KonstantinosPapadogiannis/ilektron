// usage: AXE=/path/to/axe-core/axe.min.js node shot-planner-search.cjs <width> <out-dir> [--path=/en]
// The step 2 mockup (design/mockup-planner-search/): the home page behind Caddy (:8740) with the
// planner's vehicle <select> swapped for the search field in combobox.js/.css, driven by the
// keyboard through each state and cropped to the planner and its list: <out-dir>/<width>-<state>.png.
// Every vehicle comes from the live API. Only /handover/points is answered with the reference
// board's points (fixture.cjs), since that endpoint is Φ4-T2 and does not exist yet; the shots
// are labelled so. The loading state never answers the search, the error state answers it with 500.
// axe-core 4.14 (WCAG 2.0/2.1 A and AA, 2.2 AA) runs on the planner form in each state; the report
// and the keyboard checks go to <out-dir>/<width>-report.json.
const fs = require('fs');
const path = require('path');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const { FIXTURE } = require('./fixture.cjs');

const MOCKUP = path.join(__dirname, '..', 'mockup-planner-search');

(async () => {
  const args = process.argv.slice(2);
  const width = Number(args[0] || 1440);
  const out = args[1] || '.';
  const page = (args.find((a) => a.startsWith('--path=')) || '--path=/').slice('--path='.length);
  const tag = page === '/' ? `${width}` : `${width}${page.replace(/\//g, '-')}`;
  const axePath = process.env.AXE;
  if (!axePath) throw new Error('set AXE to axe-core/axe.min.js');
  fs.mkdirSync(out, { recursive: true });

  const b = await chromium.launch({
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  const ctx = await b.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: 2 });
  let search = 'live'; // live | hold | fail
  const queries = [];
  await ctx.route('**/api/v1/**', (route) => {
    const url = new URL(route.request().url());
    const name = url.pathname.replace('/api/v1', '');
    if (name === '/handover/points') return route.fulfill({ json: FIXTURE[name] });
    if (name === '/vehicles' && url.searchParams.has('query')) {
      queries.push(`${search} ${url.searchParams.get('query')} limit=${url.searchParams.get('limit')}`);
      if (search === 'hold') return; // left pending
      if (search === 'fail') {
        return route.fulfill({ status: 500, contentType: 'application/problem+json', body: JSON.stringify({ status: 500, code: 'internal' }) });
      }
    }
    return route.continue();
  });
  const p = await ctx.newPage();
  const errors = [];
  p.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
  p.on('console', (m) => { if (m.type() === 'error') errors.push(`console: ${m.text()}`); });
  p.on('response', (r) => { if (r.status() >= 400) errors.push(`${r.status()} ${new URL(r.url()).pathname}${new URL(r.url()).search}`); });

  await p.goto(`http://localhost:8740${page}`, { waitUntil: 'networkidle' });
  await p.waitForTimeout(2500);
  await p.addStyleTag({ path: path.join(MOCKUP, 'combobox.css') });
  await p.addStyleTag({ content: 'html { scroll-behavior: auto !important; }' });
  await p.addScriptTag({ path: path.join(MOCKUP, 'combobox.js') });
  await p.waitForFunction(() => window.__ps && window.__ps.ready);
  await p.addScriptTag({ path: axePath });

  const input = p.locator('#ps-input');
  const report = { width, page, states: {}, keys: {}, queries, errors };

  // The planner just under the sticky header, then a crop of the form and the open list.
  async function shot(state) {
    await p.evaluate(() => {
      const form = document.querySelector('#ps-input').form;
      const head = document.querySelector('header').getBoundingClientRect().bottom;
      window.scrollBy(0, form.getBoundingClientRect().top - head - 16);
    });
    await p.waitForTimeout(150);
    const clip = await p.evaluate(() => {
      const boxes = [document.querySelector('#ps-input').form, document.querySelector('#ps-pop')]
        .filter((el) => el && !el.hidden).map((el) => el.getBoundingClientRect());
      const top = Math.min(...boxes.map((r) => r.top)) - 16;
      const bottom = Math.max(...boxes.map((r) => r.bottom)) + 16;
      const left = Math.max(Math.min(...boxes.map((r) => r.left)) - 16, 0);
      const right = Math.min(Math.max(...boxes.map((r) => r.right)) + 16, innerWidth);
      return { x: left, y: Math.max(top, 0), width: right - left, height: Math.min(bottom, innerHeight) - Math.max(top, 0) };
    });
    await p.screenshot({ path: path.join(out, `${tag}-${state}.png`), clip });
    const axe = await p.evaluate(async () => {
      // eslint-disable-next-line no-undef
      const r = await axe.run(document.querySelector('#ps-input').form, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } });
      return {
        violations: r.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.map((n) => n.target.join(' ')) })),
        incomplete: r.incomplete.map((v) => ({ id: v.id, nodes: v.nodes.map((n) => n.target.join(' ')).slice(0, 4) })),
        passes: r.passes.length,
      };
    });
    const aria = await p.evaluate(() => {
      const i = document.querySelector('#ps-input');
      const active = document.getElementById(i.getAttribute('aria-activedescendant') || '');
      return {
        value: i.value,
        expanded: i.getAttribute('aria-expanded'),
        activedescendant: active ? active.textContent.replace(/\s+/g, ' ').trim() : null,
        options: document.querySelectorAll('#ps-list [role="option"]').length,
        groups: [...document.querySelectorAll('#ps-list .ps-head')].map((h) => h.textContent),
        status: document.querySelector('#ps-status').textContent,
        note: (document.querySelector('#ps-note:not([hidden])') || { textContent: '' }).textContent.replace(/\s+/g, ' ').trim(),
        chosen: (document.querySelector('.ps-chosen') || { textContent: '' }).textContent,
      };
    });
    report.states[state] = { aria, axe };
  }

  // Type a query as a person would, then wait for the answer (the field waits 180 ms after a key).
  async function type(q) {
    await input.fill('');
    await input.pressSequentially(q, { delay: 40 });
    await p.waitForTimeout(300);
    if (search === 'live') {
      await p.waitForFunction(() => !/…$/.test(document.querySelector('#ps-status').textContent));
    } else await p.waitForTimeout(500);
    await p.waitForTimeout(150);
  }
  const down = async (n) => { for (let i = 0; i < n; i++) await p.keyboard.press('ArrowDown'); };
  const checkedRows = () => p.evaluate(() => document.querySelectorAll('#ps-list .ps-group:first-child [role="option"]').length);

  // The keyboard path into and out of the field: from the point select, Tab lands on the field.
  await p.locator('select[name="point"]').focus();
  await p.keyboard.press('Tab');
  report.keys.tabIn = await p.evaluate(() => document.activeElement.id);
  await p.keyboard.press('Tab');
  report.keys.tabOut = await p.evaluate(() => document.activeElement.getAttribute('name'));
  await p.keyboard.press('Shift+Tab');

  await shot('closed');
  // Down opens the checked models and moves to the first; two more moves.
  await down(3);
  await shot('browse');
  await p.keyboard.press('Escape');
  report.keys.escape = await p.evaluate(() => ({ expanded: document.querySelector('#ps-input').getAttribute('aria-expanded'), value: document.querySelector('#ps-input').value }));

  await type('kona');
  await down((await checkedRows()) + 2);
  await shot('kona');
  await type('audi');
  await down(1);
  await shot('audi');
  await p.evaluate(() => { const s = document.querySelector('#ps-list'); s.scrollTop = s.scrollHeight; });
  await shot('audi-end');
  await type('sono'); // CUPRA had no file when this mockup was approved; since Task B only Sono and e.GO have none
  await shot('nologo');
  await type('opel');
  await shot('opel');
  await type('vinfast');
  await shot('vinfast');
  // Task B: on the active row's yellow, the white of a file drawn with multiply takes the row's colour.
  await type('porsche');
  await down(1);
  await shot('multiply');
  await type('ioniq 9'); // «corsa» found nothing when approved; Task A named two Opel rows Corsa Electric
  await shot('none');

  search = 'hold';
  await type('ioniq');
  await shot('loading');
  search = 'fail';
  await type('ioniq 5');
  await shot('error');
  report.keys.retryInTabOrder = await p.evaluate(() => {
    const i = document.querySelector('#ps-input');
    return !!document.querySelector('#ps-retry') && i.compareDocumentPosition(document.querySelector('#ps-retry')) === Node.DOCUMENT_POSITION_FOLLOWING;
  });

  // A catalogue model chosen with the keyboard: the field shows it and the hint says what it is.
  search = 'live';
  await type('kona 39');
  await down((await checkedRows()) + 1);
  const picked = await p.evaluate(() => document.getElementById(document.querySelector('#ps-input').getAttribute('aria-activedescendant')).textContent.replace(/\s+/g, ' ').trim());
  await p.keyboard.press('Enter');
  report.keys.enter = { picked, value: await input.inputValue() };
  await shot('chosen');

  // The README's question 7: the same search with the 1C rows marked as estimated too.
  await p.evaluate(() => { window.__psMark1C = true; });
  await type('audi');
  await down(1);
  await shot('audi-1c');

  fs.writeFileSync(path.join(out, `${tag}-report.json`), JSON.stringify(report, null, 1));
  console.log(JSON.stringify({
    width, page,
    axe: Object.fromEntries(Object.entries(report.states).map(([k, v]) => [k, v.axe.violations.map((x) => `${x.id} (${x.impact}) ×${x.nodes.length}`)])),
    keys: report.keys,
    errors,
  }, null, 1));
  await b.close();
})();
