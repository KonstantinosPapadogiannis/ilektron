import type { CSSProperties } from "react";
import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import type { HandoverPlan } from "@/lib/api/types";
import { formatNumber } from "@/lib/format";
import { plotPoints, stationLatLon, stationName } from "@/lib/plan";

import styles from "./Slip.module.css";

interface SlipMapProps {
  plan: HandoverPlan | undefined;
  originLabel: string;
  /** Rank of the row under the pointer or focus, whose pin stands out. */
  active: number | null;
  onActive: (rank: number | null) => void;
}

/**
 * The plan's pins on their true relative positions. The MapLibre basemap (ADR 0003) goes
 * underneath once the PMTiles extract is approved; until then there are no tiles, only the pins.
 * The list carries the same information, so the pins are hidden from screen readers.
 */
export function SlipMap({ plan, originLabel, active, onActive }: SlipMapProps) {
  const { t } = useTranslation();
  const locale = useLocale();
  const plot = plan
    ? plotPoints([[plan.origin.lat, plan.origin.lon], ...plan.options.map((o) => stationLatLon(o.station))])
    : null;

  return (
    <div className={styles.map} role="region" aria-label={t("slip.mapLabel")}>
      {plan && plot && (
        <div className={styles.plot} style={{ "--ratio": plot.ratio } as CSSProperties} aria-hidden="true">
          <span
            className={`${styles.pin} ${styles.pinOrigin}`}
            style={at(plot.points[0]!)}
            title={originLabel}
          />
          {plan.options.map((o, i) => {
            const name = stationName(o.station, locale) ?? t("slip.stationFallback");
            return (
              <span
                key={i}
                className={`${styles.pin} ${o.current === "DC" ? styles.pinDc : styles.pinAc} ${active === i ? styles.pinActive : ""}`}
                style={{ ...at(plot.points[i + 1]!), zIndex: active === i ? plan.options.length + 1 : plan.options.length - i }}
                title={`${name} · ${formatNumber(o.minutes, locale)} ${t("units.min")}`}
                onMouseEnter={() => onActive(i)}
                onMouseLeave={() => onActive(null)}
              >
                {i + 1}
              </span>
            );
          })}
        </div>
      )}
      <p className={styles.credit}>
        <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">
          {t("slip.mapCredit")}
        </a>
      </p>
    </div>
  );
}

const at = ({ x, y }: { x: number; y: number }): CSSProperties => ({ left: `${x}%`, top: `${y}%` });
