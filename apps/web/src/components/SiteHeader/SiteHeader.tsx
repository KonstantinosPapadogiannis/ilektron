import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { Wordmark } from "@/components/Wordmark/Wordmark";
import { homePath, LOCALES, switchLocalePath } from "@/i18n";
import { useLocale } from "@/i18n/useLocale";

import styles from "./SiteHeader.module.css";

const NAV = ["plan", "points", "fleet", "networks", "drivers"] as const;

export function SiteHeader() {
  const { t } = useTranslation();
  const locale = useLocale();
  const { pathname, search, hash } = useLocation();
  const navigate = useNavigate();
  const home = homePath(locale);

  return (
    <header className={styles.top}>
      <div className={`${styles.inner} wrap`}>
        <Link className={styles.mark} to={home} aria-label={t("header.markLabel")}>
          <Wordmark />
        </Link>
        <nav className={styles.nav} aria-label={t("header.navLabel")}>
          {NAV.map((id) => (
            <a key={id} href={`${home}#${id}`}>
              {t(`nav.${id}`)}
            </a>
          ))}
        </nav>
        <div className={styles.end}>
          <div className={styles.lang} role="group" aria-label={t("header.langLabel")}>
            {LOCALES.map((l) => (
              <button
                key={l}
                type="button"
                lang={l}
                aria-pressed={l === locale}
                onClick={() => {
                  if (l !== locale) navigate(switchLocalePath(pathname, l) + search + hash);
                }}
              >
                {l.toUpperCase()}
              </button>
            ))}
          </div>
          <a className="btn btn--ink" href={`${home}#contact`}>
            {t("header.cta")}
          </a>
        </div>
      </div>
    </header>
  );
}
