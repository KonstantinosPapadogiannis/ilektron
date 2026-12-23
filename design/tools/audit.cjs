// usage: AXE=/path/to/axe-core/axe.min.js node audit.cjs <width> <out-prefix> [--fixture] [--path=/en]
//          [--hold=/a,/b] [--fail=/a,/b] [--reduce]
// Audits the home page behind Caddy (:8740) the way T9 needs it, and writes <out-prefix>-audit.json
// and the page's accessibility tree to <out-prefix>-aria.yml:
//   axe      axe-core 4.14 with the WCAG 2.0/2.1 A and AA rules and 2.2 AA (target-size), after a scroll
//            through the page
//   keys     every stop of the Tab key from the top: what it is, whether it is on screen, whether it
//            shows a focus outline and whether something else (e.g. the sticky header) covers it
//   targets  controls under 24×24 (WCAG 2.2 2.5.8, AA) and under 44×44 (2.5.5, AAA); links inside
//            running text are exempt and left out. Each one under 24×24 is also given 2.5.8's spacing
//            test: a 24 px circle centred on its box must not touch another control's box or another
//            undersized control's circle; `spaced` says whether it holds and `gap` how close the nearest is
//   headings, landmarks, images without alt, running animations, horizontal overflow
// --fixture, --hold and --fail work as in shot-home.cjs; --reduce asks for reduced motion.
const fs = require('fs');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const { FIXTURE } = require('./fixture.cjs');

