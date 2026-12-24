import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { FLEET } from "@/lib/fleet";
import { BOARD_RADIUS_KM } from "@/lib/plan";
import { SEARCH_LIMIT } from "@/lib/vehicleSearch";

import { ApiError, apiGet, apiPost } from "./client";
import type {
  EnquiryForm,
  EnquiryToken,
  HandoverPlan,
  HandoverPoint,
  Meta,
  Network,
  PlanRequest,
  StationsSummary,
  Vehicle,
  VehicleList,
} from "./types";

/** The points with the board's charger counts: one request feeds the planner, the slip and the board. */
export function useHandoverPoints() {
  return useQuery({
    queryKey: ["handover", "points", BOARD_RADIUS_KM],
    queryFn: ({ signal }) =>
      apiGet<HandoverPoint[]>(`/handover/points?${new URLSearchParams({ radius_km: String(BOARD_RADIUS_KM) })}`, signal),
  });
}

/** The whole fleet in one request (the mockup made one per model), one `ids` per model. */
export function useFleetVehicles() {
  return useQuery({
    queryKey: ["vehicles", FLEET],
    queryFn: async ({ signal }) =>
      (await apiGet<VehicleList>(`/vehicles?${new URLSearchParams(FLEET.map((id) => ["ids", id]))}`, signal)).items,
  });
}

/**
 * The catalogue's matches for `query`, one more than the planner shows, so it knows there are more; idle
 * while the query is empty. Not retried: the reader is typing, and the failure offers its own retry.
 */
export function useVehicleSearch(query: string) {
  return useQuery({
    queryKey: ["vehicles", "search", query],
    queryFn: ({ signal }) =>
      apiGet<VehicleList>(`/vehicles?${new URLSearchParams({ query, limit: String(SEARCH_LIMIT + 1) })}`, signal),
    enabled: query !== "",
    retry: false,
  });
}

/** One model by its id, for a plan asked for with a model the page has not loaded. */
export function fetchVehicle(client: QueryClient, id: string): Promise<Vehicle> {
  return client.fetchQuery({
    queryKey: ["vehicles", "id", id],
    queryFn: ({ signal }) => apiGet<Vehicle>(`/vehicles/${encodeURIComponent(id)}`, signal),
    staleTime: Infinity,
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

/**
 * The contact form's time token. The API refuses it within 3 s of issuing it and after 2 h, and takes it once,
 * so it is fetched when the form mounts and kept for up to 90 minutes.
 */
const enquiryToken = {
  queryKey: ["enquiries", "token"],
  queryFn: ({ signal }: { signal: AbortSignal }) => apiGet<EnquiryToken>("/enquiries/token", signal),
  staleTime: 90 * 60_000,
  gcTime: Infinity,
};
/** The API's minimum token age (ADR 0016), and a margin. */
const TOKEN_MIN_AGE_MS = 3_500;

/** Fetches the token early, so its 3 s have passed by the time the form is sent. */
export function useEnquiryToken() {
  return useQuery(enquiryToken);
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

async function sendEnquiry(client: QueryClient, form: EnquiryForm): Promise<void> {
  const post = async () => {
    const { token } = await client.fetchQuery(enquiryToken);
    await apiPost<void>("/enquiries", { ...form, form_token: token });
  };
  try {
    await post();
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 422)) throw error;
    if (error.code === "form_token_invalid") {
      // Expired or already used: a new token, which in turn needs its 3 s.
      client.removeQueries({ queryKey: enquiryToken.queryKey });
    } else if (error.code !== "form_too_fast") {
      throw error;
    }
    await sleep(TOKEN_MIN_AGE_MS);
    await post();
  } finally {
    // The API may have spent it, sent or refused; the next send takes a new one, fetched now so it is old enough.
    client.removeQueries({ queryKey: enquiryToken.queryKey });
    void client.prefetchQuery(enquiryToken);
  }
}

/**
 * Sends the contact form. Not retried by the query client: a second POST could store the enquiry twice.
 * A refused token is replaced once, inside `sendEnquiry`.
 */
export function useSendEnquiry() {
  const client = useQueryClient();
  return useMutation({ mutationFn: (form: EnquiryForm) => sendEnquiry(client, form) });
}
