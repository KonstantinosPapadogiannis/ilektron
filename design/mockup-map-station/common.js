// What the three pages share: language, formats, the reading of the API's answers, the station row
// and the shell. Fixtures under fixtures/ are the API's own answers (design/tools/capture-map-station.py).
import { COPY } from './copy.js';

const params = new URLSearchParams(location.search);
export const query = params;
export const lang = params.get('lang') === 'en' ? 'en' : 'el';
export const TZ = 'Europe/Athens';
const locale = lang === 'el' ? 'el-GR' : 'en-GB';
document.documentElement.lang = lang;

export function t(key, vars = {}) {
  const entry = COPY[key];
  if (!entry) throw new Error(`no copy for ${key}`);
  return entry[lang === 'el' ? 0 : 1].replace(/\{\{(\w+)\}\}/g, (_, k) => {
    if (vars[k] === undefined) throw new Error(`${key} needs ${k}`);
    return vars[k];
  });
}
export const tn = (key, n, vars = {}) => t(`${key}_${n === 1 ? 'one' : 'other'}`, { n: num(n), ...vars });
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
export const num = (n, digits = 0) => new Intl.NumberFormat(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(n);
const money = (n) => num(n, 2);
export const kwText = (kw) => `${num(Number(kw), Number(kw) % 1 ? 1 : 0)} kW`;

export async function fixture(name) {
  const r = await fetch(`fixtures/${name}.json`);
  if (!r.ok) throw new Error(`fixtures/${name}.json: ${r.status}`);
  return r.json();
}
/** Every published station, folded with its tariffs: all.json.gz of the capture tool, unpacked here. */
export async function country() {
  const r = await fetch('fixtures/all.json.gz');
  if (!r.ok) throw new Error(`fixtures/all.json.gz: ${r.status}`);
  // A server may already have unpacked it (Content-Encoding: gzip); the bytes tell.
  const bytes = new Uint8Array(await r.arrayBuffer());
  const text = bytes[0] === 0x1f ? new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))) : new Response(bytes);
  const { pages, tariffs, links, open_247 } = await text.json();
  const open = new Set(open_247);
  return pages.flatMap((p) => p.body.items).map((s) => ({
    ...readStation(s, (links[s.id] || []).map(([connector_id, id]) => ({ ...tariffs[id], connector_id }))), extra: { twentyfourseven: open.has(s.id) },
  }));
}
export const META = await fixture('meta');
/** Stations whose position or address was checked by hand and found wrong (ADR 0033): the API's `doubt`. */
export const DOUBTS = (await fixture('position-doubts')).stations;
/** The note under a doubtful station's name. A wrong point weighs more than a wrong address, and looks it. */
export const doubtNote = (s) => {
  const d = DOUBTS[s.id];
  if (!d) return '';
  return d.kind === 'address' ? `<p class="sr__doubt sr__doubt--address">${t('station.doubtAddress')}</p>` : `<p class="sr__doubt">${t('station.doubt')}</p>`;
};
export const NOT_IN_API = await fixture('not-in-api');
const NOW = new Date(META.now);

