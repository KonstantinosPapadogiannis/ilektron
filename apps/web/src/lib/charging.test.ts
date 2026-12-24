import {
  CURVE_MAX_KW,
  REFERENCE_SESSION,
  chargeMinutes,
  curveKw,
  curveSamples,
  hasDc,
  rangeKm,
  sparklinePoints,
  type ChargingProfile,
} from "./charging";

// Expected values for the curved profile were produced by running the mockup's
// own functions (design/mockup-approved/app.js) on the same input.
const curved: ChargingProfile = {
  usable_kwh: 77,
  consumption_kwh_100km: 17.1,
  dc_max_kw: 135,
  dc_curve: [
    { soc: 0, kw: 110 },
    { soc: 10, kw: 135 },
    { soc: 35, kw: 130 },
    { soc: 55, kw: 95 },
    { soc: 80, kw: 50 },
    { soc: 100, kw: 12 },
  ],
};

const flat = (usable_kwh: number, dc_max_kw: number | null): ChargingProfile => ({
  usable_kwh,
  consumption_kwh_100km: 15,
  dc_max_kw,
  dc_curve: null,
});

describe("curveKw", () => {
  const curve = curved.dc_curve;

  it("interpolates linearly between points", () => {
    expect(curveKw(curve, 45, 50)).toBeCloseTo(112.5, 10);
    expect(curveKw(curve, 5, 50)).toBeCloseTo(122.5, 10);
  });

  it("clamps to the first and last points outside the curve", () => {
    expect(curveKw([{ soc: 10, kw: 80 }, { soc: 90, kw: 20 }], 3, 50)).toBe(80);
    expect(curveKw([{ soc: 10, kw: 80 }, { soc: 90, kw: 20 }], 95, 50)).toBe(20);
  });

  it("falls back when there is no curve", () => {
    expect(curveKw(null, 40, 77)).toBe(77);
    expect(curveKw([], 40, 77)).toBe(77);
  });

  it("handles a vertical step without dividing by zero", () => {
    const step = [{ soc: 0, kw: 100 }, { soc: 60, kw: 100 }, { soc: 60, kw: 50 }, { soc: 100, kw: 50 }];
    expect(curveKw(step, 60, 0)).toBe(100);
    expect(curveKw(step, 61, 0)).toBe(50);
  });
});

describe("chargeMinutes", () => {
  it("uses dc_max_kw as a flat curve: 36 kWh at 100 kW is 21.6 min", () => {
    expect(chargeMinutes(flat(60, 100), 20, 80, 150)).toBeCloseTo(21.6, 10);
  });

  it("is capped by the charger: 36 kWh at 50 kW is 43.2 min", () => {
    expect(chargeMinutes(flat(60, 100), 20, 80, 50)).toBeCloseTo(43.2, 10);
  });

  it("has no minutes for a model without DC, rather than assuming a power", () => {
    expect(chargeMinutes(flat(50, null), 20, 80, 150)).toBeNull();
  });

  it("charges on the curve alone when the max DC figure is missing", () => {
    const v: ChargingProfile = { ...flat(60, null), dc_curve: [{ soc: 0, kw: 100 }, { soc: 100, kw: 100 }] };
    expect(chargeMinutes(v, 20, 80, 150)).toBeCloseTo(21.6, 10);
  });

  it("never drops below 1 kW", () => {
    const dead: ChargingProfile = { ...flat(10, 0), dc_curve: [{ soc: 0, kw: 0 }, { soc: 100, kw: 0 }] };
    expect(chargeMinutes(dead, 0, 10, 150)).toBeCloseTo(60, 10);
  });

  it("matches the mockup on a measured curve", () => {
    const { from, to, stationKw } = REFERENCE_SESSION;
    expect(chargeMinutes(curved, from, to, stationKw)).toBeCloseTo(30.023823151719434, 9);
    expect(chargeMinutes(curved, 20, 80, 50)).toBeCloseTo(55.44, 9);
    expect(chargeMinutes(curved, 10, 100, 150)).toBeCloseTo(68.14928189075366, 9);
  });

  it("samples a partial last step at its own midpoint", () => {
    expect(chargeMinutes(curved, 20.5, 21, 150)).toBeCloseTo(0.1738803161460294, 12);
  });

  it("follows a step change in the curve", () => {
    const v: ChargingProfile = {
      ...flat(60, 100),
      dc_curve: [{ soc: 0, kw: 100 }, { soc: 60, kw: 100 }, { soc: 60, kw: 50 }, { soc: 100, kw: 50 }],
    };
    // 40% at 100 kW (14.4 min) plus 20% at 50 kW (14.4 min).
    expect(chargeMinutes(v, 20, 80, 150)).toBeCloseTo(28.8, 10);
  });

  it("is zero when there is nothing to charge", () => {
    expect(chargeMinutes(curved, 80, 80, 150)).toBe(0);
    expect(chargeMinutes(curved, 90, 80, 150)).toBe(0);
  });
});

