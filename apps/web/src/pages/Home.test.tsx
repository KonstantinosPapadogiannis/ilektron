import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import i18n from "@/i18n";
import type { HandoverPoint, Vehicle } from "@/lib/api/types";
import { COMPARE, DEFAULT_VEHICLE } from "@/lib/fleet";
import { GEO_OPTION } from "@/lib/planner";
import {
  never,
  type OptionChanges,
  problem,
  stubApi,
  testOption,
  testPlan,
  testPoint,
  testVehicle,
  vehicleList,
} from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { Home } from "./Home";

const el = (key: string, options?: object) => i18n.t(key, { lng: "el", ...options });

// Test data shaped like the reference board; not live values.
const POINTS: HandoverPoint[] = [
  testPoint({
    id: "ath-airport",
    name: "Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»",
    name_en: "Athens International Airport",
    stations: 116,
    dc_stations: 28,
    dc_50kw_plus: 17,
  }),
  testPoint({ id: "pir-port", name: "Λιμάνι Πειραιά", stations: 333, dc_stations: 97, dc_50kw_plus: 54 }),
];

// Test data, not live values: the planner's default and the model the fleet section compares it with.
const VEHICLES: Vehicle[] = [
  testVehicle({
    id: DEFAULT_VEHICLE,
    brand: "Tesla",
    model: "Model Y",
    variant: "Long Range AWD",
    usable_kwh: 75,
    consumption_kwh_100km: 16.7,
    dc_max_kw: 250,
  }),
  testVehicle({
    id: COMPARE[1],
    brand: "Dacia",
    model: "Spring Electric 45",
    usable_kwh: 25,
    consumption_kwh_100km: 14.6,
    dc_max_kw: 30,
  }),
];

/** The slip's first row; a test changes what it needs. */
const option = ({ station, connector, drive, charge, ...over }: OptionChanges = {}) =>
  testOption({
    ...over,
    station: {
      name: "ΔΑΑ Στάθμευση μικρής διάρκειας Β",
      brand: "DEI Blue",
      city: "Σπάτα",
      lat: 37.9372,
      lon: 23.946,
      hours: { always: true, regular: [] },
      ...station,
    },
    connector: { socket: "T2_COMBO", standard: "IEC_62196_T2_COMBO", current: "DC", kw: 180, ...connector },
    drive: { metres: 168, ...drive },
    charge: { minutes: 16, ...charge },
  });

const WEEK = [
  ...[1, 2, 3, 4, 5].map((weekday) => ({ weekday, begin: "07:00", end: "23:00" })),
  { weekday: 6, begin: "09:00", end: "13:00" },
  { weekday: 6, begin: "17:00", end: "20:00" },
];

// Test data shaped like the reference slip; not live values.
const PLAN = testPlan({
  origin: { point: "ath-airport", lat: 37.9364, lon: 23.9445 },
  energy_kwh: 45,
  range_added_km: 269,
  stations_considered: 213,
  options: [
    option(),
    option({
      rank: 2,
      drive: { metres: 1600 },
      station: {
        name: "Shell 118 Αεροδρόμιο",
        brand: "nrg incharge",
        hours: { always: false, regular: WEEK },
        lat: 37.9295,
        lon: 23.928,
      },
    }),
    option({
      rank: 3,
      drive: { metres: 5420 },
      connector: { socket: "T2", standard: "IEC_62196_T2", current: "AC", kw: 22 },
      charge: { minutes: 95 },
      station: { name: null, brand: null, city: "", hours: null, lat: 37.889, lon: 23.925 },
    }),
    option({
      rank: 4,
      drive: { metres: 4800 },
      station: {
        name: "My market Σπάτα",
        brand: "nrg incharge",
        hours: { always: false, regular: [1, 2, 3, 4, 5, 6, 7].map((weekday) => ({ weekday, begin: "07:00", end: "23:00" })) },
        lat: 37.966,
        lon: 23.9063,
      },
    }),
  ],
});

const LISTS = { "/handover/points": POINTS, "/vehicles": vehicleList(VEHICLES) };

function planBodies(fetchMock: ReturnType<typeof stubApi>) {
  return fetchMock.mock.calls
    .filter(([url]) => String(url) === "/api/v1/handover/plan")
    .map(([, init]) => {
      expect(init?.method).toBe("POST");
      return JSON.parse(String(init?.body)) as Record<string, unknown>;
    });
}