(async () => {
  const args = process.argv.slice(2);
  const width = Number(args[0] || 1440);
  const out = args[1] || 'audit';
  const fixture = args.includes('--fixture');
  const reduce = args.includes('--reduce');
  const path = (args.find((a) => a.startsWith('--path=')) || '--path=/').slice('--path='.length);
  const list = (name) => ((args.find((a) => a.startsWith(`--${name}=`)) || '').split('=')[1] || '').split(',').filter(Boolean);
  const hold = list('hold');
  const fail = list('fail');
  const axePath = process.env.AXE;
  if (!axePath) throw new Error('set AXE to axe-core/axe.min.js');

  const b = await chromium.launch({
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  const ctx = await b.newContext({
    viewport: { width, height: width < 600 ? 844 : 900 },
    deviceScaleFactor: 1,
    reducedMotion: reduce ? 'reduce' : 'no-preference',
  });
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
  const errors = [];
  p.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));

  await p.goto(`http://localhost:8740${path}`, { waitUntil: hold.length ? 'load' : 'networkidle' });
  await p.waitForTimeout(2500);
  const h = await p.evaluate(() => document.body.scrollHeight);
  for (let y = 0; y < h; y += 700) { await p.evaluate((yy) => window.scrollTo(0, yy), y); await p.waitForTimeout(120); }
  await p.waitForTimeout(2500);
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(300);

  await p.addScriptTag({ path: axePath });
  const axe = await p.evaluate(async () => {
    // eslint-disable-next-line no-undef
    const r = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } });
    return {
      violations: r.violations.map((v) => ({
        id: v.id, impact: v.impact, help: v.help,
        nodes: v.nodes.map((n) => ({ target: n.target.join(' '), summary: n.failureSummary })),
      })),
      // What axe could not decide (mostly contrast over images or stacked layers), to check by hand.
      incomplete: r.incomplete.map((v) => ({
        id: v.id,
        nodes: v.nodes.map((n) => ({
          target: n.target.join(' '),
          text: (document.querySelector(n.target[0])?.textContent || '').trim().slice(0, 40),
          why: (n.any[0]?.message || '').slice(0, 140),
          data: n.any[0]?.data && { fg: n.any[0].data.fgColor, bg: n.any[0].data.bgColor, ratio: n.any[0].data.contrastRatio },
        })),
      })),
      passes: r.passes.length,
    };
  });

  const page = await p.evaluate(() => {
    const text = (el) => (el.getAttribute('aria-label') || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 60);
    const headings = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].map((el) => `${el.tagName} ${text(el)}`);
    const landmarks = [...document.querySelectorAll('header,nav,main,footer,aside,section[aria-labelledby],section[aria-label],form[aria-label]')]
      .map((el) => `${el.tagName.toLowerCase()}${el.id ? `#${el.id}` : ''}`);
    const noAlt = [...document.querySelectorAll('img:not([alt])')].map((el) => el.src);
    // Controls the pointer can hit; links that sit inside a sentence are exempt from 2.5.8.
    const controls = [...document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,[tabindex="0"]')]
      .filter((el) => !el.closest('[aria-hidden="true"]'))
      .filter((el) => !(el.tagName === 'A' && el.closest('p, li, span') && el.parentElement.textContent.trim() !== el.textContent.trim()));
    const target = (el) => {
      // A radio or checkbox inside its label is hit through the label.
      const hit = (el.type === 'radio' || el.type === 'checkbox') && el.closest('label') ? el.closest('label') : el;
      const r = hit.getBoundingClientRect();
      return {
        el: `${el.tagName.toLowerCase()}${el.type ? `[${el.type}]` : ''} ${text(hit)}`, w: Math.round(r.width), h: Math.round(r.height),
        box: { x: r.x + window.scrollX, y: r.y + window.scrollY, w: r.width, h: r.height },
      };
    };
    const sized = controls.map(target).filter((t) => t.w > 0 && t.h > 0);
    // 2.5.8's spacing exception, measured: how far each undersized target's 24 px circle stays from the
    // other targets' boxes, and from the other undersized targets' circles. Negative means they touch.
    const small = (t) => t.w < 24 || t.h < 24;
    const centre = ({ box }) => ({ x: box.x + box.w / 2, y: box.y + box.h / 2 });
    const toBox = (c, { box }) => Math.hypot(Math.max(box.x - c.x, 0, c.x - box.x - box.w), Math.max(box.y - c.y, 0, c.y - box.y - box.h));
    for (const t of sized.filter(small)) {
      const c = centre(t);
      let gap = Infinity;
      let near = null;
      for (const o of sized) {
        if (o === t) continue;
        const d = small(o) ? Math.hypot(c.x - centre(o).x, c.y - centre(o).y) - 24 : toBox(c, o) - 12;
        if (d < gap) { gap = d; near = o.el; }
      }
      Object.assign(t, { spaced: gap >= 0, gap: Math.round(gap * 10) / 10, near });
    }
    for (const t of sized) delete t.box;
    const running = document.getAnimations().filter((a) => a.playState === 'running')
      .map((a) => `${a.animationName || a.constructor.name} on ${a.effect?.target?.className || a.effect?.target?.tagName || '?'}`);
    return {
      headings,
      landmarks,
      noAlt,
      under24: sized.filter((t) => t.w < 24 || t.h < 24),
      under44: sized.filter((t) => t.w < 44 || t.h < 44),
      running: [...new Set(running)].map((r) => `${r} ×${running.filter((x) => x === r).length}`),
      overflow: document.documentElement.scrollWidth - window.innerWidth,
    };
  });

  // The Tab key from the top of the page, with smooth scrolling turned off so each stop has landed.
  await p.addStyleTag({ content: 'html { scroll-behavior: auto !important; }' });
  await p.evaluate(() => { window.scrollTo(0, 0); document.activeElement?.blur(); });
  const keys = [];
  for (let i = 0; i < 160; i++) {
    await p.keyboard.press('Tab');
    await p.waitForTimeout(60);
    const stop = await p.evaluate(() => {
      const el = document.activeElement;
      if (!el || el === document.body) return null;
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      const name = (el.getAttribute('aria-label') || el.labels?.[0]?.textContent || el.textContent || el.getAttribute('title') || '')
        .replace(/\s+/g, ' ').trim().slice(0, 50);
      const onScreen = r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
      // What the pointer would hit at the middle of the control: itself, a child, or something on top of it.
      const cx = Math.min(Math.max(r.left + r.width / 2, 0), innerWidth - 1);
      const cy = Math.min(Math.max(r.top + Math.min(r.height / 2, 10), 0), innerHeight - 1);
      const top = document.elementFromPoint(cx, cy);
      const label = el.closest('label');
      const covered = onScreen && top && !el.contains(top) && !top.contains(el) && !(label && label.contains(top))
        ? (top.closest('header') ? 'header' : top.className || top.tagName) : null;
      const outline = cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0;
      // A checkbox or radio may draw its ring on the label's box.
      const ring = outline || cs.boxShadow !== 'none' || (label && getComputedStyle(label).outlineStyle !== 'none');
      return {
        el: `${el.tagName.toLowerCase()}${el.id ? `#${el.id}` : ''}${el.type ? `[${el.type}]` : ''}`,
        name,
        onScreen,
        ring,
        covered,
        y: Math.round(r.top + scrollY),
      };
    });
    if (!stop) break;
    if (keys.length && keys[0].el === stop.el && keys[0].name === stop.name && keys[0].y === stop.y) break;
    keys.push(stop);
  }

  const aria = await p.locator('body').ariaSnapshot();
  fs.writeFileSync(`${out}-aria.yml`, aria);
  const report = {
    width, path, fixture, hold, fail, reduce, height: h, ...page,
    axe,
    keys: { stops: keys.length, problems: keys.filter((k) => !k.onScreen || !k.ring || k.covered), all: keys },
    errors,
  };
  fs.writeFileSync(`${out}-audit.json`, JSON.stringify(report, null, 1));
  console.log(JSON.stringify({
    width, path, fixture, hold, fail, reduce,
    axe: axe.violations.map((v) => `${v.id} (${v.impact}) ×${v.nodes.length}`),
    keyStops: keys.length,
    keyProblems: report.keys.problems,
    under24: page.under24,
    under44: page.under44.length,
    running: page.running,
    overflow: page.overflow,
    noAlt: page.noAlt,
    errors,
  }, null, 1));
  await b.close();
})();
