/**
 * Response shapes the home page reads, written by hand from the approved mockup's API
 * until Φ3 generates `schema.d.ts` from the OpenAPI document. Only the fields we use.
 */
import type { ChargingProfile } from "@/lib/charging";

/** GET /handover/points */
export interface HandoverPoint {
  /** Slug, e.g. "ath-airport". */
  id: string;
  /** Greek name. */
  name: string;
  name_en?: string | null;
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
