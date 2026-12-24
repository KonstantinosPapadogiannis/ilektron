import type { PlanStation } from "@/lib/api/types";
import { testVehicle } from "@/test/api";

import { directionsUrl, formatDistance, planRequest, plotPoints, stationName } from "./plan";

const station = (over: Partial<PlanStation> = {}): PlanStation => ({
  name: "Shell 118 Αεροδρόμιο",
  name_en: null,
  brand: "nrg incharge",
  location: { coordinates: [23.9361, 37.9328] },
  opening_hours: "24/7",
  address: { city: "Σπάτα" },
  access: null,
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

it("stationName prefers the English name under /en, then the name, then the network", () => {
  expect(stationName(station({ name_en: "Shell 118 Airport" }), "en")).toBe("Shell 118 Airport");
  expect(stationName(station({ name_en: "Shell 118 Airport" }), "el")).toBe("Shell 118 Αεροδρόμιο");
  expect(stationName(station({ name_en: null }), "en")).toBe("Shell 118 Αεροδρόμιο");
  expect(stationName(station({ name: null }), "el")).toBe("nrg incharge");
  expect(stationName(station({ name: null, brand: null }), "el")).toBeNull();
});

it("directionsUrl turns GeoJSON's [lon, lat] round", () => {
  expect(directionsUrl(station())).toBe("https://www.google.com/maps/dir/?api=1&destination=37.9328,23.9361");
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
