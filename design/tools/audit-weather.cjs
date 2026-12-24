// usage: AXE=/path/to/axe-core/axe.min.js node design/tools/audit-weather.cjs <out.json> [base]
// Audits design/mockup-weather (cd design && python3 -m http.server 8751 --bind 127.0.0.1) in its four
// states, el and en, at 1440 and 390, and writes one JSON report:
//   axe      WCAG 2.0/2.1 A and AA and 2.2 AA rules, on the product part only (the grey mockup bar is
//            left out: it is not the page)
//   keys     every Tab stop inside the forecast blocks: what it is and whether it shows a focus outline
//   targets  links and buttons in the forecast blocks under 24×24 (WCAG 2.2 2.5.8); links inside
//            running text are exempt and so listed apart
const fs = require('fs');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
const out = process.argv[2] || 'audit-weather.json';
const base = process.argv[3] || 'http://127.0.0.1:8751/mockup-weather/';
const axe = fs.readFileSync(process.env.AXE || (() => { throw new Error('set AXE'); })(), 'utf8');

(async () => {
  const browser = await chromium.launch();
  const report = [];
  let problems = 0;
  for (const lang of ['el', 'en']) {
    for (const width of [1440, 390]) {
      for (const state of ['cold', 'hot', 'mild', 'unavailable']) {
        const page = await browser.newPage({ viewport: { width, height: width > 500 ? 900 : 844 } });
        await page.goto(`${base}?state=${state}&lang=${lang}`);
        await page.waitForFunction(() => document.documentElement.dataset.ready === '1');
        await page.evaluate(() => document.fonts.ready);
        await page.addScriptTag({ content: axe });
        const res = await page.evaluate(async () => {
          const r = await window.axe.run({ exclude: [['.mock']] }, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } });
          return {
            version: window.axe.version,
            violations: r.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.map((n) => n.target.join(' ')) })),
            passes: r.passes.length,
          };
        });
        // Tab through the whole page and keep the stops that land in a forecast block.
        const keys = [];
        for (let i = 0; i < 80; i++) {
          await page.keyboard.press('Tab');
          const s = await page.evaluate(() => {
            const el = document.activeElement;
            if (!el || el === document.body) return null;
            const cs = getComputedStyle(el);
            return {
              inWx: !!el.closest('.wx'),
              text: (el.textContent || '').trim().slice(0, 40),
              href: el.getAttribute('href'),
              outline: cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2,
            };
          });
          if (!s) break;
          if (s.inWx) keys.push(s);
        }
        const targets = await page.evaluate(() => [...document.querySelectorAll('.wx a, .wx button')].map((el) => {
          const r = el.getBoundingClientRect();
          const inline = !!el.closest('p') && el.closest('p').textContent.trim() !== el.textContent.trim();
          return { text: el.textContent.trim(), w: Math.round(r.width), h: Math.round(r.height), inline };
        }));
        const small = targets.filter((t) => !t.inline && (t.w < 24 || t.h < 24));
        const noOutline = keys.filter((k) => !k.outline);
        const bad = res.violations.length + small.length + noOutline.length;
        problems += bad;
        report.push({ state, lang, width, axe: res, keys, targets });
        console.log(`${state} ${lang} ${width}: axe ${res.violations.length} violations (${res.passes} rules pass), ${keys.length} tab stops in blocks, ${noOutline.length} without outline, ${small.length} small targets`);
        if (res.violations.length) console.log('  ', JSON.stringify(res.violations));
        await page.close();
      }
    }
  }
  await browser.close();
  fs.writeFileSync(out, JSON.stringify(report, null, 1));
  console.log(problems ? `${problems} problem(s)` : 'no problems');
  process.exit(problems ? 1 : 0);
})();