it("hasDc: a curve or a max DC figure; neither means AC only", () => {
  expect(hasDc({ dc_max_kw: 100, dc_curve: null })).toBe(true);
  expect(hasDc({ dc_max_kw: null, dc_curve: [{ soc: 0, kw: 50 }] })).toBe(true);
  expect(hasDc({ dc_max_kw: null, dc_curve: [] })).toBe(false);
  expect(hasDc({ dc_max_kw: null, dc_curve: null })).toBe(false);
});

describe("rangeKm", () => {
  it("converts the added energy to km and rounds", () => {
    // 46.2 kWh / 17.1 kWh per 100 km = 270.18 km
    expect(rangeKm(curved, 20, 80)).toBe(270);
    // 30 kWh / 15 kWh per 100 km = 200 km
    expect(rangeKm(flat(50, 100), 20, 80)).toBe(200);
  });
});

describe("sparklinePoints", () => {
  it("draws 51 points on a 220×46 box", () => {
    const s = sparklinePoints(curved);
    const pts = s.line.split(" ");
    expect(s.width).toBe(220);
    expect(s.height).toBe(46);
    expect(pts).toHaveLength(51);
    expect(pts[0]).toBe("0.0,25.8");
    expect(pts[1]).toBe("4.4,24.8");
    expect(pts[25]).toBe("110.0,26.9");
    expect(pts[50]).toBe("220.0,43.8");
    expect(s.area).toBe(`0,46 ${s.line} 220,46`);
    expect(s.dashed).toBe(false);
  });

  it("draws a flat line at dc_max_kw when there is no curve", () => {
    const s = sparklinePoints({ dc_max_kw: 125, dc_curve: null });
    expect(new Set(s.line.split(" ").map((p) => p.split(",")[1]))).toEqual(new Set(["23.0"]));
  });

  it("lies on the baseline for a model without DC", () => {
    const s = sparklinePoints({ dc_max_kw: null, dc_curve: null });
    expect(s.line.split(" ").every((p) => p.endsWith(",46.0"))).toBe(true);
  });

  it(`clips power above ${CURVE_MAX_KW} kW to the top edge`, () => {
    const s = sparklinePoints({ dc_max_kw: 320, dc_curve: [{ soc: 0, kw: 320 }, { soc: 100, kw: 320 }] });
    expect(s.line.split(" ")[0]).toBe("0.0,0.0");
  });

  it("is dashed for an estimated curve", () => {
    expect(sparklinePoints({ ...curved, dc_curve_is_default: true }).dashed).toBe(true);
  });
});

describe("curveSamples", () => {
  it("reads the drawn curve at the given levels, in whole kW", () => {
    // The same curve as the sparkline above: y 25.8, 26.9 and 43.8 of 46 on a 250 kW scale.
    expect(curveSamples(curved, [0, 50, 100])).toEqual(sparklineKw(curved, [0, 25, 50]));
  });

  it("is flat at dc_max_kw when there is no curve, and keeps power above the sparkline's ceiling", () => {
    expect(curveSamples({ dc_max_kw: 125, dc_curve: null }, [20, 80])).toEqual([125, 125]);
    expect(curveSamples({ dc_max_kw: 320, dc_curve: null }, [20])).toEqual([320]);
  });

  it("has nothing to say for a model without DC", () => {
    expect(curveSamples({ dc_max_kw: null, dc_curve: null }, [20])).toBeNull();
  });
});

/** kW read back off the sparkline's points, at the given point indexes. */
function sparklineKw(v: Parameters<typeof sparklinePoints>[0], indexes: number[]) {
  const pts = sparklinePoints(v).line.split(" ");
  return indexes.map((i) => Math.round(((46 - Number(pts[i]!.split(",")[1])) / 46) * CURVE_MAX_KW));
}
