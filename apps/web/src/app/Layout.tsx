import { useLayoutEffect } from "react";
import { useTranslation } from "react-i18next";
import { Outlet, useLocation } from "react-router-dom";

import { LogoTints } from "@/components/CarLogo/CarLogo";
import { SiteFooter } from "@/components/SiteFooter/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader/SiteHeader";
import { homePath, type Locale } from "@/i18n";

export function Layout({ lang }: { lang: Locale }) {
  const { t, i18n } = useTranslation();
  // On the home page the skip link goes straight to the charging slip, as in the mockup.
  const onHome = useLocation().pathname.replace(/(.)\/$/, "$1") === homePath(lang);

  // Runs before paint so the first frame already has the right language.
  useLayoutEffect(() => {
    if (i18n.language !== lang) void i18n.changeLanguage(lang);
    document.documentElement.lang = lang;
  }, [i18n, lang]);

  useLayoutEffect(() => {
    document.title = t("meta.title");
  }, [t, i18n.language]);

  return (
    <>
      <a className="skip" href={onHome ? "#plan" : "#main"}>
        {onHome ? t("home.skipToPlan") : t("skip")}
      </a>
      <SiteHeader />
      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>
      <SiteFooter />
      {/* The fills the tinted car logos refer to, for the planner's list and the fleet table alike. */}
      <LogoTints />
    </>
  );
}
