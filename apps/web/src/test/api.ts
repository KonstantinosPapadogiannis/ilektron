import { vi } from "vitest";

import { API_BASE } from "@/lib/api/client";
import type { HandoverPlan, HandoverPoint, PlanOption, Vehicle, VehicleList } from "@/lib/api/types";

/** A status code alone answers with the API's problem+json; anything else is served as a 200 JSON body. */
export type Reply = number | Response | object;
type Route = Reply | ((url: URL, init?: RequestInit) => Reply | Promise<Reply>);

/** The error body the API sends, with its stable `code`. */
export function problem(status: number, code = status === 404 ? "not_found" : "internal_error"): Response {
  return new Response(JSON.stringify({ type: "about:blank", status, code }), {
    status,
    headers: { "Content-Type": "application/problem+json" },
  });
}

function toResponse(reply: Reply): Response {
  if (reply instanceof Response) return reply;
  if (typeof reply === "number") return problem(reply);
  return Response.json(reply);
}

/**
 * Stubs fetch with canned answers keyed by the path below /api/v1, without the query string
 * (read that from the returned mock's calls). Any other path gets a 404, as missing endpoints do today.
 * A function route runs on every request, with its URL, so it can answer by the query string,
 * differently each time, or never.
 */
export function stubApi(routes: Record<string, Route>) {
  // `init` is typed, so tests can read a request's method and body from the calls.
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(input instanceof Request ? input.url : String(input), "http://localhost");
    const route = url.pathname.startsWith(API_BASE) ? routes[url.pathname.slice(API_BASE.length)] : undefined;
    if (route === undefined) return problem(404);
    return toResponse(typeof route === "function" ? await route(url, init) : route);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** A request that never answers, for loading states. */
export const never = () => new Promise<never>(() => {});

/** Test data, not a real model: the fields a test leaves out get neutral values. */
export function testVehicle(over: Pick<Vehicle, "id" | "brand" | "model"> & Partial<Vehicle>): Vehicle {
  return {
    variant: null,
    release_year: null,
    usable_kwh: 0,
    consumption_kwh_100km: 0,
    obc_kw: null,
    ac_phases: null,
    ac_ports: [],
    dc_max_kw: null,
    dc_ports: [],
    dc_curve: null,
    dc_curve_is_default: false,
    source: "open-ev-data",
    source_url: "https://example.org/ev-data.json",
    ...over,
  };
}

/** GET /vehicles' body: the models given, none missing. */
export const vehicleList = (items: Vehicle[]): VehicleList => ({ items, missing: [] });

/**
 * Test data, not a real point: the fields a test leaves out get neutral values. The English
 * name is the Greek one unless given, which is what the page shows when the two are the same.
 */
export function testPoint(over: Pick<HandoverPoint, "id" | "name"> & Partial<HandoverPoint>): HandoverPoint {
  return {
    name_en: over.name,
    kind: "city",
    lat: 0,
    lon: 0,
    source: "https://www.openstreetmap.org/",
    stations: 0,
    dc_stations: 0,
    dc_50kw_plus: 0,
    ...over,
  };
}

/** An option's fields, with its station, connector, drive and charge each overridden in part. */
export type OptionChanges = Partial<Omit<PlanOption, "station" | "connector" | "drive" | "charge">> & {
  station?: Partial<PlanOption["station"]>;
  connector?: Partial<PlanOption["connector"]>;
  drive?: Partial<PlanOption["drive"]>;
  charge?: Partial<PlanOption["charge"]>;
};

/** Test data, not a real charger: the fields a test leaves out get neutral values. */
export function testOption({ station, connector, drive, charge, ...over }: OptionChanges = {}): PlanOption {
  return {
    rank: 1,
    station: {
      id: "GR-TEST-1",
      name: null,
      brand: null,
      address: "",
      city: "",
      lat: 0,
      lon: 0,
      hours: null,
      doubt: null,
      ...station,
    },
    connector: {
      id: 1,
      evse_id: 1,
      socket: "T2",
      standard: "IEC_62196_T2",
      current: "AC",
      kw: 22,
      status: "AVAILABLE",
      stale: false,
      ...connector,
    },
    drive: { minutes: 0, metres: 0, ...drive },
    wait_minutes: 0,
    charge: { minutes: 0, kw: 0, kwh_billed: 0, loss: 0, ...charge },
    minutes: 0,
    arrive_at: "2026-12-24T10:00:00Z",
    opening: "open",
    price: null,
    money_eur: null,
    cost_eur: null,
    ...over,
  };
}

/** Test data, not a real plan: the fields a test leaves out get neutral values. */
export function testPlan(over: Partial<HandoverPlan> = {}): HandoverPlan {
  return {
    vehicle: { id: "v1", brand: "Test", model: "One", variant: null, usable_kwh: 0, dc_curve_is_default: false },
    origin: { point: null, lat: 0, lon: 0 },
    departure_at: "2026-12-24T10:00:00Z",
    soc_from: 20,
    soc_to: 80,
    radius_km: 15,
    energy_kwh: 0,
    plans: { ac: null, dc: null },
    weights: { vot_eur_h: "20", detour_eur_km: "0" },
    stations_considered: 0,
    excluded: { incompatible: 0, out_of_service: 0, restricted: 0, position_doubt: 0, unreachable: 0, closed: 0 },
    options: [],
    explanation: null,
    assumptions: [],
    losses: { ac: [], dc: 0, source: { title: "", publisher: "", url: "https://example.org/", published: "2026-01-01" } },
    road_data: { source: "", licence: "", licence_url: "https://example.org/", as_of: "2026-01-01" },
    range_added_km: 0,
    weather: {
      status: "unavailable",
      temp_c: null,
      at: null,
      forecast_updated_at: null,
      band: null,
      advice: [],
      limits_status: "approved",
      source: { name: "MET Norway", attribution: "Data from MET Norway", license_url: "https://api.met.no/doc/License" },
    },
    ...over,
  };
}
