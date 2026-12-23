/**
 * The shapes the home page reads. Endpoints the API serves take their types from
 * `schema.d.ts`, which `make api-types` generates from the API's OpenAPI document, so a
 * change on the server breaks the typecheck here instead of the page in the browser.
 * The rest (handover and vehicles, Φ4; enquiries) are still written by hand from the
 * approved mockup and move to the generated schema when their endpoints land.
 */
import type { ChargingProfile } from "@/lib/charging";

import type { components } from "./schema";

type Schemas = components["schemas"];

/** GET /stations/summary. */
export type StationsSummary = Schemas["SummaryOut"];
/** One of the strongest stations in the summary, strongest first, capped at 5. */
export type PowerfulStation = Schemas["PowerfulStationOut"];
/** GET /networks: every brand with its station count. */
export type Network = Schemas["NetworkOut"];
/** GET /meta: the latest sync run per feed and the data sources with their licences. */
export type Meta = Schemas["MetaOut"];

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

/**
 * POST /handover/plan. The mockup sent these as GET query parameters; the body keeps
 * their names. To be checked against the OpenAPI document when Φ4 lands.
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

export type FleetSize = "1-10" | "11-50" | "51-200" | "200+";

/** The contact form's POST /enquiries body. */
export interface EnquiryRequest {
  name: string;
  company: string | null;
  email: string;
  phone: string | null;
  fleet_size: FleetSize | null;
  message: string | null;
  locale: "el" | "en";
  /** The version of the privacy note the sender agreed to; the API stores it in `consents`. */
  consent_version: string;
  /** Honeypot: people leave it empty; the API drops the enquiry silently when it is not. */
  website: string;
}
