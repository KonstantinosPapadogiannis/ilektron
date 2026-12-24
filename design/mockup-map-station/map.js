// /map. The filters, the view, the order and the selected station live in the address, so a link
// carries them: ?kw=50&plug=T2_COMBO&net=deiblue&free=1&max=0.60&open=1&sort=price&view=map&station=ID
import { createMap, boundsOf, circle, groundNote } from './basemap.js';
import { DOUBTS, META, blank, connectorsOf, country, directions, done, esc, far, fixture, freeFigure, ghostRows, isFree, km, lowestGross, netMark, netSlug, num, plugName, PLUG_ORDER, query, rowPrice, shell, stamp, stationHref, stationRow, t, tagsOf, tn, topKw } from './common.js';

const STATES = [['ready', 'Έτοιμος'], ['filtered', 'Με φίλτρα', { kw: '50', free: '1' }], ['loading', 'Φορτώνει'], ['empty', 'Κανένας με αυτά τα φίλτρα'], ['nowhere', 'Κενή περιοχή'], ['error', 'Σφάλμα']];
const state = query.get('state') || 'ready';
const PAGE = 12;
const POWERS = [22, 50, 150];
const PRICES = [0.45, 0.55, 0.65];
const $ = (sel, root = document) => root.querySelector(sel);

// ---------- Address ----------
const list = (k) => (query.get(k) || '').split(',').filter(Boolean);
const f = {
  kw: Number(query.get('kw')) || 0, plug: list('plug'), net: list('net'), free: query.get('free') === '1',
  max: Number(query.get('max')) || 0, open: query.get('open') === '1',
};
let sort = query.get('sort');
let view = query.get('view') === 'map' ? 'map' : 'list';
let selected = query.get('station');
let shown = PAGE;
if (state === 'empty') Object.assign(f, { kw: 150, plug: ['CHADEMO'], free: true });
if (state === 'filtered') Object.assign(f, { kw: f.kw || 50, free: true });

function writeAddress() {
  const p = new URLSearchParams(location.search);
  const put = (k, v) => (v ? p.set(k, v) : p.delete(k));
  put('kw', f.kw); put('plug', f.plug.join(',')); put('net', f.net.join(',')); put('free', f.free ? '1' : '');
  put('max', f.max ? f.max.toFixed(2) : ''); put('open', f.open ? '1' : '');
  put('sort', order() === sorts()[0] ? '' : sort); put('near', near?.id); put('view', view === 'map' ? 'map' : ''); put('station', selected);
  history.replaceState(null, '', `?${p}`);
}

// ---------- Filters ----------
/** The chargers of a station with the power, plug and price asked for. With «free now» one of them must be
    free: 150 kW, CCS2 and free are asked of the same charger, and the row counts free out of those. */
function matches(s, g = f) {
  const asked = g.kw || g.plug.length || g.max;
  if (g.net.length && !g.net.includes(netSlug(s.brand))) return null;
  if (g.open && !s.extra.twentyfourseven) return null;
  const hits = s.chargers.map((e) => ({
    ...e,
    matched: e.connectors.filter((c) => (!g.kw || (c.kw || 0) >= g.kw) && (!g.plug.length || g.plug.includes(c.standard.replace('IEC_62196_', '')))
      && (!g.max || (c.price.vatKnown && Math.round(c.price.energy[0].gross * 100) / 100 <= g.max))),
  })).filter((e) => e.matched.length);
  if (!hits.length || (g.free && !hits.some(isFree))) return null;
  return asked ? hits : s.chargers.map((e) => ({ ...e, matched: e.connectors }));
}
/** Stations a filter leaves out only because the operator states nothing: counted out loud, never as zero. */
function silent(all) {
  const out = { noPower: 0, noPrice: 0, noStatus: 0 };
  for (const s of all) {
    if (matches(s)) continue;
    const cs = connectorsOf(s);
    if (f.kw && cs.some((c) => c.kw === null) && matches(s, { ...f, kw: 0 })) out.noPower++;
    else if (f.max && !cs.some((c) => c.price.vatKnown) && matches(s, { ...f, max: 0 })) out.noPrice++;
    else if (f.free && s.chargers.every((e) => e.stale || e.effective_status === 'UNKNOWN') && matches(s, { ...f, free: false })) out.noStatus++;
  }
  return out;
}
const eur = (n) => num(n, 2);
const NAMES = {
  kw: () => t('filter.powerMin', { kw: f.kw }),
  plug: () => f.plug.map((p) => plugName(p === 'CHADEMO' || p === 'DOMESTIC_F' ? p : `IEC_62196_${p}`)).join(', '),
  net: () => { const first = nets.get(f.net[0]) || f.net[0]; return f.net.length > 1 ? t('filter.networkMore', { first, n: f.net.length - 1 }) : first; },
  free: () => t('filter.free'), max: () => t('filter.priceMax', { price: eur(f.max) }), open: () => t('filter.open'),
};
const isOn = (k) => (Array.isArray(f[k]) ? f[k].length > 0 : !!f[k]);
const without = (k) => ({ ...f, [k]: Array.isArray(f[k]) ? [] : 0 });
const count = () => Object.keys(NAMES).filter(isOn).length;

