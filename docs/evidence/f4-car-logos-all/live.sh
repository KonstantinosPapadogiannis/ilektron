#!/usr/bin/env bash
# Task B (every make's own logo, written as its maker writes it) live check through Caddy (:8740) on the
# dev stack: Vite behind Caddy, the API on the dev database.
# usage: bash docs/evidence/f4-car-logos-all/live.sh > docs/evidence/f4-car-logos-all/live.txt
# Also writes, next to itself:
#   live-<w>-fleet.png      the fleet section as the page is: its 23 models, every model listed
#   live-<w>-all-makes.png  the same table with one real vehicle of each of the 65 makes in the database
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
HERE="$ROOT/docs/evidence/f4-car-logos-all"
PUB="$ROOT/apps/web/public/logos/cars"
MOCK="$ROOT/design/mockup-car-logos-all"
W=http://127.0.0.1:8740
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT

echo "## 1. every file in public/logos/cars, served through Caddy, against its LOGOS.md hash"
n=0 bad=0
for f in "$PUB"/*; do
  name=$(basename "$f")
  meta=$(curl -s -o "$T/$name" -w '%{http_code} %{content_type}' "$W/logos/cars/$name")
  served=$(sha256sum "$T/$name" | cut -c1-16)
  recorded=$(grep "^| $name |" "$ROOT/LOGOS.md" | awk -F'|' '{gsub(/ /, "", $(NF-1)); print $(NF-1)}')
  same=$(cmp -s "$f" "$T/$name" && echo same || echo DIFFERENT)
  ok=$([ "$served" = "$recorded" ] && echo match || echo "MISMATCH ($recorded)")
  case "$name:$meta" in *.svg:"200 image/svg+xml"|*.png:"200 image/png"|*.webp:"200 image/webp") ;; *) ok="$ok, WRONG ANSWER";; esac
  [ "$ok" = match ] && [ "$same" = same ] || bad=$((bad + 1))
  n=$((n + 1))
  printf '  %-16s %-20s %s  LOGOS.md %s  %s as on disk\n' "$name" "$meta" "$served" "$ok" "$same"
done
echo "  $n files: $(ls "$PUB" | grep -c '\.svg$') SVG, $(ls "$PUB" | grep -c '\.png$') PNG, $(ls "$PUB" | grep -c '\.webp$') WebP; $bad not as recorded"
echo

echo "## 2. public/logos/cars against the approved mockup's files (design/mockup-car-logos-all/logos)"
only=$(diff <(ls "$PUB") <(ls "$MOCK/logos") | grep '^[<>]' || true)
same=0
for f in "$MOCK"/logos/*; do cmp -s "$f" "$PUB/$(basename "$f")" && same=$((same + 1)) || echo "  DIFFERENT: $(basename "$f")"; done
echo "  $(ls "$PUB" | wc -l) files in public, $(ls "$MOCK/logos" | wc -l) in the mockup; in one only: ${only:-none}; identical: $same"
echo

echo "## 3. one vehicle of each make, from the dev database through the API"
docker exec ilektron-db-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -c "
  SELECT DISTINCT ON (brand) id FROM vehicles
  ORDER BY brand, (dc_max_kw IS NULL), usable_kwh DESC NULLS LAST, model, variant"' > "$T/ids.txt"
curl -s -o "$T/all.json" -w '  /api/v1/vehicles?ids=… (%{http_code})' "$W/api/v1/vehicles?$(sed 's/^/ids=/' "$T/ids.txt" | paste -sd'&')"
python3 -I - "$T/all.json" "$MOCK/logos.json" <<'PY'
import json, sys
items = json.load(open(sys.argv[1]))["items"]
makes = json.load(open(sys.argv[2]))["makes"]
spellings = {s for m in makes for s in m["db"]}
print(f": {len(items)} vehicles, {len({v['brand'] for v in items})} makes as the database spells them,"
      f" {len(makes)} makes in logos.json; spellings logos.json does not know: "
      f"{sorted({v['brand'] for v in items} - spellings) or 'none'}")
PY
echo

cat > "$T/shot.cjs" <<'JS'
// node shot.cjs <mode: fleet|all> <width> <out.png> <dir> [all.json]
const fs = require('fs');
const { execFileSync } = require('child_process');
const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
/**
 * The element from the page laid out whole, as shot-home.cjs does: from the top, so the sticky header stays
 * there and does not land on the table, in bands of at most 4000 px, joined.
 */
