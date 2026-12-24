// usage: node design/tools/shot-car-logos-all.cjs [out.png] [--width=1920] [--scale=2]
// Writes design/mockup-car-logos-all/index.html from its logos.json and bounds.json and screenshots it
// (default 1920 CSS px at 2x: a 3840 px wide sheet, design/mockup-car-logos-all/logos-sheet-4k.png).
// Every make in the vehicles table gets:
//   1. a fleet-table row: the logo at its balanced size in the 56 px column, the make as its maker
//      writes it, and a real model of that make from the table;
//   2. a search-list option: the same box at the combobox's scale (0.72) in its 40 px slot, at rest
//      and active (the signal fill), as design/mockup-planner-search/combobox.css draws them;
//   3. a source row: the file as delivered, its size, how sharp it is at the size shown, the
//      treatment, any edit to the file, the source and the sha256.
// "light" files are drawn black (white files, and files whose colour is left to the page or to the
// reader's colour scheme), "tint" files in their colour, "multiply" files (a raster on white) are
// multiplied into the page, so their white is the page's own colour.
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const root = path.resolve(__dirname, '..', '..');
const dir = path.join(root, 'design', 'mockup-car-logos-all');
const args = process.argv.slice(2);
const opt = (name, fallback) => (args.find((a) => a.startsWith(`--${name}=`)) || `--${name}=${fallback}`).split('=')[1];
const out = args.find((a) => !a.startsWith('--')) || path.join(dir, 'logos-sheet-4k.png');
const WIDTH = Number(opt('width', 1920));
const SCALE = Number(opt('scale', 2));
const SEARCH = 0.72; // combobox.js: the fleet box, scaled for the 40 px slot

const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const sha = (file) => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');

const { fetched, makes, vehicles_read: read } = JSON.parse(fs.readFileSync(path.join(dir, 'logos.json'), 'utf8'));
const { rows: bounds, area, maxW, maxH } = JSON.parse(fs.readFileSync(path.join(dir, 'bounds.json'), 'utf8'));
const box = Object.fromEntries(bounds.map((r) => [r.key, r]));
const tints = [...new Set(makes.filter((m) => m.treatment === 'tint').map((m) => m.tint))];
const sorted = [...makes].sort((a, b) => b.vehicles - a.vehicles || a.name.localeCompare(b.name));

const look = (m) => ({ light: 'filter: brightness(0);', tint: `filter: url(#tint-${(m.tint || '').slice(1)});`, multiply: 'mix-blend-mode: multiply;' })[m.treatment] || '';
const img = (m, k = 1) => {
  if (!m.file) return '<span class="nologo" aria-hidden="true"></span>';
  const b = box[m.key].box;
  return `<img src="logos/${esc(m.file)}" alt="" style="width:${+(b.w * k).toFixed(1)}px;height:${+(b.h * k).toFixed(1)}px;${look(m)}">`;
};
/** Native pixels of the mark per CSS px it is shown at; an SVG draws at any size. */
const sharp = (m) => {
  if (!m.file) return '';
  if (m.file.endsWith('.svg')) return 'vector';
  const r = box[m.key];
  const n = Math.min((r.intrinsic.w * r.mark.fx) / r.shown.w, (r.intrinsic.h * r.mark.fy) / r.shown.h);
  return `<span class="${n < 3 ? 'warn' : ''}">${n.toFixed(1)} px per CSS px</span>`;
};
const host = (url) => { try { return new URL(url).host; } catch { return ''; } };
const what = (m) => ({ light: 'drawn black', tint: `drawn ${m.tint}`, multiply: 'on white, multiplied into the page', none: 'as delivered' })[m.treatment];

