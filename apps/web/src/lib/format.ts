import type { Locale } from "@/i18n";

export const INTL_LOCALE: Record<Locale, string> = { el: "el-GR", en: "en-GB" };

/** Numbers as the mockup prints them: 4.591 in Greek, 4,591 in English. */
export function formatNumber(n: number, locale: Locale, maximumFractionDigits = 0): string {
  return new Intl.NumberFormat(INTL_LOCALE[locale], { maximumFractionDigits }).format(n);
}

/**
 * A moment as the stamps print it, in Greek time: «16 Δεκεμβρίου 2026, 14:32», "16 December 2026, 14:32".
 * Date and time are joined by hand: Intl puts «στις» / "at" between them.
 */
export function formatDateTime(iso: string, locale: Locale): string {
  const at = new Date(iso);
  const options = { timeZone: "Europe/Athens" } as const;
  const date = new Intl.DateTimeFormat(INTL_LOCALE[locale], { ...options, dateStyle: "long" }).format(at);
  const time = new Intl.DateTimeFormat(INTL_LOCALE[locale], { ...options, timeStyle: "short", hourCycle: "h23" }).format(at);
  return `${date}, ${time}`;
}
