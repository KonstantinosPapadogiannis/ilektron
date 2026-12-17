import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import { useMeta, useNetworks, useStationsSummary } from "@/lib/api/queries";
import type { Network } from "@/lib/api/types";
import { formatDateTime, formatNumber } from "@/lib/format";
import { networkLogo } from "@/lib/logos";
import { stationName } from "@/lib/plan";

import styles from "./Networks.module.css";

/** Networks with a row of their own; the rest share one line under the table, as in the mockup. */
export const NETS_SHOWN = 12;

/** The rows the networks will fill, fading down the table: logos run to different widths, as real ones do. */
const GHOSTS = ["", styles.gLogoB, styles.gLogoC, styles.gLogoD];

/** The strongest chargers' places: names and towns of different lengths. */
const STRONG_GHOSTS = [styles.gNameA, styles.gNameB, styles.gNameC, styles.gNameA, styles.gNameB];

/** Only plain web links from the data become links. */
const webLink = (url: string | null | undefined) => (url && /^https?:\/\//i.test(url) ? url : null);

/** The network's logo when we have one, else its name. */
function NetworkName({ network }: { network: Network }) {
  const logo = networkLogo(network.slug) ?? networkLogo(network.name);
  const href = webLink(network.website);
  const content = logo ? (
    <span className={styles.netLogo}>
      <img
        src={logo.src}
        alt={network.name}
        className={logo.light ? styles.light : undefined}
        loading="lazy"
        decoding="async"
      />
    </span>
  ) : (
    <span className={styles.netName}>{network.name}</span>
  );
  return href ? (
    <a className={styles.net} href={href} target="_blank" rel="noopener noreferrer">
      {content}
    </a>
  ) : (
    <span className={styles.net}>{content}</span>
  );
}

/** Where the station data comes from and when it was last read; blank lines until /meta answers. */
function Stamp() {
  const { t } = useTranslation();
  const locale = useLocale();
  const meta = useMeta();
  if (!meta.data) {
    return (
      <div className={`${styles.stampBlank} ${meta.isError ? "" : styles.busy}`} aria-hidden="true">
        <span className={styles.blank} />
        <span className={`${styles.blank} ${styles.blankEnd}`} />
      </div>
    );
  }
  const { stations, updated_at } = meta.data.myfah;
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
                {formatNumber(s.max_dc_kw, locale)}
                <small>{t("units.kw")}</small>
              </b>
              <span>
                {stationName(s, locale) ?? t("slip.stationFallback")}
                {s.address?.city && <em>{s.address.city}</em>}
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
  const sorted = useMemo(() => list && [...list].sort((a, b) => b.stations - a.stations), [list]);
  const busy = !sorted && !failed;
  const fmt = (n: number) => formatNumber(n, locale);

  const top = sorted?.slice(0, NETS_SHOWN);
  const rest = sorted?.slice(NETS_SHOWN) ?? [];
  const max = top?.[0]?.stations ?? 0;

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
              <th scope="col" className={`${styles.num} ${styles.colDc}`}>
                {t("networks.colDc")}
              </th>
              <th scope="col" className={`${styles.num} ${styles.colMax}`}>
                {t("networks.colMax")}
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
                      <i style={{ width: `${Math.max(3, (n.stations / max) * 100).toFixed(1)}%` }} />
                    </span>
                    <span className={styles.countN}>{fmt(n.stations)}</span>
                  </span>
                </td>
                <td className={`${styles.num} ${styles.colDc}`}>{fmt(n.dc_stations)}</td>
                <td className={`${styles.num} ${styles.colMax}`}>
                  {n.max_dc_kw ? (
                    <>
                      {fmt(n.max_dc_kw)}
                      <small>{t("units.kw")}</small>
                    </>
                  ) : (
                    <span className={styles.none}>{t("common.acOnly")}</span>
                  )}
                </td>
              </tr>
            ))}

            {rest.length > 0 && (
              <tr className={styles.more}>
                <td colSpan={4}>
                  {t("networks.otherNets", {
                    count: rest.length,
                    list: rest.map((n) => `${n.name} (${fmt(n.stations)})`).join(", "),
                  })}
                </td>
              </tr>
            )}

            {!sorted && (
              <>
                <tr className={styles.status}>
                  <td colSpan={4}>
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
                    <td className={`${styles.num} ${styles.colDc}`}>
                      <span className={`${styles.g} ${styles.gNum} ${styles.gNumS}`} />
                    </td>
                    <td className={`${styles.num} ${styles.colMax}`}>
                      <span className={`${styles.g} ${styles.gNum}`} />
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
