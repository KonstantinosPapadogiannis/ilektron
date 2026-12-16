import { problem } from "@/test/api";

import { ApiError, apiGet, shouldRetry } from "./client";

it("gets JSON from below /api/v1", async () => {
  const fetchMock = vi.fn(async () => Response.json({ total: 3 }));
  vi.stubGlobal("fetch", fetchMock);
  await expect(apiGet("/stations/summary")).resolves.toEqual({ total: 3 });
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/v1/stations/summary",
    expect.objectContaining({ headers: { Accept: "application/json" } }),
  );
});

it("passes the caller's abort signal on", async () => {
  const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => {
    expect(init?.signal?.aborted).toBe(true);
    return Response.json([]);
  });
  vi.stubGlobal("fetch", fetchMock);
  await apiGet("/handover/points", AbortSignal.abort());
  expect(fetchMock).toHaveBeenCalledOnce();
});

it("throws an ApiError with the problem code", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => problem(404)));
  const error = await apiGet("/stations/summary").catch((e: unknown) => e);
  expect(error).toBeInstanceOf(ApiError);
  expect(error).toMatchObject({ status: 404, code: "not_found" });
});

it("keeps the status when the error page is not JSON", async () => {
  const page = new Response("<h1>502 Bad Gateway</h1>", { status: 502, headers: { "Content-Type": "text/html" } });
  vi.stubGlobal("fetch", vi.fn(async () => page));
  await expect(apiGet("/meta")).rejects.toMatchObject({ status: 502, code: null });
});

describe("shouldRetry", () => {
  it("gives up on a 4xx at once", () => {
    expect(shouldRetry(0, new ApiError(404, "not_found"))).toBe(false);
    expect(shouldRetry(0, new ApiError(400, null))).toBe(false);
  });

  it.each([new ApiError(503, null), new TypeError("Failed to fetch")])("retries %s twice", (error) => {
    expect(shouldRetry(0, error)).toBe(true);
    expect(shouldRetry(1, error)).toBe(true);
    expect(shouldRetry(2, error)).toBe(false);
  });
});
