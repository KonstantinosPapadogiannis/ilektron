// /stations/:id. The figures come from GET /v1/stations/{id} and /tariffs, the cost of a charge from
// POST /v1/cost/estimate, asked once per kind of connector and energy when the fixtures were saved.
import { createMap, groundNote } from './basemap.js';
import { DOUBTS, META, addressOf, ageOf, availability, blank, connectorsOf, country, directions, directionsHref, done, esc, far, fixture, freeFigure, ghostRows, kindsOf, km, kwText, lang, mark, netMark, num, plugName, priceWords, query, readStation, shell, stamp, stationRow, statusKey, t, tn, weekGroups, when } from './common.js';

const state = query.get('state') || 'ready';
const cases = META.cases; // which real station shows which state, chosen when the fixtures were saved
const LABELS = { ready: 'Πλήρης', parking: 'Χρέωση παραμονής', noprice: 'Χωρίς τιμή', novat: 'Χωρίς ΦΠΑ και ισχύ', stale: 'Χωρίς πρόσφατη ενημέρωση' };
const STATES = [...Object.keys(LABELS).filter((k) => cases[k]).map((k) => [k, LABELS[k]]), ['loading', 'Φορτώνει'], ['missing', 'Δεν υπάρχει (404)'], ['error', 'Σφάλμα']];
const $ = (sel) => document.querySelector(sel);

const [details, tariffs, estimates, nearby, neighbours] = await Promise.all(['stations', 'tariffs', 'estimates', 'nearby', 'neighbours'].map(fixture));
const id = query.get('id') || cases[state] || cases.ready;
// The saved pages have every answer of their own; any other station opens from the country's file.
const all = details[id] ? null : await country();
const s = details[id] ? readStation(details[id].body, tariffs[id]?.body.tariffs) : all.find((x) => x.id === id) || readStation(details[cases.ready].body, tariffs[cases.ready].body.tariffs);
const kinds = kindsOf(s);
const priced = kinds.filter((k) => k.price.known);
const estimateOf = (kind, kwh) => estimates.find((e) => e.sent.connector_id === kind.id && Number(e.sent.kwh) === kwh)?.body || worked(kind, kwh);
/** For a station without saved estimates: M1's sum for energy and a start fee; a price per hour is not worked out. */
function worked(kind, kwh) {
  const { energy, start, time } = kind.price;
  if (!energy.length || time.length) return null;
  const lists = [...new Set(energy.map((c) => c.tariff))].map((id) => {
    const parts = [...energy.filter((c) => c.tariff === id).slice(0, 1).map((c) => ['ENERGY', c, c.net * kwh]), ...start.filter((c) => c.tariff === id).slice(0, 1).map((c) => ['FLAT', c, c.net])];
    return {
      tariff_id: id, total: parts.reduce((n, [, c, x]) => n + x * (1 + (c.vat || 0) / 100), 0).toFixed(2), vat_declared: parts.every(([, c]) => c.vat !== null),
      breakdown: parts.map(([type, c, x]) => ({ type, amount: x, vat_rate: c.vat, vat_declared: c.vat !== null })),
    };
  });
  return { ...lists[0], alternatives: lists.slice(1) };
}
let chosen = Math.max(0, kinds.findIndex((k) => k.price.known));
let kwh = 30;

shell({
  page: 'station.html', states: STATES, state,
  note: ['loading', 'error', 'missing'].includes(state)
    ? (state === 'missing' ? 'Η πραγματική απάντηση του API σε κωδικό που δεν υπάρχει: 404, code "not_found".' : 'Κατάσταση της σελίδας, χωρίς δεδομένα σταθμού.')
    : `Απαντήσεις του API μας: GET /v1/stations/${esc(s.id)}, /tariffs και ${all ? 'κόστος υπολογισμένο στο mockup από τις ίδιες τιμές' : 'POST /v1/cost/estimate'}, με το ρολόι στις ${state === 'stale' ? '24 Δεκεμβρίου 2026, 22:59 (μέσα στο ωράριο του κανόνα N1)' : stamp(META.now)}. ${META.source || ''} Ωράριο και ιστότοπος: από τη βάση, το API δεν τα δίνει ακόμη.`,
});
const crumbs = `<nav class="pp__crumbs" aria-label="${t('point.crumbs')}"><a href="map.html?lang=${lang}">${t('nav.map')}</a></nav>`;
const flaps = (n, cls = '') => [...String(n)].map((c) => `<span class="flap ${cls}">${c}</span>`).join('');