let nets = new Map();
const radio = (name, value, label, on) => `<label class="op"><input type="radio" name="${name}" value="${value}"${on ? ' checked' : ''}><span>${label}</span></label>`;
const check = (name, value, label, on, extra = '') => `<label class="op"><input type="checkbox" name="${name}" value="${value}"${on ? ' checked' : ''}><span>${label}</span>${extra}</label>`;
const group = (k, title, body) => `<details class="fc${isOn(k) ? ' is-on' : ''}" name="filters" data-filter="${k}">
  <summary><span class="fc__name">${title}</span>${isOn(k) ? `<b>${esc(NAMES[k]())}</b>` : ''}</summary>
  <fieldset class="fc__body"><legend class="sr-only">${title}</legend>${body}</fieldset></details>`;
const toggle = (k) => `<button type="button" class="fc fc--toggle${f[k] ? ' is-on' : ''}" aria-pressed="${!!f[k]}" data-toggle="${k}">${t(`filter.${k}`)}</button>`;

function filterBar(all) {
  const plugs = PLUG_ORDER.filter((p) => all.some((s) => connectorsOf(s).some((c) => c.standard === p)));
  const n = count();
  return `<button type="button" class="fc fc--all${n ? ' is-on' : ''}" aria-expanded="false" aria-controls="filter-set">${t('filter.title')}${n ? ` <b>${n}</b>` : ''}</button>
  ${toggle('free')}
  <div class="filters__set" id="filter-set">
    ${group('kw', t('filter.power'), [0, ...POWERS].map((v) => radio('kw', v, v ? t('filter.powerMin', { kw: v }) : t('filter.powerAny'), f.kw === v)).join(''))}
    ${group('plug', t('filter.plug'), plugs.map((p) => p.replace('IEC_62196_', '')).map((p) => check('plug', p, plugName(p === 'CHADEMO' || p === 'DOMESTIC_F' ? p : `IEC_62196_${p}`), f.plug.includes(p))).join(''))}
    ${group('net', t('filter.network'), [...nets].map(([slug, name]) => check('net', slug, esc(name), f.net.includes(slug), `<i>${num(all.filter((s) => netSlug(s.brand) === slug).length)}</i>`)).join(''))}
    ${group('max', t('filter.price'), [0, ...PRICES].map((v) => radio('max', v, v ? t('filter.priceMax', { price: eur(v) }) : t('filter.priceAny'), f.max === v)).join('') + `<p class="fc__note">${t('filter.priceNote')}</p>`)}
    ${toggle('open')}
  </div>
  ${n ? `<button type="button" class="linkish" data-clear>${t('filter.clear')}</button>` : ''}`;
}

