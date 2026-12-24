// usage: DISPLAY=:0 node design/tools/survey-makers.cjs <makers.json> <out-dir> [--only=key,key] [--wait=4000]
// Opens each maker's official site in a VISIBLE (headed) Chromium window, one after the other, so the
// navigation can be watched, and records for each:
//   - the HTTP status, the final URL and the title (a 403 or "Access Denied" is recorded, never worked around);
//   - how often each spelling of the make occurs in the page's text (textContent, script and style removed),
//     case-sensitive, so "MAXUS" and "Maxus" are counted apart;
//   - logo candidates: inline <svg> and <img> in the top 260 px of the page, scored by "logo"/"brand" in their
//     own or their ancestors' attributes, plus every link rel=icon / apple-touch-icon / mask-icon and og:image.
//     Inline SVGs are saved as standalone files (xmlns added, <use> targets copied in) with the colour the site
//     paints them; files are downloaded byte for byte through the same browser context;
//   - a screenshot of the top of the page.
// No cookie banner is clicked and no form is filled. Writes <out-dir>/<key>/survey.json and the files.
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const args = process.argv.slice(2);
const opt = (name, fallback) => (args.find((a) => a.startsWith(`--${name}=`)) || `--${name}=${fallback}`).split('=').slice(1).join('=');
const makers = JSON.parse(fs.readFileSync(args[0], 'utf8'));
const outDir = path.resolve(args[1]);
const only = opt('only', '').split(',').filter(Boolean);
const WAIT = Number(opt('wait', 4000));

const sha = (buf) => crypto.createHash('sha256').update(buf).digest('hex');
const extOf = (type, url) => {
  if (/svg/.test(type)) return 'svg';
  if (/png/.test(type)) return 'png';
  if (/webp/.test(type)) return 'webp';
  if (/jpe?g/.test(type)) return 'jpg';
  if (/icon|ico/.test(type)) return 'ico';
  const m = String(url).split('?')[0].match(/\.(svg|png|webp|jpe?g|ico|gif)$/i);
  if (/avif/.test(type)) return 'avif';
  return m ? m[1].toLowerCase() : 'bin';
};