async function shoot(p, selector, out, dir) {
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(300);
  const r = await p.evaluate((sel) => {
    const b = document.querySelector(sel).getBoundingClientRect();
    return { x: b.x, y: b.y + window.scrollY, width: b.width, height: b.height };
  }, selector);
  const bands = [];
  for (let y = 0; y < r.height; y += 4000) {
    const f = `${dir}/band-${bands.length}.png`;
    await p.screenshot({ path: f, fullPage: true, clip: { x: r.x, y: r.y + y, width: r.width, height: Math.min(4000, r.height - y) } });
    bands.push(f);
  }
  execFileSync('convert', [...bands, '-append', out]);
  for (const f of bands) fs.unlinkSync(f);
}
(async () => {
  const [mode, w, out, dir, allJson] = process.argv.slice(2);
  const width = Number(w);
  const b = await chromium.launch({ executablePath: '/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome' });
  const p = await (await b.newContext({ viewport: { width, height: width < 600 ? 844 : 900 }, deviceScaleFactor: 1 })).newPage();
  // Failures by path. The development build mounts the app twice (React's StrictMode), and the first
  // mount's requests are cancelled by their AbortSignal: those are counted apart.
  const failed = [];
  const aborted = [];
  p.on('requestfailed', (r) => {
    const what = new URL(r.url()).pathname;
    if (r.failure().errorText === 'net::ERR_ABORTED') aborted.push(what); else failed.push(`${what} (${r.failure().errorText})`);
  });
  p.on('response', (r) => { if (r.status() >= 400) failed.push(`${new URL(r.url()).pathname} (${r.status()})`); });
  const isFleet = (u) => u.pathname === '/api/v1/vehicles' && u.searchParams.has('ids');
  let vehicles;
  if (mode === 'all') {
    // The fleet's own request (/vehicles?ids=…, the 23 models) answered with one vehicle of each make.
    const body = fs.readFileSync(allJson, 'utf8');
    vehicles = JSON.parse(body).items;
    await p.route(isFleet, (r) => r.fulfill({ status: 200, contentType: 'application/json', body }));
  }
  const answer = mode === 'all' ? null : p.waitForResponse((r) => isFleet(new URL(r.url())));
  await p.goto('http://127.0.0.1:8740/', { waitUntil: 'networkidle' });
  if (answer) vehicles = (await (await answer).json()).items;
  await p.locator('#fleet button[aria-expanded="false"]').click();
  const imgs = p.locator('#fleet [role="rowgroup"] img');
  for (let i = 0; i < await imgs.count(); i++) {
    await imgs.nth(i).scrollIntoViewIfNeeded();
    await imgs.nth(i).evaluate((el) => el.decode().catch(() => {}));
  }
  await p.waitForFunction(() => [...document.querySelectorAll('#fleet [role="rowgroup"] img')].every((el) => el.complete && el.naturalWidth > 0));
  const rows = await p.evaluate(() => [...document.querySelectorAll('#fleet [role="rowgroup"] > [role="row"]')].map((row) => {
    const img = row.querySelector('img');
    const names = row.querySelector('[role="cell"] > div');
    const slot = row.querySelector('[role="cell"]').firstElementChild;
    const r = slot.getBoundingClientRect();
    const cs = getComputedStyle(slot);
    return {
      brand: row.querySelector('[class*="brand"]').textContent,
      model: row.querySelector('button').textContent,
      file: img ? img.getAttribute('src').split('/').pop() : null,
      alt: img ? img.getAttribute('alt') : null,
      box: [r.width, r.height], margin: cs.margin, filter: cs.filter, blend: cs.mixBlendMode,
      layoutH: r.height + parseFloat(cs.marginTop) + parseFloat(cs.marginBottom),
      rowH: row.getBoundingClientRect().height, namesH: names.getBoundingClientRect().height,
      cells: [...row.querySelectorAll(':scope > [role="cell"]')].map((c) => c.getBoundingClientRect().height),
      est: !!row.querySelector('[class*="est"]'),
    };
  }));
  // The page's own colour behind the rows, from the first ancestor that paints one.
  const paper = await p.evaluate(() => {
    for (let el = document.querySelector('#fleet [role="rowgroup"]'); el; el = el.parentElement) {
      const c = getComputedStyle(el).backgroundColor;
      if (c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') return c;
    }
    return getComputedStyle(document.documentElement).backgroundColor;
  });
  // Each multiplied logo as drawn and with the blend turned off, first on the page as it is, then with the
  // rows painted in --signal, the fill of the search list's active option: the file's own white shows only
  // with the blend off.
  const signal = await p.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--signal').trim());
  const mult = [];
  const ink = [];
  for (let i = 0; i < await imgs.count(); i++) {
    const img = imgs.nth(i);
    const file = (await img.getAttribute('src')).split('/').pop();
    await img.scrollIntoViewIfNeeded();
    if (!ink.includes(file)) { await img.screenshot({ path: `${dir}/ink-${file}.png` }); ink.push(file); }
    if (await img.evaluate((el) => getComputedStyle(el).mixBlendMode) !== 'multiply' || mult.includes(file)) continue;
    // The box where it lies over the rows: a box wider than the slot reaches past the table's edge.
    const box = await img.evaluate((el) => {
      const a = el.getBoundingClientRect();
      const b = el.closest('[role="rowgroup"]').getBoundingClientRect();
      const x = Math.max(a.left, b.left), y = Math.max(a.top, b.top);
      return { x, y, width: Math.min(a.right, b.right) - x, height: Math.min(a.bottom, b.bottom) - y };
    });
    for (const [back, colour] of [['page', ''], ['signal', signal]]) {
      await img.evaluate((el, c) => { el.closest('[role="rowgroup"]').style.background = c; }, colour);
      await p.screenshot({ path: `${dir}/mul-${back}-on-${file}.png`, clip: box });
      await img.evaluate((el) => { el.style.mixBlendMode = 'normal'; });
      await p.screenshot({ path: `${dir}/mul-${back}-off-${file}.png`, clip: box });
      await img.evaluate((el) => { el.style.mixBlendMode = ''; el.closest('[role="rowgroup"]').style.background = ''; });
    }
    mult.push(file);
  }
  const tints = await p.evaluate(() => [...document.querySelectorAll('#fleet svg filter')].map((f) => ({
    id: f.id, flood: f.querySelector('feFlood').getAttribute('flood-color'), hidden: f.closest('svg').getAttribute('aria-hidden'),
  })));
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  await shoot(p, mode === 'all' ? '#fleet [role="table"]' : '#fleet', out, dir);
  fs.writeFileSync(`${dir}/rows.json`, JSON.stringify({ rows, vehicles, paper, signal, mult, tints, overflow, failed, aborted }));
  await b.close();
})();
JS

cat > "$T/report.py" <<'PY'
# python3 -I report.py <mode> <width> <dir> <logos.json> <bounds.json>
# Each row is matched to its vehicle by the model the row names, so the check covers the database's
# spelling too: the make's name, file, box, margin, look and alt, against logos.json and bounds.json.
import json, sys
from PIL import Image
mode, width, d, logos, bounds = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
data = json.load(open(f"{d}/rows.json"))
rows = data["rows"]
makes = {s: m for m in json.load(open(logos))["makes"] for s in m["db"]}
box = {r["key"]: r["box"] for r in json.load(open(bounds))["rows"]}
LOOK = {"light": ("brightness(0)", "normal"), "multiply": ("none", "multiply"), "none": ("none", "normal")}


def px(v):
    return f"{v:g}px"


def expect(m):
    """The make's name, file, box, margin and look as logos.json and bounds.json record them."""
    look = LOOK.get(m["treatment"]) or (f'url("#car-tint-{m["tint"][1:].lower()}")', "normal")
    if not m["file"]:
        return m["name"], None, None, None, look
    w, h = box[m["key"]]["w"], box[m["key"]]["h"]
    top, side = px(min(0, (32 - h) / 2)), px(min(0, (56 - w) / 2))
    return m["name"], m["file"], (w, h), top if top == side else f"{top} {side}", look


def colour(path, xy):
    return "#%02X%02X%02X" % Image.open(path).convert("RGB").getpixel(xy)[:3]


def most_ink(path):
    """The colour most of the mark's darker pixels are painted in, and its darkest pixel."""
    counts = Image.open(path).convert("RGB").getcolors(1 << 20) or []
    dark = sorted((c for c in counts if sum(c[1]) < 600), key=lambda c: -c[0])
    if not dark:
        return "-"
    darkest = min(counts, key=lambda c: sum(c[1]))[1]
    return "most #%02X%02X%02X (%d px), darkest #%02X%02X%02X" % (*dark[0][1], dark[0][0], *darkest)


label = lambda v: " ".join(x for x in (v["model"], v["variant"]) if x)
by_model = {}
for v in data["vehicles"]:
    by_model.setdefault(label(v), []).append(v)
written = sorted({r["brand"] for r in rows})
print(f"  {width} px: {len(rows)} rows, {len(written)} makes; horizontal overflow {data['overflow']} px;"
      f" failed requests: {', '.join(sorted(set(data['failed']))) or 'none'};"
      f" cancelled by the first of StrictMode's two mounts: {len(data['aborted'])}")
if mode == "fleet":
    print(f"  makes on the page: {', '.join(written)}")
tints = [f"#{t['id']} flood {t['flood']} (svg aria-hidden={t['hidden']})" for t in data["tints"]]
print(f"  tint filters in the section: {', '.join(tints) or 'none'}")
wrong, listed = [], set()
for r in rows:
    vs = [v for v in by_model.get(r["model"], []) if makes[v["brand"]]["name"] == r["brand"]]
    if len(vs) != 1:
        wrong.append(f"{r['brand']} {r['model']}: {len(vs)} vehicles of that make and model"); continue
    v = vs[0]
    name, file, wh, margin, (filt, blend) = expect(makes[v["brand"]])
    got_box = tuple(round(x, 2) for x in r["box"])
    checks = [("name", r["brand"], name), ("file", r["file"], file), ("filter", r["filter"], filt), ("blend", r["blend"], blend)]
    if file:
        checks += [("box", got_box, tuple(round(x, 2) for x in wh)), ("margin", r["margin"], margin), ("alt", r["alt"], "")]
    for what, got, want in checks:
        if got != want:
            wrong.append(f"{v['brand']} {what}: {got!r}, recorded {want!r}")
    if mode == "all" and width == 1440 and v["brand"] not in listed:
        listed.add(v["brand"])
        spelled = "" if v["brand"] == r["brand"] else f"(database: {v['brand']})"
        if not r["file"]:
            print(f"    {r['brand']:<15} {spelled:<28} no logo: its name alone, beside an empty slot")
            continue
        look = r["filter"] if r["filter"] != "none" else ("multiply" if r["blend"] == "multiply" else "as delivered")
        size = f"{got_box[0]:g} x {got_box[1]:g}"
        print(f"    {r['brand']:<15} {spelled:<28} {r['file']:<16} box {size:<11} margin {r['margin']:<12}"
              f" {look:<27} ink {most_ink(d + '/ink-' + r['file'] + '.png')}")
checked = len(rows) - sum(1 for w in wrong if "vehicles of that make" in w)
print(f"  {checked} rows checked against logos.json and bounds.json (name, file, box, margin, look, alt): "
      + ("all as recorded" if not wrong else "; ".join(wrong)))
logo = [r for r in rows if r["file"]]
print(f"  the logo in the layout: at most {max(r['layoutH'] for r in logo):g} px tall (the slot is 32);"
      f" the names beside it: {min(r['namesH'] for r in rows):g} to {max(r['namesH'] for r in rows):g} px")
CELLS = ["model", "battery", "DC", "curve", "time"]
heights = {}
for r in rows:
    heights.setdefault(round(r["rowH"], 2), []).append(r)
for h, rs in sorted(heights.items(), key=lambda kv: -len(kv[1])):
    names = ", ".join(f"{n:g}" for n in sorted({round(r["namesH"], 2) for r in rs}))
    # The cell that sets the row's height: the tallest one, and whether it holds the curve's «estimate» note.
    tallest = sorted({(CELLS[r["cells"].index(max(r["cells"]))], round(max(r["cells"]), 2), r["est"]) for r in rs})
    why = "; ".join(f"tallest cell {c} {v:g} px" + (" (curve with its estimate note)" if e and c == "curve" else "")
                    for c, v, e in tallest)
    who = "" if len(rs) > 3 else ": " + ", ".join(r["brand"] + " " + r["model"] for r in rs)
    print(f"    rows {h:g} px tall: {len(rs):>2}, names {names} px, {why}{who}")
nologo = [r for r in rows if not r["file"]]
if nologo:
    same = sorted({round(r["rowH"], 2) for r in logo if round(r["namesH"], 2) == round(nologo[0]["namesH"], 2)})
    tall = ", ".join(f"{r['brand']} {r['rowH']:g} px" for r in nologo)
    print(f"  without a logo: {tall}; rows with a logo and names as tall: {', '.join(f'{h:g}' for h in same)} px")
def white(path):
    """The share of the box's pixels that are pure white."""
    im = Image.open(path).convert("RGB")
    n = sum(c for c, rgb in im.getcolors(1 << 20) if rgb == (255, 255, 255))
    return f"{100 * n / (im.width * im.height):.0f} %"


if data["mult"]:
    print(f"  multiplied logos: the share of pure white (#FFFFFF) in the box, over the rows. The page behind the"
          f" table is {data['paper']}; then the rows are painted --signal ({data['signal']}), the search list's active fill:")
    for f in data["mult"]:
        out = [f"{back} drawn {white(f'{d}/mul-{back}-on-{f}.png')}, blend off {white(f'{d}/mul-{back}-off-{f}.png')}"
               for back in ("page", "signal")]
        print(f"    {f:<16} " + "   ".join(out))
PY

for mode in fleet all; do
  if [ $mode = fleet ]; then
    echo "## 4. the page as it is: the fleet's 23 models, every model listed"
  else
    echo "## 5. every make: the fleet's request answered with the 65 vehicles of §3, every model listed"
  fi
  for w in 1440 390; do
    out="$HERE/live-$w-$([ $mode = fleet ] && echo fleet || echo all-makes).png"
    rm -f "$T"/ink-* "$T"/mul-*
    node "$T/shot.cjs" $mode $w "$out" "$T" "$T/all.json" || { echo "  shot failed"; continue; }
    python3 -I "$T/report.py" $mode $w "$T" "$MOCK/logos.json" "$MOCK/bounds.json"
    echo "  → $(basename "$out") $(identify -format '%w x %h' "$out")"
  done
  echo
done