// ---------- Page ----------
const points = (await fixture('points')).body;
const pointName = (p) => (document.documentElement.lang === 'el' ? p.name : p.name_en);
// Where the distances are counted from: a handover point, the visitor (never written in the address), or
// nothing, when the map shows the whole country.
let near = points.find((p) => p.id === (state === 'empty' ? META.point : query.get('near'))) || null;
const RADIUS = 10;
const stations = await country();
const measure = () => stations.forEach((s) => { s.away = near ? km(near, s) : 0; });
measure();
const GREECE = boundsOf(stations.map((s) => [s.lon, s.lat]));
// Room for the key at the bottom of the map.
const MARGIN = innerWidth > 860 ? { top: 24, left: 24, right: 24, bottom: 78 } : 20;
const areaOf = () => (near ? boundsOf(circle([near.lon, near.lat], RADIUS)) : GREECE);
const netSize = new Map();
for (const s of stations) if (s.brand) netSize.set(netSlug(s.brand), (netSize.get(netSlug(s.brand)) || 0) + 1);
for (const s of [...stations].sort((a, b) => (netSize.get(netSlug(b.brand)) || 0) - (netSize.get(netSlug(a.brand)) || 0) || (a.brand || '').localeCompare(b.brand || ''))) if (s.brand) nets.set(netSlug(s.brand), s.brand);
const sorts = () => (near ? ['distance', 'power', 'price'] : ['power', 'price']);
const order = () => (sorts().includes(sort) ? sort : sorts()[0]);
const away = (s) => (near ? far(s.away) : '');

shell({
  page: 'map.html', states: STATES, state,
  note: `Απαντήσεις του API μας: GET /v1/stations και /v1/stations/{id}/tariffs, και οι ${num(stations.length)} δημοσιευμένοι σταθμοί της χώρας, με το ρολόι στις ${stamp(META.now)}. ${META.source || ''} Ωράρια: από τη βάση, το API δεν τα δίνει ακόμη.`,
});
$('#main').innerHTML = `
  <div class="split" data-view="${view}">
    <h1 class="mtitle">${t('map.title')}</h1>
    <div class="filters" id="filters" role="group" aria-label="${t('filter.title')}"></div>
    <div class="mnear">
      <label for="near">${t('map.near')}</label>
      <select id="near" class="pick"><option value="">${t('map.all')}</option><option value="me">${t('map.me')}</option>${points.map((p) => `<option value="${p.id}"${p.id === near?.id ? ' selected' : ''}>${esc(pointName(p))}</option>`).join('')}</select>
      <div class="seg" role="group" aria-label="${t('map.viewLabel')}">${['list', 'map'].map((v) => `<button type="button" data-view="${v}" aria-pressed="${view === v}">${t(v === 'list' ? 'map.viewList' : 'map.viewMap')}</button>`).join('')}</div>
    </div>
    <section class="split__list" aria-labelledby="list-title">
      <div class="lhead"><h2 id="list-title" class="sr-only">${t('map.listTitle')}</h2><p class="lhead__count" id="count" role="status"></p>
        <label class="lhead__sort" for="sort"><span>${t('filter.sort')}</span><select id="sort" class="pick"></select></label></div>
      <div id="silent"></div>
      <ul class="rows" id="rows"></ul>
      <div id="after"></div>
    </section>
    <section class="split__map" aria-label="${t('nav.map')}"><div class="canvas" id="map"></div><div id="card"></div>
      <div class="legend" role="group" aria-label="${t('map.legend')}"><span><i class="mp mp--dc" aria-hidden="true"><span>150</span></i>DC</span><span><i class="mp mp--ac" aria-hidden="true"><span>22</span></i>AC, kW</span><span><i class="lamp" aria-hidden="true"></i>${t('map.legendFree')}</span><span><i class="mc" aria-hidden="true"><span>9</span></i>${t('map.legendGroup')}</span></div>
      <p class="credit">© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a></p></section>
  </div>`;

const map = await createMap($('#map'), {
  bounds: state === 'nowhere' ? [[25.2, 38.68], [25.7, 38.98]] : areaOf(), padding: MARGIN,
  origin: near ? [near.lon, near.lat] : null,
  onSelect: (id) => choose(id, { center: false }),
  onSpot: (list) => { spot = list; selected = null; render(false); },
  onMove: () => render(false),
});
window.mockMap = map; // for design/tools/check-map-complete.cjs
$('.split__map').insertAdjacentHTML('beforeend', groundNote(map.ground));

