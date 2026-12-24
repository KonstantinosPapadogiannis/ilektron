/**
 * DC charging-time model, ported from the approved mockup (design/mockup-approved/app.js).
 *
 * SoC is in percent (0–100), power in kW, energy in kWh. Field names follow the
 * `vehicles` table so API rows can be passed in unchanged.
 */

export interface CurvePoint {
  soc: number;
  kw: number;
}

export interface ChargingProfile {
  usable_kwh: number;
  consumption_kwh_100km: number;
  dc_max_kw: number | null;
  /** Sorted by soc. Null or empty when the source has no curve for the model. */
  dc_curve: CurvePoint[] | null;
  /** True when the curve is a generic estimate rather than measured for the model. */
  dc_curve_is_default?: boolean;
}

/** Ceiling of the sparkline's y axis. */
export const CURVE_MAX_KW = 250;
/** Floor that keeps a zero-power curve point from producing an infinite time. */
export const MIN_CHARGE_KW = 1;
/** The comparison used in the fleet section: 20→80% on a 150 kW charger. */
export const REFERENCE_SESSION = { from: 20, to: 80, stationKw: 150 } as const;
export const SPARKLINE = { width: 220, height: 46, socStep: 2 } as const;

/** Power the car accepts at a given SoC, linearly interpolated between curve points. */
export function curveKw(curve: readonly CurvePoint[] | null | undefined, soc: number, fallback: number): number {
  const first = curve?.[0];
  if (!curve || !first) return fallback;
  if (soc <= first.soc) return first.kw;
  for (let i = 0; i < curve.length - 1; i++) {
    const a = curve[i]!;
    const b = curve[i + 1]!;
    if (a.soc <= soc && soc <= b.soc) {
      const span = b.soc - a.soc || 1;
      return a.kw + ((b.kw - a.kw) * (soc - a.soc)) / span;
    }
  }
  return curve[curve.length - 1]!.kw;
}

type CurveSource = Pick<ChargingProfile, "dc_max_kw" | "dc_curve">;

/**
 * Whether the model takes DC at all: it has a curve or a max DC figure. In the catalogue a model without
 * either has no DC port either (34 rows, Renault Zoe and smart EQ among them): it charges on AC only.
 */
export function hasDc(v: CurveSource): boolean {
  return Boolean(v.dc_curve?.length) || v.dc_max_kw != null;
}

/**
 * Minutes to charge from `from`% to `to`% on a DC charger of `stationKw`; null for a model without DC,
 * which that charger cannot charge. Integrates in 1% SoC steps, sampling the curve at each step's
 * midpoint and capping it by the charger's power.
 */
export function chargeMinutes(v: ChargingProfile, from: number, to: number, stationKw: number): number | null {
  if (!hasDc(v)) return null;
  const fallback = v.dc_max_kw ?? 0;
  let minutes = 0;
  for (let soc = from; soc < to; ) {
    const step = Math.min(1, to - soc);
    const carKw = curveKw(v.dc_curve, soc + step / 2, fallback);
    const kw = Math.max(Math.min(carKw, stationKw), MIN_CHARGE_KW);
    minutes += ((v.usable_kwh * step) / 100 / kw) * 60;
    soc += step;
  }
  return minutes;
}

/** Kilometres of range added between two SoC levels, rounded to whole km. */
export function rangeKm(v: ChargingProfile, from: number, to: number): number {
  return Math.round(((v.usable_kwh * (to - from)) / 100 / v.consumption_kwh_100km) * 100);
}

export interface Sparkline {
  width: number;
  height: number;
  /** SVG `points` for the curve polyline. */
  line: string;
  /** SVG `points` for the filled area under the curve. */
  area: string;
  /** Drawn dashed because the curve is an estimate. */
  dashed: boolean;
}

/** The curve the sparkline draws: the model's own, else flat at its max DC power, else flat at 0. */
function drawnCurve(v: CurveSource): CurvePoint[] {
  const flat = v.dc_max_kw ?? 0;
  return v.dc_curve?.length ? v.dc_curve : [{ soc: 0, kw: flat }, { soc: 100, kw: flat }];
}

/** DC curve as SVG points on a 220×46 box, y scaled to CURVE_MAX_KW. */
export function sparklinePoints(v: CurveSource & Pick<ChargingProfile, "dc_curve_is_default">): Sparkline {
  const { width: w, height: h, socStep } = SPARKLINE;
  const curve = drawnCurve(v);
  const pts: string[] = [];
  for (let soc = 0; soc <= 100; soc += socStep) {
    const kw = curveKw(curve, soc, 0);
    const x = (soc / 100) * w;
    const y = h - (Math.min(kw, CURVE_MAX_KW) / CURVE_MAX_KW) * h;
    pts.push(`${x.toFixed(1)},${y.toFixed(1)}`);
  }
  const line = pts.join(" ");
  return { width: w, height: h, line, area: `0,${h} ${line} ${w},${h}`, dashed: Boolean(v.dc_curve_is_default) };
}

/** The sparkline in words: the whole kW it draws at each SoC level, unclipped. Null for a model without DC. */
export function curveSamples(v: CurveSource, socs: readonly number[]): number[] | null {
  if (!hasDc(v)) return null;
  const curve = drawnCurve(v);
  return socs.map((soc) => Math.round(curveKw(curve, soc, 0)));
}
