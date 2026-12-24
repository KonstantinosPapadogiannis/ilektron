// AXE=/path/to/axe-core/axe.min.js node design/tools/audit-map-station.cjs <out.json> [base]
// Audits design/mockup-map-station in every state, el and en, at 1440 and 390:
//   axe      WCAG 2.0/2.1 A and AA and 2.2 AA, on the product only (the grey mockup bar is left out)
//   keys     every Tab stop of the product: a focus outline of 2 px or more, and not hidden under
//            something sticky when it takes focus (2.4.11)
//   targets  controls under 24×24 (2.5.8); links inside a sentence are exempt and listed apart
// Then, once per language and width, the filters with the keyboard alone (see `keyboard`).
const fs = require('fs');
const { chromium, STATES, BASE, open, pool } = require('./map-station-states.cjs');
const out = process.argv[2] || 'audit-map-station.json';
const base = process.argv[3] || BASE;
const axe = fs.readFileSync(process.env.AXE || (() => { throw new Error('set AXE'); })(), 'utf8');

async function tabStops(page) {
  const stops = [];
  for (let i = 0; i < 250; i++) {
    await page.keyboard.press('Tab');
    const s = await page.evaluate(() => {
      const el = document.activeElement;
      if (!el || el === document.body) return null;
      if (el.closest('.mock')) return { mock: true };
      // A visually hidden radio shows its focus on the chip beside it.
      const shown = el.matches('.kwhs input') ? el.nextElementSibling : el;
      const cs = getComputedStyle(shown);
      const r = shown.getBoundingClientRect();
      const x = Math.min(innerWidth - 1, Math.max(0, r.left + Math.min(r.width / 2, 40)));
      const y = r.top + r.height / 2;
      const top = document.elementFromPoint(x, y);
      return {
        what: `${el.tagName.toLowerCase()} ${(el.getAttribute('aria-label') || el.textContent || el.value || '').trim().replace(/\s+/g, ' ').slice(0, 50)}`,
        outline: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2,
        seen: r.bottom > 0 && r.top < innerHeight && !!top && (shown.contains(top) || top.contains(shown) || !!top.closest('label')?.contains(shown)),
      };
    });
    if (!s) break;
    if (!s.mock) stops.push(s);
  }
  return stops;
}

/** The map's filters without a mouse: open, choose, close with Esc, and the address and the list follow. */
async function keyboard(browser, lang, width) {
  const { page } = await open(browser, base, `map.html?lang=${lang}`, width);
  const steps = [];
  const rows = () => page.locator('.sr').count();
  const step = (name, ok) => steps.push({ name, ok: !!ok });
  const before = await page.textContent('#count');
  if (width <= 860) { await page.focus('.fc--all'); await page.keyboard.press('Enter'); step('Enter opens the filter panel', await page.isVisible('#filter-set')); }
  // One arrow from «the whole country» to the first handover point: the list and the address follow.
  await page.focus('#near');
  await page.selectOption('#near', 'ath-airport');
  step('a place chosen in «Near» is written in the address and changes the list', new URL(page.url()).searchParams.get('near') === 'ath-airport' && (await page.textContent('#count')) !== before);
  await page.focus('[data-filter="kw"] summary');
  await page.keyboard.press('Enter');
  step('Enter opens the power filter', await page.isVisible('[data-filter="kw"] fieldset'));
  await page.keyboard.press('Tab');
  await page.keyboard.press('ArrowDown');
  step('an arrow chooses 22 kW and the address says so', new URL(page.url()).searchParams.get('kw') === '22');
  step('focus stays on the choice', await page.evaluate(() => document.activeElement.name === 'kw' && document.activeElement.value === '22'));
  await page.keyboard.press('ArrowDown');
  step('a second arrow chooses 50 kW', new URL(page.url()).searchParams.get('kw') === '50');
  step('the count is announced (role=status) and changed', (await page.textContent('#count')) !== before && (await page.getAttribute('#count', 'role')) === 'status');
  await page.keyboard.press('Escape');
  step('Esc closes it and focus returns to its button', await page.evaluate(() => !document.querySelector('details.fc[open]') && document.activeElement.matches('[data-filter="kw"] summary')));
  const link = page.url();
  const listed = await rows();
  await page.goto(link);
  await page.waitForFunction(() => document.documentElement.dataset.ready === '1');
  step('the same address gives the same list', (await rows()) === listed);
  const names = await page.$$eval('.sr__name a', (a) => a.map((x) => x.textContent));
  if (names.length) {
    await page.focus('[data-show]');
    await page.keyboard.press('Enter');
    step('«on the map» opens that station’s card from the list', (await page.textContent('#card-name')) === names[0]);
  }
  await page.close();
  return { lang, width, steps };
}

