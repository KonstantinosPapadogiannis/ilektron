import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import { useStationsSummary } from "@/lib/api/queries";
import { formatNumber } from "@/lib/format";

import styles from "./Sticker.module.css";

/** The live station count from ΜΥΦΑΗ, stuck on the hero photo. */
export function Sticker() {
  const { t } = useTranslation();
  const locale = useLocale();
  const summary = useStationsSummary();
  const failed = summary.isError && !summary.data;

  return (
    <p className={styles.sticker} aria-live="polite" aria-busy={summary.isPending}>
      {summary.data && <strong className={styles.total}>{formatNumber(summary.data.total, locale)}</strong>}
      {summary.isPending && <span className={`${styles.total} ${styles.skeleton}`} aria-hidden="true" />}
      <span className={styles.text}>{failed ? t("common.loadFail") : t("hero.sticker")}</span>
    </p>
  );
}
