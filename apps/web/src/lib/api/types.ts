/**
 * Response shapes the home page reads, written by hand from the approved mockup's API
 * until Φ3 generates `schema.d.ts` from the OpenAPI document. Only the fields we use.
 */
import type { ChargingProfile } from "@/lib/charging";

/** GET /handover/points?radius_km= */
export interface HandoverPoint {
  /** Slug, e.g. "ath-airport". */
  id: string;
  /** Greek name. */
  name: string;
  name_en?: string | null;
  /** Charging stations within radius_km of the point. */
  stations: number;
  /** Of those, the ones with a DC connector. */
  dc_stations: number;
  /** Of those, the ones with a DC connector of 50 kW or more. */
  dc_50kw_plus: number;
}

/** GET /vehicles?ids= */
export interface Vehicle extends ChargingProfile {
  /** Open EV Data UUID. */
  id: string;
  brand: string;
  model: string;
  variant?: string | null;
}

/** GET /stations/summary */
export interface StationsSummary {
  total: number;
}

/**
 * POST /handover/plan. The mockup sent these as GET query parameters; the body keeps
 * their names. To be checked against the OpenAPI document when Φ3 lands.
 */
export type PlanRequest = {
  vehicle_id: string;
  soc_from: number;
  soc_to: number;
  radius_km: number;
  limit: number;
} & ({ point: string } | { lat: number; lon: number });

/** OCPI connector standard, e.g. "IEC_62196_T2_COMBO" shortened to "T2_COMBO" by the API. */
export type SocketCode = "T2" | "T2_COMBO" | "CHADEMO" | "DOMESTIC_F" | (string & {});

export interface PlanStation {
  name: string | null;
  name_en?: string | null;
  /** Network brand, matched against NET_LOGOS. */
  brand: string | null;
  /** GeoJSON point: [lon, lat]. */
  location: { coordinates: [number, number] };
  /** "24/7" or an OSM opening_hours string. */
  opening_hours: string | null;
  address: { city: string | null } | null;
  /** "customers" when only customers may charge. */
  access: string | null;
}

export interface PlanOption {
  station: PlanStation;
  /** Driving distance from the origin, in metres. */
  distance_m: number;
  current: "AC" | "DC";
  socket: SocketCode;
  station_kw: number;
  /** Charging minutes for this model from soc_from to soc_to. */
  minutes: number;
}

export interface HandoverPlan {
  /** The handover point, or the device's position (no id). */
  origin: { id?: string | null; lat: number; lon: number };
  soc_from: number;
  soc_to: number;
  energy_kwh: number;
  range_added_km: number | null;
  stations_considered: number;
  /** Ranked, best first. */
  options: PlanOption[];
}
