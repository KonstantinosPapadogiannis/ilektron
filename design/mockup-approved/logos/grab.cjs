const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
const sites = [
  ['chargespot', 'https://chargespot.gr/'],
  ['joltie', 'https://www.joltie.com/'], ['eko', 'https://www.eko.gr/'], ['blink', 'https://blinkcharging.gr/'],
  ['electrip', 'https://electripglobal.com/'], ['evziiin', 'https://www.evziiin.com/'], ['fortizo', 'https://fortizo.eu/'],
  ['evloader', 'https://www.evloader.com/'], ['lidl', 'https://www.lidl-hellas.gr/'], ['chargeplus', 'https://chargeplus.gr/'],
];
(async () => {
  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, locale: 'el-GR', userAgent: 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36' });
  for (const [k, url] of sites) {
    const p = await ctx.newPage();
    try {
      await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 });
      await p.waitForTimeout(4000);
      const info = await p.evaluate(() => {
        const sel = ['header a[href="/"] img', 'header a[href="/"] svg', '[class*="logo" i] img', '[class*="logo" i] svg', 'img[alt*="logo" i]', 'img[src*="logo" i]', 'header img', 'header svg', 'nav img'];
        for (const s of sel) {
          for (const el of document.querySelectorAll(s)) {
            const r = el.getBoundingClientRect();
            if (r.width > 40 && r.height > 12 && r.top < 200 && r.left < 900) {
              el.setAttribute('data-grab', '1');
              return { sel: s, tag: el.tagName, src: el.currentSrc || el.getAttribute('src') || null, w: r.width, h: r.height,
                svg: el.tagName.toLowerCase() === 'svg' ? el.outerHTML : null };
            }
          }
        }
        return null;
      });
      console.log(k, JSON.stringify(info && { ...info, svg: info.svg ? info.svg.length : null }));
      if (info) {
        await p.locator('[data-grab="1"]').first().screenshot({ path: `${__dirname}/networks/${k}.png`, omitBackground: true });
        if (info.svg) require('fs').writeFileSync(`${__dirname}/networks/${k}.inline.svg`, info.svg);
        if (info.src) require('fs').writeFileSync(`${__dirname}/networks/${k}.src.txt`, new URL(info.src, p.url()).href);
      } else {
        await p.screenshot({ path: `${__dirname}/networks/${k}-page.jpg`, type: 'jpeg', quality: 50 });
      }
    } catch (e) { console.log(k, 'ERR', e.message.split('\n')[0]); }
    await p.close();
  }
  await b.close();
})();