const slip = () => screen.getByRole("region", { name: i18n.t("slip.title") });
const slipStatus = () => slip().querySelector("[aria-live]");
const stub = (term: string) => within(slip()).getByText(el(term)).nextElementSibling;
const rows = () => within(slip()).queryAllByRole("listitem").filter((li) => !li.getAttribute("aria-hidden"));

async function planned() {
  await waitFor(() => expect(rows()).toHaveLength(PLAN.options.length));
}

afterEach(() => {
  Reflect.deleteProperty(navigator, "geolocation");
});

it("plans with the defaults as soon as the lists are in and fills the slip", async () => {
  const fetchMock = stubApi({ ...LISTS, "/handover/plan": PLAN });
  renderWithProviders(<Home />);
  await planned();

  expect(planBodies(fetchMock)).toEqual([
    { vehicle_id: DEFAULT_VEHICLE, soc_from: 20, soc_to: 80, radius_km: 15, limit: 6, point: "ath-airport" },
  ]);

  const section = slip();
  expect(section).toHaveAttribute("id", "plan");
  expect(section).toHaveAttribute("tabindex", "-1");
  expect(within(section).getByRole("heading", { level: 2 })).toHaveTextContent(el("slip.title"));
  expect(section.querySelector("article")).toHaveAttribute("aria-busy", "false");
  // The plan made on load does not pull the page down to the slip.
  expect(section).not.toHaveFocus();

  expect(stub("slip.car")).toHaveTextContent("Tesla Model Y Long Range AWD");
  expect(stub("slip.point")).toHaveTextContent("Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»");
  expect(stub("slip.charge")).toHaveTextContent("20 → 80%");
  expect(stub("slip.energy")).toHaveTextContent("45 kWh");
  expect(stub("slip.range")).toHaveTextContent("+269 χλμ.");
  expect(within(section).getByText(el("slip.note", { count: 213, km: "15", vot: "20" }))).toBeInTheDocument();
  expect(slipStatus()).toHaveTextContent(el("slip.ready"));
});

it("prints each option as the mockup does", async () => {
  stubApi({ ...LISTS, "/handover/plan": PLAN });
  renderWithProviders(<Home />);
  await planned();
  const [first, second, third, fourth] = rows() as [HTMLElement, HTMLElement, HTMLElement, HTMLElement];

  const logo = within(first).getByRole("img", { name: "DEI Blue" });
  expect(logo).toHaveAttribute("src", "/logos/networks/deiblue.svg");
  expect(logo).toHaveClass("light");
  expect(first).toHaveTextContent("ΔΑΑ Στάθμευση μικρής διάρκειας Β");
  expect(first).toHaveTextContent("Σπάτα, 170 μ. από το σημείο.");
  const directions = within(first).getByRole("link", {
    name: el("slip.directionsLabel", { name: "ΔΑΑ Στάθμευση μικρής διάρκειας Β" }),
  });
  expect(directions).toHaveAttribute("href", "https://www.google.com/maps/dir/?api=1&destination=37.9372,23.946");
  expect(directions).toHaveAttribute("target", "_blank");
  expect([...first.querySelectorAll(".tag")].map((tag) => tag.textContent)).toEqual([
    el("slip.pick"),
    "CCS2 DC 180 kW",
    el("slip.open247"),
  ]);
  expect(first.querySelector(".min")).toHaveTextContent("16 λεπτά");

  expect(within(second).getByRole("img", { name: "nrg incharge" })).not.toHaveClass("light");
  expect(second).toHaveTextContent("Σπάτα, 1,6 χλμ. από το σημείο.");
  expect([...second.querySelectorAll(".tag")].map((tag) => tag.textContent)).toEqual([
    "CCS2 DC 180 kW",
    el("slip.hours", { hours: "Δευ–Παρ 07:00–23:00\u00a0· Σάβ 09:00–13:00, 17:00–20:00" }),
  ]);
  // A line of the tag breaks after a «·», between two groups of days; inside a group only after a
  // comma, between two periods, never within a period or between the days and their first one.
  const groups = [...second.querySelectorAll(".hoursGroup")];
  expect(groups.map((group) => [...group.querySelectorAll(".unbroken")].map((piece) => piece.textContent))).toEqual([
    ["Δευ–Παρ 07:00–23:00\u00a0·"],
    ["Σάβ 09:00–13:00,", "17:00–20:00"],
  ]);

  // No name, network, city or hours in the data.
  expect(within(third).queryByRole("img")).not.toBeInTheDocument();
  expect(third.querySelector(".name")).toHaveTextContent(el("slip.stationFallback"));
  expect(third).toHaveTextContent(/^3.*5,4 χλμ\. από το σημείο\./);
  expect([...third.querySelectorAll(".tag")].map((tag) => tag.textContent)).toEqual(["Type 2 AC 22 kW"]);
  expect(third.querySelector(".tagDc")).toBeNull();

  // The same hours every day: the mockup's own tag, without the days.
  expect([...fourth.querySelectorAll(".tag")].map((tag) => tag.textContent)).toEqual([
    "CCS2 DC 180 kW",
    el("slip.hours", { hours: "07:00–23:00" }),
  ]);
});

