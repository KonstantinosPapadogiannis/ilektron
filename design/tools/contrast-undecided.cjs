// usage: node contrast-undecided.cjs <audit.json>
// Decides by hand the colour contrast that axe left undecided in an audit.cjs report. It opens the
// page the report audited (its width, its path, the fixture if it used one) and for each undecided
// node gives:
//   text, size, weight and the level it needs (3:1 for large text: 24 px, or 18.66 px at 700; else 4.5:1)
//   its colour, the background under it (its ancestors' background colours, composited down to the
//   first opaque one) and the WCAG ratio of the two, rounded down
//   for "due to a pseudo element": the element axe blamed, found by axe 4.14's own rule
//   (findPseudoElement: the first ancestor whose absolute ::before and ::after, with a background,
//   cover more than a quarter of the node's area), and whether the node's box meets one of them
const fs = require('fs');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const { FIXTURE } = require('./fixture.cjs');

(async () => {
  const report = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const nodes = report.axe.incomplete
    .filter((rule) => rule.id === 'color-contrast')
    .flatMap((rule) => rule.nodes)
    .map((n) => ({ target: Array.isArray(n.target) ? n.target[0] : n.target, why: n.why || '' }));

  const b = await chromium.launch({
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  const ctx = await b.newContext({ viewport: { width: report.width, height: report.width < 600 ? 844 : 900 }, deviceScaleFactor: 1 });
  if (report.fixture) {
    await ctx.route('**/api/v1/**', (route) => {
      const body = FIXTURE[new URL(route.request().url()).pathname.replace('/api/v1', '')];
      if (body) return route.fulfill({ json: body });
      return route.fulfill({ status: 404, contentType: 'application/problem+json', body: JSON.stringify({ status: 404, code: 'not_found' }) });
    });
  }
  const p = await ctx.newPage();
  await p.goto(`http://localhost:8740${report.path || '/'}`, { waitUntil: 'networkidle' });
  await p.waitForTimeout(2500);

  const out = await p.evaluate((list) => {
    const rgba = (s) => {
      const m = s.match(/rgba?\(([^)]+)\)/);
      if (!m) return null;
      const [r, g, b, a = 1] = m[1].split(/[ ,/]+/).filter(Boolean).map(Number);
      return { r, g, b, a };
    };
    const lum = ({ r, g, b }) => {
      const c = [r, g, b].map((v) => {
        const s = v / 255;
        return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    };
    const over = (top, under) => ({
      r: top.r * top.a + under.r * (1 - top.a),
      g: top.g * top.a + under.g * (1 - top.a),
      b: top.b * top.a + under.b * (1 - top.a),
      a: 1,
    });
    const hex = ({ r, g, b }) => `#${[r, g, b].map((v) => Math.round(v).toString(16).padStart(2, '0')).join('')}`;
    const name = (e) => (typeof e.className === 'string' && e.className ? `.${e.className.split(' ')[0]}` : e.tagName.toLowerCase());

    // The background under an element: its own and its ancestors' colours down to the first opaque one.
    // A background image (a select's chevron) is named and measured past: the ratio is against the
    // colour under it.
    const background = (el) => {
      const layers = [];
      let image = null;
      for (let e = el; e; e = e.parentElement) {
        const cs = getComputedStyle(e);
        if (cs.backgroundImage !== 'none' && !image) image = name(e);
        const c = rgba(cs.backgroundColor);
        if (c && c.a > 0) layers.push({ c, at: name(e) });
        if (c && c.a === 1) break;
      }
      const base = layers.length && layers[layers.length - 1].c.a === 1 ? layers.pop() : { c: { r: 255, g: 255, b: 255, a: 1 }, at: 'canvas' };
      return { colour: layers.reverse().reduce((under, l) => over(l.c, under), base.c), at: base.at, image };
    };
    // axe-core 4.14, color-contrast-evaluate.js: findPseudoElement and getPseudoElementArea.
    const pseudoArea = (e, pseudo) => {
      const s = getComputedStyle(e, pseudo);
      if (s.content === 'none' || s.display === 'none' || s.visibility === 'hidden' || s.position !== 'absolute') return 0;
      if (rgba(s.backgroundColor).a === 0 && s.backgroundImage === 'none') return 0;
      return parseFloat(s.width) * parseFloat(s.height);
    };
    const blamed = (el) => {
      const r = el.getBoundingClientRect();
      const minimum = r.width * r.height * 0.25;
      for (let e = el; e; e = e.parentElement) {
        if (pseudoArea(e, '::before') + pseudoArea(e, '::after') > minimum) return e;
      }
      return null;
    };
    // Where an element's ::before and ::after are drawn, border included.
    const boxes = (e) => {
      const r = e.getBoundingClientRect();
      return ['::before', '::after'].map((pseudo) => {
        const s = getComputedStyle(e, pseudo);
        if (s.display === 'none' || s.content === 'none') return null;
        const border = s.boxSizing === 'border-box' ? [0, 0] : [
          parseFloat(s.borderLeftWidth) + parseFloat(s.borderRightWidth),
          parseFloat(s.borderTopWidth) + parseFloat(s.borderBottomWidth),
        ];
        const w = parseFloat(s.width) + border[0];
        const h = parseFloat(s.height) + border[1];
        const left = r.left + parseFloat(s.left);
        const top = pseudo === '::before' ? r.top + parseFloat(s.top) : r.bottom + parseFloat(s.bottom) * -1 - h;
        return { pseudo, left, top, right: left + w, bottom: top + h };
      }).filter(Boolean);
    };

    return list.map(({ target, why }) => {
      const el = document.querySelector(target);
      if (!el) return { target, why, missing: true };
      const cs = getComputedStyle(el);
      const size = parseFloat(cs.fontSize);
      const weight = Number(cs.fontWeight);
      const need = size >= 24 || (weight >= 700 && size >= 18.66) ? 3 : 4.5;
      const row = { target, why, text: el.textContent.trim().replace(/\s+/g, ' ').slice(0, 48), size, weight, need };
      let opacity = 1;
      for (let e = el; e; e = e.parentElement) opacity *= Number(getComputedStyle(e).opacity);
      row.opacity = opacity;
      if (/pseudo/.test(why)) {
        const by = blamed(el);
        row.blamed = by ? name(by) : null;
        if (by) {
          const r = el.getBoundingClientRect();
          row.meets = boxes(by).filter((n) => r.left < n.right && r.right > n.left && r.top < n.bottom && r.bottom > n.top).map((n) => n.pseudo);
        }
      }
      const bg = background(el);
      const fg = rgba(cs.color);
      const f = over({ ...fg, a: fg.a * opacity }, bg.colour);
      const [hi, lo] = [lum(f), lum(bg.colour)].sort((x, y) => y - x);
      const ratio = Math.floor(((hi + 0.05) / (lo + 0.05)) * 100) / 100;
      // The wordmark's «i» is painted see-through, its dotless glyph drawn over it (T9, finding 8).
      const fill = cs.webkitTextFillColor && rgba(cs.webkitTextFillColor);
      const unpainted = fill && fill.a === 0;
      return { ...row, fg: hex(f), bg: hex(bg.colour), bgFrom: bg.at, ratio, image: bg.image, unpainted };
    });
  }, nodes);
  await b.close();

  const pseudo = out.filter((n) => /pseudo/.test(n.why));
  const decided = pseudo.filter((n) => n.ratio !== undefined);
  const pairs = {};
  for (const n of decided) {
    const key = `${n.fg} on ${n.bg} (${n.bgFrom})`;
    pairs[key] = pairs[key] || { ratio: n.ratio, need: n.need, nodes: 0, sizes: new Set() };
    pairs[key].nodes += 1;
    pairs[key].need = Math.max(pairs[key].need, n.need);
    pairs[key].sizes.add(`${n.size}px/${n.weight}`);
  }
  const lowest = decided.reduce((m, n) => (m && m.ratio / m.need <= n.ratio / n.need ? m : n), null);
  console.log(JSON.stringify({
    width: report.width,
    path: report.path || '/',
    fixture: !!report.fixture,
    undecided: out.length,
    missing: out.filter((n) => n.missing).map((n) => n.target),
    pseudo: pseudo.length,
    blamed: pseudo.reduce((m, n) => ({ ...m, [n.blamed]: (m[n.blamed] || 0) + 1 }), {}),
    underThePseudo: pseudo.filter((n) => n.meets && n.meets.length).map((n) => n.text),
    seeThrough: out.filter((n) => n.opacity !== undefined && n.opacity < 1).map((n) => n.text),
    decidedByHand: decided.length,
    belowTheirLevel: decided.filter((n) => n.ratio < n.need).map((n) => `${n.text}: ${n.ratio}`),
    lowest: lowest && { text: lowest.text, ratio: lowest.ratio, need: lowest.need, fg: lowest.fg, bg: lowest.bg },
    pairs: Object.entries(pairs).map(([k, v]) => `${k}: ${v.ratio}:1, needs ${v.need}:1, ${v.nodes} nodes, ${[...v.sizes].join(' ')}`),
    other: out.filter((n) => !/pseudo/.test(n.why)).map(({ target, why, text, fg, bg, ratio, need, image, unpainted }) => ({ target, why, text, fg, bg, ratio, need, image, unpainted })),
  }, null, 1));
})();
