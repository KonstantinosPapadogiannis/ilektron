import { getDefaultNormalizer, screen, within } from "@testing-library/react";

import i18n from "@/i18n";
import type { Weather } from "@/lib/api/types";
import { renderWithProviders } from "@/test/providers";

import { SlipWeather } from "./SlipWeather";

const el = (key: string, options?: object) => i18n.t(key, { lng: "el", ...options });

// The plan's departure (docs/evidence/phi4b-weather/plan-1.json): "today" for the forecast's times.
const TODAY = "2026-12-24T17:53:39Z";
const SOURCE = { name: "MET Norway", attribution: "Data from MET Norway", license_url: "https://api.met.no/doc/License" };
const NONE = { temp_c: null, at: null, forecast_updated_at: null, band: null, advice: [] };

// The four states of the mockup (design/mockup-weather/weather.js), with the advice advice.py gives now.
// mild: plan-1's weather as the API returned it on 2026-12-24.
const MILD: Weather = {
  status: "ok",
  temp_c: 11.0,
  at: "2026-12-24T18:00:00Z",
  forecast_updated_at: "2026-12-24T17:14:59Z",
  band: "mild",
  advice: [],
  limits_status: "approved",
  source: SOURCE,
};
// cold: MET's step for station 1's cell on 29/12 06:00 UTC in the same answer
// (docs/evidence/phi4b-weather-t2/met-steps-37.93-23.93.json).
const COLD: Weather = {
  ...MILD,
  temp_c: 1.9,
  at: "2026-12-29T06:00:00Z",
  band: "cold",
  advice: ["weather.advice.cold.precondition", "weather.advice.cold.cabin", "weather.advice.cold.slower"],
};
// hot: a TEST VALUE, not a forecast (the hot case of tests/domain/test_weather_advice.py).
const HOT: Weather = { ...MILD, temp_c: 41.0, band: "hot", advice: ["weather.advice.hot.cabin", "weather.advice.hot.slower"] };
const UNAVAILABLE: Weather = { status: "unavailable", ...NONE, limits_status: "approved", source: SOURCE };

const badge = () => screen.getByRole("region", { name: el("weather.label.slip") });
// The default normalizer turns the narrow no-break space (U+202F) into a plain one; the degrees keep it.
const exact = { normalizer: getDefaultNormalizer({ collapseWhitespace: false }) };
const advice = () => within(badge()).queryAllByRole("listitem").map((li) => li.textContent);

it("prints a mild forecast as one more fact, with when it was issued and its source", () => {
  renderWithProviders(<SlipWeather weather={MILD} today={TODAY} />);

  expect(within(badge()).getByRole("heading", { level: 3 })).toHaveTextContent("Πρόγνωση στον σταθμό 1");
  expect(within(badge()).getByText("11\u202f°C", exact)).toBeInTheDocument();
  expect(within(badge()).getByText("στις 20:00")).toBeInTheDocument();
  expect(within(badge()).getByText("Έκδοση πρόγνωσης: 19:14")).toBeInTheDocument();
  const link = within(badge()).getByRole("link", { name: "MET Norway" });
  expect(link).toHaveAttribute("href", "https://api.met.no/doc/License");
  expect(link.parentElement).toHaveTextContent(/^Δεδομένα καιρού: MET Norway$/);
  expect(within(badge()).queryByRole("img")).toBeNull();
  expect(advice()).toEqual([]);
});

it("puts a cold forecast on a panel: what it does to the charge, then what to do", () => {
  renderWithProviders(<SlipWeather weather={COLD} today={TODAY} />);

  expect(within(badge()).getByRole("img", { name: "Κρύο" })).toBeInTheDocument();
  expect(within(badge()).getByText("2\u202f°C", exact)).toBeInTheDocument();
  expect(within(badge()).getByText("Τρί 29/12, 08:00")).toBeInTheDocument();
  expect(
    within(badge()).getByText(
      "Με χαμηλή θερμοκρασία η φόρτιση μπορεί να αργήσει. Οι χρόνοι φόρτισης στο φύλλο δεν λαμβάνουν υπόψη το κρύο.",
    ),
  ).toBeInTheDocument();
  expect(advice()).toEqual([
    "Βάλτε τον σταθμό στην πλοήγηση του αυτοκινήτου, ώστε να ζεσταθεί η μπαταρία πριν φτάσετε, αν το μοντέλο το υποστηρίζει.",
    "Προθερμάνετε την καμπίνα όσο το αυτοκίνητο είναι ακόμη στον φορτιστή, πριν την παράδοση.",
  ]);
  expect(within(badge()).getByText("Έκδοση πρόγνωσης: 19:14")).toBeInTheDocument();
  expect(within(badge()).getByRole("link", { name: "MET Norway" })).toHaveAttribute("href", SOURCE.license_url);
});