function nowPanel() {
  const a = availability(s.chargers);
  // The free ones are the flaps; the list says how the rest stand.
  const rows = Object.entries(a.by).filter(([k]) => k !== 'AVAILABLE').sort((x, y) => y[1] - x[1]);
  const words = (k) => t(['RESERVED', 'INOPERATIVE'].includes(k) ? `station.count.${k}` : `status.${k}`);
  if (!a.known) {
    return `<section class="now" aria-labelledby="now-title"><h2 id="now-title">${t('station.free')}</h2><div class="now__flaps" aria-hidden="true">${flaps('?', 'flap--of')}<span class="slash">/</span>${flaps(a.total, 'flap--of')}</div>
      <p class="now__stale">${t(a.by.STALE ? 'station.stale' : 'status.UNKNOWN')}</p><p class="now__age">${t('status.last', { when: when(a.newest) })}</p></section>`;
  }
  return `<section class="now" aria-labelledby="now-title"><h2 id="now-title">${t('station.free')}</h2>
    <p class="now__flaps"><span class="sr-only" style="font-size:16px">${t('status.freeOf', { free: a.free, total: a.total })}</span><span aria-hidden="true" style="display:contents">${flaps(a.free)}<span class="slash">/</span>${flaps(a.total, 'flap--of')}</span></p>
    ${rows.length ? `<ul>${rows.map(([k, n]) => `<li>${mark(k)}${words(k)}<b>${num(n)}</b></li>`).join('')}</ul>` : ''}
    <p class="now__age">${t('status.last', { when: when(a.newest) })}</p></section>`;
}

function kindRow(k, i) {
  const words = priceWords(k.price);
  const paidIdle = k.price.idle.filter((c) => c.net > 0).sort((a, b) => b.gross - a.gross)[0];
  const vat = k.price.energy.find((c) => c.vat !== null && c.vat !== 6)?.vat;
  const notes = [
    k.price.lists > 1 ? t('station.twoPrices') : '',
    paidIdle ? t(k.price.idle.some((c) => c.net === 0) ? 'station.idleUnclear' : 'station.idle', { price: `${t('price.hour', { price: num(paidIdle.gross, 2) })} ${paidIdle.vat === null ? t('price.vatUnknown') : t('price.withVat')}` }) : '',
  ].filter(Boolean).map((x) => `<p>${x}</p>`).join('') + (vat > 6 ? `<p class="warn">${t('station.highVat', { vat: num(vat) })}</p>` : '');
  const kw = k.kw ? `<span class="kind__kw">${num(k.kw, k.kw % 1 ? 1 : 0)} <small>kW</small></span>` : '';
  const body = `<span><span>${kw}</span><span class="kind__plug">${plugName(k.standard)}${k.power_type === 'DC' ? ' DC' : ''}</span>${k.kw ? '' : `<span class="kind__kw--none">${t('station.noKw')}</span>`}</span>
    <span class="kind__price">${words ? `<b>${words.main} <span style="display:inline">${words.vat}</span></b>${words.detail.map((d) => `<span>${d}</span>`).join('')}` : `<b class="is-none">${t('price.none')}</b>`}</span>`;
  const several = priced.length > 1 || (priced.length && kinds.length > 1);
  const figure = freeFigure(k.chargers, { brief: true }).replace(/<p /, '<div ').replace(/<\/p>$/, '</div>');
  return `<li class="kind${several ? '' : ' kind--one'}">
    ${several ? `<label class="kind__main"><input type="radio" name="kind" value="${i}"${i === chosen ? ' checked' : ''}${k.price.known ? '' : ' disabled'}>${body}${figure.replace(/^<div /, '<span ').replace(/<\/div>$/, '</span>').replace(/<b /, '<b ')}</label>` : `<div class="kind__main kind__main--fixed">${body}${figure}</div>`}
    ${notes ? `<div class="kind__notes">${notes}</div>` : ''}
    <details${k.chargers.length <= 4 && kinds.length <= 2 && availability(k.chargers).known ? ' open' : ''}><summary>${tn('station.see', k.chargers.length)}</summary><ul class="each">${k.chargers.map((e) => `<li>${mark(statusKey(e))}<span>${t('station.charger', { n: e.n })}: ${t(`status.${statusKey(e)}`)}<small>${ageOf(e)}</small></span></li>`).join('')}</ul></details>
  </li>`;
}

