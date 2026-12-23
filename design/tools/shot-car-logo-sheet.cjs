// usage: node design/tools/shot-car-logo-sheet.cjs [out.png]
// Writes design/mockup-car-logos/index.html, one row per make of design/mockup-car-logos/logos.json:
// today's simple-icons file, the official file as delivered, the official file as the fleet table would
// draw it in today's 32 x 32 slot (A) and at the balanced size of bounds.json (B), its treatment, its
// source and its sha256. Then screenshots the page at 2x (default design/mockup-car-logos/logos-sheet.png).
// The page opens straight from disk: the data is written into it and the images are relative paths.
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const root = path.resolve(__dirname, '..', '..');
const dir = path.join(root, 'design', 'mockup-car-logos');
const out = process.argv[2] || path.join(dir, 'logos-sheet.png');

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const sha = (file) => crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');

const { fetched, makes } = JSON.parse(fs.readFileSync(path.join(dir, 'logos.json'), 'utf8'));
const { rows: bounds, area, maxW, maxH } = JSON.parse(fs.readFileSync(path.join(dir, 'bounds.json'), 'utf8'));
const box = Object.fromEntries(bounds.map((r) => [r.key, r]));
const tints = [...new Set(makes.filter((m) => m.treatment === 'tint').map((m) => m.tint))];

// A "light" file is white; a "tint" file is white when it says so, else it has no colour of its own.
const white = (m) => m.treatment === 'light' || m.white === true;
const look = (m) => (m.treatment === 'light' ? 'filter: brightness(0);' : m.treatment === 'tint' ? `filter: url(#tint-${m.tint.slice(1)});` : '');
const treatment = (m) => {
  if (m.treatment === 'light') return 'white file, drawn black';
  if (m.treatment === 'tint') return `${white(m) ? 'white' : 'uncoloured'} file, drawn ${m.tint}`;
  return 'as delivered';
};
/** Host and file name; the full URL is in logos.json and LOGOS.md. */
const where = (url, dom) => {
  const u = new URL(url);
  const name = dom ? 'header, saved from the page' : decodeURIComponent(u.pathname.split('/').pop());
  return `<b>${esc(u.host)}</b><br><span>${esc(name)}</span>`;
};

const rows = makes.map((m) => {
  const today = `../../apps/web/public/logos/cars/${m.key}.svg`;
  const b = box[m.key].box;
  if (!m.file) {
    return `<tr>
      <th scope="row">${esc(m.brand)}</th>
      <td><img class="slot" src="${today}" alt=""></td>
      <td colspan="3" class="none">No official file yet. ${esc(m.note)}.</td>
      <td></td><td></td><td></td></tr>`;
  }
  const file = `logos/${m.file}`;
  const dark = white(m);
  return `<tr>
    <th scope="row">${esc(m.brand)}</th>
    <td><img class="slot" src="${today}" alt=""></td>
    <td><span class="file${dark ? ' file--dark' : ''}"><img src="${file}" alt=""></span></td>
    <td><img class="slot" src="${file}" alt="" style="${look(m)}"></td>
    <td><span class="col"><img src="${file}" alt="" style="width:${b.w}px;height:${b.h}px;${look(m)}"></span></td>
    <td>${esc(treatment(m))}</td>
    <td class="src">${where(m.source, m.dom)}${m.tintSource ? `<br><span>colour from ${esc(new URL(m.tintSource).host)}</span>` : ''}</td>
    <td class="sha">${sha(path.join(dir, file)).slice(0, 12)}</td></tr>`;
});

const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Car logos: official files</title>
<link rel="stylesheet" href="../../apps/web/node_modules/@fontsource-variable/geologica/index.css">
<link rel="stylesheet" href="../../apps/web/node_modules/@fontsource/fira-sans-extra-condensed/900-italic.css">
<link rel="stylesheet" href="../mockup-approved/styles.css">
<style>
  /* The app's name for the self-hosted variable face (apps/web/src/styles/tokens.css). */
  :root { --text: "Geologica Variable", "Geologica", system-ui, sans-serif; }
  .sheet { padding: 40px var(--gutter) 56px; max-width: 1240px; }
  .sheet h1 { font: italic 900 44px/0.95 var(--display); margin: 0 0 12px; }
  .sheet p { margin: 0 0 6px; color: var(--kerb); font-size: 14px; max-width: 74ch; }
  table { border-collapse: collapse; width: 100%; margin-top: 28px; font-size: 13px; }
  thead th { text-align: left; font-weight: 500; color: var(--kerb); padding: 0 12px 10px 0; border-bottom: 2px solid var(--ink); }
  tbody th { text-align: left; font: 560 15px/1.2 var(--text); padding-right: 12px; }
  td, tbody th { padding: 12px 12px 12px 0; border-bottom: 1px solid var(--line); vertical-align: middle; }
  .slot { display: block; width: 32px; height: 32px; object-fit: contain; }
  .col { display: grid; width: ${maxW}px; height: ${maxH}px; place-items: center; }
  .col img { display: block; }
  .file { display: grid; place-items: center; width: 120px; height: 64px; border: 1px solid var(--line); border-radius: 6px; }
  .file img { max-width: 104px; max-height: 52px; }
  .file--dark { background: var(--ink); border-color: var(--ink); }
  .none { color: var(--kerb); }
  .src { color: var(--kerb); max-width: 260px; overflow-wrap: anywhere; line-height: 1.35; }
  .src b { color: var(--ink); font-weight: 560; }
  .src span { font-size: 12px; }
  .sha { font: 12px/1.3 ui-monospace, monospace; color: var(--kerb); }
</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true">${tints.map((c) => `<filter id="tint-${c.slice(1)}" color-interpolation-filters="sRGB"><feFlood flood-color="${c}"/><feComposite in2="SourceAlpha" operator="in"/></filter>`).join('')}</svg>
<main class="sheet">
  <h1>Car logos: official files</h1>
  <p>One row per make in the fleet table. Fetched ${esc(fetched)} from each maker's own site; the files are kept as delivered, and a white file is drawn black or in the maker's colour on our white page.</p>
  <p>A: today's 32 × 32 slot. B: the same visual area for every mark (${area} × ${area} px, at most ${maxW} × ${maxH}), in a ${maxW} px column.</p>
  <table>
    <thead><tr><th>Make</th><th>Today</th><th>Official file</th><th>A</th><th>B</th><th>Treatment</th><th>Source</th><th>sha256</th></tr></thead>
    <tbody>
${rows.join('\n')}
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
  const p = await (await b.newContext({ viewport: { width: 1240, height: 900 }, deviceScaleFactor: 2 })).newPage();
  const failed = [];
  p.on('requestfailed', (r) => failed.push(r.url()));
  await p.goto(`file://${page}`, { waitUntil: 'load' });
  await p.evaluate(() => document.fonts.ready);
  const broken = await p.evaluate(() => [...document.images].filter((i) => !i.complete || i.naturalWidth === 0).map((i) => i.getAttribute('src')));
  await p.screenshot({ path: out, fullPage: true });
  console.log(JSON.stringify({ out: path.relative(root, out), rows: makes.length, broken, failed, fonts: await p.evaluate(() => [...document.fonts].filter((f) => f.status === 'loaded').map((f) => `${f.family} ${f.style} ${f.weight}`)) }));
  await b.close();
})();
