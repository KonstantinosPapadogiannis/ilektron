/** How the forecast at the charge prints (M19, ADR 0029): whole degrees, and times in Greek time. */
import type { Locale } from "@/i18n";

import { INTL_LOCALE } from "./format";

const TZ = "Europe/Athens";

/**
 * Whole degrees with halves away from zero, the rounding the API bands on, so «35 °C» is always hot.
 * A real minus (U+2212) and a narrow no-break space before °C (U+202F); never «−0 °C».
 */
export function formatDegrees(c: number): string {
  const n = Math.sign(c) * Math.round(Math.abs(c)) || 0;
  return `${n < 0 ? "\u2212" : ""}${Math.abs(n)}\u202f°C`;
}

const dayKey = (at: Date) => new Intl.DateTimeFormat("en-CA", { timeZone: TZ, dateStyle: "short" }).format(at);

/**
 * A forecast's time in Athens: the clock alone on the day of `today` («20:00»), with the weekday and the
 * date on any other day («Τρί 29/12, 08:00», "Tue 29 Dec, 08:00").
 */
export function forecastTime(iso: string, today: string, locale: Locale): { sameDay: boolean; text: string } {
  const at = new Date(iso);
  const intl = INTL_LOCALE[locale];
  const clock = new Intl.DateTimeFormat(intl, { timeZone: TZ, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(at);
  if (dayKey(at) === dayKey(new Date(today))) return { sameDay: true, text: clock };
  const weekday = new Intl.DateTimeFormat(intl, { timeZone: TZ, weekday: "short" }).format(at);
  const date = new Intl.DateTimeFormat(intl, { timeZone: TZ, day: "numeric", month: locale === "el" ? "numeric" : "short" }).format(at);
  return { sameDay: false, text: `${weekday} ${date}, ${clock}` };
}
