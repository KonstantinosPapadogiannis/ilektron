// usage: node design/tools/shot-car-logos.cjs <width> <out.png> [--variant=today|a|b] [--scale=1]
// Screenshots the fleet section (#fleet) of the live home page behind Caddy (:8740) with every model
// listed, and the car logos of design/mockup-car-logos/logos.json in place of today's simple-icons files:
//   today  the page as it is
//   a      the official files in today's 32 x 32 slot
//   b      the official files at the sizes of design/mockup-car-logos/bounds.json, in a 56 px slot
// "light" files are drawn black (filter: brightness(0)) and "tint" files in their colour, through an SVG
// filter that keeps the file's shape and floods it. Nothing in apps/web changes: the files are swapped
// on the wire and the CSS is added to the page, so the shot shows real models from the real API.
const fs = require('fs');
const path = require('path');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const root = path.resolve(__dirname, '..', '..');
const dir = path.join(root, 'design', 'mockup-car-logos');

(async () => {
  const args = process.argv.slice(2);
  const width = Number(args[0] || 1440);
  const out = args[1] || 'fleet.png';
  const opt = (name, fallback) => (args.find((a) => a.startsWith(`--${name}=`)) || `--${name}=${fallback}`).split('=')[1];
  const variant = opt('variant', 'b');
  const scale = Number(opt('scale', 1));
  const { makes } = JSON.parse(fs.readFileSync(path.join(dir, 'logos.json'), 'utf8'));
  const { rows: bounds, maxW } = JSON.parse(fs.readFileSync(path.join(dir, 'bounds.json'), 'utf8'));
  const byKey = Object.fromEntries(makes.map((m) => [m.key, m]));

  const sel = (key) => `#fleet img[src$="/logos/cars/${key}.svg"]`;
  const tints = [...new Set(makes.filter((m) => m.file && m.treatment === 'tint').map((m) => m.tint))];
  const css = [];
  if (variant !== 'today') {
    for (const m of makes.filter((mk) => mk.file)) {
      if (m.treatment === 'light') css.push(`${sel(m.key)} { filter: brightness(0); }`);
      if (m.treatment === 'tint') css.push(`${sel(m.key)} { filter: url(#tint-${m.tint.slice(1)}); }`);
    }
  }
  if (variant === 'b') {
    css.push(`#fleet [role="row"] > [role="cell"]:first-child { grid-template-columns: ${maxW}px minmax(0, 1fr); }`);
    css.push('#fleet img[src*="/logos/cars/"] { justify-self: center; max-width: none; }');
    for (const r of bounds) css.push(`${sel(r.key)} { width: ${r.box.w}px; height: ${r.box.h}px; }`);
  }

  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const ctx = await b.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: scale });
  const swapped = [];
  if (variant !== 'today') {
    await ctx.route('**/logos/cars/*.svg', (route) => {
      const key = path.basename(new URL(route.request().url()).pathname, '.svg');
      const m = byKey[key];
      if (!m || !m.file) return route.continue();
      swapped.push(key);
      const file = path.join(dir, 'logos', m.file);
      return route.fulfill({ body: fs.readFileSync(file), contentType: file.endsWith('.png') ? 'image/png' : 'image/svg+xml' });
    });
  }
  const p = await ctx.newPage();
  const logs = [];
  p.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
  p.on('response', (r) => { if (r.status() >= 400) logs.push(`${r.status()} ${new URL(r.url()).pathname}`); });
  await p.goto('http://localhost:8740/', { waitUntil: 'networkidle' });
  await p.evaluate((colours) => {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('width', '0');
    svg.setAttribute('height', '0');
    svg.style.position = 'absolute';
    for (const c of colours) {
      const filter = document.createElementNS(ns, 'filter');
      filter.id = `tint-${c.slice(1)}`;
      filter.setAttribute('color-interpolation-filters', 'sRGB');
      const flood = document.createElementNS(ns, 'feFlood');
      flood.setAttribute('flood-color', c);
      const comp = document.createElementNS(ns, 'feComposite');
      comp.setAttribute('in2', 'SourceAlpha');
      comp.setAttribute('operator', 'in');
      filter.append(flood, comp);
      svg.append(filter);
    }
    document.body.append(svg);
  }, tints);
  if (css.length) await p.addStyleTag({ content: css.join('\n') });
  // Every model, so every make is in the shot. Opening the list scrolls to its button, out of reach of
  // the first lazy logos on a phone, so walk the section from its top for each of them to load.
  await p.locator('#fleet button[aria-expanded="false"]').click();
  const { top, height } = await p.evaluate(() => {
    const r = document.querySelector('#fleet').getBoundingClientRect();
    return { top: r.top + window.scrollY, height: r.height };
  });
  for (let y = top; y < top + height; y += 400) { await p.evaluate((yy) => window.scrollTo(0, yy), y); await p.waitForTimeout(80); }
  await p.waitForFunction(() => [...document.querySelectorAll('#fleet img[src*="/logos/cars/"]')].every((i) => i.complete && i.naturalWidth > 0), null, { timeout: 15000 });
  const shown = await p.evaluate(() => [...document.querySelectorAll('#fleet [role="row"]')].map((r) => r.querySelector('[class*="brand"]')?.textContent).filter(Boolean));
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(300);
  const clip = await p.evaluate(() => {
    const r = document.querySelector('#fleet').getBoundingClientRect();
    return { x: r.x, y: r.y + window.scrollY, width: r.width, height: r.height };
  });
  await p.screenshot({ path: out, fullPage: true, clip });
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  console.log(JSON.stringify({ width, variant, rows: shown.length, makes: [...new Set(shown)].length, swapped: [...new Set(swapped)].sort(), overflow, logs }));
  await b.close();
})();
