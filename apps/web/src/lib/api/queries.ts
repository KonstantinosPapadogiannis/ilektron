import { useQuery } from "@tanstack/react-query";

import { FLEET } from "@/lib/fleet";

import { apiGet } from "./client";
import type { HandoverPoint, StationsSummary, Vehicle } from "./types";

export function useHandoverPoints() {
  return useQuery({
    queryKey: ["handover", "points"],
    queryFn: ({ signal }) => apiGet<HandoverPoint[]>("/handover/points", signal),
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
