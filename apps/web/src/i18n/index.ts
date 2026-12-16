import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import el from "./el.json";
import en from "./en.json";

export const LOCALES = ["el", "en"] as const;
export type Locale = (typeof LOCALES)[number];
export const DEFAULT_LOCALE: Locale = "el";

/** Greek lives at the root, English under /en. */
export function localeFromPath(pathname: string): Locale {
  return pathname === "/en" || pathname.startsWith("/en/") ? "en" : DEFAULT_LOCALE;
}

/** The same page in another locale: "/en/map" <-> "/map". */
export function switchLocalePath(pathname: string, to: Locale): string {
  const bare = localeFromPath(pathname) === "en" ? pathname.slice(3) || "/" : pathname;
  if (to === DEFAULT_LOCALE) return bare;
  return bare === "/" ? "/en" : `/en${bare}`;
}

export function homePath(locale: Locale): string {
  return locale === DEFAULT_LOCALE ? "/" : "/en";
}

void i18n.use(initReactI18next).init({
  resources: { el: { translation: el }, en: { translation: en } },
  lng: typeof window === "undefined" ? DEFAULT_LOCALE : localeFromPath(window.location.pathname),
  fallbackLng: DEFAULT_LOCALE,
  supportedLngs: LOCALES,
  interpolation: { escapeValue: false },
  returnNull: false,
});

export default i18n;