const eur = (x) => `${lang === 'el' ? '' : '€'}${num(Number(x), 2)}${lang === 'el' ? ' €' : ''}`;
function costPanel() {
  const k = kinds[chosen];
  const site = s.extra.website;
  if (!priced.length) {
    return `<h2 id="cost-title">${t('cost.title')}</h2><div class="cost__blank"><b>${t('price.none')}</b>${t('station.noPriceWhy')} ${t('cost.none')}${site ? `<br><a href="${esc(site)}" rel="noopener">${t('station.noPriceLink')}</a>` : ''}</div>`;
  }
  const e = estimateOf(k, kwh);
  if (!e) return `<h2 id="cost-title">${t('cost.title')}</h2><div class="cost__blank"><b>${priceWords(k.price).main}</b>${t('cost.byHour')}</div>`;
  const lists = [{ breakdown: e.breakdown, total: e.total, tariff_id: e.tariff_id }, ...e.alternatives].filter((x, i, all) => all.findIndex((y) => y.tariff_id === x.tariff_id) === i).sort((a, b) => a.total - b.total);
  const lines = (x) => {
    const paid = x.breakdown.filter((c) => Number(c.amount) !== 0);
    const vat = new Map();
    for (const c of paid) if (c.vat_declared) vat.set(c.vat_rate, (vat.get(c.vat_rate) || 0) + (Number(c.amount) * Number(c.vat_rate)) / 100);
    return `<dl class="lines">${paid.map((c) => `<div><dt>${t(`cost.line.${c.type}`, { kwh: num(kwh) })}</dt><dd>${eur(c.amount)}</dd></div>`).join('')}${[...vat].map(([r, n]) => `<div><dt>${t('cost.vat', { vat: num(Number(r)) })}</dt><dd>${eur(n)}</dd></div>`).join('')}</dl>`;
  };
  const range = lists.length > 1 && lists[0].total !== lists.at(-1).total;
  return `<h2 id="cost-title">${t('cost.title')}</h2>
    <fieldset><legend>${t('cost.energy')}</legend><div class="kwhs">${[10, 30, 50].map((n) => `<label><input type="radio" name="kwh" value="${n}"${n === kwh ? ' checked' : ''}><span>${n} kWh</span></label>`).join('')}</div></fieldset>
    <p class="cost__for">${plugName(k.standard)}${k.power_type === 'DC' ? ' DC' : ''}${k.kw ? ` ${kwText(k.kw)}` : ''}</p>
    ${lists.map((x, i) => `${lists.length > 1 ? `<p class="lines__cap">${t('cost.list', { n: i + 1 })}</p>` : ''}${lines(x)}`).join('')}
    <div class="sum" role="status"><span>${t(e.vat_declared ? 'cost.total' : 'cost.totalNoVat')}</span><b${range ? ' class="is-range"' : ''}>${range ? t('cost.range', { min: num(Number(lists[0].total), 2), max: num(Number(lists.at(-1).total), 2) }) : eur(e.total)}</b></div>
    <p class="cost__note">${t('cost.note', { kwh: num(kwh) })}</p>`;
}

