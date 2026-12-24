import { useId, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Trans, useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import { useFleetVehicles } from "@/lib/api/queries";
import type { Vehicle } from "@/lib/api/types";
import { chargeMinutes, curveSamples, rangeKm, REFERENCE_SESSION, sparklinePoints } from "@/lib/charging";
import { brandName, COMPARE, vehicleName } from "@/lib/fleet";
import { formatNumber } from "@/lib/format";
import { CAR_TINTS, carLogo, slotMargin, tintFilterId } from "@/lib/logos";

import styles from "./Fleet.module.css";

interface FleetProps {
  /** Asks the planner for the plan with this model. */
  onPlan: (vehicleId: string) => void;
}

/** Models listed until the reader asks for all of them, as in the mockup. */
const MODELS_SHOWN = 12;

const { from, to, stationKw } = REFERENCE_SESSION;

/** The rows the models will fill: brand and model names run to different lengths, as real ones do. */
const GHOSTS = [
  { brand: "", name: "" },
  { brand: styles.gBrandB, name: styles.gNameB },
  { brand: "", name: styles.gNameC },
  { brand: styles.gBrandB, name: styles.gNameD },
];

interface ModelRow {
  vehicle: Vehicle;
  /** Minutes and km of range for the reference session. */
  minutes: number;
  km: number;
}

/** The models on the reference session, quickest first, as in the mockup. */
const byMinutes = (vehicles: readonly Vehicle[]): ModelRow[] =>
  vehicles
    .map((vehicle) => ({ vehicle, minutes: chargeMinutes(vehicle, from, to, stationKw), km: rangeKm(vehicle, from, to) }))
    .sort((a, b) => a.minutes - b.minutes);

/** Where the curve is read out for screen readers: the reference session's ends and its middle. */
const CURVE_SOCS = [from, 50, to] as const;

/**
 * The fills for the logos drawn in their maker's colour: each keeps the file's shape (its alpha) and floods
 * it with the colour, so the file itself stays as delivered.
 */
function LogoTints() {
  return (
    <svg className={styles.tints} width="0" height="0" aria-hidden="true">
      {CAR_TINTS.map((hex) => (
        <filter key={hex} id={tintFilterId(hex)} colorInterpolationFilters="sRGB">
          <feFlood floodColor={hex} />
          <feComposite in2="SourceAlpha" operator="in" />
        </filter>
      ))}
    </svg>
  );
}

/** The DC curve on the sparkline scale; dashed when it is an estimate. Screen readers get the kW it shows. */
function Sparkline({ vehicle }: { vehicle: Vehicle }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const { width, height, line, area, dashed } = sparklinePoints(vehicle);
  const kw = curveSamples(vehicle, CURVE_SOCS);
  const fmt = (n: number) => formatNumber(n, locale);
  const [soc1, soc2, soc3] = CURVE_SOCS.map(fmt);
  const label =
    kw && t("fleet.curveText", { kw1: fmt(kw[0]!), kw2: fmt(kw[1]!), kw3: fmt(kw[2]!), soc1, soc2, soc3 });
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      {...(label ? { role: "img", "aria-label": label } : { "aria-hidden": true })}
    >
      <polygon points={area} />
      <polyline points={line} vectorEffect="non-scaling-stroke" strokeDasharray={dashed ? "4 3" : undefined} />
    </svg>
  );
}

/**
 * The mockup's comparison: on the same charger, a big battery that takes power fast against a small one
 * that cannot. Left out when either model is missing or the figures do not bear the sentence out.
 */
