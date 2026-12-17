import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import i18n from "@/i18n";
import type { Meta, Network, PowerfulStation, StationsSummary } from "@/lib/api/types";
import { never, problem, stubApi } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { NETS_SHOWN, Networks } from "./Networks";

const el = (key: string, options?: object) => i18n.t(key, { lng: "el", ...options });

const net = (slug: string, name: string, stations: number, dc_stations: number, max_dc_kw: number | null, website?: string) =>
  ({ slug, name, stations, dc_stations, max_dc_kw, website: website ?? null }) satisfies Network;

// Test data, not live values. Out of order on purpose: the table sorts by stations. Four networks have
// logos (one of them white), eight have none, ChargePlus is AC only and the two smallest share the last line.
const FILLERS = Array.from({ length: 8 }, (_, i) => net(`t-${i + 1}`, `Test ${i + 1}`, 300 - i, 1, 50));
const NETWORKS: Network[] = [
  net("joltie", "Joltie", 436, 90, 160),
  net("plugq", "PlugQ", 26, 2, 120),
  net("nrg", "nrg incharge", 1082, 239, 500, "https://nrg.example"),
  ...FILLERS,
  net("deiblue", "ΔΕΗ blue", 1073, 338, 360),
  net("acrovolt", "AcroVolt", 9, 0, null),
  net("chargeplus", "ChargePlus", 35, 0, null),
];

const station = (id: string, name: string | null, max_dc_kw: number, city: string | null, extra: Partial<PowerfulStation> = {}) =>
  ({ id, name, brand: "nrg", max_dc_kw, address: city ? { city } : null, ...extra }) satisfies PowerfulStation;

const SUMMARY: StationsSummary = {
  total: 4358,
  most_powerful: [
    station("s1", "Σταθμός Α", 500, "Λάρισα", { name_en: "Station A" }),
    station("s2", null, 480, null),
  ],
};

// 12:32 UTC is 14:32 in Athens in December.
const META: Meta = { myfah: { updated_at: "2026-12-16T12:32:00Z", stations: 4358 } };

const section = () => screen.getByRole("region", { name: el("networks.title") });
const table = () => screen.getByRole("table");
const status = () => table().querySelector("[aria-live]");
/** The body's rows, the status and ghost rows included. */
const bodyRows = () => [...table().querySelectorAll("tbody tr")] as HTMLElement[];
/** The networks' own rows: four cells each. */
const rows = () => bodyRows().filter((r) => r.children.length === 4);
const cells = (r: HTMLElement) => [...r.children].map((c) => c.textContent);
const strongest = () => screen.getByRole("complementary", { name: el("networks.strongTitle") });
/** By id, not by name: the name changes with the language. */
const stamp = () => document.querySelector("#networks .stamp, #networks .stampBlank");

async function loaded() {
  await waitFor(() => expect(rows()).toHaveLength(NETS_SHOWN));
}

it("lists the networks with the most stations first, the rest on one line", async () => {
  stubApi({ "/networks": NETWORKS, "/stations/summary": SUMMARY, "/meta": META });
  renderWithProviders(<Networks />);
  await loaded();

  expect(section()).toHaveAttribute("id", "networks");
  expect(table()).toHaveAccessibleName(el("networks.caption"));
  expect(table()).toHaveAttribute("aria-busy", "false");
  expect(within(table()).getAllByRole("columnheader").map((h) => h.textContent)).toEqual([
    "Δίκτυο",
    "Σταθμοί",
    "Με DC",
    "Μέγιστη ισχύς",
  ]);
  expect(rows().map((r) => r.children[0]!.textContent || r.querySelector("img")?.alt)).toEqual([
    "nrg incharge",
    "ΔΕΗ blue",
    "Joltie",
    ...FILLERS.map((n) => n.name),
    "ChargePlus",
  ]);
  expect(cells(rows()[0]!).slice(1)).toEqual(["1.082", "239", "500kW"]);
  expect(cells(rows()[11]!).slice(1)).toEqual(["35", "0", el("common.acOnly")]);
  expect(bodyRows().at(-1)).toHaveTextContent(el("networks.otherNets", { count: 2, list: "PlugQ (26), AcroVolt (9)" }));
  expect(status()).toBeNull();
});