let spot = null; // stations that share one place, listed in the card
function choose(id, how) { selected = id; spot = null; map.select(id, how); render(false); }
function goNear(place) {
  near = place;
  measure();
  shown = PAGE;
  map.origin(near ? [near.lon, near.lat] : null);
  map.map.fitBounds(areaOf(), { padding: MARGIN, duration: 0 });
  render(false);
}
const ORDER = { distance: (a, b) => a.s.away - b.s.away, power: (a, b) => topKw(b.s) - topKw(a.s) || a.s.away - b.s.away, price: (a, b) => lowestGross(a.s) - lowestGross(b.s) || a.s.away - b.s.away };

function render(redraw = true) {
  writeAddress();
  if (redraw) {
    const open = $('.fc[open]')?.dataset.filter;
    const expanded = $('.fc--all')?.getAttribute('aria-expanded') === 'true';
    $('#filters').innerHTML = filterBar(stations);
    if (open) $(`.fc[data-filter="${open}"]`).open = true;
    if (expanded) $('.fc--all').setAttribute('aria-expanded', 'true');
  }
  $('#count').textContent = ''; $('#silent').innerHTML = ''; $('#after').innerHTML = '';
  $('#sort').innerHTML = sorts().map((k) => `<option value="${k}"${order() === k ? ' selected' : ''}>${t(`sort.${k}`)}</option>`).join('');
  $('.lhead__sort').hidden = state === 'loading' || state === 'error';
  if (state === 'loading') { $('#count').textContent = t('map.loading'); $('#rows').innerHTML = ghostRows(6); return; }
  if (state === 'error') { $('#rows').innerHTML = ''; $('#after').innerHTML = blank(t('map.failTitle'), t('common.error'), `<button type="button" class="btn btn--ink">${t('common.retry')}</button>`, 'alert'); return; }

  const here = stations.filter((s) => map.inView(s));
  const hits = here.map((s) => ({ s, match: matches(s) })).filter((x) => x.match).sort(ORDER[order()]);
  if (redraw) map.show(hits.length || count() ? stations.filter((s) => matches(s)) : stations);
  $('#count').textContent = count() ? t('map.countOf', { n: num(hits.length), total: num(here.length) }) : tn('map.count', here.length);
  const quiet = Object.entries(silent(here)).filter(([, n]) => n).map(([k, n]) => tn(`map.${k}`, n));
  $('#silent').innerHTML = `<p class="lnote">${[...quiet, ...(hits.length && near ? [t('map.straight')] : [])].join(' ')}</p>`;
  $('#rows').innerHTML = hits.slice(0, shown).map(({ s, match }) => stationRow(s, { distance: away(s), showButton: true, match })).join('');
  if (!here.length) {
    $('#silent').innerHTML = '';
    $('#after').innerHTML = blank(t('map.emptyAreaTitle'), t('map.emptyAreaText'), `<button type="button" class="btn btn--ink" data-wider>${t('map.wider')}</button>`);
  } else if (!hits.length) {
    // What each filter costs, so the way out is one tap and not a guess.
    const drops = Object.keys(NAMES).filter(isOn).map((k) => [k, here.filter((s) => matches(s, without(k))).length]).filter(([, n]) => n).sort((a, b) => b[1] - a[1]);
    $('#after').innerHTML = blank(t('map.emptyTitle'), t('map.emptyText', { n: num(here.length) }), `${drops.map(([k, n]) => `<button type="button" class="btn btn--line" data-drop="${k}">${t('map.emptyDrop', { filter: esc(NAMES[k]()), n: num(n) })}</button>`).join('')}<button type="button" class="btn btn--ink" data-clear>${t('filter.clear')}</button>`);
  } else if (hits.length > shown) {
    $('#after').innerHTML = `<button type="button" class="btn btn--line more" data-more>${t('map.more', { n: num(Math.min(PAGE, hits.length - shown)) })}</button>`;
  }
  const s = stations.find((x) => x.id === selected);
  $('#card').innerHTML = s ? `<article class="card" aria-labelledby="card-name"><button type="button" class="card__x" aria-label="${t('map.close')}" data-close></button>
      <div class="sr__net">${netMark(s.brand)}</div><h3 id="card-name" class="sr__name">${esc(s.name)}</h3><p class="sr__meta">${[s.city, away(s)].filter(Boolean).map(esc).join(', ')}</p>${DOUBTS[s.id] ? `<p class="sr__doubt">${t('station.doubt')}</p>` : ''}
      <p class="tags">${tagsOf(connectorsOf(s))}</p><p class="sr__price${rowPrice(connectorsOf(s)) ? '' : ' is-none'}">${rowPrice(connectorsOf(s)) || t('price.none')}</p>${freeFigure(s.chargers)}
      <p class="card__do"><a class="btn btn--signal" href="${esc(stationHref(s))}">${t('map.open')}</a>${directions(s)}</p></article>` : '';
  if (spot) {
    $('#card').innerHTML = `<article class="card" aria-labelledby="card-name"><button type="button" class="card__x" aria-label="${t('map.close')}" data-close></button>
      <h3 id="card-name" class="sr__name">${t('map.spot', { n: num(spot.length) })}</h3>
      <ul class="card__spot">${spot.map((x) => `<li><button type="button" data-show="${esc(x.id)}"><span>${esc(x.name)}</span><span>${esc(x.brand || '')}</span></button></li>`).join('')}</ul></article>`;
  }
  $('.split__map').classList.toggle('has-card', !!s || !!spot);
}