function page() {
  const near = (all ? all.filter((x) => x.id !== s.id && km(s, x) <= 10) : (nearby[id] || []).map((n) => readStation(neighbours[n].body, tariffs[n]?.body.tariffs)))
    .map((x) => ({ x, d: km(s, x) })).sort((a, b) => a.d - b.d).slice(0, 3);
  const hours = s.extra.twentyfourseven ? t('slip.open247') : s.extra.regular_hours?.length
    ? `<span class="facts__hours">${weekGroups(s.extra.regular_hours).map(([d, h]) => `<span>${d}</span><span>${h}</span>`).join('')}</span>` : t('station.hoursNone');
  $('#main').innerHTML = `
  <div class="pp wrap">
    <div class="pp__head">
      <div class="pp__id">${crumbs}
        ${s.brand ? `<div class="pp__net">${netMark(s.brand)}</div>` : ''}
        <h1 class="pp__title">${esc(s.name)}</h1>
        <p class="pp__counts">${addressOf(s).map(esc).join(', ')}</p>
        ${DOUBTS[s.id] ? `<p class="sr__doubt">${t('station.doubt')}</p>` : ''}
        ${s.extra.twentyfourseven ? `<p class="tags"><span class="tag">${t('slip.open247')}</span></p>` : ''}
        <p class="pp__do"><a class="btn btn--signal" href="${directionsHref(s)}" aria-label="${esc(t('slip.directionsLabel', { name: s.name }))}">${t('slip.directions')}</a><a class="btn btn--line" href="map.html?lang=${lang}&view=map&station=${encodeURIComponent(id)}">${t('map.show')}</a></p>
      </div>
      ${nowPanel()}
    </div>
    <section class="sec" aria-label="${t('station.chargers')}">
      <div class="sslip">
        <div class="kinds"><h2 class="kinds__title">${t('station.chargers')}</h2><ul class="rows">${kinds.map(kindRow).join('')}</ul><p class="kinds__src">${t('station.source')}</p></div>
        <section class="cost" id="cost" aria-labelledby="cost-title">${costPanel()}</section>
      </div>
    </section>
    <section class="sec" aria-labelledby="where-title">
      <div class="sec__head"><h2 class="sec__title" id="where-title">${t('station.where')}</h2></div>
      <div class="where"><div class="where__map"><div class="canvas" id="map"></div><p class="credit">© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a></p></div>
        <dl class="facts"><div><dt>${t('station.address')}</dt><dd>${addressOf(s).map(esc).join('<br>')}</dd></div><div><dt>${t('station.hours')}</dt><dd>${hours}</dd></div>${s.brand ? `<div><dt>${t('station.network')}</dt><dd>${esc(s.brand)}</dd></div>` : ''}</dl></div>
    </section>
    <section class="sec" aria-labelledby="near-title">
      <div class="sec__head"><h2 class="sec__title" id="near-title">${t('station.nearby')}</h2><a href="map.html?lang=${lang}">${t('station.nearbyMap')}</a></div>
      ${near.length ? `<ul class="rows">${near.map(({ x, d }) => stationRow(x, { distance: t('station.fromHere', { far: far(d) }) })).join('')}</ul>` : `<p class="lnote">${t('station.nearbyNone')}</p>`}
    </section>
  </div>`;
  document.addEventListener('change', (e) => {
    if (e.target.name === 'kind') chosen = Number(e.target.value);
    else if (e.target.name === 'kwh') kwh = Number(e.target.value);
    else return;
    $('#cost').innerHTML = costPanel();
    if (e.target.name === 'kwh') $(`[name="kwh"][value="${kwh}"]`).focus();
  });
}

if (state === 'loading') {
  $('#main').innerHTML = `<div class="pp wrap" aria-busy="true"><p class="sr-only" role="status">${t('station.loading')}</p><div class="pp__head"><div class="pp__id" style="width:100%">${crumbs}<span class="gh" style="width:110px;height:30px"></span><span class="gh" style="width:70%;height:54px"></span><span class="gh" style="width:44%;height:17px"></span></div>
    <div class="now now--ghost" aria-hidden="true"><p style="color:var(--night-text);font-size:14px">${t('station.free')}</p><div class="now__flaps">${flaps(' ')}${flaps(' ')}<span class="slash">/</span>${flaps(' ')}${flaps(' ')}</div></div></div>
    <div class="sec"><div class="sslip" aria-hidden="true"><div class="kinds"><p class="kinds__title">${t('station.chargers')}</p><ul class="rows" style="padding-inline:26px">${ghostRows(3)}</ul></div><div class="cost"><p style="font:italic 900 32px/1 var(--display)">${t('cost.title')}</p><p class="cost__blank">${t('station.loading')}</p></div></div></div></div>`;
} else if (state === 'missing') {
  $('#main').innerHTML = `<div class="pp wrap">${crumbs}<div class="sec" style="padding-top:28px">${blank(`<span role="heading" aria-level="1">${t('station.missingTitle')}</span>`, t('station.missingText'), `<a class="btn btn--signal" href="map.html?lang=${lang}">${t('station.missingGo')}</a>`)}</div></div>`;
} else if (state === 'error') {
  $('#main').innerHTML = `<div class="pp wrap">${crumbs}<div class="sec" style="padding-top:28px">${blank(`<span role="heading" aria-level="1">${t('station.failTitle')}</span>`, t('common.error'), `<button type="button" class="btn btn--ink">${t('common.retry')}</button>`, 'alert')}</div></div>`;
} else {
  page();
  const map = await createMap($('#map'), { bounds: [[s.lon - 0.012, s.lat - 0.008], [s.lon + 0.012, s.lat + 0.008]] });
  $('.where__map').insertAdjacentHTML('beforeend', groundNote(map.ground));
  map.show([s]);
  await map.idle();
}
done();
