// The slip map on our own Greece extract (ADR 0003): MapLibre + the Protomaps style, no landcover.
// Tiles come from `pmtiles serve data/tiles --port=8750 --cors='*'`; ?tiles= overrides the TileJSON URL.
import * as maplibregl from '../vendor/maplibre-gl.mjs';
import { layers, namedFlavor } from '../vendor/basemaps.mjs';

const params = new URLSearchParams(location.search);
const state = document.documentElement.dataset.state;
const tiles = params.get('tiles') || 'http://127.0.0.1:8750/greece.json';
const flavor = params.get('flavor') || 'white';

// The handover point and radius of the reference slip, used here only to draw the "plan" state.
const ORIGIN = [23.9445, 37.9364];
const RADIUS_KM = 15;

function ring([lon, lat], km, steps = 96) {
  const coords = [];
  for (let i = 0; i <= steps; i++) {
    const a = (i / steps) * 2 * Math.PI;
    coords.push([lon + (km / (111.32 * Math.cos((lat * Math.PI) / 180))) * Math.cos(a), lat + (km / 110.57) * Math.sin(a)]);
  }
  return coords;
}

const style = {
  version: 8,
  glyphs: 'https://protomaps.github.io/basemaps-assets/fonts/{fontstack}/{range}.pbf',
  sprite: `https://protomaps.github.io/basemaps-assets/sprites/v4/${flavor}`,
  sources: { protomaps: { type: 'vector', url: tiles } },
  // White keeps ink pins and yellow marks the loudest things on the map; the sea gets a pale tint.
  layers: layers('protomaps', { ...namedFlavor(flavor), water: '#d5e1e7' }, { lang: 'el' }).filter((l) => l.id !== 'landcover'),
};

const circle = ring(ORIGIN, RADIUS_KM);
const lons = circle.map((c) => c[0]);
const lats = circle.map((c) => c[1]);
const view = state === 'plan'
  ? [[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]]
  : [[23.55, 37.78], [24.12, 38.12]]; // Attica: the default camera before any point is known

const map = new maplibregl.Map({
  container: 'map',
  style,
  bounds: view,
  fitBoundsOptions: { padding: 28 },
  attributionControl: false,
  dragRotate: false,
  pitchWithRotate: false,
});
map.touchZoomRotate.disableRotation();

map.on('load', () => {
  if (state === 'plan') {
    map.addSource('radius', { type: 'geojson', data: { type: 'Feature', geometry: { type: 'Polygon', coordinates: [circle] } } });
    map.addLayer({ id: 'radius-fill', type: 'fill', source: 'radius', paint: { 'fill-color': '#000', 'fill-opacity': 0.035 } });
    map.addLayer({ id: 'radius-line', type: 'line', source: 'radius', paint: { 'line-color': '#000', 'line-width': 1.5, 'line-dasharray': [3, 2.5] } });
    const origin = document.createElement('div');
    origin.className = 'origin';
    origin.setAttribute('aria-hidden', 'true');
    new maplibregl.Marker({ element: origin }).setLngLat(ORIGIN).addTo(map);
    const label = document.createElement('div');
    label.className = 'ring-label';
    label.textContent = `${RADIUS_KM} χλμ.`;
    const north = circle[Math.round(circle.length / 4)];
    new maplibregl.Marker({ element: label, anchor: 'center' }).setLngLat(north).addTo(map);
  }
  document.documentElement.dataset.mapReady = '1';
});
map.on('idle', () => { document.documentElement.dataset.mapIdle = '1'; });