it("shows logos next to their data, links only real websites and scales the bars to the biggest network", async () => {
  stubApi({
    "/networks": [...NETWORKS.slice(0, -1), net("chargeplus", "ChargePlus", 35, 0, null, "javascript:alert(1)")],
  });
  renderWithProviders(<Networks />);
  await loaded();

  const [nrg, dei, joltie] = rows();
  const link = within(nrg!).getByRole("link", { name: "nrg incharge" });
  expect(link).toHaveAttribute("href", "https://nrg.example");
  expect(link).toHaveAttribute("target", "_blank");
  expect(link).toHaveAttribute("rel", "noopener noreferrer");
  expect(within(dei!).getByRole("img", { name: "ΔΕΗ blue" })).toHaveClass("light");
  expect(within(joltie!).getByRole("img", { name: "Joltie" })).not.toHaveClass("light");
  // No logo: the name in text.
  expect(within(rows()[3]!).queryByRole("img")).toBeNull();
  expect(within(rows()[3]!).getByText("Test 1")).toBeInTheDocument();
  // Not a web address: no link.
  expect(within(rows()[11]!).queryByRole("link")).toBeNull();

  const bar = (r: HTMLElement) => (r.querySelector(".track i") as HTMLElement).style.width;
  expect(bar(nrg!)).toBe("100%");
  expect(bar(joltie!)).toBe("40.3%");
  // The smallest still shows a sliver.
  expect(bar(rows()[11]!)).toBe("3.2%");
});

it("draws ghost rows while the networks are on their way", () => {
  stubApi({ "/networks": never });
  renderWithProviders(<Networks />);

  expect(table()).toHaveAttribute("aria-busy", "true");
  expect(status()).toHaveTextContent(el("networks.loading"));
  expect(table().querySelectorAll(".ghost")).toHaveLength(4);
  expect(within(table()).queryByRole("button")).toBeNull();
});

it("says the table is blank when the networks fail, and tries again on request", async () => {
  let requests = 0;
  stubApi({ "/networks": () => (++requests === 1 ? problem(500) : NETWORKS) });
  const user = userEvent.setup();
  renderWithProviders(<Networks />);

  const retry = await within(table()).findByRole("button", { name: el("common.retry") });
  expect(status()).toHaveTextContent(el("networks.failTitle"));
  expect(status()).toHaveTextContent(el("networks.failText"));
  // Nothing is coming: the ghost rows stay, still.
  expect(table()).toHaveAttribute("aria-busy", "false");
  expect(table().querySelectorAll(".ghost")).toHaveLength(4);

  await user.click(retry);
  await loaded();
  expect(requests).toBe(2);
  expect(table().querySelector(".ghost")).toBeNull();
});

it("keeps the table blank, with the same message, when there are no networks", async () => {
  stubApi({ "/networks": [] });
  renderWithProviders(<Networks />);

  await waitFor(() => expect(status()).toHaveTextContent(el("networks.failTitle")));
  expect(table()).toHaveAttribute("aria-busy", "false");
  expect(within(table()).getByRole("button", { name: el("common.retry") })).toBeEnabled();
});

it("leaves no line under the table when every network has a row", async () => {
  stubApi({ "/networks": NETWORKS.slice(0, 5) });
  renderWithProviders(<Networks />);
  await waitFor(() => expect(rows()).toHaveLength(5));
  expect(bodyRows()).toHaveLength(5);
});

