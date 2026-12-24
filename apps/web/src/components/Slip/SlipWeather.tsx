import { Trans, useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import type { Weather } from "@/lib/api/types";
import { forecastTime, formatDegrees } from "@/lib/weather";

import styles from "./SlipWeather.module.css";

const LABEL_ID = "slip-weather-label";

const ICONS = {
  cold: (
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
      <path d="M12 2v20M3.3 7l17.4 10M3.3 17L20.7 7" />
      <path d="M9 3.5l3 2.5 3-2.5M9 20.5l3-2.5 3 2.5M3.6 10.6l3.6-1.3-.6-3.8M17.4 18.5l-.6-3.8 3.6-1.3M3.6 13.4l3.6 1.3-.6 3.8M17.4 5.5l-.6 3.8 3.6 1.3" />
    </svg>
  ),
  hot: (
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
      <circle cx="12" cy="12" r="4.2" />
      <path d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8" />
    </svg>
  ),
};

interface SlipWeatherProps {
  /** The plan's `weather`; null when the answer has none. */
  weather: Weather | null;
  /** The plan's departure: a time on its day prints without the date. */
  today: string;
}

/**
 * The forecast at station 1 on the slip's stub (M19, design/mockup-weather, ADR 0029). Mild, it is one more
 * printed fact; cold or hot, a black panel that says what it does to the charge, then what to do. It changes
 * no figure on the slip, and says so.
 */
export function SlipWeather({ weather, today }: SlipWeatherProps) {
  const { t } = useTranslation();
  const locale = useLocale();
  if (!weather) return null;

  const label = (
    <h3 id={LABEL_ID} className={styles.label}>
      {t("weather.label.slip")}
    </h3>
  );
  const { status, temp_c: temp, at, forecast_updated_at: issuedAt, band, source } = weather;

  if (status !== "ok" || temp == null || at == null || issuedAt == null || band == null) {
    return (
      <section className={styles.wx} aria-labelledby={LABEL_ID}>
        {label}
        <div className={styles.blank}>
          <p className={styles.blankTitle}>{t("weather.unavailable.title")}</p>
          {status === "beyond_horizon" && <p>{t("weather.beyondHorizon")}</p>}
          <p>{t("weather.unavailable.text")}</p>
        </div>
      </section>
    );
  }

  const when = forecastTime(at, today, locale);
  const read = (
    <p className={styles.read}>
      <b className={styles.temp}>{formatDegrees(temp)}</b>
      <span className={styles.when}>{when.sameDay ? t("weather.today", { time: when.text }) : when.text}</span>
    </p>
  );
  // The issue time and the credit sit next to the value, whatever the band.
  const credit = (
    <p className={styles.src}>
      <span>{t("weather.issued", { time: forecastTime(issuedAt, today, locale).text })}</span>
      <br />
      <span>
        <Trans
          i18nKey="weather.source"
          values={{ name: source.name }}
          // Not <link>: Trans parses it as HTML's void element and the name falls out of the anchor.
          components={{ credit: <a href={source.license_url} target="_blank" rel="noopener" /> }}
        />
      </span>
    </p>
  );

  if (band === "mild") {
    return (
      <section className={styles.wx} aria-labelledby={LABEL_ID}>
        {label}
        {read}
        {credit}
      </section>
    );
  }

  // What the band does to the charge is stated first, with what the slip leaves out; the rest are actions.
  const slower = weather.advice.filter((key) => key.endsWith(".slower"));
  const actions = weather.advice.filter((key) => !key.endsWith(".slower"));
  return (
    <section className={`${styles.wx} ${styles.alert}`} aria-labelledby={LABEL_ID}>
      <div className={styles.panel}>
        <div className={styles.top}>
          <span className={styles.icon} role="img" aria-label={t(`weather.band.${band}`)}>
            {ICONS[band]}
          </span>
          {label}
        </div>
        {read}
        {slower.length > 0 && (
          <p className={styles.slower}>{[...slower.map((key) => t(key)), t(`weather.slipTimes.${band}`)].join(" ")}</p>
        )}
        {actions.length > 0 && (
          <ul className={styles.advice}>
            {actions.map((key) => (
              <li key={key}>{t(key)}</li>
            ))}
          </ul>
        )}
      </div>
      {credit}
    </section>
  );
}
