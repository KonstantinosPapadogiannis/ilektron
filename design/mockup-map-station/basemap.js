// The map of the three pages: MapLibre on our own Greece extract (ADR 0003), drawn as the live slip
// draws it (apps/web/src/lib/map/basemap.ts), with this page's pins on top.
//   pmtiles serve data/tiles --port=8750 --cors='*'      (?tiles= overrides the TileJSON URL)
// Without tiles the pins still stand in their places on a plain ground, and the page says so.
import * as maplibregl from '../vendor/maplibre-gl.mjs';
import { layers, namedFlavor } from '../vendor/basemaps.mjs';
import { availability, esc, hasDc, kwText, lang, num, query, t, topKw } from './common.js';

const TILES = query.get('tiles') || 'http://127.0.0.1:8750/greece.json';
const ASSETS = new URL('../../apps/web/public/map/', import.meta.url).href;
const CLUSTER_PX = 62;
const APART_PX = 40; // two pins this far apart no longer cover each other
const MAX_ZOOM = 18;

async function groundStyle() {
  const plain = { version: 8, sources: {}, layers: [{ id: 'ground', type: 'background', paint: { 'background-color': '#eeeff0' } }] };
  if (query.get('ground') === 'none') return [plain, false];
  try {
    const r = await fetch(TILES, { signal: AbortSignal.timeout(4000) });
    if (!r.ok) throw new Error(r.status);
  } catch {
    return [plain, false];
  }
  return [{
    version: 8,
    glyphs: `${ASSETS}fonts/{fontstack}/{range}.pbf`,
    sprite: `${ASSETS}sprites/white`,
    sources: { protomaps: { type: 'vector', url: TILES } },
    layers: layers('protomaps', { ...namedFlavor('white'), water: '#d5e1e7' }, { lang }).filter((l) => l.id !== 'landcover'),
  }, true];
}

export function circle([lon, lat], km, steps = 96) {
  return Array.from({ length: steps + 1 }, (_, i) => {
    const a = (i / steps) * 2 * Math.PI;
    return [lon + (km / (111.32 * Math.cos((lat * Math.PI) / 180))) * Math.cos(a), lat + (km / 110.57) * Math.sin(a)];
  });
}
export const boundsOf = (pts) => [
  [Math.min(...pts.map((p) => p[0])), Math.min(...pts.map((p) => p[1]))],
  [Math.max(...pts.map((p) => p[0])), Math.max(...pts.map((p) => p[1]))],
];

/** A station's pin: its top kW, black for DC, white for AC, a yellow lamp on top while a charger is free. */
export function pinHtml(s) {
  const a = availability(s.chargers);
  const kw = topKw(s);
  const state = a.known ? t('map.pinFree', { n: num(a.free) }) : t(a.by.STALE ? 'status.STALE' : 'status.UNKNOWN');
  const el = document.createElement('button');
  el.type = 'button';
  el.className = `mp ${hasDc(s) ? 'mp--dc' : 'mp--ac'}${a.free ? ' is-free' : ''}`;
  el.dataset.pin = s.id;
  // Everything a pin does, its row in the list does too, so Tab does not walk through hundreds of pins.
  el.tabIndex = -1;
  el.setAttribute('aria-label', t('map.pin', { name: s.name, kw: kw ? kwText(kw) : t('station.noKw'), state }));
  el.innerHTML = `<span>${kw ? num(kw) : hasDc(s) ? 'DC' : 'AC'}</span>`;
  return el;
}
function clusterHtml(group) {
  const free = group.filter((s) => availability(s.chargers).free).length;
  const el = document.createElement('button');
  el.type = 'button';
  el.className = `mc${group.length >= 1000 ? ' mc--most' : group.length >= 100 ? ' mc--huge' : group.length >= 10 ? ' mc--big' : ''}`;
  el.tabIndex = -1;
  el.setAttribute('aria-label', t('map.cluster', { n: num(group.length), free: num(free) }));
  el.innerHTML = `<span>${num(group.length)}</span>`;
  return el;
}

