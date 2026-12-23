#!/usr/bin/env bash
# Car logos live check through Caddy (:8740) on the dev stack (Vite behind Caddy, API on the dev database).
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
W=http://127.0.0.1:8740
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT

echo "## 1. every file in public/logos/cars, served through Caddy, against its LOGOS.md hash"
for f in "$ROOT"/apps/web/public/logos/cars/*; do
  name=$(basename "$f")
  meta=$(curl -s -o "$T/$name" -w '%{http_code} %{content_type}' "$W/logos/cars/$name")
  served=$(sha256sum "$T/$name" | cut -c1-16)
  recorded=$(grep "^| $name |" "$ROOT/LOGOS.md" | awk -F'|' '{gsub(/ /, "", $(NF-1)); print $(NF-1)}')
  same=$(cmp -s "$f" "$T/$name" && echo same || echo DIFFERENT)
  printf '  %-15s %-20s %s  LOGOS.md %s  %s as on disk\n' "$name" "$meta" "$served" \
    "$([ "$served" = "$recorded" ] && echo match || echo "MISMATCH ($recorded)")" "$same"
done
echo
echo "## 2. the mockup's files (as fetched; Škoda with xmlns added there), against public/logos/cars"
for f in "$ROOT"/design/mockup-car-logos/logos/*; do
  name=$(basename "$f")
  [ -e "$ROOT/apps/web/public/logos/cars/$name" ] || continue
  printf '  %-15s %s\n' "$name" "$(cmp -s "$f" "$ROOT/apps/web/public/logos/cars/$name" && echo identical || echo DIFFERENT)"
done
echo
echo "## 3. each logo as the page draws it, 1440 px, every model listed"
node - "$T" <<'JS'
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
(async () => {
  const dir = process.argv[2];
  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  await p.goto('http://127.0.0.1:8740/', { waitUntil: 'networkidle' });
  await p.locator('#fleet button[aria-expanded="false"]').click();
  const imgs = p.locator('#fleet img[src*="/logos/cars/"]');
  const rows = [];
  for (let i = 0; i < await imgs.count(); i++) {
    const img = imgs.nth(i);
    await img.scrollIntoViewIfNeeded();
    await p.waitForFunction((el) => el.complete && el.naturalWidth > 0, await img.elementHandle());
    const info = await img.evaluate((el) => {
      const r = el.getBoundingClientRect();
      const row = el.closest('[role="row"]');
      return {
        file: el.getAttribute('src').split('/').pop(), alt: el.getAttribute('alt'),
        brand: row.querySelector('[class*="brand"]').textContent, box: `${r.width} x ${r.height}`,
        filter: getComputedStyle(el).filter,
      };
    });
    if (rows.some((r) => r.file === info.file)) continue;
    await img.screenshot({ path: `${dir}/${info.file}.png` });
    rows.push(info);
  }
  const tints = await p.evaluate(() => [...document.querySelectorAll('#fleet svg filter')].map((f) => ({
    id: f.id, flood: f.querySelector('feFlood').getAttribute('flood-color'),
    hidden: f.closest('svg').getAttribute('aria-hidden'),
  })));
  require('fs').writeFileSync(`${dir}/rows.json`, JSON.stringify({ rows, tints }));
  await b.close();
})();
JS
python3 - "$T" <<'PY'
import json, subprocess, sys
d = sys.argv[1]
data = json.load(open(f"{d}/rows.json"))
print(f"  {len(data['rows'])} makes in the table; tint filters in the section: "
      + ", ".join(f"#{t['id']} flood {t['flood']} (svg aria-hidden={t['hidden']})" for t in data["tints"]))
for r in data["rows"]:
    # The darkest colours drawn, by how many pixels have them: what the mark is painted in.
    hist = subprocess.run(["convert", f"{d}/{r['file']}.png", "-format", "%c", "histogram:info:-"],
                          capture_output=True, text=True).stdout
    px = []
    for line in hist.splitlines():
        n, rest = line.split(":", 1)
        px.append((int(n), rest.split("#", 1)[1][:6], sum(int(rest.split("#", 1)[1][i:i + 2], 16) for i in (0, 2, 4))))
    ink = sorted((p for p in px if p[2] < 600), key=lambda p: -p[0])[:2]
    print(f"  {r['brand']:<14} {r['file']:<15} alt={r['alt']!r:<3} box {r['box']:<11} filter {r['filter']:<28}"
          f" most used ink: " + ", ".join(f"#{c} ({n} px)" for n, c, _ in ink))
PY
