// usage: node design/tools/logo-bounds.cjs [--dir=design/mockup-car-logos] [--area=30] [--max-w=56] [--max-h=32] [--keys=opel,ford,citroen=path/to/file.png] > design/mockup-car-logos/bounds.json
// Measures where each car logo in <dir>/logos.json actually draws on a white page:
// the box of the pixels that are not white once the file's treatment is applied ("light" and "tint"
// files are drawn black for this), as a share of the file's own width and height. An opaque icon on
// a coloured tile measures as the whole tile, which is what the reader sees. Makes without an
// official file are measured from today's simple-icons file in apps/web/public/logos/cars/, and so are
// the makes named in --keys, which have a file there but are not in logos.json. A key written as
// key=path measures that file instead (a path from the repo root), e.g. a candidate not yet in public/.
//
// It then sizes each logo for the fleet table so the marks carry the same visual weight: a mark of
// aspect a gets sqrt(area^2 * a) by sqrt(area^2 / a) CSS px, capped at max-w by max-h, and the <img>
// box is that size divided by the share the mark fills of its file, so the file's own margin is kept.
// Makes listed without a file (none found yet) are left out. Raster files of any type the browser
// decodes (png, webp, jpg) are sized from their pixels; a "multiply" file (a raster or SVG on white) is drawn as is.
const fs = require('fs');
const path = require('path');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const root = path.resolve(__dirname, '..', '..');
const dir = path.join(root, (process.argv.find((a) => a.startsWith('--dir=')) || '--dir=design/mockup-car-logos').slice('--dir='.length));
const arg = (name, fallback) => Number((process.argv.find((a) => a.startsWith(`--${name}=`)) || '').split('=')[1] || fallback);
const AREA = arg('area', 30);
const MAX_W = arg('max-w', 56);
const MAX_H = arg('max-h', 32);
const KEYS = (process.argv.find((a) => a.startsWith('--keys=')) || '--keys=').slice('--keys='.length).split(',').filter(Boolean);

/** The file's own size: width/height attributes, else the viewBox, else the raster's. */
function intrinsic(file, buf) {
  if (!file.endsWith('.svg')) return null; // a raster: its pixels, read in the browser
  const tag = buf.toString('utf8').match(/<svg\b[^>]*>/s)[0];
  const attr = (name) => {
    const m = tag.match(new RegExp(`\\s${name}=["']([\\d.]+)(px)?["']`));
    return m ? Number(m[1]) : null;
  };
  const vb = tag.match(/viewBox=["']([^"']+)["']/);
  const [, , vw, vh] = vb ? vb[1].trim().split(/[\s,]+/).map(Number) : [];
  return { w: attr('width') ?? vw, h: attr('height') ?? vh };
}

(async () => {
  const all = JSON.parse(fs.readFileSync(path.join(dir, 'logos.json'), 'utf8')).makes;
  const listed = all.filter((m) => m.file || !Object.hasOwn(m, 'source') || m.source !== null);
  const makes = [...listed, ...KEYS.map((k) => { const [key, at] = k.split('='); return { key, at, file: null, treatment: 'none' }; })];
  const items = makes.map((m) => {
    const file = m.at ? path.join(root, m.at) : m.file ? path.join(dir, 'logos', m.file) : path.join(root, 'apps', 'web', 'public', 'logos', 'cars', `${m.key}.svg`);
    const buf = fs.readFileSync(file);
    const ext = path.extname(file).slice(1).toLowerCase();
    const mime = ext === 'svg' ? 'image/svg+xml' : `image/${ext === 'jpg' ? 'jpeg' : ext}`;
    const black = m.treatment === 'light' || m.treatment === 'tint';
    return { key: m.key, file: path.relative(root, file), black, size: intrinsic(file, buf), url: `data:${mime};base64,${buf.toString('base64')}` };
  });

  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const p = await b.newPage();
  const measured = await p.evaluate(async (list) => {
    const out = [];
    for (const it of list) {
      const img = new Image();
      img.src = it.url;
      await img.decode();
      if (!it.size) it.size = { w: img.naturalWidth, h: img.naturalHeight };
      // Drawn large, so a thin stroke is still several pixels wide.
      const scale = 800 / Math.max(it.size.w, it.size.h);
      const W = Math.round(it.size.w * scale);
      const H = Math.round(it.size.h * scale);
      const c = document.createElement('canvas');
      c.width = W;
      c.height = H;
      const g = c.getContext('2d');
      g.fillStyle = '#fff';
      g.fillRect(0, 0, W, H);
      if (it.black) g.filter = 'brightness(0)';
      g.drawImage(img, 0, 0, W, H);
      const px = g.getImageData(0, 0, W, H).data;
      let x0 = W, y0 = H, x1 = -1, y1 = -1, ink = 0;
      for (let y = 0; y < H; y++) {
        for (let x = 0; x < W; x++) {
          const i = (y * W + x) * 4;
          if (765 - px[i] - px[i + 1] - px[i + 2] > 45) {
            ink += 1;
            if (x < x0) x0 = x;
            if (x > x1) x1 = x;
            if (y < y0) y0 = y;
            if (y > y1) y1 = y;
          }
        }
      }
      const fx = (x1 - x0 + 1) / W;
      const fy = (y1 - y0 + 1) / H;
      out.push({ key: it.key, size: it.size, fx, fy, cx: (x0 + x1 + 1) / 2 / W, cy: (y0 + y1 + 1) / 2 / H, ink: ink / (fx * W * fy * H) });
    }
    return out;
  }, items);
  await b.close();

  const round = (n) => Math.round(n * 2) / 2;
  const rows = measured.map((m, i) => {
    const { file } = items[i];
    const { size } = m;
    const aspect = (m.fx * size.w) / (m.fy * size.h);
    let w = AREA * Math.sqrt(aspect);
    let h = AREA / Math.sqrt(aspect);
    if (w > MAX_W) { w = MAX_W; h = w / aspect; }
    if (h > MAX_H) { h = MAX_H; w = h * aspect; }
    return {
      key: m.key, file, intrinsic: size,
      mark: { fx: +m.fx.toFixed(3), fy: +m.fy.toFixed(3), cx: +m.cx.toFixed(3), cy: +m.cy.toFixed(3), aspect: +aspect.toFixed(3), ink: +m.ink.toFixed(3) },
      shown: { w: +w.toFixed(1), h: +h.toFixed(1) },
      box: { w: round(w / m.fx), h: round(h / m.fy) },
    };
  });
  console.log(JSON.stringify({ area: AREA, maxW: MAX_W, maxH: MAX_H, rows }, null, 1));
})();
