// usage: AXE=/path/to/axe-core/axe.min.js node design/tools/audit-slip-weather.cjs <out.json> [state,state...]
// Audits the live home page behind Caddy (:8740) with the forecast badge (M19, Φ4β-T3) in each state of
// weather-states.cjs, and live (the real API and MET Norway), in el and en, at 1440 and 390 px. Writes one
// JSON report:
//   axe       axe-core with the WCAG 2.0/2.1 A and AA rules and 2.2 AA, on the whole page; the violations
//             with a node in the badge are counted apart. Where axe cannot decide a badge text's contrast
//             (at 1440 the ticket's punched holes, .slip::before and ::after, keep it from finding the
//             background), `byHand` measures it: the text's colour on the first opaque background under it,
//             against the ratio axe expected, and whether either hole overlaps the text
//   keys      the Tab key from the top of the page until it leaves the slip: the slip's stops in order, each
//             with whether it is on screen and shows a focus ring, `covered` when something (e.g. the sticky
//             header) lies on its top, and `hidden` when it lies on all of it: the centre and four inset
//             corners of its visible part. Only hidden fails 2.4.11 (2.2 AA): the map's tall canvas is
//             partly covered at 1440, as docs/evidence/t9 found (5), and passes.
//   link      the badge's link: href, target, rel, size, whether it sits in running text (which WCAG 2.2
//             2.5.8 exempts from 24×24), and its focus ring's contrast with the stub behind it (2.4.13 asks 3:1)
//   headings  the slip's headings, in order
//   aria      the badge's accessibility tree (Playwright's ariaSnapshot): what a screen reader reads, in order
//   motion    animations running in the badge
// Prints one line per page and ends with a non-zero code on any axe violation, undecided rule that the
// measuring does not settle, key-stop problem, page error or missing badge.
const fs = require('fs');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const { STATES, planFor } = require('./weather-states.cjs');

const out = process.argv[2] || 'audit-slip-weather.json';
const only = (process.argv[3] || '').split(',').filter(Boolean);
const axePath = process.env.AXE;
if (!axePath) throw new Error('set AXE to axe-core/axe.min.js');
const BADGE = 'section[aria-labelledby="slip-weather-label"]';

