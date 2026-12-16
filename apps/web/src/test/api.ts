import { vi } from "vitest";

import { API_BASE } from "@/lib/api/client";

/** A status code alone answers with the API's problem+json; anything else is served as a 200 JSON body. */
export type Reply = number | Response | object;
type Route = Reply | (() => Reply | Promise<Reply>);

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
 * A function route runs on every request, so it can answer differently each time or never.
 */
export function stubApi(routes: Record<string, Route>) {
  // `init` is unused here but typed, so tests can read a request's method and body from the calls.
  const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
    const { pathname } = new URL(input instanceof Request ? input.url : String(input), "http://localhost");
    const route = pathname.startsWith(API_BASE) ? routes[pathname.slice(API_BASE.length)] : undefined;
    if (route === undefined) return problem(404);
    return toResponse(typeof route === "function" ? await route() : route);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** A request that never answers, for loading states. */
export const never = () => new Promise<never>(() => {});
