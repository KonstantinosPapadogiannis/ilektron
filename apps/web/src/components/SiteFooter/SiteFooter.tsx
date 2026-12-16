import { useTranslation } from "react-i18next";

import { Wordmark } from "@/components/Wordmark/Wordmark";
import { homePath } from "@/i18n";
import { useLocale } from "@/i18n/useLocale";

import styles from "./SiteFooter.module.css";

// Every source we show data or photos from, with the attribution its licence asks for.
const SOURCES = [
  { key: "footer.myfah", href: "https://electrokinisi.yme.gov.gr/public/HelpMyfah/PublicData/" },
  { label: "Open EV Data", href: "https://github.com/KilowattApp/open-ev-data" },
  { label: "OpenStreetMap", href: "https://www.openstreetmap.org/copyright" },
  { label: "Protomaps", href: "https://protomaps.com" },
  { key: "footer.photos", href: "https://unsplash.com/license" },
] as const;

export function SiteFooter() {
  const { t } = useTranslation();
  const home = homePath(useLocale());

  return (
    <footer className={styles.foot}>
      <div className="wrap">
        <div className={styles.top}>
          <p className={styles.mark} aria-hidden="true">
            <Wordmark />
          </p>
          <nav className={styles.nav} aria-label={t("footer.navLabel")}>
            <div>
              <h2>{t("footer.product")}</h2>
              <a href={`${home}#plan`}>{t("nav.plan")}</a>
              <a href={`${home}#points`}>{t("nav.points")}</a>
              <a href={`${home}#fleet`}>{t("nav.fleet")}</a>
              <a href={`${home}#networks`}>{t("nav.networks")}</a>
            </div>
            <div>
              <h2>{t("footer.for")}</h2>
              <a href={`${home}#contact`}>{t("footer.rental")}</a>
              <a href={`${home}#contact`}>{t("footer.leasing")}</a>
              <a href={`${home}#contact`}>{t("footer.sharing")}</a>
              <a href={`${home}#drivers`}>{t("nav.drivers")}</a>
            </div>
            <div>
              <h2>{t("footer.data")}</h2>
              {SOURCES.map((s) => (
                <a key={s.href} href={s.href} rel="noopener" target="_blank">
                  {"key" in s ? t(s.key) : s.label}
                </a>
              ))}
            </div>
          </nav>
        </div>
        <div className={styles.legal}>
          <p>{t("footer.dataLegal")}</p>
          <p>{t("footer.live")}</p>
          <p>{t("footer.trademarks")}</p>
          <p className={styles.copy}>© 2026 ilektron</p>
        </div>
      </div>
    </footer>
  );
}
