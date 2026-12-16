import { useState, type Ref } from "react";
import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import { useFleetVehicles, useHandoverPoints } from "@/lib/api/queries";
import type { HandoverPlan, PlanOption } from "@/lib/api/types";
import { vehicleName } from "@/lib/fleet";
import { formatNumber } from "@/lib/format";
import { networkLogo } from "@/lib/logos";
import { directionsUrl, formatDistance, stationName, WIDE_RADIUS_KM } from "@/lib/plan";
import { pointName, type PlanQuery } from "@/lib/planner";

import { SlipMap, type MapSearch } from "./SlipMap";
import styles from "./Slip.module.css";

/**
 * waiting: no plan asked for yet (the lists are loading); locating: finding the device;
 * computing: the request is out; listsFailed: the points or models did not load;
 * error: the plan request failed; done: the plan is in.
 */
export type SlipPhase = "waiting" | "locating" | "computing" | "listsFailed" | "error" | "done";

interface SlipProps {
  ref?: Ref<HTMLElement>;
  phase: SlipPhase;
  /** The plan asked for, which the stub shows as soon as it is asked. */
  query: PlanQuery | null;
  radiusKm: number;
  plan: HandoverPlan | undefined;
  onRetry: () => void;
  /** Asks again for the points or models that did not load. */
  onRetryLists: () => void;
  onWiden: () => void;
}

/** The rows the plan will fill, in their real columns: name widths and tag counts vary as real rows do. */
const GHOSTS = [
  { name: "", tags: 2 },
  { name: styles.gNameB, tags: 2 },
  { name: styles.gNameC, tags: 1 },
  { name: styles.gNameB, tags: 1 },
];

/** A printed form's blank, waiting for the value. */
const Blank = ({ short = false }: { short?: boolean }) => (
  <span className={`${styles.blank} ${short ? styles.blankShort : ""}`} aria-hidden="true" />
);

/** The charging slip: the plan on a yellow stub, the quickest stops and a map. */
export function Slip({ ref, phase, query, radiusKm, plan, onRetry, onRetryLists, onWiden }: SlipProps) {
  const { t } = useTranslation();
  const locale = useLocale();
  const points = useHandoverPoints();
  const vehicles = useFleetVehicles();
  const [active, setActive] = useState<number | null>(null);

  const busy = phase === "waiting" || phase === "locating" || phase === "computing";
  const shown = phase === "done" ? plan : undefined;
  const fmt = (n: number, digits = 0) => formatNumber(n, locale, digits);

  const vehicle = query && vehicles.data?.find((v) => v.id === query.vehicleId);
  const origin = query?.origin;
  const point = origin?.kind === "point" ? points.data?.find((p) => p.id === origin.id) : undefined;
  const pointLabel = origin?.kind === "geo" ? t("planner.yourLocation") : point ? pointName(point, locale) : null;

  // What the stub says before the plan's numbers are in: shimmer bars while they are computed, blanks otherwise.
  const pending = (short = false) =>
    phase === "computing" ? <span className={`${styles.bar} ${short ? styles.barShort : ""}`} aria-hidden="true" /> : <Blank short={short} />;

  // A blank slip (the lists or the plan failed) says why and offers one action, as a block in the list.
  let status: string;
  let detail: string | null = null;
  let blank = false;
  let action: { label: string; run: () => void } | null = null;
  if (phase === "waiting") status = t("slip.waiting");
  else if (phase === "locating") status = t("planner.locating");
  else if (phase === "computing")
    status = t(origin?.kind === "geo" ? "slip.searchingYou" : "slip.searchingPoint", { km: fmt(radiusKm) });
  else if (phase === "listsFailed") {
    status = t("slip.blankTitle");
    detail = t("slip.blankText");
    blank = true;
    action = { label: t("common.retry"), run: onRetryLists };
  } else if (phase === "error" || !shown) {
    status = t("slip.failTitle");
    detail = t("common.error");
    blank = true;
    action = { label: t("common.retry"), run: onRetry };
  } else if (shown.options.length === 0) {
    status = t("slip.empty", { km: fmt(radiusKm) });
    if (radiusKm < WIDE_RADIUS_KM) action = { label: t("slip.widen", { km: fmt(WIDE_RADIUS_KM) }), run: onWiden };
  } else status = t("slip.ready");

  // While the request is out, the map draws the circle it searches.
  const search: MapSearch | null =
    phase === "computing" && origin
      ? origin.kind === "geo"
        ? { at: [origin.lon, origin.lat], km: radiusKm }
        : { pointId: origin.id, km: radiusKm }
      : null;

  return (
    <section ref={ref} id="plan" className={`${styles.section} wrap`} aria-labelledby="slip-title" tabIndex={-1}>
      <article className={styles.slip} aria-busy={busy}>
        <div className={styles.stub}>
          <h2 id="slip-title" className={styles.title}>
            {t("slip.title")}
          </h2>
          <dl className={styles.facts}>
            <div>
              <dt>{t("slip.car")}</dt>
              <dd>{vehicle ? <span className={styles.inkIn}>{vehicleName(vehicle)}</span> : <Blank />}</dd>
            </div>
            <div>
              <dt>{t("slip.point")}</dt>
              <dd>{pointLabel ? <span className={styles.inkIn}>{pointLabel}</span> : <Blank />}</dd>
            </div>
            <div>
              <dt>{t("slip.charge")}</dt>
              <dd className={styles.soc}>
                {query ? (
                  <span className={styles.inkIn}>
                    {t("slip.socRange", { from: fmt(query.socFrom), to: fmt(query.socTo) })}
                  </span>
                ) : (
                  <Blank short />
                )}
              </dd>
            </div>
            <div>
              <dt>{t("slip.energy")}</dt>
              <dd>{shown ? `${fmt(shown.energy_kwh, 1)} kWh` : pending(true)}</dd>
            </div>
            <div>
              <dt>{t("slip.range")}</dt>
              <dd>
                {shown
                  ? shown.range_added_km != null && t("slip.rangeAdd", { km: fmt(shown.range_added_km) })
                  : pending(true)}
              </dd>
            </div>
          </dl>
          <p className={styles.note}>
            {shown && t("slip.note", { count: shown.stations_considered, km: fmt(radiusKm) })}
          </p>
        </div>

        <div className={styles.body}>
          <div className={styles.list}>
            <div className={blank ? styles.blankSlip : styles.status}>
              <div className={styles.say} aria-live="polite">
                <p className={blank ? styles.blankTitle : undefined}>{status}</p>
                {detail && <p>{detail}</p>}
              </div>
              {action && (
                <button type="button" className={`btn btn--line ${blank ? styles.small : ""}`} onClick={action.run}>
                  {action.label}
                </button>
              )}
            </div>
            {!shown && (
              <ol className={styles.ghosts} aria-hidden="true">
                {GHOSTS.map((ghost, i) => (
                  <li key={i} className={styles.ghost}>
                    <span className={`${styles.g} ${styles.gRank}`} />
                    <span className={`${styles.g} ${styles.gNet}`} />
                    <span className={styles.gInfo}>
                      <span className={`${styles.g} ${styles.gName} ${ghost.name}`} />
                      <span className={`${styles.g} ${styles.gMeta}`} />
                      <span className={styles.gTags}>
                        {Array.from({ length: ghost.tags }, (_, j) => (
                          <span key={j} className={`${styles.g} ${styles.gTag}`} />
                        ))}
                      </span>
                    </span>
                    <span className={`${styles.g} ${styles.gMin}`} />
                  </li>
                ))}
              </ol>
            )}
            {shown && (
              <ol className={styles.options}>
                {shown.options.map((option, i) => (
                  <OptionRow
                    key={i}
                    option={option}
                    rank={i}
                    fromPoint={origin?.kind !== "geo"}
                    active={active === i}
                    onActive={(on) => setActive(on ? i : null)}
                  />
                ))}
              </ol>
            )}
          </div>
          <SlipMap
            plan={shown}
            search={search}
            originLabel={pointLabel ?? ""}
            active={active}
            onActive={setActive}
          />
        </div>
      </article>
    </section>
  );
}

