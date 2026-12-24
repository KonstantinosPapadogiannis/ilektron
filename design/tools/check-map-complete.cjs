// Does the /map mockup really show every station, each at its own coordinates?
//   node design/tools/check-map-complete.cjs [base]
// 1. at every half zoom level the groups hold every published station exactly once;
// 2. the tip of a station's pin is on its coordinates, to the pixel;
// 3. every group of a crowded area opens until it is pins, or a list where stations share a spot.
const { chromium, BASE, open } = require('./map-station-states.cjs');
const base = process.argv[2] || BASE;
(async () => {
  const browser = await chromium.launch();
  const { page } = await open(browser, base, 'map.html', 1440);
  const failed = [];
  const say = (ok, text) => { if (!ok) failed.push(text); console.log(`${ok ? 'ok ' : 'NO '} ${text}`); };
  const total = await page.evaluate(async () => (await (await import('./common.js')).country()).length);
  const levels = await page.evaluate(() => Array.from({ length: 27 }, (_, i) => 5 + i / 2).map((z) => {
    const ids = window.mockMap.groupsAt(z).flatMap((g) => g.list.map((s) => s.id));
    return { z, all: ids.length, once: new Set(ids).size, groups: window.mockMap.groupsAt(z).length };
  }));
  say(levels.every((l) => l.all === total && l.once === total), `zoom 5 to 18: ${total} stations at every level, each once (${levels[0].groups} marks at zoom 5, ${levels.at(-1).groups} at 18)`);

  // Pins against their coordinates, in ten places from the crowded centre to an island.
  let pins = 0; let worst = 0;
  for (const [name, at] of [['Athens', [23.735, 37.976]], ['Thessaloniki', [22.944, 40.633]], ['Heraklion', [25.134, 35.338]], ['Skyros', [24.57, 38.905]], ['Patras', [21.735, 38.246]], ['Rhodes', [28.222, 36.443]], ['Ioannina', [20.853, 39.665]], ['Volos', [22.945, 39.361]], ['Mykonos', [25.329, 37.446]], ['Corfu', [19.92, 39.62]]]) {
    const off = await page.evaluate(async (c) => {
      const { map, groupsAt } = window.mockMap;
      map.jumpTo({ center: c, zoom: 15 });
      await new Promise((r) => (map.loaded() ? r() : map.once('idle', r)));
      const by = new Map(groupsAt(15).filter((g) => g.list.length === 1).map((g) => [g.list[0].id, g.list[0]]));
      const box = map.getContainer().getBoundingClientRect();
      return [...document.querySelectorAll('#map [data-pin]')].map((el) => {
        const s = by.get(el.dataset.pin);
        const p = map.project([s.lon, s.lat]);
        const r = el.parentElement.getBoundingClientRect();
        return Math.hypot(r.left + r.width / 2 - box.left - p.x, r.bottom - box.top - p.y);
      });
    }, at);
    pins += off.length; worst = Math.max(worst, ...off);
    if (!off.length) failed.push(`no pin in ${name}`);
  }
  say(worst <= 1, `${pins} pins at zoom 15 in ten places: the tip is at most ${worst.toFixed(2)} px from the coordinates`);

  // Click the biggest group near the centre of Athens until nothing is left to open.
  await page.evaluate(() => window.mockMap.map.jumpTo({ center: [23.735, 37.976], zoom: 11 }));
  let clicks = 0; let end = '';
  for (; clicks < 14 && !end; clicks++) {
    end = await page.evaluate(async () => {
      const { map } = window.mockMap;
      const big = [...document.querySelectorAll('#map .mc')].sort((a, b) => Number(b.textContent) - Number(a.textContent))[0];
      if (!big) return 'pins only';
      const moved = new Promise((r) => { map.once('moveend', () => r(true)); setTimeout(() => r(false), 1500); });
      big.click();
      if (document.querySelector('.card__spot')) return `a list of ${document.querySelectorAll('.card__spot li').length} stations at one spot`;
      await moved;
      return '';
    });
  }
  say(!!end, `the biggest group of Athens opens in ${clicks} clicks to ${end || 'nothing'}`);
  await browser.close();
  console.log(failed.length ? `${failed.length} failed` : 'no problems');
  process.exit(failed.length ? 1 : 0);
})();