// ---------- Time ----------
const day = (d) => new Intl.DateTimeFormat('en-CA', { timeZone: TZ, dateStyle: 'short' }).format(d);
const clock = (d) => new Intl.DateTimeFormat(locale, { timeZone: TZ, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(d);
/** «13:15» today, «12/12» this year, «5/10/2024» before: as much as an age needs. */
export function when(iso) {
  const d = new Date(iso);
  if (day(d) === day(NOW)) return clock(d);
  const sameYear = day(d).slice(0, 4) === day(NOW).slice(0, 4);
  return new Intl.DateTimeFormat(locale, { timeZone: TZ, day: 'numeric', month: lang === 'el' ? 'numeric' : 'short', ...(sameYear ? {} : { year: 'numeric' }) }).format(d);
}
export const stamp = (iso) => `${new Intl.DateTimeFormat(locale, { timeZone: TZ, dateStyle: 'long' }).format(new Date(iso))}, ${clock(new Date(iso))}`;

/** Mon–Sun hours as groups of days that keep the same hours: the rule of apps/web/src/lib/hours.ts. */
export function weekGroups(regular) {
  const names = Array.from({ length: 7 }, (_, i) => new Intl.DateTimeFormat(locale, { weekday: 'short', timeZone: 'UTC' }).format(Date.UTC(2024, 0, 1 + i)));
  const byDay = new Map();
  // A day that opens and closes at the same minute says nothing (domain/ranking/hours.py calls it unclear).
  for (const h of regular) byDay.set(h.weekday, [...(byDay.get(h.weekday) || []), h.period_begin === h.period_end ? t('station.hoursNone') : `${h.period_begin}–${h.period_end}`].sort());
  const runs = [];
  for (let d = 1; d <= 7; d++) {
    const hours = byDay.get(d);
    if (!hours) continue;
    const last = runs.at(-1);
    if (last && last.to === d - 1 && last.hours.join() === hours.join()) last.to = d;
    else runs.push({ from: d, to: d, hours });
  }
  return runs.map((r) => [r.from === 1 && r.to === 7 ? t('station.everyDay') : r.to > r.from ? `${names[r.from - 1]}–${names[r.to - 1]}` : names[r.from - 1], r.hours.join(', ')]);
}

// ---------- Networks ----------
// NET_LOGOS of apps/web/src/lib/logos.ts, with its exact-name rule.
const LOGOS = {
  nrg: ['nrg.svg', ['nrg incharge']], deiblue: ['deiblue.svg', ['DEI Blue', 'ΔΕΗ blue'], 1], chargespot: ['chargespot.svg', ['Chargespot']],
  joltie: ['joltie.svg', ['Joltie']], eko: ['eko.png', ['EKO Charge&Go', 'ΕΚΟ']], blink: ['blink.svg', ['Blink', 'Blink Charging'], 1],
  evloader: ['evloader.png', ['EV Loader']], lidl: ['lidl.svg', ['Lidl', 'Lidl Hellas']], electrip: ['electrip.svg', ['electrip'], 1],
  evziiin: ['evziiin.png', ['EVziiin'], 1], fortizo: ['fortizo.webp', ['Fortizo']], chargeplus: ['chargeplus.png', ['ChargePlus', 'Charge Plus']],
};
const compact = (s) => String(s || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
export const netSlug = (brand) => compact(brand) || 'none';
export function netMark(brand) {
  if (!brand) return '';
  const hit = Object.entries(LOGOS).find(([slug, [, names]]) => [slug, ...names].some((n) => compact(n) === compact(brand)))?.[1];
  return hit
    ? `<img src="../mockup-approved/logos/networks/${hit[0]}" alt="${esc(brand)}"${hit[2] ? ' class="is-light"' : ''}>`
    : `<span class="net-name">${esc(brand)}</span>`;
}

// ---------- Reading a station ----------
const PLUGS = { IEC_62196_T2: 'Type 2', IEC_62196_T2_COMBO: 'CCS2', CHADEMO: 'CHAdeMO', DOMESTIC_F: 'Schuko' };
export const plugName = (standard) => PLUGS[standard] || standard;
export const PLUG_ORDER = Object.keys(PLUGS);

/**
 * What a connector costs, from its tariffs. Prices per kWh carry VAT when the operator states a rate.
 * OCPI 2.2.1 defines TIME and PARKING_TIME prices per hour (mod_tariffs, TariffDimensionType).
 */
export function priceOf(tariffs) {
  const parts = tariffs.flatMap((x) => x.elements.flatMap((e) => e.price_components.map((c) => ({ ...c, tariff: x.tariff_id }))));
  const read = (type) => parts.filter((c) => c.type === type).map((c) => ({
    net: Number(c.price), vat: c.vat === null ? null : Number(c.vat), gross: Number(c.price) * (1 + Number(c.vat ?? 0) / 100), tariff: c.tariff,
  }));
  const energy = read('ENERGY').sort((a, b) => a.gross - b.gross);
  const paid = (type) => read(type).filter((c) => c.net > 0);
  return {
    energy, time: paid('TIME'), start: paid('FLAT'), idle: read('PARKING_TIME'),
    lists: new Set(energy.map((c) => c.tariff)).size,
    known: energy.length > 0 || paid('TIME').length > 0,
    vatKnown: energy.length > 0 && energy.every((c) => c.vat !== null),
  };
}

/** The API's station with its tariffs folded in: chargers, their connectors and a price for each. */
export function readStation(s, tariffs) {
  const byConnector = new Map();
  for (const x of tariffs || []) byConnector.set(x.connector_id, [...(byConnector.get(x.connector_id) || []), x]);
  const chargers = s.evses.filter((e) => e.effective_status !== 'REMOVED').map((e, i) => ({
    ...e, n: i + 1,
    connectors: e.connectors.map((c) => ({ ...c, kw: c.kw === null ? null : Number(c.kw), price: priceOf(byConnector.get(c.id) || []), lists: (byConnector.get(c.id) || []).map((x) => x.tariff_id) })),
  }));
  return { ...s, name: s.name || t('slip.stationFallback'), lon: Number(s.lon), lat: Number(s.lat), chargers, extra: NOT_IN_API[s.id] || {} };
}
export const connectorsOf = (s) => s.chargers.flatMap((e) => e.connectors);
export const isFree = (e) => e.effective_status === 'AVAILABLE';
export const topKw = (s) => Math.max(0, ...connectorsOf(s).map((c) => c.kw || 0));
export const hasDc = (s) => connectorsOf(s).some((c) => c.power_type === 'DC');

/** Free out of all, how the rest stand, and the newest moment any of them changed. */
export function availability(chargers) {
  const by = {};
  for (const e of chargers) { const k = e.stale ? 'STALE' : e.effective_status; by[k] = (by[k] || 0) + 1; }
  const newest = chargers.map((e) => e.last_updated).filter(Boolean).sort().at(-1);
  const known = chargers.length - (by.STALE || 0) - (by.UNKNOWN || 0);
  return { free: by.AVAILABLE || 0, total: chargers.length, known, by, newest };
}

/** Chargers of the same plug, power and price lists, strongest first: the rows of the station page. */
export function kindsOf(s) {
  const kinds = new Map();
  for (const e of s.chargers) for (const c of e.connectors) {
    const key = [c.standard, c.power_type, c.kw, ...new Set([...c.lists].sort((a, b) => a - b))].join('|');
    if (!kinds.has(key)) kinds.set(key, { ...c, chargers: [] });
    kinds.get(key).chargers.push(e);
  }
  return [...kinds.values()].sort((a, b) => (b.kw || 0) - (a.kw || 0) || PLUG_ORDER.indexOf(a.standard) - PLUG_ORDER.indexOf(b.standard));
}

export function km(a, b) {
  const rad = Math.PI / 180;
  const h = Math.sin(((b.lat - a.lat) * rad) / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(((b.lon - a.lon) * rad) / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(h));
}

/** «340 μ.» under a kilometre, «2,6 χλμ.» above. */
export const far = (d) => (d < 0.95 ? t('distance.m', { m: num(Math.max(10, Math.round(d * 100) * 10)) }) : t('distance.km', { km: num(d, 1) }));

// ---------- Words for prices and status ----------
/** A connector's price in words: { main, vat, detail }. */
export function priceWords(price) {
  if (!price.known) return null;
  const extra = [
    ...(price.energy.length ? [] : price.time.slice(0, 1).map((c) => t('price.hour', { price: money(c.gross) }))),
    ...price.start.slice(0, 1).map((c) => t('price.start', { price: money(c.gross) })),
  ];
  const e = price.energy;
  const [min, max] = [e[0]?.gross, e.at(-1)?.gross].map((x) => (x === undefined ? '' : money(x)));
  const main = [...(e.length ? [min === max ? t('price.kwh', { price: min }) : t('price.kwhRange', { min, max })] : []), ...extra].join(' + ');
  const nets = [...new Map(e.filter((c) => c.vat !== null).map((c) => [`${c.net}|${c.vat}`, c])).values()];
  const vatKnown = e.length ? price.vatKnown : [...price.time, ...price.start].every((c) => c.vat !== null);
  return {
    main, vat: vatKnown ? t('price.withVat') : t('price.vatUnknown'),
    detail: vatKnown ? nets.map((c) => t('price.net', { price: num(c.net, Math.max(2, String(c.net).split('.')[1]?.length || 0)), vat: num(c.vat) })) : [],
  };
}
/** One price for a row: the lowest with VAT, else the lowest there is. */
export function rowPrice(connectors) {
  const known = connectors.filter((c) => c.price.energy.length);
  const pool = known.some((c) => c.price.vatKnown) ? known.filter((c) => c.price.vatKnown) : known;
  const all = pool.flatMap((c) => c.price.energy.map((e) => money(e.gross)));
  if (all.length) {
    const low = all.reduce((a, b) => (Number(a.replace(',', '.')) <= Number(b.replace(',', '.')) ? a : b));
    return `${t(new Set(all).size > 1 ? 'price.kwhFrom' : 'price.kwh', { price: low })} ${pool[0].price.vatKnown ? t('price.withVat') : `(${t('price.vatUnknown')})`}`;
  }
  const other = connectors.map((c) => priceWords(c.price)).find(Boolean);
  return other ? `${other.main} (${other.vat})` : null;
}
export const lowestGross = (s) => Math.min(Infinity, ...connectorsOf(s).filter((c) => c.price.vatKnown).flatMap((c) => c.price.energy.map((e) => e.gross)));

export const mark = (status) => `<i class="st st--${status.toLowerCase()}" aria-hidden="true"></i>`;
export const statusKey = (e) => (e.stale ? 'STALE' : e.effective_status);
export const ageOf = (e) => (e.last_updated ? t(e.stale || e.effective_status === 'UNKNOWN' ? 'status.last' : 'status.since', { when: when(e.last_updated) }) : '');

/** The figure of a row: «11/14», on yellow while anything is free; a dashed blank when nobody knows. */
export function freeFigure(chargers, { matching = false, brief = false } = {}) {
  const a = availability(chargers);
  if (!a.known) {
    const key = a.by.STALE ? 'status.STALE' : 'status.UNKNOWN';
    return `<p class="fig fig--none"><b aria-hidden="true">?</b><span${brief ? ' class="sr-only"' : ''}>${t(key)}</span>${a.newest && !brief ? `<span>${t('status.lastShort', { when: when(a.newest) })}</span>` : ''}</p>`;
  }
  return `<p class="fig${a.free ? ' is-free' : ''}"><b aria-hidden="true"><em>${num(a.free)}</em>/${num(a.total)}</b><span class="sr-only">${t('status.freeOf', { free: num(a.free), total: num(a.total) })} </span><span>${a.total === 1 && !a.free ? t(`status.${statusKey(chargers[0])}`) : t(`status.free_${a.total === 1 ? 'one' : 'other'}`)}</span>${matching ? `<span>${t('status.matching')}</span>` : ''}<span>${t(a.total === 1 ? 'status.since' : 'status.updated', { when: when(a.newest) })}</span></p>`;
}

// ---------- The station row, one for all three pages ----------
export const tagsOf = (connectors) => {
  const seen = new Map();
  for (const c of [...connectors].sort((a, b) => (b.kw || 0) - (a.kw || 0))) {
    const label = `${plugName(c.standard)}${c.power_type === 'DC' ? ' DC' : ''}${c.kw ? ` ${kwText(c.kw)}` : ''}`;
    if (!seen.has(label)) seen.set(label, c.power_type === 'DC');
  }
  return [...seen].map(([label, dc]) => `<span class="tag${dc ? ' tag--dc' : ''}">${esc(label)}</span>`).join('');
};
/** «Ριζάρη 4, Αθήνα 106 75»: the registry's address, with the city only when it is not in it already. */
export function addressOf(s) {
  const [address, city] = [s.address, s.city].map((x) => String(x || '').trim().replace(/\s+/g, ' '));
  return compact(address).includes(compact(city)) ? [address || city] : [address, city].filter(Boolean);
}
export const stationHref = (s) => `station.html?id=${encodeURIComponent(s.id)}&lang=${lang}`;
export const directionsHref = (s) => `https://www.google.com/maps/dir/?api=1&destination=${s.lat},${s.lon}`;
export const directions = (s) => `<a href="${directionsHref(s)}" aria-label="${esc(t('slip.directionsLabel', { name: s.name }))}">${t('slip.directions')}</a>`;

export function stationRow(s, { distance, showButton = false, match = null, level = 'h3' } = {}) {
  const chargers = match || s.chargers;
  const connectors = match ? match.flatMap((e) => e.matched) : connectorsOf(s);
  const price = rowPrice(connectors);
  const place = [s.city, distance].filter(Boolean).map(esc).join(', ');
  return `<li class="sr" data-station="${esc(s.id)}">
    <div class="sr__net">${netMark(s.brand)}</div>
    <div class="sr__info">
      <${level} class="sr__name"><a href="${esc(stationHref(s))}">${esc(s.name)}</a></${level}>
      <p class="sr__meta">${place}</p>
      <p class="tags">${tagsOf(connectors)}${s.extra.twentyfourseven ? `<span class="tag">${t('slip.open247')}</span>` : ''}</p>
      ${doubtNote(s)}
      <p class="sr__price${price ? '' : ' is-none'}">${price || t('price.none')}</p>
      <p class="sr__do">${directions(s)}${showButton ? `<button type="button" class="linkish" data-show="${esc(s.id)}" aria-label="${esc(t('map.showLabel', { name: s.name }))}">${t('map.show')}</button>` : ''}</p>
    </div>
    ${freeFigure(chargers, { matching: !!match && match.length < s.chargers.length })}
  </li>`;
}
export const ghostRows = (n) => Array.from({ length: n }, () => '<li class="sr sr--ghost" aria-hidden="true"><span class="gh gh--net"></span><span class="gh__lines"><span class="gh gh--name"></span><span class="gh gh--meta"></span><span class="gh gh--tags"></span></span><span class="gh gh--fig"></span></li>').join('');

/** A blank that says what happened and what to do: the empty and failed states. */
export const blank = (title, text, actions = '', role = 'status') => `<div class="blank" role="${role}"><p class="blank__title">${title}</p>${text ? `<p>${text}</p>` : ''}${actions ? `<div class="blank__do">${actions}</div>` : ''}</div>`;

// ---------- Shell ----------
const withParams = (changes) => {
  const p = new URLSearchParams(location.search);
  for (const [k, v] of Object.entries(changes)) (v === null ? p.delete(k) : p.set(k, v));
  return `?${p}`;
};
export function shell({ page, states, state, note }) {
  const links = states.map(([key, label, extra = {}]) => `<a href="${esc(withParams({ state: key, id: null, ...extra }))}"${key === state ? ' aria-current="page"' : ''}>${label}</a>`).join('');
  const pages = [['map.html', '/map'], ['station.html', '/stations/:id'], ['point.html', '/handover/:point']];
  document.getElementById('shell-top').outerHTML = `
  <aside class="mock" aria-label="Στοιχεία του mockup"><div class="mock__inner wrap">
    <p class="mock__title">Mockup Φ5-T1</p>
    <nav class="mock__switch" aria-label="Σελίδα">${pages.map(([f, p]) => `<a href="${f}?lang=${lang}"${f === page ? ' aria-current="page"' : ''}>${p}</a>`).join('')}</nav>
    <nav class="mock__switch" aria-label="Κατάσταση">${links}</nav>
    <p class="mock__data">${note}</p>
  </div></aside>
  <header class="top"><div class="top__inner wrap">
    <a class="mark" href="#" aria-label="${t('header.markLabel')}"><span class="mark__i">i</span>lektron</a>
    <nav class="nav" aria-label="${t('header.navLabel')}">
      <a class="nav__map" href="map.html?lang=${lang}"${page === 'map.html' ? ' aria-current="page"' : ''}>${t('nav.map')}</a>
      ${['plan', 'points', 'fleet', 'networks', 'drivers'].map((k) => `<a href="#">${t(`nav.${k}`)}</a>`).join('')}
    </nav>
    <div class="top__end">
      <div class="lang" role="group" aria-label="${t('header.langLabel')}">${['el', 'en'].map((l) => `<a href="${esc(withParams({ lang: l }))}" lang="${l}"${l === lang ? ' aria-current="true"' : ''}>${l.toUpperCase()}</a>`).join('')}</div>
      <a class="btn btn--ink" href="#">${t('header.cta')}</a>
    </div>
  </div></header>`;
  document.getElementById('shell-foot').outerHTML = `
  <footer class="foot"><div class="wrap">
    <nav class="foot__nav foot__nav--mock" aria-label="${t('footer.navLabel')}">
      <div><h2>${t('footer.product')}</h2><a href="map.html?lang=${lang}">${t('nav.map')}</a>${['plan', 'points', 'fleet', 'networks'].map((k) => `<a href="#">${t(`nav.${k}`)}</a>`).join('')}</div>
      <div><h2>${t('footer.data')}</h2><a href="https://electrokinisi.yme.gov.gr/public/HelpMyfah/PublicData/">${t('footer.myfah')}</a><a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a><a href="https://protomaps.com">Protomaps</a><a href="https://api.met.no/doc/License">${t('footer.weather')}</a></div>
    </nav>
    <div class="foot__legal"><p>${t('footer.dataLegal')}</p><p>${t('footer.live')}</p></div>
  </div></footer>`;
}
export const done = () => { document.documentElement.dataset.ready = '1'; };
