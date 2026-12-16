import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { homePath } from "@/i18n";
import { useLocale } from "@/i18n/useLocale";

import styles from "./Home.module.css";

export function NotFound() {
  const { t } = useTranslation();
  const home = homePath(useLocale());
  return (
    <section className={`${styles.hero} wrap`} aria-labelledby="nf-title">
      <div>
        <h1 id="nf-title" className={styles.title}>
          {t("notFound.title")}
        </h1>
        <p className={styles.lede}>{t("notFound.body")}</p>
        <p className={styles.lede}>
          <Link className="btn btn--ink" to={home}>
            {t("notFound.home")}
          </Link>
        </p>
      </div>
    </section>
  );
}
