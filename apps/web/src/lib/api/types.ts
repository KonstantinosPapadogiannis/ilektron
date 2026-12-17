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
  name_en?: string | null;
  brand: string | null;
  max_dc_kw: number;
  address: { city: string | null } | null;
}

/** GET /stations/summary. A count left out or null is one the data cannot give. */
export interface StationsSummary {
  total: number;
  /** Stations with a DC charger of at least 150 kW and 50 kW. */
  dc_150kw_plus?: number | null;
  dc_50kw_plus?: number | null;
  /** Connectors per socket standard across the country. */
  sockets?: { socket: SocketCode; count: number }[];
  /** Strongest first. */
  most_powerful?: PowerfulStation[];
}

/**
 * GET /networks: every network with its station counts. Unlike the mockup's `?limit=40`, the list is
 * whole, so the line under the table can name and count every smaller network.
 */
export interface Network {
  /** Brand slug, the logo's key when we have one. */
  slug: string;
  name: string;
  stations: number;
  dc_stations: number;
  /** Null when the network has AC chargers only. */
  max_dc_kw: number | null;
  website?: string | null;
}

/** GET /meta: where the station data comes from and how fresh it is. */
export interface Meta {
  myfah: {
    /** ISO 8601 time of the last ΜΥΦΑΗ import. */
    updated_at: string;
    /** Published locations in that import. */
    stations: number;
  };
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
