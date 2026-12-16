/**
 * The slip's basemap: MapLibre on our own Greece extract (ADR 0003), drawn with the Protomaps
 * `white` flavour. Tiles, glyphs and sprites all come from this origin; nothing loads from a
 * third-party host. Loaded with import() so the home page does not wait for MapLibre.
 */
import "maplibre-gl/dist/maplibre-gl.css";

import { layers, namedFlavor } from "@protomaps/basemaps";
import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { PMTiles, Protocol } from "pmtiles";

/** [lon, lat], the order MapLibre and GeoJSON use. */
export type LonLat = [number, number];
type Bounds = [LonLat, LonLat];

/** Served by Caddy from data/tiles (`make tiles`). */
const TILES_PATH = "/tiles/greece.pmtiles";
const SOURCE = "protomaps";
const FLAVOR = "white";
/** Attica: the camera before any point is known. */
const ATTICA: Bounds = [
  [23.55, 37.78],
  [24.12, 38.12],
];
const LOAD_TIMEOUT_MS = 20_000;

/** The interface strings MapLibre shows, in the page's language. */
export interface BasemapText {
  title: string;
  zoomIn: string;
  zoomOut: string;
  scrollWindows: string;
  scrollMac: string;
  touch: string;
}

export interface Basemap {
  /** Puts `element` on the map at `at`; the returned function takes it off. */
  place(element: HTMLElement, at: LonLat): () => void;
  /** Draws a dashed ring of `km` around `center` and returns its northernmost point. */
  ring(center: LonLat, km: number): LonLat;
  clearRing(): void;
  /** Frames the points, or a ring around the first one when it is alone; Attica when empty. */
  frame(points: readonly LonLat[], ringKm?: number): void;
  remove(): void;
}

let protocol: Protocol | undefined;

/** A polygon approximating a circle of `km` around `center`, good enough at Greek latitudes. */
function circle([lon, lat]: LonLat, km: number, steps = 96): LonLat[] {
  const dLon = km / (111.32 * Math.cos((lat * Math.PI) / 180));
  const dLat = km / 110.57;
  return Array.from({ length: steps + 1 }, (_, i) => {
    const a = (i / steps) * 2 * Math.PI;
    return [lon + dLon * Math.cos(a), lat + dLat * Math.sin(a)];
  });
}

function boundsOf(points: readonly LonLat[]): Bounds {
  const lons = points.map((p) => p[0]);
  const lats = points.map((p) => p[1]);
  return [
    [Math.min(...lons), Math.min(...lats)],
    [Math.max(...lons), Math.max(...lats)],
  ];
}

function style(tilesUrl: string, lang: "el" | "en"): maplibregl.StyleSpecification {
  return {
    version: 8,
    // MapLibre resolves these in its worker, so they must be absolute.
    glyphs: `${location.origin}/map/fonts/{fontstack}/{range}.pbf`,
    sprite: `${location.origin}/map/sprites/${FLAVOR}`,
    sources: { [SOURCE]: { type: "vector", url: `pmtiles://${tilesUrl}` } },
    // White keeps the ink pins and the yellow origin the loudest things on the map; the sea gets a
    // pale tint. Landcover is ESA WorldCover (CC BY), not OSM, so it is left out.
    layers: layers(SOURCE, { ...namedFlavor(FLAVOR), water: "#d5e1e7" }, { lang }).filter(
      (layer) => layer.id !== "landcover",
    ),
  };
}

/**
 * Creates the map in `container` and resolves once it has drawn, or rejects when the tiles are
 * not served or WebGL is missing, so the caller can fall back to the plain pin plot.
 */
export async function createBasemap(container: HTMLElement, lang: "el" | "en", text: BasemapText): Promise<Basemap> {
  if (!protocol) {
    maplibregl.setWorkerUrl(workerUrl);
    protocol = new Protocol();
    maplibregl.addProtocol("pmtiles", protocol.tile);
  }
  const tilesUrl = `${location.origin}${TILES_PATH}`;
  const archive = new PMTiles(tilesUrl);
  // Fails fast when Caddy does not serve the extract (e.g. Vite opened directly on :5273).
  const header = await archive.getHeader();
  protocol.add(archive);

  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const map = new maplibregl.Map({
    container,
    style: style(tilesUrl, lang),
    bounds: ATTICA,
    fitBoundsOptions: { padding: 28 },
    maxBounds: [
      [header.minLon - 1, header.minLat - 1],
      [header.maxLon + 1, header.maxLat + 1],
    ],
    minZoom: 5,
    maxZoom: header.maxZoom + 2,
    attributionControl: false,
    dragRotate: false,
    pitchWithRotate: false,
    // The map sits in a scrolling page: wheel and one-finger drags scroll the page, not the map.
    cooperativeGestures: true,
    locale: {
      "Map.Title": text.title,
      "NavigationControl.ZoomIn": text.zoomIn,
      "NavigationControl.ZoomOut": text.zoomOut,
      "CooperativeGesturesHandler.WindowsHelpText": text.scrollWindows,
      "CooperativeGesturesHandler.MacHelpText": text.scrollMac,
      "CooperativeGesturesHandler.MobileHelpText": text.touch,
    },
  });
  map.touchZoomRotate.disableRotation();
  map.keyboard.disableRotation();
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
  // The slip's map is already a labelled region; the canvas only explains the keys.
  map.getCanvas().removeAttribute("role");

  try {
    await new Promise<void>((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error("The basemap did not load in time.")), LOAD_TIMEOUT_MS);
      map.once("load", () => {
        clearTimeout(timer);
        resolve();
      });
    });
  } catch (error) {
    map.remove();
    throw error;
  }

  const camera = { padding: 48, maxZoom: 14, duration: reduceMotion ? 0 : 600 };

  return {
    place(element, at) {
      const marker = new maplibregl.Marker({ element, anchor: "center" }).setLngLat(at).addTo(map);
      return () => marker.remove();
    },
    ring(center, km) {
      const coords = circle(center, km);
      const data = { type: "Feature" as const, properties: {}, geometry: { type: "Polygon" as const, coordinates: [coords] } };
      const source = map.getSource<maplibregl.GeoJSONSource>("radius");
      if (source) source.setData(data);
      else {
        map.addSource("radius", { type: "geojson", data });
        map.addLayer({ id: "radius-fill", type: "fill", source: "radius", paint: { "fill-color": "#000", "fill-opacity": 0.035 } });
        map.addLayer({
          id: "radius-line",
          type: "line",
          source: "radius",
          paint: { "line-color": "#000", "line-width": 1.5, "line-dasharray": [3, 2.5] },
        });
      }
      return coords[Math.round(coords.length / 4)]!;
    },
    clearRing() {
      if (!map.getSource("radius")) return;
      map.removeLayer("radius-line");
      map.removeLayer("radius-fill");
      map.removeSource("radius");
    },
    frame(points, ringKm) {
      if (points.length === 0) map.fitBounds(ATTICA, camera);
      else if (points.length === 1 && ringKm) map.fitBounds(boundsOf(circle(points[0]!, ringKm)), camera);
      else map.fitBounds(boundsOf(points), camera);
    },
    remove() {
      map.remove();
    },
  };
}
