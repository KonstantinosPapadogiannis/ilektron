// /handover/:point, the station page's variant: the approved M19 top (../mockup-weather), then the
// chargers around the point with the map beside them.
import { createMap, boundsOf, circle, groundNote } from './basemap.js';
import { META, TZ, blank, country, done, esc, far, fixture, ghostRows, isFree, km, lang, num, query, shell, stamp, stationRow, t } from './common.js';

const state = query.get('state') || 'cold';
const STATES = [['cold', 'Κρύο'], ['hot', 'Ζέστη'], ['mild', 'Ήπιο'], ['unavailable', 'Καιρός μη διαθέσιμος'], ['loading', 'Φορτώνει'], ['empty', 'Κανένας σταθμός'], ['missing', 'Δεν υπάρχει (404)'], ['error', 'Σφάλμα']];
const CODES = { 'ath-airport': 'ATH', 'skg-airport': 'SKG', 'her-airport': 'HER', 'cha-airport': 'CHQ', 'rho-airport': 'RHO' };
const $ = (sel) => document.querySelector(sel);
const SHOWN = 8;
const RADIUS = 10;

const weather = await fixture('weather');
const wxState = weather.states[state] ? state : 'mild';
const point = (await fixture(`point-${META.point}`)).body;
const name = lang === 'el' ? point.name : point.name_en;
// Who is within the radius is the API's answer; the country's file has their prices.
const within = new Set((await fixture('area')).flatMap((p) => p.body.items.map((s) => s.id)));
const stations = (await country()).map((s) => ({ ...s, away: km(point, s) }))
  .filter((s) => within.has(s.id)).sort((a, b) => a.away - b.away);
const f = { free: false, fast: false };

const NOTES = {
  empty: 'Κατάσταση της σελίδας: το σημείο απαντά, χωρίς σταθμούς γύρω του.', missing: 'Η πραγματική απάντηση του API σε σημείο που δεν υπάρχει: 404, code "not_found".',
  loading: 'Κατάσταση της σελίδας, χωρίς δεδομένα.', error: 'Κατάσταση της σελίδας, χωρίς δεδομένα.',
};
shell({
  page: 'point.html', states: STATES, state,
  note: NOTES[state] || `Απαντήσεις του API μας: GET /v1/handover/points/${META.point} και GET /v1/stations?near=, με το ρολόι στις ${stamp(META.now)}. ${META.source || ''} Καιρός: ${weather.states[state].note}`,
});