it("shows what it is doing while the plan is worked out, and holds the button", async () => {
  stubApi({ ...LISTS, "/handover/plan": never });
  renderWithProviders(<Home />);

  await waitFor(() => expect(stub("slip.car")).toHaveTextContent("Tesla Model Y Long Range AWD"));
  expect(slipStatus()).toHaveTextContent(el("slip.searchingPoint", { km: "15" }));
  expect(slip().querySelector("article")).toHaveAttribute("aria-busy", "true");
  // The rows the plan will fill, and a bar where each computed number will go.
  expect(slip().querySelectorAll(".ghost")).toHaveLength(4);
  expect(stub("slip.energy")?.querySelector(".bar")).toBeInTheDocument();
  expect(stub("slip.energy")).toHaveTextContent("");
  expect(screen.getByRole("button", { name: el("slip.computing") })).toBeDisabled();
});

it("says when the plan fails and tries again on request", async () => {
  let requests = 0;
  stubApi({ ...LISTS, "/handover/plan": () => (++requests === 1 ? problem(500) : PLAN) });
  const user = userEvent.setup();
  renderWithProviders(<Home />);

  const retry = await within(slip()).findByRole("button", { name: el("common.retry") });
  expect(slipStatus()).toHaveTextContent(el("slip.failTitle"));
  expect(slipStatus()).toHaveTextContent(el("slip.failServer"));
  expect(rows()).toHaveLength(0);
  // Nothing is coming: the empty rows stay still.
  expect(slip().querySelector("article")).toHaveAttribute("aria-busy", "false");
  expect(slip().querySelectorAll(".ghost")).toHaveLength(4);
  expect(screen.getByRole("button", { name: el("planner.go") })).toBeEnabled();

  await user.click(retry);
  await planned();
  expect(requests).toBe(2);
});

it.each([
  ["the roads are not answering", () => problem(503, "routing_unavailable"), "slip.failRouting"],
  ["the server cannot be reached", () => Promise.reject(new TypeError("Failed to fetch")), "common.error"],
])("says when %s", async (_, answer, detail) => {
  stubApi({ ...LISTS, "/handover/plan": answer });
  renderWithProviders(<Home />);

  await within(slip()).findByRole("button", { name: el("common.retry") });
  expect(slipStatus()).toHaveTextContent(el("slip.failTitle"));
  expect(slipStatus()).toHaveTextContent(el(detail));
});

it("prints the forecast at station 1 on the stub, under the facts and above the note", async () => {
  // Test data: MET's step for station 1's cell on 29/12 06:00 UTC (docs/evidence/phi4b-weather-t2), on PLAN.
  const weather = {
    ...PLAN.weather,
    status: "ok" as const,
    temp_c: 1.9,
    at: "2026-12-29T06:00:00Z",
    forecast_updated_at: "2026-12-24T17:14:59Z",
    band: "cold" as const,
    advice: ["weather.advice.cold.precondition", "weather.advice.cold.cabin", "weather.advice.cold.slower"],
  };
  stubApi({ ...LISTS, "/handover/plan": { ...PLAN, weather } });
  renderWithProviders(<Home />);

  const badge = await within(slip()).findByRole("region", { name: el("weather.label.slip") });
  const facts = slip().querySelector("dl");
  const note = within(slip()).getByText(el("slip.note", { count: 213, km: "15", vot: "20" }));
  expect(badge.previousElementSibling).toBe(facts);
  expect(badge.nextElementSibling).toBe(note);
  expect(within(badge).getByRole("img", { name: el("weather.band.cold") })).toBeInTheDocument();
  expect(within(badge).getAllByRole("listitem")).toHaveLength(2);
});

it("says on the stub when the forecast is unavailable", async () => {
  stubApi({ ...LISTS, "/handover/plan": PLAN });
  renderWithProviders(<Home />);
  await planned();

  const badge = within(slip()).getByRole("region", { name: el("weather.label.slip") });
  expect(badge).toHaveTextContent(el("weather.unavailable.title"));
});

