import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import { useStationsSummary } from "@/lib/api/queries";
import type { StationsSummary } from "@/lib/api/types";
import { formatNumber } from "@/lib/format";

import styles from "./Drivers.module.css";

/** The facts under the text, in the mockup's order. */
const FACTS = ["dc_150kw_plus", "dc_50kw_plus", "ccs_points"] as const;
type Fact = (typeof FACTS)[number];

/** Each fact's figure; null when the summary cannot give it. */
function factValues(summary: StationsSummary): Record<Fact, number | null> {
  return {
    dc_150kw_plus: summary.dc_150kw_plus ?? null,
    dc_50kw_plus: summary.dc_50kw_plus ?? null,
    ccs_points: summary.sockets?.find((s) => s.socket === "T2_COMBO")?.count ?? null,
  };
}

/** What the driver gets with the keys, and three country-wide figures from /stations/summary. */
export function Drivers() {
  const { t } = useTranslation();
  const locale = useLocale();
  const summary = useStationsSummary();
  const values = summary.data && factValues(summary.data);

  return (
    <section className={styles.drivers} id="drivers" aria-labelledby="drivers-title">
      <div className={`wrap ${styles.inner}`}>
        <div className={styles.text}>
          <h2 id="drivers-title">{t("drivers.title")}</h2>
          <p>{t("drivers.text1")}</p>
          <p>{t("drivers.text2")}</p>
          {values ? (
            <dl className={styles.facts}>
              {FACTS.filter((key) => values[key] != null).map((key) => (
                <div key={key}>
                  <dt>{t(`drivers.facts.${key}`)}</dt>
                  <dd>{formatNumber(values[key]!, locale)}</dd>
                </div>
              ))}
            </dl>
          ) : (
            // The labels with a ruled blank for each figure: they breathe while the summary is coming and
            // stay still if it failed. The failure is said once, beside the strongest chargers, with its retry.
            <dl className={`${styles.facts} ${summary.isError ? "" : styles.busy}`} aria-hidden="true">
              {FACTS.map((key) => (
                <div key={key}>
                  <dt>{t(`drivers.facts.${key}`)}</dt>
                  <dd>
                    <span className={styles.blank} />
                  </dd>
                </div>
              ))}
            </dl>
          )}
        </div>
        <figure className={styles.photo}>
          <img
            src="/img/driver-id4.jpg"
            width={1600}
            height={1067}
            loading="lazy"
            decoding="async"
            alt={t("drivers.photoAlt")}
          />
        </figure>
      </div>
    </section>
  );
}