(async () => {
  const browser = await chromium.launch();
  const report = { axe: null, pages: [], keyboard: [] };
  const jobs = [];
  for (const lang of ['el', 'en']) for (const width of [1440, 390]) {
    for (const [name, states] of Object.entries(STATES)) for (const state of states) jobs.push({ name, state, lang, width });
    jobs.push({ keyboard: true, lang, width });
  }
  let problems = 0;
  const log = await pool(jobs, async ({ keyboard: keys, name, state, lang, width }) => {
    if (keys) {
      const run = await keyboard(browser, lang, width);
      report.keyboard.push(run);
      return run.steps.map((s) => { if (!s.ok) problems++; return `  keyboard ${lang} ${width}: ${s.ok ? 'ok ' : 'NO '} ${s.name}`; }).join('\n');
    }
    const { page } = await open(browser, base, `${name}.html?state=${state}&lang=${lang}`, width);
    await page.addScriptTag({ content: axe });
    const res = await page.evaluate(async () => {
      const r = await window.axe.run({ exclude: [['.mock']] }, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } });
      const pick = (list) => list.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.slice(0, 6).map((n) => `${n.target.join(' ')} :: ${(n.any[0] || n.all[0] || n.none[0])?.message || ''}`) }));
      return { version: window.axe.version, violations: pick(r.violations), incomplete: pick(r.incomplete), passes: r.passes.length };
    });
    report.axe = res.version;
    const stops = await tabStops(page);
    const small = await page.evaluate(() => [...document.querySelectorAll('main a, main button, main summary, main select, main input, header a, header button')].filter((el) => el.checkVisibility() && el.tabIndex >= 0).map((el) => {
      const box = el.matches('input') ? el.closest('label') || el : el;
      const r = box.getBoundingClientRect();
      const p = el.closest('p');
      const inline = !!p && getComputedStyle(el).display === 'inline' && p.textContent.trim() !== el.textContent.trim();
      return { text: el.textContent.trim().slice(0, 40), w: Math.round(r.width), h: Math.round(r.height), inline };
    }).filter((x) => x.w < 24 || x.h < 24));
    const dim = stops.filter((s) => !s.outline);
    const hidden = stops.filter((s) => !s.seen);
    const tight = small.filter((x) => !x.inline);
    problems += res.violations.length + dim.length + hidden.length + tight.length;
    report.pages.push({ page: name, state, lang, width, violations: res.violations, incomplete: res.incomplete, passes: res.passes, stops, small });
    await page.close();
    const line = `${name} ${state} ${lang} ${width}: axe ${res.violations.length} (${res.passes} pass, ${res.incomplete.length} to check by eye), ${stops.length} stops, ${dim.length} without outline, ${hidden.length} covered, ${tight.length} small`;
    return [line, ...Object.entries({ violations: res.violations, dim, hidden, tight }).filter(([, l]) => l.length).map(([k, l]) => `   ${k} ${JSON.stringify(l.slice(0, 4))}`)].join('\n');
  });
  log.forEach((l) => console.log(l));
  await browser.close();
  fs.writeFileSync(out, JSON.stringify(report, null, 1));
  console.log(problems ? `${problems} problem(s)` : 'no problems');
  process.exit(problems ? 1 : 0);
})();