function Compare({ vehicles }: { vehicles: readonly Vehicle[] }) {
  const locale = useLocale();
  const [a, b] = COMPARE.map((id) => vehicles.find((v) => v.id === id));
  if (!a || !b || b.dc_max_kw == null) return null;
  const aMinutes = Math.round(chargeMinutes(a, from, to, stationKw));
  const bMinutes = Math.round(chargeMinutes(b, from, to, stationKw));
  if (bMinutes <= aMinutes) return null;
  const fmt = (n: number, digits?: number) => formatNumber(n, locale, digits);

  return (
    <p className={styles.compare}>
      <Trans
        i18nKey="fleet.compare"
        values={{
          stationKw: fmt(stationKw),
          from: fmt(from),
          to: fmt(to),
          a: `${brandName(a.brand)} ${a.model}`,
          aMinutes: fmt(aMinutes),
          b: `${brandName(b.brand)} ${b.model}`,
          bMinutes: fmt(bMinutes),
          ratio: fmt(a.usable_kwh / b.usable_kwh, 1),
          bKw: fmt(b.dc_max_kw),
        }}
        components={{ b: <b /> }}
      />
    </p>
  );
}

/** The fleet's models side by side: battery, DC power and curve, and the minutes on the same charger. */
export function Fleet({ onPlan }: FleetProps) {
  const { t } = useTranslation();
  const locale = useLocale();
  const vehicles = useFleetVehicles();
  const [open, setOpen] = useState(false);
  const more = useRef<HTMLButtonElement>(null);
  const listId = useId();

  // Nothing to list is a failure too: the list stays blank and offers the same retry.
  const failed = (vehicles.isError && !vehicles.data) || vehicles.data?.length === 0;
  const list = failed ? undefined : vehicles.data;
  const rows = useMemo(() => list && byMinutes(list), [list]);
  const shown = open ? rows : rows?.slice(0, MODELS_SHOWN);
  const busy = !rows && !failed;
  const fmt = (n: number, digits?: number) => formatNumber(n, locale, digits);

  const toggle = () => {
    flushSync(() => setOpen(!open));
    // Folding the list pulls the button up past the reader: bring it back into view.
    if (open) more.current?.scrollIntoView?.({ block: "nearest" });
  };

  return (
    <section className={`wrap ${styles.fleet}`} id="fleet" aria-labelledby="fleet-title">
      <LogoTints />
      <div className={styles.intro}>
        <figure className={styles.photo}>
          <img
            src="/img/airport-rental.jpg"
            width={1800}
            height={1200}
            loading="lazy"
            decoding="async"
            alt={t("fleet.photoAlt")}
          />
        </figure>
        <div className={styles.text}>
          <h2 id="fleet-title">{t("fleet.title")}</h2>
          {list ? (
            <Compare vehicles={list} />
          ) : (
            // The comparison's lines, still blank: they breathe while the models are coming.
            <div className={`${styles.compareBlank} ${busy ? styles.busy : ""}`} aria-hidden="true">
              <span className={styles.blank} />
              <span className={styles.blank} />
              <span className={styles.blank} />
              <span className={`${styles.blank} ${styles.blankEnd}`} />
            </div>
          )}
          <p>{t("fleet.text")}</p>
        </div>
      </div>

      <div className={styles.models}>
        <div className={styles.table} role="table" aria-label={t("fleet.listLabel")} aria-busy={busy}>
          <div className={`${styles.row} ${styles.head}`} role="row">
            <span role="columnheader">{t("fleet.colModel")}</span>
            <span role="columnheader">{t("fleet.colBattery")}</span>
            <span role="columnheader">{t("fleet.colDc")}</span>
            <span role="columnheader">{t("fleet.colCurve")}</span>
            <span role="columnheader">{t("fleet.colTime", { from: fmt(from), to: fmt(to), stationKw: fmt(stationKw) })}</span>
          </div>

          <div id={listId} role="rowgroup">
            {shown?.map(({ vehicle: v, minutes, km }) => {
              const logo = carLogo(v.brand);
              const range = fmt(km);
              return (
                <div key={v.id} className={styles.row} role="row">
                  <div className={styles.model} role="cell">
                    {logo ? (
                      <img
                        className={[styles.logo, logo.light && styles.light, logo.multiply && styles.multiply]
                          .filter(Boolean)
                          .join(" ")}
                        src={logo.src}
                        alt=""
                        style={{
                          width: logo.w,
                          height: logo.h,
                          margin: slotMargin(logo),
                          filter: logo.tint && `url(#${tintFilterId(logo.tint)})`,
                        }}
                        loading="lazy"
                        decoding="async"
                      />
                    ) : (
                      <span className={styles.logo} />
                    )}
                    <div>
                      <span className={styles.brand}>{brandName(v.brand)}</span>
                      <button
                        type="button"
                        className={styles.name}
                        aria-label={t("fleet.planLabel", { name: vehicleName(v) })}
                        onClick={() => onPlan(v.id)}
                      >
                        {[v.model, v.variant].filter(Boolean).join(" ")}
                      </button>
                    </div>
                  </div>
                  <span className={styles.num} role="cell">
                    {fmt(v.usable_kwh, 1)}
                    <small>kWh</small>
                  </span>
                  <span className={styles.num} role="cell">
                    {v.dc_max_kw == null ? "–" : <>{fmt(v.dc_max_kw)}<small>{t("units.kw")}</small></>}
                  </span>
                  <div className={styles.curve} role="cell">
                    <Sparkline vehicle={v} />
                    {v.dc_curve_is_default && <span className={styles.est}>{t("fleet.curveEst")}</span>}
                  </div>
                  <span className={styles.time} role="cell">
                    <span className="sr-only">{t("fleet.time", { count: Math.round(minutes), km: range })}</span>
                    <span aria-hidden="true">
                      <b>{fmt(Math.round(minutes))}</b>
                      <span className={styles.timeSub}>
                        {t("units.min")}, {t("slip.rangeAdd", { km: range })}
                      </span>
                    </span>
                  </span>
                </div>
              );
            })}

            {!rows && (
              <>
                <div className={styles.status} role="row">
                  <div role="cell" aria-colspan={5}>
                    <div className={styles.say} aria-live="polite">
                      {failed ? (
                        <>
                          <p className={styles.failTitle}>{t("fleet.failTitle")}</p>
                          <p>{t("fleet.failText")}</p>
                        </>
                      ) : (
                        <p>{t("fleet.loading")}</p>
                      )}
                    </div>
                    {failed && (
                      <button
                        type="button"
                        className={`btn btn--line ${styles.retry}`}
                        disabled={vehicles.isFetching}
                        onClick={() => void vehicles.refetch()}
                      >
                        {t("common.retry")}
                      </button>
                    )}
                  </div>
                </div>
                {/* The rows the models will fill. They sweep while the models are coming; failed, they stop as dashed outlines. */}
                <div className={styles.ghosts} aria-hidden="true">
                  {GHOSTS.map((ghost, i) => (
                    <div key={i} className={`${styles.row} ${styles.ghost}`}>
                      <div className={styles.model}>
                        <span className={`${styles.g} ${styles.gLogo}`} />
                        <div className={styles.gNames}>
                          <span className={`${styles.g} ${styles.gBrand} ${ghost.brand}`} />
                          <span className={`${styles.g} ${styles.gName} ${ghost.name}`} />
                        </div>
                      </div>
                      <span className={styles.num}>
                        <span className={`${styles.g} ${styles.gNum}`} />
                      </span>
                      <span className={styles.num}>
                        <span className={`${styles.g} ${styles.gNum}`} />
                      </span>
                      <div className={styles.curve}>
                        <span className={`${styles.g} ${styles.gCurve}`} />
                      </div>
                      <span className={styles.time}>
                        <span className={`${styles.g} ${styles.gTime}`} />
                        <span className={`${styles.g} ${styles.gTimeSub}`} />
                      </span>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>

        {rows && rows.length > MODELS_SHOWN && (
          <button
            ref={more}
            type="button"
            className={`btn btn--line ${styles.more}`}
            aria-expanded={open}
            aria-controls={listId}
            onClick={toggle}
          >
            {open ? t("fleet.less") : t("fleet.more", { count: rows.length })}
          </button>
        )}
      </div>
    </section>
  );
}