const fleetRows = sorted.map((m) => `<div class="frow"><span class="fslot">${img(m)}</span><span><span class="fbrand">${esc(m.name)}</span><span class="fname">${esc(m.name)} ${esc(m.sample)}</span></span><span class="fcount">${m.vehicles}</span></div>`).join('');
const opt1 = (m, active) => `<div class="ps-opt${active ? ' is-active' : ''}"><span class="ps-logo">${img(m, SEARCH)}</span><span><span class="ps-brand">${esc(m.name)}</span><span class="ps-name">${esc(m.sample)}</span></span></div>`;
const searchRows = sorted.map((m) => `<div class="pair">${opt1(m, false)}${opt1(m, true)}</div>`).join('');
const srcRows = sorted.map((m) => {
  const file = m.file ? path.join(dir, 'logos', m.file) : null;
  const r = box[m.key];
  const spelled = m.db.filter((b) => b !== m.name);
  return `<tr>
    <th scope="row">${esc(m.name)}${spelled.length ? `<small>table: ${esc(spelled.join(', '))}</small>` : ''}</th>
    <td>${m.file ? `<span class="file${m.treatment === 'light' ? ' file--grey' : ''}"><img src="logos/${esc(m.file)}" alt=""></span>` : '<span class="none">no file</span>'}</td>
    <td>${r ? `${r.intrinsic.w} × ${r.intrinsic.h}` : ''}<br>${sharp(m)}</td>
    <td>${m.file ? esc(what(m)) : ''}${m.edit ? `<br><b>edited:</b> ${esc(m.edit)}` : ''}</td>
    <td class="src">${m.source ? `<b>${esc(host(m.source))}</b><br><span>${esc(m.dom ? 'drawn in the page, saved from it' : decodeURIComponent(new URL(m.source).pathname.split('/').pop()))}</span>` : ''}${m.note ? `<br><span class="note">${esc(m.note)}</span>` : ''}${m.approved ? `<br><span>approved ${esc(m.approved)}</span>` : ''}</td>
    <td class="sha">${file ? sha(file).slice(0, 12) : ''}</td></tr>`;
}).join('\n');

