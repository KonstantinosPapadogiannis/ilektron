// Renders the two doubt notes of decision 3 (ADR 0033) where design/mockup-map-station shows them: the
// station's page, the map's card, and a row of «Nearby stations» on a neighbour's page. el and en, at 1440
// and 390 px. Checks that each note says what its kind says, that nothing overflows, that the console is
// clean, and runs axe (WCAG 2.0/2.1 A and AA and 2.2 AA) on the product.
//   python3 -m http.server 8751 --bind 127.0.0.1          (from the repo's root)
//   pmtiles serve data/tiles --port=8750 --cors='*'
//   AXE=/path/to/axe-core/axe.min.js node design/tools/shot-doubts.cjs <out> [base]
const fs = require('fs');
const { chromium, BASE, open } = require('./map-station-states.cjs');
const out = process.argv[2];
const base = process.argv[3] || BASE;
const axe = fs.readFileSync(process.env.AXE || (() => { throw new Error('set AXE'); })(), 'utf8');

const POSITION = 'GR-BLK-Sa6bc8a43-cf2a-49cc-8b79-445bd25068cd'; // Kokkonis Mercedes Benz
const ADDRESS = 'GR-PPC-Scs32731-L'; // G065 AB Melissia
const NOTE = {
  position: { el: 'Η θέση που δηλώνει ο φορέας δεν ταιριάζει με τη διεύθυνση.', en: 'The position the operator states doesn’t match the address.' },
  address: { el: 'Η διεύθυνση που δηλώνει ο φορέας δεν φαίνεται σωστή.', en: 'The address the operator states doesn’t look right.' },
};
// name, kind, page, and the element to shoot: it must hold exactly one note, of that kind.
const SHOTS = [
  ['page-position', 'position', `station.html?id=${POSITION}`, '.pp__head'],
  ['page-address', 'address', `station.html?id=${ADDRESS}`, '.pp__head'],
  ['card-position', 'position', `map.html?view=map&station=${POSITION}`, '#card .card'],
  ['card-address', 'address', `map.html?view=map&station=${ADDRESS}`, '#card .card'],
  // Stella Fitness Park stands on the same point as Kokkonis; BP Papathanasiou is 90 m from Melissia.
  ['row-position', 'position', 'station.html?id=GR-BLK-S5cc76d67-ea01-4cbd-9c93-77c1d5feb9f4', `li.sr[data-station="${POSITION}"]`],
  ['row-address', 'address', 'station.html?id=GR-HEC-SG082', `li.sr[data-station="${ADDRESS}"]`],
];

(async () => {
  const browser = await chromium.launch();
  const lines = [];
  let bad = 0;
  for (const lang of ['el', 'en']) for (const width of [1440, 390]) for (const [name, kind, path, sel] of SHOTS) {
    const { page, errs } = await open(browser, base, `${path}&lang=${lang}`, width, width > 500 ? 1 : 2);
    const el = page.locator(sel).first();
    await el.scrollIntoViewIfNeeded();
    const file = `${out}/${name}-${lang}-${width}.png`;
    await el.screenshot({ path: file });
    const seen = await el.evaluate((n) => [...n.querySelectorAll('.sr__doubt')].map((p) => ({ text: p.textContent, soft: p.classList.contains('sr__doubt--address'), border: getComputedStyle(p).borderLeft })));
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    await page.addScriptTag({ content: axe });
    const found = await page.evaluate(async () => (await axe.run({ include: ['body'], exclude: ['.mock'] }, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] })).violations.map((v) => `${v.id} ×${v.nodes.length}`));
    await page.close();
    const ok = seen.length === 1 && seen[0].text === NOTE[kind][lang] && seen[0].soft === (kind === 'address') && overflow <= 0 && !errs.length && !found.length;
    if (!ok) bad++;
    lines.push(`${ok ? 'ok ' : 'BAD'} ${file} note ${JSON.stringify(seen)} overflow ${overflow} axe [${found.join(', ')}] ${errs.join(' | ')}`.trimEnd());
  }
  await browser.close();
  lines.push(`${lines.length} shots, ${bad} bad`);
  fs.writeFileSync(`${out}/mockup-notes.txt`, `${lines.join('\n')}\n`);
  console.log(lines.join('\n'));
  process.exit(bad ? 1 : 0);
})();
