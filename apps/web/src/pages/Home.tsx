import { useTranslation } from "react-i18next";

import styles from "./Home.module.css";

// Φ0 shell: the hero copy only. Planner slip, live numbers and the rest of the
// approved mockup arrive in Φ5 once the API serves them.
export function Home() {
  const { t } = useTranslation();
  return (
    <section className={`${styles.hero} wrap`} aria-labelledby="hero-title">
      <div>
        <h1 id="hero-title" className={styles.title}>
          <span className={styles.line}>
            <span>{t("home.h1a")}</span>
          </span>
          <span className={styles.line}>
            <span>{t("home.h1b")}</span>
          </span>
          <span className={styles.line}>
            <span>{t("home.h1c")}</span>
          </span>
        </h1>
        <p className={styles.lede}>{t("home.lede")}</p>
      </div>
    </section>
  );
}
