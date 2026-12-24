// usage: DISPLAY=:0 AXE=/path/to/axe-core/axe.min.js node shot-planner-search-live.cjs <width> <out-dir> [--path=/en]
//        HEADLESS=1 AXE=… node shot-planner-search-live.cjs <width> <out-dir>   (pixel comparison, see below)
// Task C: the planner's vehicle search as built (apps/web/src/components/Planner/VehicleSearch.tsx), on
// the home page behind Caddy (:8740), in a visible browser. It drives the field through the states of
// shot-planner-search.cjs, which shot the approved mockup (design/mockup-planner-search/) and, after
// Task B, its logos (docs/evidence/f4-car-logos-all/search/), with the same keys and queries, so each
// <out-dir>/<width>-<state>.png sits next to its approved twin. audi-1c, the mockup's question 7, was
// answered «no» and is replaced by nodc: «zoe», a model without fast (DC) charging, chosen with Enter.
// Every vehicle comes from the live API. Only /handover/points is answered with the reference board's
// points (fixture.cjs), since that endpoint is Φ4-T2 and does not exist yet. The loading state never
// answers the search, the error state answers it with 500. axe-core 4.14 (WCAG 2.0/2.1 A and AA, 2.2
// AA) runs on the planner form in each state; the report and the keyboard checks go to
// <out-dir>/<width>-report.json.
const fs = require('fs');
const path = require('path');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const { FIXTURE } = require('./fixture.cjs');

