import { ApiError } from "@/lib/api/client";
import type { PlanStation } from "@/lib/api/types";
import { testVehicle } from "@/test/api";

import { directionsUrl, formatDistance, planFailure, planRequest, plotPoints, stationName } from "./plan";

// Test data, not a real station.
const station = (over: Partial<PlanStation> = {}): PlanStation => ({
  id: "GR-TEST-1",
  name: "Shell 118 Αεροδρόμιο",
  brand: "nrg incharge",
  address: "Οδός δοκιμής 1",
  city: "Σπάτα",
  lat: 37.9328,
  lon: 23.9361,
  hours: { always: true, regular: [] },
  doubt: null,
  ...over,
});

describe("planRequest", () => {
  const rest = { vehicle: testVehicle({ id: "v1", brand: "Test", model: "One" }), socFrom: 20, socTo: 80 };

  it("sends the point's slug", () => {
    expect(planRequest({ origin: { kind: "point", id: "ath-airport" }, ...rest }, 15)).toEqual({
      vehicle_id: "v1",
      soc_from: 20,
      soc_to: 80,
      radius_km: 15,
      limit: 6,
      point: "ath-airport",
    });
  });

  it("sends the device's position instead of a point", () => {
    const body = planRequest({ origin: { kind: "geo", lat: 40.6401, lon: 22.9444 }, ...rest }, 40);
    expect(body).toMatchObject({ radius_km: 40, lat: 40.6401, lon: 22.9444 });
    expect(body).not.toHaveProperty("point");
  });
});

it("stationName is the station's name, else its network", () => {
  expect(stationName(station())).toBe("Shell 118 Αεροδρόμιο");
  expect(stationName(station({ name: null }))).toBe("nrg incharge");
  expect(stationName(station({ name: null, brand: null }))).toBeNull();
});

it("directionsUrl drives to the station", () => {
  expect(directionsUrl(station())).toBe("https://www.google.com/maps/dir/?api=1&destination=37.9328,23.9361");
});

describe("planFailure", () => {
  it.each([
    ["no answer at all", new TypeError("Failed to fetch"), "common.error"],
    ["a proxy's error page, without a problem code", new ApiError(502, null), "common.error"],
    ["the roads not answering", new ApiError(503, "routing_unavailable"), "slip.failRouting"],
    ["the API failing", new ApiError(500, "internal_error"), "slip.failServer"],
    ["the API refusing the request", new ApiError(404, "point_not_found"), "slip.failServer"],
  ])("%s", (_, error, key) => {
    expect(planFailure(error)).toBe(key);
  });
});

describe("formatDistance", () => {
  it.each([
    [168, "el", "170", "units.m"],
    [140, "el", "140", "units.m"],
    [994, "el", "990", "units.m"],
    [995, "el", "1", "units.km"],
    [1600, "el", "1,6", "units.km"],
    [5420, "en", "5.4", "units.km"],
    [12000, "el", "12", "units.km"],
  ] as const)("%s m in %s", (m, locale, value, unit) => {
    expect(formatDistance(m, locale)).toEqual({ value, unit });
  });
});

describe("plotPoints", () => {
  it("keeps true proportions and centres the points", () => {
    // Two points 0.1° of longitude apart at 60°N are 0.05° of latitude apart on the ground.
    const plot = plotPoints([
      [60, 10],
      [60.05, 10.1],
    ]);
    expect(plot.ratio).toBeCloseTo(1);
    expect(plot.points[0]!.x).toBeCloseTo(0);
    expect(plot.points[0]!.y).toBeCloseTo(100);
    expect(plot.points[1]!.x).toBeCloseTo(100);
    expect(plot.points[1]!.y).toBeCloseTo(0);
  });

  it("puts a lone point in the middle", () => {
    const { ratio, points } = plotPoints([[37.9, 23.9]]);
    expect(ratio).toBe(1);
    expect(points[0]!.x).toBeCloseTo(50);
    expect(points[0]!.y).toBeCloseTo(50);
  });

  it("caps how flat the plot gets", () => {
    const plot = plotPoints([
      [0, 0],
      [0, 1],
    ]);
    expect(plot.ratio).toBeCloseTo(2.4);
    for (const p of plot.points) expect(p.y).toBeCloseTo(50);
  });

  it("is empty without points", () => {
    expect(plotPoints([])).toEqual({ ratio: 1, points: [] });
  });
});
