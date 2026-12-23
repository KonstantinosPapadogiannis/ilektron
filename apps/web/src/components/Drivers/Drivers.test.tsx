import { screen, waitFor, within } from "@testing-library/react";

import i18n from "@/i18n";
import type { StationsSummary } from "@/lib/api/types";
import { never, stubApi } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { Drivers } from "./Drivers";

const el = (key: string, options?: object) => i18n.t(key, { lng: "el", ...options });

// Test data, not live values; the four-digit count checks the number format.
const SUMMARY: StationsSummary = {
  total_stations: 4358,
  total_evses: 10120,
  evses_by_effective_status: { AVAILABLE: 8100 },
  stations_by_brand: { "χωρίς δίκτυο": 4358 },
  most_powerful: [],
  dc_150kw_plus: 195,
  dc_50kw_plus: 883,
  sockets: [
    { socket: "T2", count: 7120 },
    { socket: "T2_COMBO", count: 2260 },
  ],
};

const section = () => screen.getByRole("region", { name: el("drivers.title") });
/** By id, not by name: the name changes with the language. */
const facts = () => document.querySelector<HTMLElement>("#drivers dl")!;
/** Each fact as [label, figure]. */
const pairs = () => [...facts().querySelectorAll("div")].map((d) => [d.querySelector("dt")!.textContent, d.querySelector("dd")!.textContent]);

it("tells what the driver gets, with three country-wide figures and the photo", async () => {
  stubApi({ "/stations/summary": SUMMARY });
  renderWithProviders(<Drivers />);

  expect(section()).toHaveAttribute("id", "drivers");
  expect(within(section()).getByText(el("drivers.text1"))).toBeInTheDocument();
  expect(within(section()).getByText(el("drivers.text2"))).toBeInTheDocument();
  expect(within(section()).getByRole("img", { name: el("drivers.photoAlt") })).toHaveAttribute("src", "/img/driver-id4.jpg");

  await waitFor(() =>
    expect(pairs()).toEqual([
      [el("drivers.facts.dc_150kw_plus"), "195"],
      [el("drivers.facts.dc_50kw_plus"), "883"],
      [el("drivers.facts.ccs_points"), "2.260"],
    ]),
  );
  expect(facts()).not.toHaveAttribute("aria-hidden");
});

it("leaves out a figure the summary cannot give", async () => {
  stubApi({ "/stations/summary": { ...SUMMARY, dc_150kw_plus: null, sockets: [{ socket: "T2", count: 7120 }] } });
  renderWithProviders(<Drivers />);

  await waitFor(() => expect(pairs()).toEqual([[el("drivers.facts.dc_50kw_plus"), "883"]]));
});

it("keeps the labels over ruled blanks that breathe while the summary is on its way", () => {
  stubApi({ "/stations/summary": never });
  renderWithProviders(<Drivers />);

  expect(facts()).toHaveAttribute("aria-hidden", "true");
  expect(facts()).toHaveClass("busy");
  expect(pairs().map(([label]) => label)).toEqual([
    el("drivers.facts.dc_150kw_plus"),
    el("drivers.facts.dc_50kw_plus"),
    el("drivers.facts.ccs_points"),
  ]);
  expect(facts().querySelectorAll("dd .blank")).toHaveLength(3);
});

it("keeps the blanks still and says nothing more when the summary fails", async () => {
  stubApi({});
  renderWithProviders(<Drivers />);

  // The failure and its retry are said once, beside the strongest chargers.
  await waitFor(() => expect(facts()).not.toHaveClass("busy"));
  expect(facts().querySelectorAll("dd .blank")).toHaveLength(3);
  expect(within(section()).queryByRole("button")).toBeNull();
});

it("uses the English labels and number format under /en", async () => {
  await i18n.changeLanguage("en");
  stubApi({ "/stations/summary": SUMMARY });
  renderWithProviders(<Drivers />, { route: "/en" });

  expect(screen.getByRole("region", { name: "The driver knows where to charge before setting off" })).toBeInTheDocument();
  await waitFor(() => expect(pairs()[2]).toEqual(["CCS2 sockets across the country", "2,260"]));
  await i18n.changeLanguage("el");
});
