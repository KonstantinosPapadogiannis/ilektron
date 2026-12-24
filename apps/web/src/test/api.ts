import { vi } from "vitest";

import { API_BASE } from "@/lib/api/client";
import type { HandoverPoint, Vehicle, VehicleList } from "@/lib/api/types";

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