const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Car logos: every make in the vehicles table</title>
<link rel="stylesheet" href="../../apps/web/node_modules/@fontsource-variable/geologica/index.css">
<link rel="stylesheet" href="../../apps/web/node_modules/@fontsource/fira-sans-extra-condensed/900-italic.css">
<link rel="stylesheet" href="../mockup-approved/styles.css">
<link rel="stylesheet" href="../mockup-planner-search/combobox.css">
<style>
  :root { --text: "Geologica Variable", "Geologica", system-ui, sans-serif; }
  .sheet { padding: 48px var(--gutter) 64px; }
  .sheet h1 { font: italic 900 52px/0.95 var(--display); margin: 0 0 14px; }
  .sheet h2 { font: italic 900 32px/1 var(--display); margin: 56px 0 8px; }
  .sheet p { margin: 0 0 6px; color: var(--kerb); font-size: 15px; max-width: 96ch; }
  .flist { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); column-gap: 48px; margin-top: 20px; border-top: 2px solid var(--ink); }
  .frow { display: grid; grid-template-columns: ${maxW}px minmax(0, 1fr) auto; gap: 14px; align-items: center; min-height: 64px; padding: 10px 0; border-bottom: 1px solid var(--line); }
  .fslot { display: grid; place-items: center; width: ${maxW}px; }
  .fslot img, .ps-logo img { display: block; max-width: none; }
  .fbrand { display: block; font-size: 13px; color: var(--kerb); }
  .fname { display: block; font: 560 17px/1.25 var(--text); }
  .fcount { font-size: 13px; color: var(--kerb); font-variant-numeric: tabular-nums; }
  .nologo { display: block; width: 32px; height: 22px; border: 1.5px dashed var(--line); border-radius: 4px; }
  .slist { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px 28px; margin-top: 20px; }
  .pair { display: grid; grid-template-columns: 1fr 1fr; gap: 4px; }
  .pair .ps-opt { border: 1px solid var(--line); border-radius: 6px; }
  table { border-collapse: collapse; width: 100%; margin-top: 20px; font-size: 13px; }
  thead th { text-align: left; font-weight: 500; color: var(--kerb); padding: 0 14px 10px 0; border-bottom: 2px solid var(--ink); }
  tbody th { text-align: left; font: 560 15px/1.2 var(--text); padding-right: 14px; }
  tbody th small { display: block; font: 400 12px/1.3 var(--text); color: var(--kerb); margin-top: 3px; }
  td, tbody th { padding: 10px 14px 10px 0; border-bottom: 1px solid var(--line); vertical-align: middle; }
  .file { display: grid; place-items: center; width: 140px; height: 64px; border: 1px solid var(--line); border-radius: 6px; }
  .file img { max-width: 124px; max-height: 52px; }
  .file img[src$=".svg"] { width: 124px; height: 52px; object-fit: contain; } /* a vector's own size is arbitrary: drawn to the tile */
  .file--grey { background: #8c9196; border-color: #8c9196; } /* white and black files both show on it */
  .none, .note { color: var(--kerb); }
  .warn { color: #a33a00; font-weight: 600; }
  .src { color: var(--kerb); max-width: 420px; overflow-wrap: anywhere; line-height: 1.35; }
  .src b { color: var(--ink); font-weight: 560; }
  .sha { font: 12px/1.3 ui-monospace, monospace; color: var(--kerb); }
</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true">${tints.map((c) => `<filter id="tint-${c.slice(1)}" color-interpolation-filters="sRGB"><feFlood flood-color="${c}"/><feComposite in2="SourceAlpha" operator="in"/></filter>`).join('')}</svg>
<main class="sheet">
  <h1>Car logos: every make in the vehicles table</h1>
  <p>${makes.length} makes, ${makes.reduce((n, m) => n + m.vehicles, 0)} vehicles (${esc(read)}). Files fetched ${esc(fetched)} from each maker's own site in a visible browser; each make is written as its maker writes it. Sorted by how many vehicles the make has.</p>
  <p>Every mark has the same visual area (${area} × ${area} CSS px, at most ${maxW} × ${maxH}), measured from its pixels by design/tools/logo-bounds.cjs. A dashed box marks a make with no official file.</p>
  <h2>1. Fleet table</h2>
  <p>The make, a real model of it from the table, and how many vehicles the make has.</p>
  <div class="flist">${fleetRows}</div>
  <h2>2. Planner search list</h2>
  <p>Each option at rest and active, at the combobox's scale (${SEARCH}) in its 40 px slot.</p>
  <div class="slist">${searchRows}</div>
  <h2>3. Sources</h2>
  <table>
    <thead><tr><th>Make</th><th>File as delivered</th><th>Size</th><th>Treatment</th><th>Source</th><th>sha256</th></tr></thead>
    <tbody>
${srcRows}
    </tbody>
  </table>
</main>
</body>
</html>
`;

(async () => {
  const page = path.join(dir, 'index.html');
  fs.writeFileSync(page, html);
  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const p = await (await b.newContext({ viewport: { width: WIDTH, height: 1000 }, deviceScaleFactor: SCALE })).newPage();
  const failed = [];
  p.on('requestfailed', (r) => failed.push(r.url()));
  await p.goto(`file://${page}`, { waitUntil: 'load' });
  await p.evaluate(() => document.fonts.ready);
  const broken = await p.evaluate(() => [...document.images].filter((i) => !i.complete || i.naturalWidth === 0).map((i) => i.getAttribute('src')));
  await p.screenshot({ path: out, fullPage: true });
  // Crops of the first two parts, for a quick look at 1x.
  for (const [sel, name] of [['.flist', 'fleet'], ['.slist', 'search']]) {
    await p.locator(sel).screenshot({ path: path.join(path.dirname(out), `${name}-crop.png`) });
  }
  console.log(JSON.stringify({ out: path.relative(root, out), makes: makes.length, broken: [...new Set(broken)], failed }));
  await b.close();
})();
