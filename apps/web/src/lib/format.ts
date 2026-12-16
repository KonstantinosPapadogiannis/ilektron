import type { Locale } from "@/i18n";

const NUMBER_LOCALE: Record<Locale, string> = { el: "el-GR", en: "en-GB" };

/** Numbers as the mockup prints them: 4.591 in Greek, 4,591 in English. */
export function formatNumber(n: number, locale: Locale, maximumFractionDigits = 0): string {
  return new Intl.NumberFormat(NUMBER_LOCALE[locale], { maximumFractionDigits }).format(n);
}
