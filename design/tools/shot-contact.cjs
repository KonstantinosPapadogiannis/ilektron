// usage: node shot-contact.cjs <width> <out-prefix> [--path=/en]
// Walks the contact form (#contact) through its states and crops each one:
//   <out-prefix>-contact-invalid.png  sent empty: the errors, the first field focused
//   <out-prefix>-contact-sending.png  filled and sent while /enquiries never answers
//   <out-prefix>-contact-error.png    /enquiries answers 500
//   <out-prefix>-contact-rate.png     /enquiries answers 429
//   <out-prefix>-contact-sent.png     /enquiries answers 204
// Only /enquiries is stubbed; the form's sample entries are test input, never shown as real data.
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');

const REPLIES = {
  sending: null,
  error: { status: 500, code: 'internal_error' },
  rate: { status: 429, code: 'rate_limited' },
  sent: 204,
};

(async () => {
  const args = process.argv.slice(2);
  const width = Number(args[0] || 1440);
  const out = args[1] || 'contact';
  const path = (args.find((a) => a.startsWith('--path=')) || '--path=/').slice('--path='.length);
  const b = await chromium.launch({
    executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome',
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  const report = {};

  const open = async (reply) => {
    const ctx = await b.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: 1 });
    await ctx.route('**/api/v1/enquiries', (route) => {
      if (reply === null) return; // left pending
      if (reply === 204) return route.fulfill({ status: 204 });
      return route.fulfill({ status: reply.status, contentType: 'application/problem+json', body: JSON.stringify(reply) });
    });
    const p = await ctx.newPage();
    const logs = [];
    p.on('pageerror', (e) => logs.push(`pageerror: ${e.message}`));
    await p.goto(`http://localhost:8740${path}#contact`, { waitUntil: 'load' });
    await p.locator('#contact img').scrollIntoViewIfNeeded();
    await p.waitForTimeout(800);
    return { ctx, p, logs };
  };
  const shoot = async (p, name) => {
    await p.waitForTimeout(400);
    const box = await p.evaluate(() => {
      const r = document.querySelector('#contact').getBoundingClientRect();
      return { x: r.x, y: r.top + window.scrollY, width: r.width, height: r.height };
    });
    await p.screenshot({ path: `${out}-contact-${name}.png`, fullPage: true, clip: box });
  };
  const fill = async (p) => {
    await p.fill('#contact-name', 'Test Sender');
    await p.fill('#contact-email', 'test@example.com');
    await p.check('#contact [name="consent"]');
    await p.click('#contact button[type="submit"]');
  };

  {
    const { ctx, p, logs } = await open(204);
    await p.click('#contact button[type="submit"]');
    report.invalid = {
      focused: await p.evaluate(() => document.activeElement?.id),
      described: await p.evaluate(() => [...document.querySelectorAll('#contact [aria-invalid="true"]')].map((e) => [e.name, document.getElementById(e.getAttribute('aria-describedby'))?.textContent])),
      logs,
    };
    await shoot(p, 'invalid');
    await ctx.close();
  }
  for (const [name, reply] of Object.entries(REPLIES)) {
    const { ctx, p, logs } = await open(reply);
    await fill(p);
    await p.waitForTimeout(600);
    report[name] = {
      focused: await p.evaluate(() => document.activeElement?.className || document.activeElement?.tagName),
      status: await p.evaluate(() => document.querySelector('#contact [role="status"]')?.textContent),
      button: await p.evaluate(() => document.querySelector('#contact button')?.disabled ?? 'gone'),
      logs,
    };
    await shoot(p, name);
    await ctx.close();
  }
  console.log(JSON.stringify({ width, path, report }, null, 1));
  await b.close();
})();
