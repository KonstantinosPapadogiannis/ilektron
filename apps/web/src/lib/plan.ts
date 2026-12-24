/** Charging slip rules, ported from the approved mockup (design/mockup-approved/app.js). */
import type { Locale } from "@/i18n";
import { ApiError } from "@/lib/api/client";
import type { PlanRequest, PlanStation } from "@/lib/api/types";
import { formatNumber } from "@/lib/format";
import type { PlanQuery } from "@/lib/planner";

/** Search radius of a plan, and of the "search wider" button when nothing is found. */
export const PLAN_RADIUS_KM = 15;
export const WIDE_RADIUS_KM = 40;
/** Radius the points board asks its counts for; its text quotes it. */
export const BOARD_RADIUS_KM = 10;
/** Rows on the slip. */
export const PLAN_LIMIT = 6;

export function planRequest(query: PlanQuery, radiusKm: number): PlanRequest {
  const base = {
    vehicle_id: query.vehicle.id,
    soc_from: query.socFrom,
    soc_to: query.socTo,
    radius_km: radiusKm,
    limit: PLAN_LIMIT,
  };
  const { origin } = query;
  return origin.kind === "point" ? { ...base, point: origin.id } : { ...base, lat: origin.lat, lon: origin.lon };
}

/** The station's name, else its network; null when the data has neither (show slip.stationFallback). */
export function stationName(s: Pick<PlanStation, "name" | "brand">): string | null {
  return s.name || s.brand || null;
}

/** [lat, lon] of a station. */
export function stationLatLon(s: Pick<PlanStation, "lat" | "lon">): [number, number] {
  return [s.lat, s.lon];
}

export function directionsUrl(s: Pick<PlanStation, "lat" | "lon">): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${s.lat},${s.lon}`;
}

/**
 * What the slip says when a plan fails: the API answers with a problem code, so an answer
 * without one (no answer at all, or a proxy's error page) never reached it.
 */
export function planFailure(error: unknown): "common.error" | "slip.failRouting" | "slip.failServer" {
  if (!(error instanceof ApiError) || error.code === null) return "common.error";
  return error.code === "routing_unavailable" ? "slip.failRouting" : "slip.failServer";
}

/**
 * A driving distance as the mockup prints it: tens of metres under a kilometre, else km with one
 * decimal. Unlike the mockup, 995 m reads "1 km", not "1.000 m".
 */
export function formatDistance(m: number, locale: Locale): { value: string; unit: "units.m" | "units.km" } {
  const tens = Math.round(m / 10) * 10;
  if (tens < 1000) return { value: formatNumber(tens, locale), unit: "units.m" };
  return { value: formatNumber(m / 1000, locale, 1), unit: "units.km" };
}

export interface MapPoint {
  /** Percent from the left and top edges of the plot. */
  x: number;
  y: number;
}

export interface MapPlot {
  /** Width over height of the plot, for CSS aspect-ratio. */
  ratio: number;
  points: MapPoint[];
}

/** Smallest side of the plot in degrees of latitude (about 450 m), so one point or a tight cluster still spreads out. */
const MIN_SPAN = 0.004;
/** The plot never gets flatter or taller than this. */
const MAX_RATIO = 2.4;

/**
 * Places [lat, lon] points on a plot that keeps true proportions (equirectangular, scaled by the
 * cosine of the mean latitude). Stands in for the basemap until ADR 0003's PMTiles are in.
 */
export function plotPoints(latLons: readonly (readonly [number, number])[]): MapPlot {
  if (latLons.length === 0) return { ratio: 1, points: [] };
  const meanLat = latLons.reduce((sum, [lat]) => sum + lat, 0) / latLons.length;
  const k = Math.cos((meanLat * Math.PI) / 180);
  const xs = latLons.map(([, lon]) => lon * k);
  const ys = latLons.map(([lat]) => lat);

  let [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  let w = Math.max(maxX - minX, MIN_SPAN);
  let h = Math.max(maxY - minY, MIN_SPAN);
  if (w / h > MAX_RATIO) h = w / MAX_RATIO;
  if (h / w > MAX_RATIO) w = h / MAX_RATIO;
  // Centre the points in the padded span.
  minX = (minX + maxX - w) / 2;
  maxY = (minY + maxY + h) / 2;

  return {
    ratio: w / h,
    points: latLons.map((_, i) => ({ x: ((xs[i]! - minX) / w) * 100, y: ((maxY - ys[i]!) / h) * 100 })),
  };
}
