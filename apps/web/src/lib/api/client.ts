/** Same-origin API: Caddy proxies /api to the API service. */
export const API_BASE = "/api/v1";

const TIMEOUT_MS = 12_000;

/** A non-2xx answer. `code` is the stable problem+json code, when the API sent one. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string | null;

  constructor(status: number, code: string | null) {
    super(`API answered ${status}${code ? ` (${code})` : ""}`);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: "application/json" },
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  });
  if (!res.ok) throw new ApiError(res.status, await problemCode(res));
  return (await res.json()) as T;
}

/** POSTs `body` as JSON: computations such as /handover/plan, and writes such as /enquiries (which may answer 204). */
export async function apiPost<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  });
  if (!res.ok) throw new ApiError(res.status, await problemCode(res));
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

async function problemCode(res: Response): Promise<string | null> {
  try {
    const body: unknown = await res.json();
    if (body && typeof body === "object" && "code" in body && typeof body.code === "string") return body.code;
  } catch {
    // Not JSON (e.g. a proxy error page): the status is all we have.
  }
  return null;
}

/** Retry policy for queries: a 4xx won't change on retry; network errors and 5xx get two more tries. */
export function shouldRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof ApiError && error.status < 500) return false;
  return failureCount < 2;
}