/** Creates the map; resolves once it has drawn. `ground` is false when the tiles could not be reached. */
export async function createMap(container, { bounds, padding = 40, ring = null, origin = null, onSelect = () => {}, onSpot = () => {}, onMove = () => {} }) {
  const [style, ground] = await groundStyle();
  const map = new maplibregl.Map({
    container, style, bounds, fitBoundsOptions: { padding, maxZoom: 14 }, attributionControl: false, maxZoom: MAX_ZOOM,
    dragRotate: false, pitchWithRotate: false, cooperativeGestures: innerWidth <= 860, fadeDuration: 0,
    locale: { 'NavigationControl.ZoomIn': t('slip.mapZoomIn'), 'NavigationControl.ZoomOut': t('slip.mapZoomOut'), 'Map.Title': t('slip.mapKeys') },
  });
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
  map.getCanvas().removeAttribute('role');
  await new Promise((resolve) => map.once('load', resolve));

  if (ring) {
    map.addSource('radius', { type: 'geojson', data: { type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [circle(ring.center, ring.km)] } } });
    map.addLayer({ id: 'radius-fill', type: 'fill', source: 'radius', paint: { 'fill-color': '#000', 'fill-opacity': 0.03 } });
    map.addLayer({ id: 'radius-line', type: 'line', source: 'radius', paint: { 'line-color': '#000', 'line-width': 1.5, 'line-dasharray': [3, 2.5] } });
  }
  let originMark = null;
  const setOrigin = (at) => {
    originMark?.remove();
    originMark = null;
    if (!at) return;
    const el = document.createElement('div');
    el.innerHTML = '<span class="pin pin--origin"></span>';
    el.setAttribute('aria-hidden', 'true');
    originMark = new maplibregl.Marker({ element: el }).setLngLat(at).addTo(map);
  };
  setOrigin(origin);

  let stations = [];
  let markers = [];
  let active = null;
  // Groups are made once per half zoom level over all the stations, in the map's own pixels, so they
  // hold still while the map is dragged. The app will use supercluster (plan §Φ5).
  let groups = new Map();
  const pixel = (s, scale) => [((s.lon + 180) / 360) * scale, (0.5 - Math.asinh(Math.tan((s.lat * Math.PI) / 180)) / (2 * Math.PI)) * scale];
  function groupsAt(zoom) {
    const step = Math.round(zoom * 2) / 2;
    if (groups.has(step)) return groups.get(step);
    const scale = 512 * 2 ** step;
    const px = step >= MAX_ZOOM - 1 ? APART_PX : CLUSTER_PX;
    const cells = new Map();
    const out = [];
    for (const s of stations) {
      const [x, y] = pixel(s, scale);
      const [cx, cy] = [Math.floor(x / px), Math.floor(y / px)];
      let near = null;
      if (s.id !== active) for (let i = cx - 1; i <= cx + 1 && !near; i++) for (let j = cy - 1; j <= cy + 1 && !near; j++) near = cells.get(`${i},${j}`)?.find((g) => Math.hypot(g.x - x, g.y - y) < px);
      if (near) { near.list.push(s); continue; }
      const g = { x, y, scale, list: [s] };
      out.push(g);
      if (s.id !== active) cells.set(`${cx},${cy}`, [...(cells.get(`${cx},${cy}`) || []), g]);
    }
    const merged = step >= MAX_ZOOM - 1 ? out : settle(out);
    groups.set(step, merged);
    return merged;
  }
  // A group is drawn in the middle of its stations, which can bring two of them onto each other: the
  // bigger one takes the smaller in, so no number is ever hidden behind another.
  const half = (n) => (n >= 1000 ? 31 : n >= 100 ? 26 : n >= 10 ? 21 : n > 1 ? 17 : 19);
  // A pin stands on its place, so what one sees of it is 20 px higher.
  const middle = (g) => [g.sx / g.n, g.sy / g.n - (g.n === 1 ? 20 : 0)];
  function settle(list) {
    const all = list.map((g) => ({ ...g, solo: g.list[0].id === active }));
    for (const g of all) { g.n = g.list.length; g.sx = 0; g.sy = 0; }
    const scale = all.length ? all[0].scale : 0;
    for (const g of all) for (const s of g.list) { const [x, y] = pixel(s, scale); g.sx += x; g.sy += y; }
    let live = all.sort((a, b) => b.n - a.n);
    for (let again = true; again;) {
      again = false;
      const cells = new Map();
      const kept = [];
      for (const g of live) {
        const [x, y] = middle(g);
        const [cx, cy] = [Math.floor(x / 52), Math.floor(y / 52)];
        let big = null;
        if (!g.solo) for (let i = cx - 1; i <= cx + 1 && !big; i++) for (let j = cy - 1; j <= cy + 1 && !big; j++) big = cells.get(`${i},${j}`)?.find((o) => { const [ox, oy] = middle(o); return Math.hypot(ox - x, oy - y) < half(o.n) + half(g.n); });
        if (big) { big.list = big.list.concat(g.list); big.n += g.n; big.sx += g.sx; big.sy += g.sy; again = true; continue; }
        kept.push(g);
        if (!g.solo) cells.set(`${cx},${cy}`, [...(cells.get(`${cx},${cy}`) || []), g]);
      }
      live = kept.sort((a, b) => b.n - a.n);
    }
    return live;
  }
  const draw = () => {
    markers.forEach((m) => m.remove());
    markers = [];
    const { width, height } = container.getBoundingClientRect();
    for (const { list } of groupsAt(map.getZoom())) {
      const one = list.length === 1;
      const at = one ? [list[0].lon, list[0].lat] : [list.reduce((n, s) => n + s.lon, 0) / list.length, list.reduce((n, s) => n + s.lat, 0) / list.length];
      const p = map.project(at);
      if (p.x < -60 || p.y < -60 || p.x > width + 60 || p.y > height + 60) continue;
      const el = one ? pinHtml(list[0]) : clusterHtml(list);
      if (one && list[0].id === active) el.classList.add('is-active');
      el.addEventListener('click', () => {
        if (one) { onSelect(list[0].id); return; }
        const spots = list.map((s) => pixel(s, 512 * 2 ** MAX_ZOOM));
        const wide = Math.max(...spots.map((a) => Math.hypot(a[0] - spots[0][0], a[1] - spots[0][1])));
        // Stations that no zoom can part are listed instead.
        if (wide < APART_PX) onSpot(list);
        else map.fitBounds(boundsOf(list.map((s) => [s.lon, s.lat])), { padding: 90, maxZoom: MAX_ZOOM });
      });
      // MapLibre positions the wrapper; a pin's stem ends exactly on the station's coordinates.
      const holder = document.createElement('div');
      holder.append(el);
      markers.push(new maplibregl.Marker({ element: holder, anchor: one ? 'bottom' : 'center' }).setLngLat(at).addTo(map));
    }
  };
  map.on('moveend', () => { draw(); onMove(); });

  return {
    map, ground, groupsAt,
    origin: setOrigin,
    show(list) { stations = list; groups = new Map(); draw(); },
    select(id, { center = true } = {}) {
      if (active !== id) groups = new Map();
      active = id;
      draw();
      const s = stations.find((x) => x.id === id);
      // On a phone the card covers the lower half, so the pin goes to the middle of what is left.
      if (s && center) map.easeTo({ center: [s.lon, s.lat], zoom: Math.max(map.getZoom(), 15), offset: [0, innerWidth <= 860 ? -130 : 0], duration: 0 });
    },
    hover(id) { for (const el of container.querySelectorAll('[data-pin]')) el.classList.toggle('is-hover', el.dataset.pin === id); },
    inView: (s) => map.getBounds().contains([s.lon, s.lat]),
    idle: () => (map.loaded() ? Promise.resolve() : new Promise((r) => map.once('idle', r))),
  };
}
export const groundNote = (ok) => (ok ? '' : `<p class="ground">${esc(t('map.noGround'))}</p>`);
