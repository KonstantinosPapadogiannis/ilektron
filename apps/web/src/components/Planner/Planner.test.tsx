import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import i18n from "@/i18n";
import type { HandoverPoint, Vehicle } from "@/lib/api/types";
import { DEFAULT_VEHICLE, FLEET } from "@/lib/fleet";
import { GEO_OPTION, type PlanQuery } from "@/lib/planner";
import { never, stubApi } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { Planner } from "./Planner";

const el = (key: string, options?: object) => i18n.t(key, { lng: "el", ...options });

// The airport and the default model are not the first options, so the tests show they are chosen.
const POINTS: HandoverPoint[] = [
  { id: "pir-port", name: "Λιμάνι Πειραιά", name_en: null },
  { id: "ath-airport", name: "Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»", name_en: "Athens International Airport" },
];

/** The planner reads only the names; the charging fields matter from the slip on. */
function vehicle(id: string, brand: string, model: string, variant: string | null = null): Vehicle {
  return { id, brand, model, variant, usable_kwh: 0, consumption_kwh_100km: 0, dc_max_kw: null, dc_curve: null };
}

const VEHICLES: Vehicle[] = [
  vehicle(DEFAULT_VEHICLE, "Tesla", "Model Y", "Long Range AWD"),
  vehicle("test-peugeot", "Peugeot", "e-208"),
  vehicle("test-kona", "Hyundai", "Kona Electric", "64 kWh"),
  vehicle("test-ioniq", "Hyundai", "Ioniq 5"),
];

const LOADED = { "/handover/points": POINTS, "/vehicles": VEHICLES };

function renderPlanner(route = "/") {
  const onPlan = vi.fn<(query: PlanQuery) => void>();
  renderWithProviders(<Planner onPlan={onPlan} />, { route });
  return onPlan;
}

function fields() {
  return {
    point: screen.getByLabelText<HTMLSelectElement>(el("planner.point")),
    car: screen.getByLabelText<HTMLSelectElement>(el("planner.car")),
    from: screen.getByLabelText<HTMLInputElement>(el("planner.from")),
    to: screen.getByLabelText<HTMLInputElement>(el("planner.to")),
    go: screen.getByRole("button", { name: el("planner.go") }),
    alert: screen.getByRole("alert"),
  };
}

async function loaded() {
  await screen.findByRole("option", { name: "Λιμάνι Πειραιά" });
  await screen.findByRole("option", { name: "Tesla Model Y Long Range AWD" });
  return fields();
}

function stubGeolocation(getCurrentPosition: (ok: PositionCallback, fail: PositionErrorCallback) => void) {
  Object.defineProperty(navigator, "geolocation", { value: { getCurrentPosition }, configurable: true });
}

const at = (latitude: number, longitude: number) => ({ coords: { latitude, longitude } }) as GeolocationPosition;

afterEach(() => {
  Reflect.deleteProperty(navigator, "geolocation");
});

it("shows what is loading until the points and models arrive", () => {
  stubApi({ "/handover/points": never, "/vehicles": never });
  renderPlanner();
  const { point, car, alert } = fields();
  expect(point).toHaveDisplayValue(el("planner.loadingPoints"));
  expect(car).toHaveDisplayValue(el("planner.loadingCars"));
  expect(alert).toBeEmptyDOMElement();
  expect(screen.queryByRole("button", { name: el("common.retry") })).not.toBeInTheDocument();
});

it("starts on the airport and the mockup's model, with the fleet grouped by brand", async () => {
  const fetchMock = stubApi(LOADED);
  renderPlanner();
  const { point, car } = await loaded();

  expect(point).toHaveValue("ath-airport");
  expect(within(point).getAllByRole("option").map((o) => o.textContent)).toEqual([
    "Λιμάνι Πειραιά",
    "Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»",
    el("planner.myLocation"),
  ]);

  expect(car).toHaveValue(DEFAULT_VEHICLE);
  const groups = [...car.querySelectorAll("optgroup")].map((g) => [
    g.label,
    [...g.querySelectorAll("option")].map((o) => o.textContent),
  ]);
  expect(groups).toEqual([
    ["Hyundai", ["Hyundai Ioniq 5", "Hyundai Kona Electric 64 kWh"]],
    ["Peugeot", ["Peugeot e-208"]],
    ["Tesla", ["Tesla Model Y Long Range AWD"]],
  ]);

  // The whole fleet comes in one request.
  const vehicleUrls = fetchMock.mock.calls.map(([url]) => String(url)).filter((url) => url.startsWith("/api/v1/vehicles"));
  expect(vehicleUrls).toHaveLength(1);
  expect(new URL(vehicleUrls[0]!, "http://localhost").searchParams.get("ids")).toBe(FLEET.join(","));
});

it("uses the English names under /en", async () => {
  await i18n.changeLanguage("en");
  stubApi(LOADED);
  renderPlanner("/en");
  expect(await screen.findByRole("option", { name: "Athens International Airport" })).toBeInTheDocument();
  expect(screen.getByRole("option", { name: "Λιμάνι Πειραιά" })).toBeInTheDocument();
  expect(screen.getByRole("option", { name: "My location" })).toBeInTheDocument();
  expect(screen.getByLabelText("Handover point")).toHaveValue("ath-airport");
});

