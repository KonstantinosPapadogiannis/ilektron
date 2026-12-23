import { useMutation, useQuery } from "@tanstack/react-query";

import { FLEET } from "@/lib/fleet";
import { BOARD_RADIUS_KM } from "@/lib/plan";

import { apiGet, apiPost } from "./client";
import type { EnquiryRequest, HandoverPlan, HandoverPoint, Meta, Network, PlanRequest, StationsSummary, Vehicle } from "./types";

/** The points with the board's charger counts: one request feeds the planner, the slip and the board. */
export function useHandoverPoints() {
  return useQuery({
    queryKey: ["handover", "points", BOARD_RADIUS_KM],
    queryFn: ({ signal }) =>
      apiGet<HandoverPoint[]>(`/handover/points?${new URLSearchParams({ radius_km: String(BOARD_RADIUS_KM) })}`, signal),
  });
}

/** The whole fleet in one request (the mockup made one per model). */
export function useFleetVehicles() {
  return useQuery({
    queryKey: ["vehicles", FLEET],
    queryFn: ({ signal }) => apiGet<Vehicle[]>(`/vehicles?${new URLSearchParams({ ids: FLEET.join(",") })}`, signal),
  });
}

export function useStationsSummary() {
  return useQuery({
    queryKey: ["stations", "summary"],
    queryFn: ({ signal }) => apiGet<StationsSummary>("/stations/summary", signal),
  });
}

export function useNetworks() {
  return useQuery({
    queryKey: ["networks"],
    queryFn: async ({ signal }) => (await apiGet<{ items: Network[] }>("/networks", signal)).items,
  });
}

export function useMeta() {
  return useQuery({
    queryKey: ["meta"],
    queryFn: ({ signal }) => apiGet<Meta>("/meta", signal),
  });
}

/**
 * The charging slip for `request`; idle while it is null. A query rather than a mutation:
 * the plan changes nothing on the server, so the same request may be answered from the cache.
 */
export function useHandoverPlan(request: PlanRequest | null) {
  return useQuery({
    queryKey: ["handover", "plan", request],
    queryFn: ({ signal }) => apiPost<HandoverPlan>("/handover/plan", request, signal),
    enabled: request !== null,
  });
}

/** Sends the contact form. Not retried: a second POST could store the enquiry twice. */
export function useSendEnquiry() {
  return useMutation({ mutationFn: (body: EnquiryRequest) => apiPost<unknown>("/enquiries", body) });
}
