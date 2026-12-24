import type { HoursPeriod } from "@/lib/api/types";

import { weekGroups } from "./hours";

const period = (weekday: number, begin: string, end: string): HoursPeriod => ({ weekday, begin, end });
/** The same hours on every day from `from` to `to`, ISO weekdays. */
const days = (from: number, to: number, begin: string, end: string) =>
  Array.from({ length: to - from + 1 }, (_, i) => period(from + i, begin, end));

it("joins the days in a row that keep the same hours", () => {
  expect(weekGroups(days(1, 5, "08:00", "21:00"), "el")).toEqual([{ days: "Δευ–Παρ", periods: ["08:00–21:00"] }]);
  expect(weekGroups(days(1, 5, "08:00", "21:00"), "en")).toEqual([{ days: "Mon–Fri", periods: ["08:00–21:00"] }]);
});

it("names a day on its own", () => {
  expect(weekGroups([period(6, "09:00", "15:00")], "el")).toEqual([{ days: "Σάβ", periods: ["09:00–15:00"] }]);
});

it("keeps a day's periods together, then the next group", () => {
  const week = [...days(1, 5, "08:00", "14:00"), ...days(1, 5, "17:00", "21:00"), period(6, "09:00", "15:00")];
  week.sort((a, b) => a.weekday - b.weekday || a.begin.localeCompare(b.begin)); // as the API sends them
  expect(weekGroups(week, "el")).toEqual([
    { days: "Δευ–Παρ", periods: ["08:00–14:00", "17:00–21:00"] },
    { days: "Σάβ", periods: ["09:00–15:00"] },
  ]);
});

it("does not join days that share only a period", () => {
  const week = [period(1, "08:00", "14:00"), period(1, "17:00", "21:00"), period(2, "08:00", "14:00")];
  expect(weekGroups(week, "en")).toEqual([
    { days: "Mon", periods: ["08:00–14:00", "17:00–21:00"] },
    { days: "Tue", periods: ["08:00–14:00"] },
  ]);
});

it("keeps apart days with the same hours that are not in a row", () => {
  expect(weekGroups([period(1, "08:00", "21:00"), period(2, "09:00", "17:00"), period(3, "08:00", "21:00")], "el")).toEqual([
    { days: "Δευ", periods: ["08:00–21:00"] },
    { days: "Τρί", periods: ["09:00–17:00"] },
    { days: "Τετ", periods: ["08:00–21:00"] },
  ]);
});

it("leaves out the days the station is closed", () => {
  expect(weekGroups([period(1, "08:00", "21:00"), period(3, "08:00", "21:00")], "en")).toEqual([
    { days: "Mon", periods: ["08:00–21:00"] },
    { days: "Wed", periods: ["08:00–21:00"] },
  ]);
});

it("names no days when every day keeps the same hours, as the mockup's «Ωράριο 07:00–23:00»", () => {
  expect(weekGroups(days(1, 7, "07:00", "23:00"), "el")).toEqual([{ days: null, periods: ["07:00–23:00"] }]);
  const split = [...days(1, 7, "08:00", "14:00"), ...days(1, 7, "17:00", "21:00")];
  split.sort((a, b) => a.weekday - b.weekday || a.begin.localeCompare(b.begin));
  expect(weekGroups(split, "en")).toEqual([{ days: null, periods: ["08:00–14:00", "17:00–21:00"] }]);
  // Six days in a row are still named: the seventh is closed.
  expect(weekGroups(days(1, 6, "07:00", "23:00"), "el")).toEqual([{ days: "Δευ–Σάβ", periods: ["07:00–23:00"] }]);
});

it("prints the times as the registry gives them, the end of the day and nights included", () => {
  expect(weekGroups(days(1, 6, "06:00", "23:59"), "el")).toEqual([{ days: "Δευ–Σάβ", periods: ["06:00–23:59"] }]);
  expect(weekGroups(days(5, 6, "20:00", "02:00"), "en")).toEqual([{ days: "Fri–Sat", periods: ["20:00–02:00"] }]);
});

it("has no group without a period", () => {
  expect(weekGroups([], "el")).toEqual([]);
});