function setView(v) {
  view = v;
  $('.split').dataset.view = v;
  document.querySelectorAll('[data-view][aria-pressed]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === v)));
  map.map.resize();
}
document.addEventListener('click', (e) => {
  const b = e.target.closest('button');
  for (const d of document.querySelectorAll('details.fc[open]')) if (!d.contains(e.target)) d.open = false;
  if (!b) return;
  const { toggle: k, view: v, drop, show } = b.dataset;
  if (b.classList.contains('fc--all')) b.setAttribute('aria-expanded', String(b.getAttribute('aria-expanded') !== 'true'));
  else if (k) { f[k] = !f[k]; render(); $(`[data-toggle="${k}"]`).focus(); }
  else if (v) { setView(v); writeAddress(); }
  else if (drop) { Object.assign(f, without(drop)); render(); }
  else if ('clear' in b.dataset) { Object.assign(f, { kw: 0, plug: [], net: [], free: false, max: 0, open: false }); render(); }
  else if ('more' in b.dataset) { shown += PAGE; render(false); }
  else if ('wider' in b.dataset) map.map.zoomTo(map.map.getZoom() - 1.5, { duration: 0 });
  else if (show) { setView('map'); choose(show, { center: true }); if (innerWidth <= 860) $('.split').scrollIntoView(); }
  else if ('close' in b.dataset) choose(null, { center: false });
});
document.addEventListener('change', (e) => {
  const { name, value, checked, id } = e.target;
  if (id === 'sort') { sort = value; render(false); return; }
  if (id === 'near') {
    if (value !== 'me') { goNear(points.find((p) => p.id === value) || null); return; }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => goNear({ lon: coords.longitude, lat: coords.latitude }),
      () => { e.target.value = near?.id || ''; $('#silent').innerHTML = `<p class="lnote" role="alert">${t('map.meFail')}</p>`; },
    );
    return;
  }
  if (name === 'kw' || name === 'max') f[name] = Number(value);
  else if (name === 'plug' || name === 'net') f[name] = checked ? [...f[name], value] : f[name].filter((x) => x !== value);
  else return;
  shown = PAGE;
  render();
  $(`[name="${name}"][value="${value}"]`).focus();
});
document.addEventListener('keydown', (e) => {
  const open = $('details.fc[open]');
  if (e.key === 'Escape' && open) { open.open = false; $('summary', open).focus(); }
});
$('#rows').addEventListener('pointerover', (e) => map.hover(e.target.closest('.sr')?.dataset.station));
$('#rows').addEventListener('focusin', (e) => map.hover(e.target.closest('.sr')?.dataset.station));

render();
if (selected) map.select(selected, { center: true });
if (state === 'loading' || state === 'error') map.show([]);
await map.idle();
done();
