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

/** One of the most powerful stations in GET /stations/summary. */
export interface PowerfulStation {
  id: string;
  name: string | null;
  brand: string | null;
  /** A decimal string, e.g. "300.0" (NUMERIC(7,1) on the wire). */
  max_dc_kw: string;
  address: { city: string | null };
}

/** One OCPI connector standard's count in GET /stations/summary, standard already shortened to SocketCode. */
export interface SocketCount {
  socket: SocketCode;
  count: number;
}

/** GET /stations/summary (`SummaryOut`, services/api/ilektron_api/stations/schemas.py). */
export interface StationsSummary {
  total_stations: number;
  total_evses: number;
  evses_by_effective_status: Record<string, number>;
  stations_by_brand: Record<string, number>;
  /** Strongest first, capped at 5. */
  most_powerful: PowerfulStation[];
  /** Stations (not connectors) with at least one DC connector at or above the threshold. */
  dc_50kw_plus: number | null;
  dc_150kw_plus: number | null;
  /** Connector count per socket standard; only the standards actually seen are present. */
  sockets: SocketCount[] | null;
}

/**
 * GET /networks: every brand in `brands` with its station count (`NetworkOut`,
 * services/api/ilektron_api/networks/schemas.py). No logo/website/DC breakdown yet --
 * `brands` carries only slug, display_name and a logo path the API never exposes.
 */
export interface Network {
  /** Brand slug, the logo's key when we have one. */
  slug: string;
  display_name: string;
  station_count: number;
}

/** One feed's latest sync run in GET /meta's `sync_status.latest` (`SyncRunOut`). */
export interface SyncRun {
  feed: "static" | "dynamic" | (string & {});
  started_at: string;
  finished_at: string | null;
  outcome: string;
}

/** GET /meta (`MetaOut`, services/api/ilektron_api/meta/schemas.py): no `myfah` block --
 * the station count comes from /stations/summary, freshness from sync_status.latest. */
export interface Meta {
  api_version: string;
  sync_status: { latest: SyncRun[] };
  sources: { items: { name: string; license: string; url: string; attribution: string }[] };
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
