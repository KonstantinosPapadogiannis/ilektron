import { useLayoutEffect } from "react";
import { useTranslation } from "react-i18next";
import { Outlet } from "react-router-dom";

import { SiteFooter } from "@/components/SiteFooter/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader/SiteHeader";
import type { Locale } from "@/i18n";

export function Layout({ lang }: { lang: Locale }) {
  const { t, i18n } = useTranslation();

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
      <a className="skip" href="#main">
        {t("skip")}
      </a>
      <SiteHeader />
      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>
      <SiteFooter />
    </>
  );
}
