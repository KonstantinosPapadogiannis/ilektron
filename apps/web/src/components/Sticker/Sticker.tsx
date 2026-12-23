import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import { useStationsSummary } from "@/lib/api/queries";
import { formatNumber } from "@/lib/format";

import styles from "./Sticker.module.css";

/**
 * The live station count from ΜΥΦΑΗ, stuck on the hero photo. It is decoration that carries a
 * number, so it slaps on with the number or never appears: no placeholder, no error.
 */
export function Sticker() {
  const { t } = useTranslation();
  const locale = useLocale();
  const summary = useStationsSummary();
  if (!summary.data) return null;

  return (
    <p className={styles.sticker}>
      <strong className={styles.total}>{formatNumber(summary.data.total_stations, locale)}</strong>
      <span className={styles.text}>{t("hero.sticker")}</span>
    </p>
  );
}
