// usage: node design/tools/shot-fleet-1b.cjs <width> <out-prefix> [--variant=today|after]
// The fleet fixes of step 1b on the live home page behind Caddy (:8740), every model listed:
//   today  the page as it is
//   after  Citroën's emblem alone (design/mockup-fleet-1b/citroen.png, cropped from the maker's file) in
//          its measured 26 x 32 box, and the makes written as their makers write them (Škoda,
//          Mercedes-Benz, MINI) where Open EV Data spells them otherwise; and, an open question, the
//          map's OpenStreetMap credit as a 24 px tall target (WCAG 2.2 2.5.8: it sits on the map)
// Writes <out-prefix>-fleet.png (the section), <out-prefix>-rows.png (the rows of those four makes, at
// 2x, stacked) and <out-prefix>-credit.png (the map's corner with the OpenStreetMap credit, at 2x).
// Nothing in apps/web changes: the file is swapped on the wire and the text and CSS are set on the page.
// Since step 1b is live, "today" is the page with the fixes, and the rows are found by either spelling.
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const root = path.resolve(__dirname, '..', '..');
const dir = path.join(root, 'design', 'mockup-fleet-1b');

/** Open EV Data's spelling → the maker's. */
const NAMES = { Skoda: 'Škoda', Mercedes: 'Mercedes-Benz', Mini: 'MINI' };
const ROWS = ['Citroën', 'Skoda', 'Mercedes', 'Mini'];

(async () => {
  const args = process.argv.slice(2);
  const width = Number(args[0] || 1440);
  const out = args[1] || 'fleet';
  const variant = (args.find((a) => a.startsWith('--variant=')) || '--variant=after').split('=')[1];
  const after = variant === 'after';

  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const shoot = async (scale, fn) => {
    const ctx = await b.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: scale });
    if (after) {
      await ctx.route('**/logos/cars/citroen.png', (route) =>
        route.fulfill({ body: fs.readFileSync(path.join(dir, 'citroen.png')), contentType: 'image/png' }));
    }
    const p = await ctx.newPage();
    const logs = [];
    p.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
    p.on('response', (r) => { if (r.status() >= 400) logs.push(`${r.status()} ${new URL(r.url()).pathname}`); });
    await p.goto('http://localhost:8740/', { waitUntil: 'networkidle' });
    await p.locator('#fleet button[aria-expanded="false"]').click();
    // The pointer stays where it clicked and would hover (underline) whatever name scrolls under it.
    await p.mouse.move(0, 0);
    // Walk the section from its top so every lazy logo loads.
    const { top, height } = await p.evaluate(() => {
      const r = document.querySelector('#fleet').getBoundingClientRect();
      return { top: r.top + window.scrollY, height: r.height };
    });
    for (let y = top; y < top + height; y += 400) { await p.evaluate((yy) => window.scrollTo(0, yy), y); await p.waitForTimeout(80); }
    await p.waitForFunction(() => [...document.querySelectorAll('#fleet img[src*="/logos/cars/"]')].every((i) => i.complete && i.naturalWidth > 0), null, { timeout: 15000 });
    if (after) {
      await p.addStyleTag({ content: [
        '#fleet img[src$="/logos/cars/citroen.png"] { width: 26px !important; height: 32px !important; }',
        'p:has(> a[href="https://www.openstreetmap.org/copyright"]) { padding: 0; }',
        'a[href="https://www.openstreetmap.org/copyright"] { display: inline-flex; align-items: center; min-height: 24px; padding: 0 8px; }',
      ].join('\n') });
      await p.evaluate((names) => {
        for (const el of document.querySelectorAll('#fleet [role="row"] [class*="brand"]')) {
          if (names[el.textContent]) el.textContent = names[el.textContent];
        }
      }, NAMES);
    }
    const result = await fn(p);
    await ctx.close();
    return { ...result, logs };
  };

  const fleet = await shoot(1, async (p) => {
    await p.evaluate(() => window.scrollTo(0, 0));
    await p.waitForTimeout(300);
    const clip = await p.evaluate(() => {
      const r = document.querySelector('#fleet').getBoundingClientRect();
      return { x: r.x, y: r.y + window.scrollY, width: r.width, height: r.height };
    });
    await p.screenshot({ path: `${out}-fleet.png`, fullPage: true, clip });
    const brands = await p.evaluate(() => [...document.querySelectorAll('#fleet [role="row"] [class*="brand"]')].map((el) => el.textContent));
    const citroen = await p.evaluate(() => {
      const r = document.querySelector('#fleet img[src$="/logos/cars/citroen.png"]').getBoundingClientRect();
      return `${r.width} x ${r.height}`;
    });
    const overflow = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    return { rows: brands.length, brands: [...new Set(brands)], citroen, overflow };
  });

  // The rows that change, at 2x so they can be read on a phone, stacked in one image.
  const parts = [];
  await shoot(2, async (p) => {
    for (const [i, brand] of ROWS.entries()) {
      const spellings = [brand, NAMES[brand]].filter(Boolean).join('|');
      const row = p.locator('#fleet [role="rowgroup"] > [role="row"]').filter({ has: p.locator('[class*="brand"]', { hasText: new RegExp(`^(${spellings})$`) }) }).first();
      await row.scrollIntoViewIfNeeded();
      const file = `${out}-row${i}.png`;
      await row.screenshot({ path: file });
      parts.push(file);
    }
    return {};
  });
  execFileSync('convert', [...parts, '-background', 'white', '-gravity', 'west', '-append', `${out}-rows.png`]);
  for (const f of parts) fs.unlinkSync(f);

  // The map's corner with the credit, at 2x.
  const credit = await shoot(2, async (p) => {
    const link = p.locator('a[href="https://www.openstreetmap.org/copyright"]').first();
    await link.scrollIntoViewIfNeeded();
    const box = await link.evaluate((el) => {
      const r = el.getBoundingClientRect();
      const m = el.closest('p').parentElement.getBoundingClientRect();
      return { link: `${Math.round(r.width)} x ${Math.round(r.height)}`, clip: { x: Math.max(m.right - 260, m.x), y: m.bottom - 90, width: Math.min(260, m.width), height: 90 } };
    });
    await p.screenshot({ path: `${out}-credit.png`, clip: box.clip });
    return { link: box.link };
  });

  console.log(JSON.stringify({ width, variant, ...fleet, credit: credit.link, logs: [...new Set([...fleet.logs, ...credit.logs])] }));
  await b.close();
})();