it("prints no forecast while the plan is out, or when no charger is in range", async () => {
  stubApi({ ...LISTS, "/handover/plan": { ...PLAN, options: [] } });
  renderWithProviders(<Home />);
  expect(within(slip()).queryByRole("region", { name: el("weather.label.slip") })).not.toBeInTheDocument();

  // There is no station 1 to forecast for.
  await within(slip()).findByRole("button", { name: el("slip.widen", { km: "40" }) });
  expect(within(slip()).queryByRole("region", { name: el("weather.label.slip") })).not.toBeInTheDocument();
});

it("offers a wider search when nothing is in range, and only once", async () => {
  const fetchMock = stubApi({ ...LISTS, "/handover/plan": { ...PLAN, options: [] } });
  const user = userEvent.setup();
  renderWithProviders(<Home />);

  const widen = await within(slip()).findByRole("button", { name: el("slip.widen", { km: "40" }) });
  expect(slipStatus()).toHaveTextContent(el("slip.empty", { km: "15" }));
  await user.click(widen);

  await waitFor(() => expect(slipStatus()).toHaveTextContent(el("slip.empty", { km: "40" })));
  expect(planBodies(fetchMock).map((body) => body.radius_km)).toEqual([15, 40]);
  expect(within(slip()).queryByRole("button")).not.toBeInTheDocument();
  expect(within(slip()).getByText(el("slip.note", { count: 213, km: "40", vot: "20" }))).toBeInTheDocument();
});

it("says the data did not load when the lists fail, without asking for a plan", async () => {
  let pointRequests = 0;
  const fetchMock = stubApi({
    ...LISTS,
    "/handover/points": () => (++pointRequests === 1 ? 404 : POINTS),
    "/handover/plan": PLAN,
  });
  const user = userEvent.setup();
  renderWithProviders(<Home />);

  await waitFor(() => expect(slipStatus()).toHaveTextContent(el("slip.blankTitle")));
  expect(slipStatus()).toHaveTextContent(el("slip.blankText"));
  expect(slip().querySelector("article")).toHaveAttribute("aria-busy", "false");
  expect(stub("slip.energy")?.querySelector(".blank")).toBeInTheDocument();
  expect(planBodies(fetchMock)).toHaveLength(0);

  // The slip's own button fetches the list that failed, and the first plan follows.
  await user.click(within(slip()).getByRole("button", { name: el("common.retry") }));
  await planned();
  expect(pointRequests).toBe(2);
  expect(fetchMock.mock.calls.filter(([url]) => String(url).startsWith("/api/v1/vehicles"))).toHaveLength(1);
});

it("brings the slip into view when the user plans", async () => {
  const fetchMock = stubApi({ ...LISTS, "/handover/plan": PLAN });
  const user = userEvent.setup();
  renderWithProviders(<Home />);
  await planned();

  await user.selectOptions(screen.getByLabelText(el("planner.point")), "pir-port");
  await user.click(screen.getByRole("button", { name: el("planner.go") }));
  expect(slip()).toHaveFocus();
  await planned();
  expect(planBodies(fetchMock).at(-1)).toMatchObject({ point: "pir-port", radius_km: 15 });
  expect(stub("slip.point")).toHaveTextContent("Λιμάνι Πειραιά");
});

it("plans the point picked on the board and brings the slip into view", async () => {
  const fetchMock = stubApi({ ...LISTS, "/handover/plan": PLAN });
  const user = userEvent.setup();
  renderWithProviders(<Home />);
  await planned();

  await user.click(screen.getByRole("button", { name: el("points.goLabel", { name: "Λιμάνι Πειραιά" }) }));
  expect(slip()).toHaveFocus();
  await planned();
  expect(planBodies(fetchMock).at(-1)).toMatchObject({ point: "pir-port", radius_km: 15 });
  // The form shows the point the slip is for.
  expect(screen.getByLabelText(el("planner.point"))).toHaveValue("pir-port");
  expect(stub("slip.point")).toHaveTextContent("Λιμάνι Πειραιά");
});

it("plans the model picked in the fleet list and brings the slip into view", async () => {
  const fetchMock = stubApi({ ...LISTS, "/handover/plan": PLAN });
  const user = userEvent.setup();
  renderWithProviders(<Home />);
  await planned();

  await user.click(screen.getByRole("button", { name: el("fleet.planLabel", { name: "Dacia Spring Electric 45" }) }));
  expect(slip()).toHaveFocus();
  await planned();
  expect(planBodies(fetchMock).at(-1)).toMatchObject({ vehicle_id: COMPARE[1], point: "ath-airport" });
  // The form shows the model the slip is for.
  expect(screen.getByRole("combobox", { name: el("planner.car") })).toHaveValue("Dacia Spring Electric 45");
  expect(stub("slip.car")).toHaveTextContent("Dacia Spring Electric 45");
});