interface OptionRowProps {
  option: PlanOption;
  rank: number;
  fromPoint: boolean;
  active: boolean;
  onActive: (on: boolean) => void;
}

function OptionRow({ option, rank, fromPoint, active, onActive }: OptionRowProps) {
  const { t } = useTranslation();
  const locale = useLocale();
  const { station } = option;
  const name = stationName(station, locale) ?? t("slip.stationFallback");
  const logo = networkLogo(station.brand);
  const distance = formatDistance(option.distance_m, locale);
  const city = station.address?.city;
  const hours = station.opening_hours;
  const dc = option.current === "DC";

  return (
    <li
      className={`${styles.row} ${active ? styles.active : ""}`}
      style={{ animationDelay: `${rank * 60}ms` }}
      onMouseEnter={() => onActive(true)}
      onMouseLeave={() => onActive(false)}
      onFocus={() => onActive(true)}
      onBlur={() => onActive(false)}
    >
      <span className={styles.rank} aria-hidden="true">
        {rank + 1}
      </span>
      <span className={styles.net}>
        {logo ? (
          <img
            src={logo.src}
            alt={station.brand ?? ""}
            className={logo.light ? styles.light : undefined}
            loading="lazy"
            decoding="async"
          />
        ) : (
          <span className={styles.netName}>{station.brand}</span>
        )}
      </span>
      <div className={styles.info}>
        <p className={styles.name}>{name}</p>
        <p className={styles.meta}>
          {city && `${city}, `}
          {distance.value} {t(distance.unit)} {fromPoint ? t("slip.fromPoint") : t("slip.fromYou")}.{" "}
          <a
            href={directionsUrl(station)}
            target="_blank"
            rel="noopener"
            aria-label={t("slip.directionsLabel", { name })}
          >
            {t("slip.directions")}
          </a>
        </p>
        <p className={styles.tags}>
          {rank === 0 && <span className={`${styles.tag} ${styles.tagPick}`}>{t("slip.pick")}</span>}
          <span className={`${styles.tag} ${dc ? styles.tagDc : ""}`}>
            {t(`sockets.${option.socket}`, { defaultValue: option.socket })} {option.current}{" "}
            {formatNumber(option.station_kw, locale)} {t("units.kw")}
          </span>
          {hours && (
            <span className={styles.tag}>{hours === "24/7" ? t("slip.open247") : t("slip.hours", { hours })}</span>
          )}
          {station.access === "customers" && <span className={styles.tag}>{t("slip.customers")}</span>}
        </p>
      </div>
      <p className={styles.min}>
        <b>{formatNumber(option.minutes, locale)}</b> <span>{t("units.min")}</span>
      </p>
    </li>
  );
}
