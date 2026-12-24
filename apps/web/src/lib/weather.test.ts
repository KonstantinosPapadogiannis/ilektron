import { forecastTime, formatDegrees } from "./weather";

describe("formatDegrees", () => {
  it.each([
    [11, "11\u202f°C"],
    [1.9, "2\u202f°C"],
    [34.5, "35\u202f°C"],
    [-2.5, "\u22123\u202f°C"],
    [-2.4, "\u22122\u202f°C"],
    [-0.4, "0\u202f°C"],
    [0, "0\u202f°C"],
  ])("prints %s °C as «%s»: whole degrees, halves away from zero, a real minus, never −0", (c, shown) => {
    expect(formatDegrees(c)).toBe(shown);
  });
});

describe("forecastTime", () => {
  // The plan's departure: "today" for the forecast's times.
  const TODAY = "2026-12-24T17:53:39Z";

  it("gives the clock alone on the plan's day, in Athens time", () => {
    expect(forecastTime("2026-12-24T18:00:00Z", TODAY, "el")).toEqual({ sameDay: true, text: "20:00" });
    expect(forecastTime("2026-12-24T17:14:59Z", TODAY, "en")).toEqual({ sameDay: true, text: "19:14" });
  });

  it("adds the weekday and the date on another day", () => {
    expect(forecastTime("2026-12-29T06:00:00Z", TODAY, "el")).toEqual({ sameDay: false, text: "Τρί 29/12, 08:00" });
    expect(forecastTime("2026-12-29T06:00:00Z", TODAY, "en")).toEqual({ sameDay: false, text: "Tue 29 Dec, 08:00" });
  });

  it("counts the days in Athens, not in UTC", () => {
    // 22:30 UTC on the 24th is 00:30 on the 25th in Athens.
    expect(forecastTime("2026-12-24T22:30:00Z", TODAY, "el")).toEqual({ sameDay: false, text: "Παρ 25/12, 00:30" });
  });
});