// ---------- The badge, as approved (display rules of ../mockup-weather/README.md) ----------
const locale = lang === 'el' ? 'el-GR' : 'en-GB';
const fmt = (o) => (iso) => new Intl.DateTimeFormat(locale, { timeZone: TZ, ...o }).format(new Date(iso));
const clock = fmt({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const dayOf = (iso) => new Intl.DateTimeFormat('en-CA', { timeZone: TZ, dateStyle: 'short' }).format(new Date(iso));
const day = (iso) => `${fmt({ weekday: 'short' })(iso)} ${fmt(lang === 'el' ? { day: 'numeric', month: 'numeric' } : { day: 'numeric', month: 'short' })(iso)}`;
const today = (iso) => dayOf(iso) === dayOf(weather.now);
const degrees = (c) => { const n = Math.sign(c) * Math.round(Math.abs(c)) || 0; return `${n < 0 ? '\u2212' : ''}${Math.abs(n)}\u202f°C`; };
const ICONS = {
  cold: '<path d="M12 2v20M3.3 7l17.4 10M3.3 17L20.7 7"/><path d="M9 3.5l3 2.5 3-2.5M9 20.5l3-2.5 3 2.5M3.6 10.6l3.6-1.3-.6-3.8M17.4 18.5l-.6-3.8 3.6-1.3M3.6 13.4l3.6 1.3-.6 3.8M17.4 5.5l-.6 3.8 3.6 1.3"/>',
  hot: '<circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/>',
};
function badge() {
  const w = weather.states[wxState].weather;
  const label = `<h2 class="wx__label" id="wx-label">${t('weather.label.point')}</h2>`;
  if (w.status !== 'ok') return `<section class="wx" aria-labelledby="wx-label">${label}<p class="wx__blank">${t('weather.unavailable.title')}</p></section>`;
  const src = `<p class="wx__src">${t('weather.issued', { time: today(w.forecast_updated_at) ? clock(w.forecast_updated_at) : `${day(w.forecast_updated_at)}, ${clock(w.forecast_updated_at)}` })}<br>${t('weather.source')}<a href="${w.source.license_url}">${w.source.name}</a></p>`;
  const read = `<p class="wx__read"><b class="wx__temp">${degrees(w.temp_c)}</b><span class="wx__when">${today(w.at) ? t('weather.today', { time: clock(w.at) }) : `${day(w.at)}, ${clock(w.at)}`}</span></p>`;
  if (w.band === 'mild') return `<section class="wx" aria-labelledby="wx-label">${label}${read}${src}</section>`;
  const advice = w.advice.filter((k) => !k.endsWith('.precondition'));
  return `<section class="wx wx--alert" aria-labelledby="wx-label"><div class="wx__panel"><div class="wx__top"><span class="wx__icon" role="img" aria-label="${t(`weather.band.${w.band}`)}"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">${ICONS[w.band]}</svg></span>${label}</div>${read}
    ${advice.filter((k) => k.endsWith('.slower')).map((k) => `<p class="wx__slower">${t(k)}</p>`).join('')}
    <ul class="wx__advice">${advice.filter((k) => !k.endsWith('.slower')).map((k) => `<li>${t(k)}</li>`).join('')}</ul></div>${src}</section>`;
}

const crumbs = `<nav class="pp__crumbs" aria-label="${t('point.crumbs')}"><a href="#">${t('nav.points')}</a></nav>`;
if (state === 'missing') {
  $('#main').innerHTML = `<div class="pp wrap">${crumbs}<div class="sec" style="padding-top:28px">${blank(`<span role="heading" aria-level="1">${t('point.missingTitle')}</span>`, '', `<a class="btn btn--signal" href="#">${t('point.missingGo')}</a>`)}</div></div>`;
  done();
} else {
  const counts = state === 'loading' ? '<span class="gh" style="width:min(420px,100%);height:18px"></span>'
    : state === 'error' ? '' : `<p class="pp__counts">${t('point.counts', { km: RADIUS, ...(state === 'empty' ? { stations: 0, dc: 0, fast: 0 } : { stations: num(point.stations), dc: num(point.dc_stations), fast: num(point.dc_50kw_plus) }) })}</p>`;
  $('#main').innerHTML = `<div class="pp wrap">
    <div class="pp__head"><div class="pp__id">${crumbs}
      <h1 class="pp__title">${CODES[point.id] ? `<span class="pp__code">${CODES[point.id]}</span>` : ''}<span>${esc(name)}</span></h1>${counts}
      <p class="pp__do"><a class="btn btn--signal" href="#">${t('point.plan')}</a></p></div>
      ${state === 'loading' ? '<div class="wx" aria-hidden="true"><span class="gh" style="width:130px;height:13px"></span><span class="gh" style="width:170px;height:34px"></span><span class="gh" style="width:150px;height:12px"></span></div>' : badge()}</div>
    <section class="sec" aria-labelledby="st-title">
      <div class="sec__head"><h2 class="sec__title" id="st-title">${t('point.stations')}</h2><div class="chips" id="chips"></div></div>
      <div class="around"><div class="around__list"><p class="sr-only" role="status" id="count"></p><ul class="rows" id="rows"></ul><div id="after"></div></div>
        <div class="around__map"><div class="around__stick"><div class="canvas" id="map"></div><p class="credit">© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a></p></div></div></div>
    </section></div>`;
  const at = [point.lon, point.lat];
  const ring = { center: at, km: RADIUS };
  const map = await createMap($('#map'), { bounds: boundsOf(circle(at, RADIUS)), padding: 18, ring, origin: at, onSelect: (id) => { location.href = `station.html?lang=${lang}&id=${encodeURIComponent(id)}`; } });
  $('.around__stick').insertAdjacentHTML('beforeend', groundNote(map.ground));

  const wide = `<a class="btn btn--line" href="map.html?lang=${lang}&near=${point.id}">${t('map.wider')}</a>`;
  const render = () => {
    const plain = ['loading', 'empty', 'error'].includes(state);
    $('#chips').innerHTML = plain ? '' : `<button type="button" class="fc fc--toggle${f.free ? ' is-on' : ''}" aria-pressed="${f.free}" data-k="free" data-toggle="free">${t('filter.free')}</button><button type="button" class="fc fc--toggle${f.fast ? ' is-on' : ''}" aria-pressed="${f.fast}" data-k="fast" data-toggle="open">${t('point.fast')}</button>`;
    if (state === 'loading') { $('#rows').innerHTML = ghostRows(5); $('#count').textContent = t('map.loading'); return; }
    if (state === 'empty') { $('#after').innerHTML = blank(t('point.emptyTitle', { km: RADIUS }), t('point.emptyText'), wide); return; }
    if (state === 'error') { $('#after').innerHTML = blank(t('point.failTitle'), t('common.error'), `<button type="button" class="btn btn--ink">${t('common.retry')}</button>`, 'alert'); return; }
    // Both chips together ask for one charger: DC, 50 kW and up, and free.
    const hits = stations.map((s) => {
      const match = s.chargers.map((e) => ({ ...e, matched: e.connectors.filter((c) => !f.fast || (c.power_type === 'DC' && (c.kw || 0) >= 50)) })).filter((e) => e.matched.length);
      return { s, match };
    }).filter((x) => x.match.length && (!f.free || x.match.some(isFree)));
    map.show(hits.map((x) => x.s));
    $('#count').textContent = `${num(hits.length)}`;
    $('#rows').innerHTML = hits.slice(0, SHOWN).map(({ s, match }) => stationRow(s, { distance: far(s.away), match: f.fast ? match : null })).join('');
    $('#after').innerHTML = hits.length ? `<p class="around__all"><a class="btn btn--line" href="map.html?lang=${lang}&near=${point.id}${f.free ? '&free=1' : ''}${f.fast ? '&kw=50' : ''}">${t('point.all')}</a></p>` : blank(t('point.noneMatch'), '', wide);
  };
  $('#chips').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; f[b.dataset.k] = !f[b.dataset.k]; render(); $(`[data-k="${b.dataset.k}"]`).focus(); });
  $('#rows').addEventListener('pointerover', (e) => map.hover(e.target.closest('.sr')?.dataset.station));
  render();
  await map.idle();
  done();
}
