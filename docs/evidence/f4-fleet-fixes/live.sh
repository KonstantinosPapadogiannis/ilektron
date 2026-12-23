#!/usr/bin/env bash
# Fleet fixes (step 1b) live check through Caddy (:8740) on the dev stack (Vite behind Caddy, API on the dev database).
# usage: AXE=/path/to/axe-core/axe.min.js bash docs/evidence/f4-fleet-fixes/live.sh > docs/evidence/f4-fleet-fixes/live.txt
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
W=http://127.0.0.1:8740
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
: "${AXE:?set AXE to axe-core/axe.min.js}"

echo "## 1. citroen.png, served through Caddy, against LOGOS.md and the approved mockup's file"
meta=$(curl -s -o "$T/citroen.png" -w '%{http_code} %{content_type}' "$W/logos/cars/citroen.png")
served=$(sha256sum "$T/citroen.png" | cut -c1-16)
recorded=$(grep "^| citroen.png |" "$ROOT/LOGOS.md" | awk -F'|' '{gsub(/ /, "", $(NF-1)); print $(NF-1)}')
echo "  $meta  $(identify -format '%w x %h' "$T/citroen.png")  $served  LOGOS.md $([ "$served" = "$recorded" ] && echo match || echo "MISMATCH ($recorded)")"
echo "  against design/mockup-fleet-1b/citroen.png: $(cmp -s "$T/citroen.png" "$ROOT/design/mockup-fleet-1b/citroen.png" && echo identical || echo DIFFERENT)"
echo

echo "## 2. the makes as the page writes them (1440 px, every model listed), and the 2.5.8 targets (1440 and 390)"
node - "$AXE" <<'JS'
const fs = require('fs');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
(async () => {
  const axePath = process.argv[2];
  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  for (const width of [1440, 390]) {
    const p = await (await b.newContext({ viewport: { width, height: width < 600 ? 844 : 900 } })).newPage();
    await p.goto('http://127.0.0.1:8740/', { waitUntil: 'networkidle' });
    await p.locator('#fleet button[aria-expanded="false"]').click();
    if (width === 1440) {
      const rows = await p.evaluate(() => [...document.querySelectorAll('#fleet [role="rowgroup"] > [role="row"]')].map((row) => ({
        brand: row.querySelector('[class*="brand"]').textContent,
        button: row.querySelector('button').getAttribute('aria-label'),
        logo: (row.querySelector('img') || { getAttribute: () => '(none)' }).getAttribute('src'),
      })));
      console.log(`  fleet rows: ${rows.length}; makes: ${[...new Set(rows.map((r) => r.brand))].join(', ')}`);
      for (const r of rows.filter((x) => /^(Škoda|Mercedes-Benz|MINI|smart|Citroën)$/.test(x.brand))) {
        console.log(`    ${r.brand.padEnd(14)} ${r.logo.padEnd(26)} button: ${r.button}`);
      }
      const spelt = rows.filter((r) => /^(Skoda|Mercedes|Mini)$/.test(r.brand) || /για (Skoda|Mercedes|Mini) /.test(r.button));
      console.log(`  rows still in Open EV Data's spelling: ${spelt.length}`);
      const groups = await p.evaluate(() => [...document.querySelectorAll('select optgroup')].map((g) => g.label));
      console.log(`  planner's groups: ${groups.join(', ')}`);
    }
    await p.addScriptTag({ content: fs.readFileSync(axePath, 'utf8') });
    const r = await p.evaluate(async () => {
      // eslint-disable-next-line no-undef
      const res = await axe.run(document, { runOnly: { type: 'rule', values: ['target-size'] } });
      // eslint-disable-next-line no-undef
      return { version: axe.version, violations: res.violations.reduce((s, x) => s + x.nodes.length, 0), passes: res.passes.reduce((s, x) => s + x.nodes.length, 0) };
    });
    const credit = await p.evaluate(() => {
      const r = document.querySelector('[class*="credit"] > a[href="https://www.openstreetmap.org/copyright"]').getBoundingClientRect();
      return `${r.width} x ${r.height}`;
    });
    console.log(`  ${width}: axe-core ${r.version} target-size, every model listed: ${r.violations} violations, ${r.passes} nodes pass; map's OSM credit ${credit}`);
  }
  await b.close();
})();
JS