(async () => {
  const args = process.argv.slice(2);
  const width = Number(args[0] || 1440);
  const out = args[1] || '.';
  const page = (args.find((a) => a.startsWith('--path=')) || '--path=/').slice('--path='.length);
  const tag = page === '/' ? `${width}` : `${width}${page.replace(/\//g, '-')}`;
  const axePath = process.env.AXE;
  if (!axePath) throw new Error('set AXE to axe-core/axe.min.js');
  // HEADLESS=1 launches the browser as shot-planner-search.cjs did for the approved shots (headless,
  // software GL, scrollbars hidden), for a pixel comparison with them; by default it is a visible one.
  const headless = process.env.HEADLESS === '1';
  if (!headless && !process.env.DISPLAY) throw new Error('set DISPLAY (e.g. :0): this script opens a visible browser');
  fs.mkdirSync(out, { recursive: true });

  const b = await chromium.launch({
    headless,
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: headless ? ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] : [],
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
  const input = p.locator('input[role="combobox"][name="vehicle"]');
  await p.waitForFunction(() => {
    const i = document.querySelector('input[role="combobox"][name="vehicle"]');
    return i && !i.disabled && i.value;
  });
  await p.waitForTimeout(1500);
  await p.addStyleTag({ content: 'html { scroll-behavior: auto !important; }' });
  await p.addScriptTag({ path: axePath });

  // The field's parts, found by their roles: CSS module class names are hashed.
  await p.evaluate(() => {
    window.__vs = () => {
      const i = document.querySelector('input[role="combobox"][name="vehicle"]');
      const list = document.getElementById(i.getAttribute('aria-controls'));
      const pop = list.parentElement;
      const root = i.parentElement.parentElement;
      return { i, list, pop, root, status: root.querySelector('[role="status"]') };
    };
  });
  const report = { width, page, states: {}, keys: {}, queries, errors };

  // The logos are lazy: wait for the ones in the list's view to arrive before a shot.
  async function logos() {
    await p.waitForFunction(() => {
      const { list } = window.__vs();
      const box = list.getBoundingClientRect();
      return [...list.querySelectorAll('img')]
        .filter((img) => { const r = img.getBoundingClientRect(); return r.bottom > box.top && r.top < box.bottom; })
        .every((img) => img.complete && img.naturalWidth > 0);
    }, null, { timeout: 5000 }).catch(() => errors.push('logos: not all loaded in time'));
  }

  // The planner just under the sticky header, then a crop of the form and the open list.
  async function shot(state) {
    await p.evaluate(() => {
      const form = window.__vs().i.form;
      const head = document.querySelector('header').getBoundingClientRect().bottom;
      window.scrollBy(0, form.getBoundingClientRect().top - head - 16);
    });
    await p.waitForTimeout(150);
    await logos();
    const clip = await p.evaluate(() => {
      const { i, pop } = window.__vs();
      const boxes = [i.form, pop].filter((el) => el && !el.hidden).map((el) => el.getBoundingClientRect());
      const top = Math.min(...boxes.map((r) => r.top)) - 16;
      const bottom = Math.max(...boxes.map((r) => r.bottom)) + 16;
      const left = Math.max(Math.min(...boxes.map((r) => r.left)) - 16, 0);
      const right = Math.min(Math.max(...boxes.map((r) => r.right)) + 16, innerWidth);
      return { x: left, y: Math.max(top, 0), width: right - left, height: Math.min(bottom, innerHeight) - Math.max(top, 0) };
    });
    await p.screenshot({ path: path.join(out, `${tag}-${state}.png`), clip });
    const axe = await p.evaluate(async () => {
      // eslint-disable-next-line no-undef
      const r = await axe.run(window.__vs().i.form, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } });
      return {
        violations: r.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.map((n) => n.target.join(' ')) })),
        incomplete: r.incomplete.map((v) => ({ id: v.id, nodes: v.nodes.map((n) => n.target.join(' ')).slice(0, 4) })),
        passes: r.passes.length,
      };
    });
    const aria = await p.evaluate(() => {
      const squash = (s) => s.replace(/\s+/g, ' ').trim();
      const { i, list, pop, status } = window.__vs();
      const active = document.getElementById(i.getAttribute('aria-activedescendant') || '');
      // The notes are the pop's divs with no role and not hidden from the tree: none and error.
      const note = [...pop.children].find((c) => c.tagName === 'DIV' && !c.hidden && !c.getAttribute('role') && !c.getAttribute('aria-hidden'));
      const [, ...described] = (i.getAttribute('aria-describedby') || '').split(' ');
      return {
        value: i.value,
        expanded: i.getAttribute('aria-expanded'),
        activedescendant: active ? squash(active.textContent) : null,
        options: list.querySelectorAll('[role="option"]').length,
        groups: [...list.querySelectorAll('[role="group"] > [role="presentation"]')].map((h) => h.textContent),
        status: status.textContent,
        busy: list.getAttribute('aria-busy'),
        note: note ? squash(note.textContent) : '',
        chosen: described.map((id) => document.getElementById(id)).filter(Boolean).map((el) => squash(el.textContent)).join(' | '),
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
      await p.waitForFunction(() => !/…$/.test(window.__vs().status.textContent));
    } else await p.waitForTimeout(500);
    await p.waitForTimeout(150);
  }
  const down = async (n) => { for (let i = 0; i < n; i++) await p.keyboard.press('ArrowDown'); };
  const checkedRows = () => p.evaluate(() => window.__vs().list.querySelectorAll('[role="group"][aria-labelledby$="-g-checked"] [role="option"]').length);
  const activeText = () => p.evaluate(() => {
    const active = document.getElementById(window.__vs().i.getAttribute('aria-activedescendant') || '');
    return active ? active.textContent.replace(/\s+/g, ' ').trim() : null;
  });

  // The keyboard path into and out of the field: from the point select, Tab lands on the field.
  await p.locator('select[name="point"]').focus();
  await p.keyboard.press('Tab');
  report.keys.tabIn = await p.evaluate(() => document.activeElement.getAttribute('name'));
  report.keys.selectedOnFocus = await p.evaluate(() => {
    const i = document.activeElement;
    return i.selectionStart === 0 && i.selectionEnd === i.value.length;
  });
  await p.keyboard.press('Tab');
  report.keys.tabOut = await p.evaluate(() => document.activeElement.getAttribute('name'));
  await p.keyboard.press('Shift+Tab');

  await shot('closed');
  // Down opens the checked models and moves to the first; two more moves.
  await down(3);
  await shot('browse');
  await p.keyboard.press('Escape');
  report.keys.escape = await p.evaluate(() => ({ expanded: window.__vs().i.getAttribute('aria-expanded'), value: window.__vs().i.value }));

  await type('kona');
  await down((await checkedRows()) + 2);
  await shot('kona');
  await type('audi');
  await down(1);
  await shot('audi');
  await p.evaluate(() => { const s = window.__vs().list; s.scrollTop = s.scrollHeight; });
  await shot('audi-end');
  await type('sono'); // since Task B only Sono and e.GO have no logo file
  await shot('nologo');
  await type('opel');
  await shot('opel');
  await type('vinfast');
  await shot('vinfast');
  // Task B: on the active row's yellow, the white of a file drawn with multiply takes the row's colour.
  await type('porsche');
  await down(1);
  await shot('multiply');
  await type('ioniq 9');
  await shot('none');

  search = 'hold';
  await type('ioniq');
  await shot('loading');
  search = 'fail';
  await type('ioniq 5');
  await shot('error');
  // Tab from the field reaches the retry button, inside the field, and the list stays open.
  report.keys.retry = await (async () => {
    await input.focus();
    await p.keyboard.press('Tab');
    const r = await p.evaluate(() => ({
      focused: document.activeElement.tagName === 'BUTTON' && window.__vs().pop.contains(document.activeElement),
      name: document.activeElement.textContent,
      open: !window.__vs().pop.hidden,
    }));
    await p.keyboard.press('Shift+Tab');
    r.back = await p.evaluate(() => document.activeElement === window.__vs().i);
    return r;
  })();

  // A catalogue model chosen with the keyboard: the field shows it and the hint says what it is.
  search = 'live';
  await type('kona 39');
  await down((await checkedRows()) + 1);
  const picked = await activeText();
  await p.keyboard.press('Enter');
  report.keys.enter = { picked, value: await input.inputValue() };
  await shot('chosen');

  // A model without fast (DC) charging: its row says AC only, and once chosen the hint says so too.
  await type('zoe');
  const acOnly = await p.evaluate(() => {
    const rows = [...window.__vs().list.querySelectorAll('[role="option"]')];
    const last = (o) => o.lastElementChild.lastElementChild;
    return { rows: rows.length, index: rows.findIndex((o) => !last(o).querySelector('small')), text: rows.map((o) => last(o).textContent) };
  });
  await down(acOnly.index + 1);
  await shot('nodc');
  const pickedAc = await activeText();
  await p.keyboard.press('Enter');
  report.keys.nodc = { ...acOnly, picked: pickedAc, value: await input.inputValue() };
  await shot('nodc-chosen');

  fs.writeFileSync(path.join(out, `${tag}-report.json`), JSON.stringify(report, null, 1));
  console.log(JSON.stringify({
    width, page,
    axe: Object.fromEntries(Object.entries(report.states).map(([k, v]) => [k, v.axe.violations.map((x) => `${x.id} (${x.impact}) ×${x.nodes.length}`)])),
    keys: report.keys,
    errors,
  }, null, 1));
  await b.close();
})();
