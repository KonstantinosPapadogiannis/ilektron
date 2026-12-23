import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import { useMeta, useNetworks, useStationsSummary } from "@/lib/api/queries";
import type { Network } from "@/lib/api/types";
import { formatDateTime, formatNumber } from "@/lib/format";
import { networkLogo } from "@/lib/logos";

import styles from "./Networks.module.css";

/** Networks with a row of their own; the rest share one line under the table, as in the mockup. */
export const NETS_SHOWN = 12;

/** The rows the networks will fill, fading down the table: logos run to different widths, as real ones do. */
const GHOSTS = ["", styles.gLogoB, styles.gLogoC, styles.gLogoD];

/** The strongest chargers' places: names and towns of different lengths. */
const STRONG_GHOSTS = [styles.gNameA, styles.gNameB, styles.gNameC, styles.gNameA, styles.gNameB];

/** The network's logo when we have one, else its name. */
function NetworkName({ network }: { network: Network }) {
  const logo = networkLogo(network.slug) ?? networkLogo(network.display_name);
  return logo ? (
    <span className={styles.net}>
      <span className={styles.netLogo}>
        <img
          src={logo.src}
          alt={network.display_name}
          className={logo.light ? styles.light : undefined}
          loading="lazy"
          decoding="async"
        />
      </span>
    </span>
  ) : (
    <span className={styles.net}>
      <span className={styles.netName}>{network.display_name}</span>
    </span>
  );
}

/** Where the station data comes from and when it was last read; blank lines until both answer. */
function Stamp() {
  const { t } = useTranslation();
  const locale = useLocale();
  const meta = useMeta();
  const summary = useStationsSummary();
  const updated_at = meta.data?.sync_status.latest
    .map((r) => r.finished_at)
    .filter((d): d is string => d !== null)
    .sort()
    .at(-1);
  const stations = summary.data?.total_stations;

  if (updated_at === undefined || stations === undefined) {
    const failed = meta.isError || summary.isError;
    return (
      <div className={`${styles.stampBlank} ${failed ? "" : styles.busy}`} aria-hidden="true">
        <span className={styles.blank} />
        <span className={`${styles.blank} ${styles.blankEnd}`} />
      </div>
    );
  }
  return <p className={styles.stamp}>{t("networks.stamp", { count: stations, updated: formatDateTime(updated_at, locale) })}</p>;
}

/** The most powerful chargers in the country, from /stations/summary. */
function Strongest() {
  const { t } = useTranslation();
  const locale = useLocale();
  const summary = useStationsSummary();
  const stations = summary.data?.most_powerful;
  // An answer without the list is a failure too: the list stays blank and offers the same retry.
  const failed = (summary.isError && !summary.data) || (!!summary.data && !stations?.length);
  const busy = !stations?.length && !failed;

  return (
    <aside className={styles.strongest} aria-labelledby="strongest-title" aria-busy={busy}>
      <h3 id="strongest-title">{t("networks.strongTitle")}</h3>
      {stations?.length ? (
        <ol>
          {stations.map((s) => (
            <li key={s.id}>
              <b>
                {formatNumber(Number(s.max_dc_kw), locale)}
                <small>{t("units.kw")}</small>
              </b>
              <span>
                {s.name ?? s.brand ?? t("slip.stationFallback")}
                {s.address.city && <em>{s.address.city}</em>}
              </span>
            </li>
          ))}
        </ol>
      ) : (
        <>
          <div className={styles.status}>
            <p aria-live="polite">{failed ? t("networks.strongFail") : t("networks.strongLoading")}</p>
            {failed && (
              <button
                type="button"
                className={`btn btn--line ${styles.retry}`}
                disabled={summary.isFetching}
                onClick={() => void summary.refetch()}
              >
                {t("common.retry")}
              </button>
            )}
          </div>
          {/* The places the chargers will fill: they sweep while loading and stop as dashed outlines when failed. */}
          <ol className={styles.ghostList} aria-hidden="true">
            {STRONG_GHOSTS.map((name, i) => (
              <li key={i}>
                <span className={`${styles.g} ${styles.gKw}`} />
                <span className={styles.gPlace}>
                  <span className={`${styles.g} ${styles.gName} ${name}`} />
                  <span className={`${styles.g} ${styles.gCity}`} />
                </span>
              </li>
            ))}
          </ol>
        </>
      )}
    </aside>
  );
}

