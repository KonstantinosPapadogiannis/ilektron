import { useTranslation } from "react-i18next";

import { Planner } from "@/components/Planner/Planner";
import { Sticker } from "@/components/Sticker/Sticker";

import styles from "./Hero.module.css";

// The question a rental desk asks every morning, answered by the planner below it.
export function Hero() {
  const { t } = useTranslation();
  return (
    <section className={`${styles.hero} wrap`} aria-labelledby="hero-title">
      <div className={styles.copy}>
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
        <Planner />
      </div>
      <figure className={styles.photo}>
        <img src="/img/handover-charger.jpg" width={1200} height={1800} alt={t("hero.photoAlt")} fetchPriority="high" />
        <Sticker />
      </figure>
    </section>
  );
}