it("puts a hot forecast on the same panel, with the heat's words", () => {
  renderWithProviders(<SlipWeather weather={HOT} today={TODAY} />);

  expect(within(badge()).getByRole("img", { name: "Ζέστη" })).toBeInTheDocument();
  expect(within(badge()).getByText("41\u202f°C", exact)).toBeInTheDocument();
  expect(within(badge()).getByText("στις 20:00")).toBeInTheDocument();
  expect(
    within(badge()).getByText(
      "Με υψηλή θερμοκρασία η φόρτιση μπορεί να αργήσει. Οι χρόνοι φόρτισης στο φύλλο δεν λαμβάνουν υπόψη τη ζέστη.",
    ),
  ).toBeInTheDocument();
  expect(advice()).toEqual(["Δροσίστε την καμπίνα όσο το αυτοκίνητο είναι ακόμη στον φορτιστή, πριν την παράδοση."]);
});

it("says once that the forecast is unavailable, and that the plan does not depend on it", () => {
  renderWithProviders(<SlipWeather weather={UNAVAILABLE} today={TODAY} />);

  expect(within(badge()).getByText("Πρόγνωση καιρού μη διαθέσιμη")).toBeInTheDocument();
  expect(within(badge()).getByText("Οι χρόνοι και το κόστος του πλάνου δεν εξαρτώνται από αυτήν.")).toBeInTheDocument();
  expect(within(badge()).queryByText(/°C/)).toBeNull();
  expect(within(badge()).queryByRole("link")).toBeNull();
  expect(within(badge()).queryByRole("img")).toBeNull();
});

it("says how far forecasts reach when the charge is past it", () => {
  renderWithProviders(<SlipWeather weather={{ ...UNAVAILABLE, status: "beyond_horizon" }} today={TODAY} />);

  expect(within(badge()).getByText("Πρόγνωση καιρού μη διαθέσιμη")).toBeInTheDocument();
  expect(within(badge()).getByText("Η πρόγνωση φτάνει ως 9 ημέρες μπροστά.")).toBeInTheDocument();
  expect(within(badge()).getByText("Οι χρόνοι και το κόστος του πλάνου δεν εξαρτώνται από αυτήν.")).toBeInTheDocument();
});

it("dates the issue time when the forecast was issued on another day", () => {
  renderWithProviders(<SlipWeather weather={{ ...MILD, forecast_updated_at: "2026-12-23T17:14:59Z" }} today={TODAY} />);

  expect(within(badge()).getByText("Έκδοση πρόγνωσης: Τετ 23/12, 19:14")).toBeInTheDocument();
});

it("shows nothing without a weather answer", () => {
  const { container } = renderWithProviders(<SlipWeather weather={null} today={TODAY} />);

  expect(container).toBeEmptyDOMElement();
});

it("uses the English texts and dates under /en", async () => {
  await i18n.changeLanguage("en");
  renderWithProviders(<SlipWeather weather={COLD} today={TODAY} />, { route: "/en" });

  const region = screen.getByRole("region", { name: "Forecast at station 1" });
  expect(within(region).getByRole("img", { name: "Cold" })).toBeInTheDocument();
  expect(within(region).getByText("Tue 29 Dec, 08:00")).toBeInTheDocument();
  expect(
    within(region).getByText("In the cold, charging may take longer. The charging times on this slip don’t account for the cold."),
  ).toBeInTheDocument();
  expect(within(region).getByText("Forecast issued 19:14")).toBeInTheDocument();
  expect(within(region).getByRole("link", { name: "MET Norway" }).parentElement).toHaveTextContent(
    /^Weather data: MET Norway$/,
  );
  await i18n.changeLanguage("el");
});