/** Every charging network in ΜΥΦΑΗ with its stations, the ones with DC and its strongest charger. */
export function Networks() {
  const { t } = useTranslation();
  const locale = useLocale();
  const networks = useNetworks();

  // Nothing to list is a failure too: the table stays blank and offers the same retry.
  const failed = (networks.isError && !networks.data) || networks.data?.length === 0;
  const list = failed ? undefined : networks.data;
  const sorted = useMemo(() => list && [...list].sort((a, b) => b.station_count - a.station_count), [list]);
  const busy = !sorted && !failed;
  const fmt = (n: number) => formatNumber(n, locale);

  const top = sorted?.slice(0, NETS_SHOWN);
  const rest = sorted?.slice(NETS_SHOWN) ?? [];
  const max = top?.[0]?.station_count ?? 0;

  return (
    <section className={styles.networks} id="networks" aria-labelledby="networks-title">
      <div className={`wrap ${styles.inner}`}>
        <div className={styles.head}>
          <h2 id="networks-title">{t("networks.title")}</h2>
          <p>{t("networks.text")}</p>
          <Stamp />
        </div>

        <table className={styles.nets} aria-busy={busy}>
          <caption className="sr-only">{t("networks.caption")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("networks.colName")}</th>
              <th scope="col" className={`${styles.num} ${styles.colCount}`}>
                {t("networks.colStations")}
              </th>
            </tr>
          </thead>
          <tbody>
            {top?.map((n) => (
              <tr key={n.slug}>
                <td>
                  <NetworkName network={n} />
                </td>
                <td className={`${styles.num} ${styles.colCount}`}>
                  <span className={styles.count}>
                    <span className={styles.track} aria-hidden="true">
                      <i style={{ width: `${Math.max(3, (n.station_count / max) * 100).toFixed(1)}%` }} />
                    </span>
                    <span className={styles.countN}>{fmt(n.station_count)}</span>
                  </span>
                </td>
              </tr>
            ))}

            {rest.length > 0 && (
              <tr className={styles.more}>
                <td colSpan={2}>
                  {t("networks.otherNets", {
                    count: rest.length,
                    list: rest.map((n) => `${n.display_name} (${fmt(n.station_count)})`).join(", "),
                  })}
                </td>
              </tr>
            )}

            {!sorted && (
              <>
                <tr className={styles.status}>
                  <td colSpan={2}>
                    <div className={styles.say} aria-live="polite">
                      {failed ? (
                        <>
                          <p className={styles.failTitle}>{t("networks.failTitle")}</p>
                          <p>{t("networks.failText")}</p>
                        </>
                      ) : (
                        <p>{t("networks.loading")}</p>
                      )}
                    </div>
                    {failed && (
                      <button
                        type="button"
                        className={`btn btn--line ${styles.retry}`}
                        disabled={networks.isFetching}
                        onClick={() => void networks.refetch()}
                      >
                        {t("common.retry")}
                      </button>
                    )}
                  </td>
                </tr>
                {/* The rows the networks will fill, in the real columns. */}
                {GHOSTS.map((logo, i) => (
                  <tr key={i} className={styles.ghost} aria-hidden="true">
                    <td>
                      <span className={styles.net}>
                        <span className={`${styles.g} ${styles.gLogo} ${logo}`} />
                      </span>
                    </td>
                    <td className={`${styles.num} ${styles.colCount}`}>
                      <span className={styles.count}>
                        <span className={`${styles.g} ${styles.gTrack}`} />
                        <span className={`${styles.g} ${styles.gNum}`} />
                      </span>
                    </td>
                  </tr>
                ))}
              </>
            )}
          </tbody>
        </table>

        <Strongest />
      </div>
    </section>
  );
}