it("says when a list fails to load and retries only that list", async () => {
  let pointRequests = 0;
  const fetchMock = stubApi({ ...LOADED, "/handover/points": () => (++pointRequests === 1 ? 404 : POINTS) });
  const user = userEvent.setup();
  renderPlanner();

  const retry = await screen.findByRole("button", { name: el("common.retry") });
  const { point, car, alert } = fields();
  expect(alert).toHaveTextContent(el("common.loadFail"));
  expect(point).toBeDisabled();
  await waitFor(() => expect(car).toHaveValue(DEFAULT_VEHICLE));
  expect(car).toBeEnabled();

  await user.click(retry);
  await waitFor(() => expect(point).toHaveValue("ath-airport"));
  expect(point).toBeEnabled();
  expect(alert).toBeEmptyDOMElement();
  expect(screen.queryByRole("button", { name: el("common.retry") })).not.toBeInTheDocument();
  expect(fetchMock.mock.calls.filter(([url]) => String(url).startsWith("/api/v1/vehicles"))).toHaveLength(1);
});

it("checks the battery levels as the mockup does", async () => {
  stubApi(LOADED);
  const user = userEvent.setup();
  renderPlanner();
  const { from, to, alert } = await loaded();
  expect(from).toHaveValue(20);
  expect(to).toHaveValue(80);

  await user.clear(to);
  await user.type(to, "20");
  expect(alert).toHaveTextContent(el("planner.errSoc"));
  expect(from).toHaveAttribute("aria-invalid", "true");
  expect(to).toHaveAttribute("aria-invalid", "true");
  expect(to).toHaveAccessibleDescription(`${el("planner.errSoc")} ${el("planner.socHint")}`);

  await user.type(to, "0");
  expect(alert).toHaveTextContent("Η μπαταρία τώρα παίρνει τιμές από 0 έως 95% και ο στόχος από 10 έως 100%.");
  expect(from).toHaveAttribute("aria-invalid", "false");
  expect(to).toHaveAttribute("aria-invalid", "true");

  await user.clear(to);
  await user.type(to, "80");
  expect(alert).toBeEmptyDOMElement();
  expect(to).toHaveAttribute("aria-invalid", "false");
  expect(to).toHaveAccessibleDescription(el("planner.socHint"));

  // An empty field is out of range, not 0%.
  await user.clear(from);
  expect(alert).toHaveTextContent(el("planner.errSocRange", { fromMin: 0, fromMax: 95, toMin: 10, toMax: 100 }));
  expect(from).toHaveAttribute("aria-invalid", "true");
  expect(to).toHaveAttribute("aria-invalid", "false");
});

it("plans from the chosen point", async () => {
  stubApi(LOADED);
  const user = userEvent.setup();
  const onPlan = renderPlanner();
  const { point, from, go } = await loaded();

  await user.selectOptions(point, "pir-port");
  await user.clear(from);
  await user.type(from, "35");
  await user.click(go);
  expect(onPlan).toHaveBeenCalledExactlyOnceWith({
    origin: { kind: "point", id: "pir-port" },
    vehicleId: DEFAULT_VEHICLE,
    socFrom: 35,
    socTo: 80,
  });
});

it("does not plan with invalid levels", async () => {
  stubApi(LOADED);
  const user = userEvent.setup();
  const onPlan = renderPlanner();
  const { to, go, alert } = await loaded();

  await user.clear(to);
  await user.type(to, "15");
  await user.click(go);
  expect(onPlan).not.toHaveBeenCalled();
  expect(alert).toHaveTextContent(el("planner.errSoc"));
});

it("plans from the device's location, rounded to five decimals", async () => {
  stubApi(LOADED);
  stubGeolocation((ok) => ok(at(37.9838096, 23.7275388)));
  const user = userEvent.setup();
  const onPlan = renderPlanner();
  const { point, go } = await loaded();

  await user.selectOptions(point, GEO_OPTION);
  await user.click(go);
  await waitFor(() => expect(onPlan).toHaveBeenCalledOnce());
  expect(onPlan).toHaveBeenCalledWith({
    origin: { kind: "geo", lat: 37.98381, lon: 23.72754 },
    vehicleId: DEFAULT_VEHICLE,
    socFrom: 20,
    socTo: 80,
  });
});

it.each([
  ["the user refuses", () => stubGeolocation((_ok, fail) => fail({ code: 1 } as GeolocationPositionError)), "planner.errGeo"],
  ["there is no geolocation", () => {}, "planner.errGeo"],
  ["the device is outside Greece", () => stubGeolocation((ok) => ok(at(51.5074, -0.1278))), "planner.errGeoOut"],
])("says so when %s, until the battery levels change", async (_case, setUp, message) => {
  stubApi(LOADED);
  setUp();
  const user = userEvent.setup();
  const onPlan = renderPlanner();
  const { point, to, go, alert } = await loaded();

  await user.selectOptions(point, GEO_OPTION);
  await user.click(go);
  await waitFor(() => expect(alert).toHaveTextContent(el(message)));
  expect(onPlan).not.toHaveBeenCalled();
  expect(go).toBeEnabled();

  await user.clear(to);
  await user.type(to, "90");
  expect(alert).toBeEmptyDOMElement();
});

it("holds the button while it waits for the location", async () => {
  let answer: PositionCallback | undefined;
  stubGeolocation((ok) => {
    answer = ok;
  });
  stubApi(LOADED);
  const user = userEvent.setup();
  const onPlan = renderPlanner();
  const { point, go } = await loaded();

  await user.selectOptions(point, GEO_OPTION);
  await user.click(go);
  expect(go).toBeDisabled();
  expect(go.closest("form")).toHaveAttribute("aria-busy", "true");

  await act(async () => answer?.(at(40.6401, 22.9444)));
  expect(go).toBeEnabled();
  expect(go.closest("form")).toHaveAttribute("aria-busy", "false");
  expect(onPlan).toHaveBeenCalledWith(expect.objectContaining({ origin: { kind: "geo", lat: 40.6401, lon: 22.9444 } }));
});