describe("the stamp", () => {
  it("names ΜΥΦΑΗ, the last update in Greek time and the station count", async () => {
    stubApi({ "/meta": META });
    renderWithProviders(<Networks />);
    await waitFor(() =>
      expect(stamp()).toHaveTextContent("Στοιχεία ΜΥΦΑΗ, τελευταία ενημέρωση 16 Δεκεμβρίου 2026, 14:32, 4.358 σταθμοί."),
    );
  });

  it("is two ruled lines that breathe while /meta is on its way", () => {
    stubApi({ "/meta": never });
    renderWithProviders(<Networks />);
    expect(stamp()).toHaveClass("stampBlank", "busy");
    expect(stamp()).toHaveAttribute("aria-hidden", "true");
    expect(stamp()!.querySelectorAll(".blank")).toHaveLength(2);
  });

  it("stays still, and says nothing, when /meta fails", async () => {
    const fetchMock = stubApi({});
    renderWithProviders(<Networks />);
    await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/meta"))).toBe(true));
    await waitFor(() => expect(stamp()).not.toHaveClass("busy"));
    expect(stamp()).toHaveClass("stampBlank");
  });
});

describe("the strongest chargers", () => {
  it("list the power, the station's name, else its network, and the town", async () => {
    stubApi({ "/stations/summary": SUMMARY });
    renderWithProviders(<Networks />);

    const items = await within(strongest()).findAllByRole("listitem");
    expect(items.map((li) => li.textContent)).toEqual(["500kWΣταθμός ΑΛάρισα", "480kWnrg"]);
    expect(strongest()).toHaveAttribute("aria-busy", "false");
  });

  it("sweep as ghosts while the summary is on its way", () => {
    stubApi({ "/stations/summary": never });
    renderWithProviders(<Networks />);

    expect(strongest()).toHaveAttribute("aria-busy", "true");
    expect(within(strongest()).getByText(el("networks.strongLoading"))).toHaveAttribute("aria-live", "polite");
    expect(strongest().querySelectorAll(".ghostList li")).toHaveLength(5);
    expect(within(strongest()).queryByRole("listitem")).toBeNull();
  });

  it("say what is missing when the summary fails, and try again on request", async () => {
    let requests = 0;
    stubApi({ "/stations/summary": () => (++requests === 1 ? problem(500) : SUMMARY) });
    const user = userEvent.setup();
    renderWithProviders(<Networks />);

    await user.click(await within(strongest()).findByRole("button", { name: el("common.retry") }));
    expect(await within(strongest()).findAllByRole("listitem")).toHaveLength(2);
    expect(requests).toBe(2);
  });

  it("count as failed when the summary has no list", async () => {
    stubApi({ "/stations/summary": { total: 4358 } });
    renderWithProviders(<Networks />);

    expect(await within(strongest()).findByText(el("networks.strongFail"))).toBeInTheDocument();
    expect(strongest()).toHaveAttribute("aria-busy", "false");
  });
});

it("uses the English texts, names and number format under /en", async () => {
  await i18n.changeLanguage("en");
  stubApi({ "/networks": NETWORKS, "/stations/summary": SUMMARY, "/meta": META });
  renderWithProviders(<Networks />, { route: "/en" });
  await loaded();

  expect(screen.getByRole("region", { name: "Every network on one map" })).toBeInTheDocument();
  expect(table()).toHaveAccessibleName("Charging networks in Greece, by number of stations");
  expect(cells(rows()[0]!).slice(1)).toEqual(["1,082", "239", "500kW"]);
  expect(cells(rows()[11]!)[3]).toBe("AC only");
  expect(bodyRows().at(-1)).toHaveTextContent("2 more networks with fewer stations: PlugQ (26), AcroVolt (9).");
  await waitFor(() => expect(stamp()).toHaveTextContent("MYFAH data, last updated 16 December 2026, 14:32, 4,358 stations."));
  const items = await within(screen.getByRole("complementary", { name: "The most powerful chargers in Greece" })).findAllByRole(
    "listitem",
  );
  expect(items[0]).toHaveTextContent("500kWStation AΛάρισα");
  await i18n.changeLanguage("el");
});
