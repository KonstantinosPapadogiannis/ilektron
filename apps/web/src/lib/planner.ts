/** Planner rules, ported from the approved mockup (design/mockup-approved/app.js). */
import type { Locale } from "@/i18n";
import type { HandoverPoint, Vehicle } from "@/lib/api/types";

/** The point the planner starts on, as in the mockup. */
export const DEFAULT_POINT = "ath-airport";
/** Value of the "my location" option in the point select. */
export const GEO_OPTION = "__geo";

/** Battery levels the planner accepts, in percent. */
export const SOC = {
  from: { min: 0, max: 95, initial: 20 },
  to: { min: 10, max: 100, initial: 80 },
  step: 5,
} as const;

export function pointName(p: Pick<HandoverPoint, "name" | "name_en">, locale: Locale): string {
  return (locale === "en" && p.name_en) || p.name;
}

/** An empty field reads as NaN, so it fails the range check (the mockup's Number("") gave 0). */
export function parseSoc(value: string): number {
  return value.trim() === "" ? Number.NaN : Number(value);
}

export interface SocCheck {
  /** "range": a value outside SOC; "order": the target is not above the current level. */
  error: "range" | "order" | null;
  fromInvalid: boolean;
  toInvalid: boolean;
}

export function checkSoc(from: number, to: number): SocCheck {
  const fromOk = Number.isFinite(from) && from >= SOC.from.min && from <= SOC.from.max;
  const toOk = Number.isFinite(to) && to >= SOC.to.min && to <= SOC.to.max;
  const misordered = to <= from;
  return {
    error: !fromOk || !toOk ? "range" : misordered ? "order" : null,
    fromInvalid: !fromOk || (toOk && misordered),
    toInvalid: !toOk || (fromOk && misordered),
  };
}

export interface LatLon {
  lat: number;
  lon: number;
}

/** A loose box around Greece, as in the mockup; positions outside it get planner.errGeoOut. */
export const GREECE_BBOX = { latMin: 34, latMax: 42, lonMin: 19, lonMax: 30 } as const;

export function inGreece({ lat, lon }: LatLon): boolean {
  const b = GREECE_BBOX;
  return lat >= b.latMin && lat <= b.latMax && lon >= b.lonMin && lon <= b.lonMax;
}

const POSITION_OPTIONS: PositionOptions = { enableHighAccuracy: false, timeout: 10_000, maximumAge: 300_000 };

/** The device's position. Rejects when the browser has no geolocation or the user refuses it. */
export function getPosition(geo: Geolocation | undefined = navigator.geolocation): Promise<LatLon> {
  return new Promise((resolve, reject) => {
    if (!geo) {
      reject(new Error("Geolocation is not available"));
      return;
    }
    geo.getCurrentPosition(
      (pos) => resolve({ lat: pos.coords.latitude, lon: pos.coords.longitude }),
      reject,
      POSITION_OPTIONS,
    );
  });
}

/** Five decimals (about a metre) is all the plan needs, so nothing finer leaves the browser. */
export function roundCoord(n: number): number {
  return Math.round(n * 1e5) / 1e5;
}

export type PlanOrigin = { kind: "point"; id: string } | ({ kind: "geo" } & LatLon);

/** What the planner hands over for POST /handover/plan: the whole vehicle, which may be from outside the fleet. */
export interface PlanQuery {
  origin: PlanOrigin;
  vehicle: Vehicle;
  socFrom: number;
  socTo: number;
}