(async () => {
  const browser = await chromium.launch({
    headless: false,
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: ['--window-size=1440,900'],
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'el-GR' });
  for (const m of makers) {
    if (only.length && !only.includes(m.key)) continue;
    const dir = path.join(outDir, m.key);
    fs.mkdirSync(dir, { recursive: true });
    const rec = { key: m.key, url: m.url, spellings: m.spellings, visited: new Date().toISOString() };
    const page = await context.newPage();
    // The files the page itself received while it loaded: a site that serves its logo to the visible
    // browser but refuses a second, separate request for it is read from here, never worked around.
    const loaded = new Map();
    page.on('response', (r) => {
      const t = r.headers()['content-type'] || '';
      if (r.ok() && /image|svg/.test(t)) loaded.set(r.url(), r.body().then((body) => ({ body, type: t })).catch(() => null));
    });
    currentLoaded = loaded;
    try {
      const res = await page.goto(m.url, { waitUntil: 'domcontentloaded', timeout: 45000 });
      rec.status = res ? res.status() : null;
      await page.waitForTimeout(WAIT);
      rec.finalUrl = page.url();
      rec.title = await page.title();
      await page.screenshot({ path: path.join(dir, 'top.png'), clip: { x: 0, y: 0, width: 1440, height: 260 } });

      const found = await page.evaluate((spellings) => {
        const body = document.body.cloneNode(true);
        body.querySelectorAll('script,style,noscript,template').forEach((n) => n.remove());
        const text = body.textContent || '';
        const counts = {};
        for (const s of spellings) {
          const re = new RegExp(`(?<![\\p{L}\\p{N}])${s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![\\p{L}\\p{N}])`, 'gu');
          counts[s] = (text.match(re) || []).length;
        }
        const denied = /access denied|forbidden|403/i.test(document.title) || /Access Denied/.test(text.slice(0, 2000));

        const score = (el) => {
          let s = 0;
          let n = el;
          for (let i = 0; n && i < 5; i++, n = n.parentElement) {
            const attrs = [n.id, n.getAttribute('class'), n.getAttribute('aria-label'), n.getAttribute('alt'), n.getAttribute('title'), n.getAttribute('src'), n.getAttribute('href') === '/' ? 'home' : '', n.tagName === 'HEADER' ? 'header' : ''].join(' ').toLowerCase();
            if (/logo/.test(attrs)) s += 3;
            if (/brand/.test(attrs)) s += 1;
            if (/home|header/.test(attrs)) s += 1;
          }
          return s;
        };
        const paint = (el) => {
          const cs = getComputedStyle(el);
          return { color: cs.color, fill: cs.fill };
        };
        const cands = [];
        // Every element, inside open shadow roots too (web components such as Porsche's).
        const all = [];
        const walk = (root) => {
          for (const el of root.querySelectorAll('*')) {
            all.push(el);
            if (el.shadowRoot) walk(el.shadowRoot);
          }
        };
        walk(document);
        for (const el of all.filter((e) => /^(svg|img)$/i.test(e.tagName))) {
          if (el.tagName.toLowerCase() === 'svg' && el.parentElement && el.parentElement.closest('svg')) continue;
          const r = el.getBoundingClientRect();
          const sc = score(el);
          if (r.width < 18 || r.height < 8 || r.width > 700 || r.right < 0 || r.left > 1440) continue;
          if (r.top + window.scrollY > 260 && sc < 3) continue;
          const c = { tag: el.tagName.toLowerCase(), score: sc, box: { x: r.x, y: r.y, w: r.width, h: r.height }, paint: paint(el) };
          if (c.tag === 'img') {
            if (!(el.currentSrc || el.src)) continue;
            c.src = el.currentSrc || el.src;
            c.natural = { w: el.naturalWidth, h: el.naturalHeight };
            c.alt = el.getAttribute('alt');
          } else {
            const clone = el.cloneNode(true);
            const defs = [];
            for (const u of el.querySelectorAll('use')) {
              const ref = (u.getAttribute('href') || u.getAttribute('xlink:href') || '').trim();
              if (ref.startsWith('#')) {
                const target = (el.getRootNode().getElementById ? el.getRootNode().getElementById(ref.slice(1)) : null) || document.getElementById(ref.slice(1));
                if (target) defs.push(target.outerHTML);
              }
            }
            if (!clone.getAttribute('xmlns')) clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
            if (defs.length && !clone.getAttribute('xmlns:xlink')) clone.setAttribute('xmlns:xlink', 'http://www.w3.org/1999/xlink');
            let html = clone.outerHTML;
            if (defs.length) html = html.replace(/(<svg\b[^>]*>)/, `$1<defs>${defs.join('')}</defs>`);
            c.svg = html;
            c.label = el.getAttribute('aria-label') || (el.querySelector('title') || {}).textContent || null;
          }
          cands.push(c);
        }
        for (const el of all.filter((e) => /logo/i.test(`${e.id} ${e.getAttribute('class') || ''}`))) {
          const bg = getComputedStyle(el).backgroundImage;
          const m = bg && bg.match(/url\("?([^")]+)"?\)/);
          if (m) {
            const r = el.getBoundingClientRect();
            cands.push({ tag: 'bg', score: score(el) + 1, box: { x: r.x, y: r.y, w: r.width, h: r.height }, paint: paint(el), src: new URL(m[1], location.href).href });
          }
        }
        cands.sort((a, b) => b.score - a.score || a.box.y - b.box.y || a.box.x - b.box.x);
        const icons = [...document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"], link[rel="apple-touch-icon-precomposed"], link[rel="mask-icon"], link[rel="shortcut icon"]')]
          .map((l) => ({ rel: l.getAttribute('rel'), sizes: l.getAttribute('sizes'), href: l.href, color: l.getAttribute('color') }));
        const og = document.querySelector('meta[property="og:image"]');
        return { counts, denied, cands: cands.slice(0, 10), icons, og: og ? og.content : null };
      }, m.spellings);

      rec.counts = found.counts;
      rec.denied = found.denied;
      rec.og = found.og;
      rec.candidates = [];
      let i = 0;
      for (const c of found.cands) {
        i += 1;
        if (c.svg) {
          const file = `cand-${i}.svg`;
          fs.writeFileSync(path.join(dir, file), c.svg);
          rec.candidates.push({ ...c, svg: undefined, file, sha256: sha(Buffer.from(c.svg)), dom: true });
        } else {
          rec.candidates.push({ ...c, file: await download(context, c.src, dir, `cand-${i}`) });
        }
      }
      rec.icons = [];
      let j = 0;
      for (const ic of found.icons) {
        j += 1;
        rec.icons.push({ ...ic, file: await download(context, ic.href, dir, `icon-${j}`) });
      }
    } catch (e) {
      rec.error = String(e.message || e).split('\n')[0];
    }
    fs.writeFileSync(path.join(dir, 'survey.json'), JSON.stringify(rec, null, 1));
    const top = (rec.candidates || [])[0];
    console.log(`${m.key}\t${rec.status ?? '-'}\t${rec.denied ? 'DENIED' : ''}\t${JSON.stringify(rec.counts || {})}\t${rec.candidates ? rec.candidates.length : 0} cands\t${top ? (top.file && top.file.name || top.file) + ' ' + top.tag + ' s' + top.score : ''}\t${rec.error || ''}`);
    await page.close();
  }
  await browser.close();
})();

let currentLoaded = new Map();

async function download(context, url, dir, base) {
  const seen = url && currentLoaded.get(url) && (await currentLoaded.get(url));
  if (seen) {
    const file = `${base}.${extOf(seen.type, url)}`;
    fs.writeFileSync(path.join(dir, file), seen.body);
    return { name: file, url, status: 200, type: seen.type, from: 'page-load', sha256: sha(seen.body), bytes: seen.body.length };
  }
  if (!url || url.startsWith('data:')) {
    if (url && url.startsWith('data:')) {
      const m = url.match(/^data:([^;,]+)(;base64)?,(.*)$/s);
      if (!m) return null;
      const buf = m[2] ? Buffer.from(m[3], 'base64') : Buffer.from(decodeURIComponent(m[3]));
      const file = `${base}.${extOf(m[1], '')}`;
      fs.writeFileSync(path.join(dir, file), buf);
      return { name: file, from: 'data-url', sha256: sha(buf), bytes: buf.length };
    }
    return null;
  }
  try {
    const r = await context.request.get(url, { timeout: 30000 });
    const buf = await r.body();
    const type = r.headers()['content-type'] || '';
    const file = `${base}.${extOf(type, url)}`;
    fs.writeFileSync(path.join(dir, file), buf);
    return { name: file, url, status: r.status(), type, sha256: sha(buf), bytes: buf.length };
  } catch (e) {
    return { url, error: String(e.message || e).split('\n')[0] };
  }
}