(async () => {
  const browser = await chromium.launch({
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  const report = [];
  let problems = 0;
  for (const state of [...STATES, 'live'].filter((s) => !only.length || only.includes(s))) {
    for (const lang of ['el', 'en']) {
      for (const width of [1440, 390]) {
        const ctx = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 900 } });
        if (state !== 'live') await ctx.route('**/api/v1/handover/plan', (route) => route.fulfill({ json: planFor(state) }));
        const page = await ctx.newPage();
        const errors = [];
        page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
        await page.goto(`http://localhost:8740${lang === 'en' ? '/en' : '/'}`, { waitUntil: 'networkidle' });
        await page.waitForFunction(() => document.querySelector('#plan article')?.getAttribute('aria-busy') === 'false', null, { timeout: 20000 });
        await page.evaluate(() => document.fonts.ready);
        await page.waitForTimeout(1800);

        await page.addScriptTag({ path: axePath });
        const axe = await page.evaluate(async (badge) => {
          // eslint-disable-next-line no-undef
          const r = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] } });
          const inBadge = (target) => !!document.querySelector(target)?.closest(badge);
          return {
            // eslint-disable-next-line no-undef
            version: axe.version,
            violations: r.violations.map((v) => ({
              id: v.id, impact: v.impact, help: v.help,
              nodes: v.nodes.map((n) => ({ target: n.target.join(' '), inBadge: inBadge(n.target.join(' ')) })),
            })),
            // What axe could not decide, to look at by hand; only the badge's.
            incomplete: r.incomplete
              .map((v) => ({
                id: v.id,
                nodes: v.nodes.filter((n) => inBadge(n.target.join(' '))).map((n) => ({
                  target: n.target.join(' '),
                  why: n.any.map((c) => c.data?.messageKey || c.message).join(', '),
                  expected: n.any.map((c) => c.data?.expectedContrastRatio).find(Boolean) || null,
                })),
              }))
              .filter((v) => v.nodes.length),
            passes: r.passes.length,
          };
        }, BADGE);
        // The undecided contrasts, measured: colour on the first opaque background, and the holes' boxes.
        axe.byHand = await page.evaluate((nodes) => {
          const rgb = (s) => (s.match(/[\d.]+/g) || []).map(Number);
          const lum = ([r, g, b]) => {
            const c = [r, g, b].map((v) => { const x = v / 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; });
            return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
          };
          // A see-through colour is seen blended over what lies behind it.
          const over = (fg, bg) => { const [r, g, b, a = 1] = rgb(fg); const z = rgb(bg); return [r, g, b].map((v, i) => v * a + z[i] * (1 - a)); };
          const ratio = (a, b) => { const [x, y] = [lum(over(a, b)), lum(rgb(b))].sort((p, q) => q - p); return Math.round(((x + 0.05) / (y + 0.05)) * 100) / 100; };
          const bgOf = (el) => { for (let e = el; e; e = e.parentElement) { const bg = getComputedStyle(e).backgroundColor; if (rgb(bg)[3] !== 0 && bg !== 'transparent') return bg; } return 'rgb(255, 255, 255)'; };
          const slip = document.querySelector('#plan article');
          const sr = slip.getBoundingClientRect();
          const holes = ['::before', '::after'].map((pseudo) => {
            const cs = getComputedStyle(slip, pseudo);
            if (cs.display === 'none' || cs.content === 'none') return null;
            const [w, h, left] = [parseFloat(cs.width), parseFloat(cs.height), parseFloat(cs.left)];
            const top = cs.top !== 'auto' ? sr.top + parseFloat(cs.top) : sr.bottom - parseFloat(cs.bottom) - h;
            return { pseudo, left: sr.left + left, top, right: sr.left + left + w, bottom: top + h };
          }).filter(Boolean);
          return nodes.map(({ target, expected }) => {
            const el = document.querySelector(target);
            const r = el.getBoundingClientRect();
            const fg = getComputedStyle(el).color;
            const bg = bgOf(el);
            const got = ratio(fg, bg);
            const holed = holes.filter((h) => h.left < r.right && h.right > r.left && h.top < r.bottom && h.bottom > r.top).map((h) => h.pseudo);
            return { target, fg, bg, ratio: got, expected, pass: got >= parseFloat(expected) && !holed.length, holesOver: holed };
          });
        }, axe.incomplete.filter((v) => v.id === 'color-contrast').flatMap((v) => v.nodes));

        // Tab from the top of the page until focus has been in the slip and left it. This comes before the
        // link's ring is read below: focusing the link would move the point Tab starts from.
        await page.addStyleTag({ content: 'html { scroll-behavior: auto !important; }' });
        await page.evaluate(() => { window.scrollTo(0, 0); document.activeElement?.blur(); });
        const keys = [];
        let seen = false;
        for (let i = 0; i < 160; i++) {
          await page.keyboard.press('Tab');
          await page.waitForTimeout(60);
          const stop = await page.evaluate((badge) => {
            const el = document.activeElement;
            if (!el || el === document.body) return null;
            const r = el.getBoundingClientRect();
            const cs = getComputedStyle(el);
            const onScreen = r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
            const cx = Math.min(Math.max(r.left + r.width / 2, 0), innerWidth - 1);
            const cy = Math.min(Math.max(r.top + Math.min(r.height / 2, 10), 0), innerHeight - 1);
            const other = (x, y) => { const hit = document.elementFromPoint(x, y); return hit && !el.contains(hit) && !hit.contains(el) ? hit : null; };
            const over = onScreen ? other(cx, cy) : null;
            const covered = over ? (over.closest('header') ? 'header' : over.className || over.tagName) : null;
            // The visible part of the box, and five points in it: covered at all five, it is hidden.
            const [l, t, rr, b] = [Math.max(r.left, 0), Math.max(r.top, 0), Math.min(r.right, innerWidth - 1), Math.min(r.bottom, innerHeight - 1)];
            const inset = (a, z) => a + (z - a) * 0.2;
            const hidden = onScreen && [[(l + rr) / 2, (t + b) / 2], [inset(l, rr), inset(t, b)], [inset(rr, l), inset(t, b)], [inset(l, rr), inset(b, t)], [inset(rr, l), inset(b, t)]]
              .every(([x, y]) => other(x, y));
            return {
              el: `${el.tagName.toLowerCase()}${el.id ? `#${el.id}` : ''}`,
              name: (el.getAttribute('aria-label') || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 50),
              inPlan: !!el.closest('#plan'),
              inBadge: !!el.closest(badge),
              onScreen,
              ring: (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0) || cs.boxShadow !== 'none',
              covered,
              hidden,
            };
          }, BADGE);
          if (!stop) break;
          if (stop.inPlan) { seen = true; keys.push(stop); } else if (seen) break;
        }
        const facts = await page.evaluate((badge) => {
          const root = document.querySelector(badge);
          const rgb = (s) => (s.match(/[\d.]+/g) || []).map(Number);
          const lum = ([r, g, b]) => {
            const c = [r, g, b].map((v) => { const x = v / 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; });
            return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
          };
          // A see-through colour is seen blended over what lies behind it.
          const over = (fg, bg) => { const [r, g, b, a = 1] = rgb(fg); const z = rgb(bg); return [r, g, b].map((v, i) => v * a + z[i] * (1 - a)); };
          const ratio = (a, b) => { const [x, y] = [lum(over(a, b)), lum(rgb(b))].sort((p, q) => q - p); return Math.round(((x + 0.05) / (y + 0.05)) * 100) / 100; };
          // The first ancestor with an opaque background: what the ring is drawn on.
          const behind = (el) => { for (let e = el.parentElement; e; e = e.parentElement) { const bg = getComputedStyle(e).backgroundColor; if (rgb(bg)[3] !== 0 && bg !== 'transparent') return bg; } return 'rgb(255, 255, 255)'; };
          const a = root?.querySelector('a');
          let link = null;
          if (a) {
            a.focus({ focusVisible: true });
            const cs = getComputedStyle(a);
            const r = a.getBoundingClientRect();
            const p = a.closest('p');
            link = {
              text: a.textContent.trim(), href: a.getAttribute('href'), target: a.getAttribute('target'), rel: a.getAttribute('rel'),
              w: Math.round(r.width), h: Math.round(r.height),
              inline: !!p && p.textContent.trim() !== a.textContent.trim(),
              ring: `${cs.outlineStyle} ${cs.outlineWidth} ${cs.outlineColor}`,
              behind: behind(a),
              ringContrast: ratio(cs.outlineColor, behind(a)),
            };
            a.blur();
          }
          return {
            badge: !!root,
            headings: [...document.querySelectorAll('#plan h1, #plan h2, #plan h3, #plan h4')].map((h) => `${h.tagName} ${h.textContent.trim()}`),
            link,
            motion: root ? document.getAnimations().filter((x) => root.contains(x.effect?.target)).map((x) => x.animationName || x.constructor.name) : [],
          };
        }, BADGE);
        const aria = facts.badge ? await page.locator(BADGE).ariaSnapshot() : null;

        const keyProblems = keys.filter((k) => !k.onScreen || !k.ring || k.hidden);
        const badgeStops = keys.filter((k) => k.inBadge);
        const undecided = axe.incomplete.filter((v) => v.id !== 'color-contrast').length + axe.byHand.filter((n) => !n.pass).length;
        const bad = axe.violations.length + undecided + keyProblems.length + errors.length + (facts.badge ? 0 : 1);
        problems += bad;
        report.push({ state, lang, width, axe, keys: { all: keys, problems: keyProblems, covered: keys.filter((k) => k.covered) }, ...facts, aria, errors });
        console.log(`${state} ${lang} ${width}: axe ${axe.violations.length} violations (${axe.violations.filter((v) => v.nodes.some((n) => n.inBadge)).length} in the badge, ${axe.passes} rules pass, ${axe.incomplete.length} undecided in the badge${axe.byHand.length ? `: ${axe.byHand.length} contrasts measured by hand, ${axe.byHand.filter((n) => n.pass).length} pass, lowest ${Math.min(...axe.byHand.map((n) => n.ratio))}:1` : ''}); `
          + `${keys.length} Tab stops in the slip, ${keyProblems.length} with a problem (${keys.filter((k) => k.covered).map((k) => `${k.el} partly under the ${k.covered}`).join(', ') || 'none covered'}), badge: ${badgeStops.map((k) => k.name).join(', ') || 'none'} `
          + `(stop ${keys.findIndex((k) => k.inBadge) + 1} of ${keys.length}); link ${facts.link ? `${facts.link.w}×${facts.link.h}${facts.link.inline ? ' inline' : ''}, ring ${facts.link.ringContrast}:1` : 'none'}; motion ${facts.motion.length}`);
        if (axe.violations.length) console.log('   ', JSON.stringify(axe.violations));
        if (undecided) console.log('    undecided:', JSON.stringify({ incomplete: axe.incomplete, byHand: axe.byHand }));
        if (keyProblems.length) console.log('   ', JSON.stringify(keyProblems));
        if (errors.length) console.log('   ', errors.join(' | '));
        await ctx.close();
      }
    }
  }
  await browser.close();
  fs.writeFileSync(out, `${JSON.stringify(report, null, 1)}\n`);
  console.log(problems ? `${problems} problem(s)` : 'no problems');
  process.exit(problems ? 1 : 0);
})();
