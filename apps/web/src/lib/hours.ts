/** A station's week on the slip (Φ4-T4), as groups of days: «Δευ–Παρ 08:00–21:00 · Σάβ 09:00–15:00». */
import type { Locale } from "@/i18n";
import type { HoursPeriod } from "@/lib/api/types";
import { INTL_LOCALE } from "@/lib/format";

const NAMES = new Map<Locale, string[]>();

/** Monday to Sunday, short: «Δευ», "Mon". 1 January 2024 was a Monday. */
function weekdayNames(locale: Locale): string[] {
  let names = NAMES.get(locale);
  if (!names) {
    const format = new Intl.DateTimeFormat(INTL_LOCALE[locale], { weekday: "short", timeZone: "UTC" });
    names = Array.from({ length: 7 }, (_, i) => format.format(Date.UTC(2024, 0, 1 + i)));
    NAMES.set(locale, names);
  }
  return names;
}

/**
 * Days in a row that keep the same hours: «Δευ–Παρ», with that day's periods, «08:00–14:00».
 * `days` is null when all seven keep them, which the slip writes as the mockup did: «Ωράριο 07:00–23:00».
 */
export interface DayGroup {
  days: string | null;
  periods: string[];
}

/**
 * The week as groups of days in a row that keep the same hours, the days as Intl names them.
 * Closed days are left out; the periods come sorted, as the API sends them, and their times are
 * printed as given, so 23:59 ends a day and an end before the start is past midnight.
 */
export function weekGroups(periods: readonly HoursPeriod[], locale: Locale): DayGroup[] {
  const byDay = new Map<number, string[]>();
  for (const { weekday, begin, end } of periods) byDay.set(weekday, [...(byDay.get(weekday) ?? []), `${begin}–${end}`]);
  const runs: { from: number; to: number; periods: string[] }[] = [];
  for (let day = 1; day <= 7; day++) {
    const hours = byDay.get(day);
    if (!hours) continue;
    const last = runs.at(-1);
    if (last && last.to === day - 1 && last.periods.join() === hours.join()) last.to = day;
    else runs.push({ from: day, to: day, periods: hours });
  }
  const names = weekdayNames(locale);
  return runs.map(({ from, to, periods }) => ({
    days: from === 1 && to === 7 ? null : to > from ? `${names[from - 1]}–${names[to - 1]}` : names[from - 1]!,
    periods,
  }));
}