it("says it is finding the device, then plans from there", async () => {
  let answer: PositionCallback | undefined;
  Object.defineProperty(navigator, "geolocation", {
    value: { getCurrentPosition: (ok: PositionCallback) => (answer = ok) },
    configurable: true,
  });
  const fetchMock = stubApi({ ...LISTS, "/handover/plan": PLAN });
  const user = userEvent.setup();
  renderWithProviders(<Home />);
  await planned();

  await user.selectOptions(screen.getByLabelText(el("planner.point")), GEO_OPTION);
  await user.click(screen.getByRole("button", { name: el("planner.go") }));
  expect(slipStatus()).toHaveTextContent(el("planner.locating"));
  expect(slip().querySelector("article")).toHaveAttribute("aria-busy", "true");

  await act(async () => answer?.({ coords: { latitude: 37.9838096, longitude: 23.7275388 } } as GeolocationPosition));
  await planned();
  expect(planBodies(fetchMock).at(-1)).toMatchObject({ lat: 37.98381, lon: 23.72754 });
  expect(planBodies(fetchMock).at(-1)).not.toHaveProperty("point");
  expect(stub("slip.point")).toHaveTextContent(el("planner.yourLocation"));
  expect(slipStatus()).toHaveTextContent(el("slip.readyYou"));
  expect(rows()[0]).toHaveTextContent(`170 μ. ${el("slip.fromYou")}.`);
});

it("says when nothing is in range of the device", async () => {
  Object.defineProperty(navigator, "geolocation", {
    value: { getCurrentPosition: (ok: PositionCallback) => ok({ coords: { latitude: 37.98381, longitude: 23.72754 } } as GeolocationPosition) },
    configurable: true,
  });
  stubApi({ ...LISTS, "/handover/plan": testPlan({ ...PLAN, options: [] }) });
  const user = userEvent.setup();
  renderWithProviders(<Home />);
  await waitFor(() => expect(slipStatus()).toHaveTextContent(el("slip.empty", { km: "15" })));

  await user.selectOptions(screen.getByLabelText(el("planner.point")), GEO_OPTION);
  await user.click(screen.getByRole("button", { name: el("planner.go") }));
  await waitFor(() => expect(slipStatus()).toHaveTextContent(el("slip.emptyYou", { km: "15" })));
});

it("lights up the pin of the row under the pointer", async () => {
  stubApi({ ...LISTS, "/handover/plan": PLAN });
  const user = userEvent.setup();
  renderWithProviders(<Home />);
  await planned();

  const map = within(slip()).getByRole("region", { name: el("slip.mapLabel") });
  const pin = (rank: number) => within(map).getByText(String(rank), { selector: ".pin" });
  expect(pin(2)).toHaveClass("pinDc");
  expect(pin(3)).toHaveClass("pinAc");
  expect(map.querySelector(".pinOrigin")).toHaveAttribute("title", "Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»");
  expect(map.querySelector(".pinActive")).toBeNull();

  await user.hover(rows()[1]!);
  expect(rows()[1]).toHaveClass("active");
  expect(pin(2)).toHaveClass("pinActive");
  await user.unhover(rows()[1]!);
  expect(pin(2)).not.toHaveClass("pinActive");

  await user.hover(pin(3));
  expect(rows()[2]).toHaveClass("active");
  expect(within(map).getByRole("link", { name: el("slip.mapCredit") })).toHaveAttribute(
    "href",
    "https://www.openstreetmap.org/copyright",
  );
});

it("uses the English texts and number format under /en", async () => {
  await i18n.changeLanguage("en");
  stubApi({ ...LISTS, "/handover/plan": PLAN });
  renderWithProviders(<Home />, { route: "/en" });
  await planned();

  const section = slip();
  expect(section).toHaveAccessibleName("Charging slip");
  expect(within(section).getByText("Handover").nextElementSibling).toHaveTextContent("Athens International Airport");
  expect(within(section).getByText("Range added").nextElementSibling).toHaveTextContent("+269 km");
  expect(rows()[1]).toHaveTextContent("Σπάτα, 1.6 km from the point.");
  expect(rows()[2]!.querySelector(".min")).toHaveTextContent("95 min");
  await i18n.changeLanguage("el");
});
