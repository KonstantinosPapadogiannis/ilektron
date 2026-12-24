import { act, screen, waitFor, within } from "@testing-library/react";
import { createRef } from "react";
import userEvent from "@testing-library/user-event";

import i18n from "@/i18n";
import type { HandoverPoint, Vehicle } from "@/lib/api/types";
import { DEFAULT_VEHICLE, FLEET } from "@/lib/fleet";
import { GEO_OPTION, type PlanQuery } from "@/lib/planner";
import { never, stubApi, testVehicle, vehicleList } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { Planner, type PlannerHandle } from "./Planner";

const el = (key: string, options?: object) => i18n.t(key, { lng: "el", ...options });

/** The planner reads only the names; the counts are the board's. */
const NO_COUNTS = { stations: 0, dc_stations: 0, dc_50kw_plus: 0 };

// The airport and the default model are not the first options, so the tests show they are chosen.
const POINTS: HandoverPoint[] = [
  { id: "pir-port", name: "Λιμάνι Πειραιά", name_en: null, ...NO_COUNTS },
  { id: "ath-airport", name: "Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»", name_en: "Athens International Airport", ...NO_COUNTS },
];

/** Test data, not live values: the planner reads the names, and DC for its hint. */
function vehicle(id: string, brand: string, model: string, variant: string | null = null, over: Partial<Vehicle> = {}): Vehicle {
  return testVehicle({ id, brand, model, variant, dc_max_kw: 100, ...over });
}

// Ids of the checked models, so the field lists them as checked; their names are the tests' own.
const [, PEUGEOT_ID, KONA_ID, IONIQ_ID] = FLEET;
const TESLA = vehicle(DEFAULT_VEHICLE, "Tesla", "Model Y", "Long Range AWD");
const KONA = vehicle(KONA_ID, "Hyundai", "Kona Electric", "64 kWh");
const VEHICLES: Vehicle[] = [TESLA, vehicle(PEUGEOT_ID, "Peugeot", "e-208"), KONA, vehicle(IONIQ_ID, "Hyundai", "Ioniq 5")];

const LOADED = { "/handover/points": POINTS, "/vehicles": vehicleList(VEHICLES) };

function renderPlanner(route = "/") {
  const onPlan = vi.fn<(query: PlanQuery) => void>();
  renderWithProviders(<Planner onPlan={onPlan} />, { route });
  return onPlan;
}

const GO_NAMES = [el("planner.go"), el("slip.computing"), el("planner.locating")];

function fields() {
  return {
    point: screen.getByLabelText<HTMLSelectElement>(el("planner.point")),
    car: screen.getByRole<HTMLInputElement>("combobox", { name: el("planner.car") }),
    from: screen.getByLabelText<HTMLInputElement>(el("planner.from")),
    to: screen.getByLabelText<HTMLInputElement>(el("planner.to")),
    // The submit button names what it is doing while it works.
    go: screen.getByRole("button", { name: (name) => GO_NAMES.includes(name) }),
    alert: screen.getByRole("alert"),
  };
}

async function loaded() {
  await screen.findByRole("option", { name: "Λιμάνι Πειραιά" });
  await waitFor(() => expect(fields().car).toHaveValue("Tesla Model Y Long Range AWD"));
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
  const { point, car, go, alert } = fields();
  expect(point).toHaveDisplayValue(el("planner.loadingPoints"));
  expect(car).toHaveValue("");
  expect(car).toHaveAttribute("placeholder", el("planner.loadingCars"));
  expect(point).toBeDisabled();
  expect(car).toBeDisabled();
  expect(point).toHaveAttribute("aria-busy", "true");
  expect(car).toHaveAttribute("aria-busy", "true");
  // Nothing to plan with yet.
  expect(go).toBeDisabled();
  expect(alert).toBeEmptyDOMElement();
  expect(screen.queryByRole("button", { name: el("common.retry") })).not.toBeInTheDocument();
});

it("starts on the airport and the mockup's model", async () => {
  const fetchMock = stubApi(LOADED);
  renderPlanner();
  const { point, car } = await loaded();

  expect(point).toHaveValue("ath-airport");
  expect(within(point).getAllByRole("option").map((o) => o.textContent)).toEqual([
    "Λιμάνι Πειραιά",
    "Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»",
    el("planner.myLocation"),
  ]);

  // The model is one of ours with DC, so the hint has nothing to add about it.
  expect(car).toHaveValue("Tesla Model Y Long Range AWD");
  expect(car).toHaveAccessibleDescription(el("planner.search.help"));

  // The whole fleet comes in one request, one `ids` per model.
  const vehicleUrls = fetchMock.mock.calls.map(([url]) => String(url)).filter((url) => url.startsWith("/api/v1/vehicles"));
  expect(vehicleUrls).toHaveLength(1);
  expect(new URL(vehicleUrls[0]!, "http://localhost").searchParams.getAll("ids")).toEqual([...FLEET]);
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
  expect(alert).toHaveTextContent(el("planner.failPoints"));
  expect(point).toBeDisabled();
  expect(point).toHaveDisplayValue(el("planner.notLoaded"));
  expect(point).toHaveAttribute("aria-describedby", alert.id);
  await waitFor(() => expect(car).toHaveValue("Tesla Model Y Long Range AWD"));
  expect(car).toHaveAccessibleDescription(el("planner.search.help"));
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
  expect(onPlan).toHaveBeenCalledExactlyOnceWith(
    { origin: { kind: "point", id: "pir-port" }, vehicle: TESLA, socFrom: 35, socTo: 80 },
    "user",
  );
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
  expect(onPlan).toHaveBeenCalledWith(
    { origin: { kind: "geo", lat: 37.98381, lon: 23.72754 }, vehicle: TESLA, socFrom: 20, socTo: 80 },
    "user",
  );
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
  expect(onPlan).toHaveBeenCalledWith(
    expect.objectContaining({ origin: { kind: "geo", lat: 40.6401, lon: 22.9444 } }),
    "user",
  );
});

it("plans once with the defaults when asked to, as soon as both lists are in", async () => {
  let points: (reply: HandoverPoint[]) => void = () => {};
  stubApi({ ...LOADED, "/handover/points": () => new Promise((resolve) => (points = resolve)) });
  const onPlan = vi.fn<(query: PlanQuery, trigger: string) => void>();
  const user = userEvent.setup();
  renderWithProviders(<Planner autoPlan onPlan={onPlan} />);

  await waitFor(() => expect(fields().car).toHaveValue("Tesla Model Y Long Range AWD"));
  expect(onPlan).not.toHaveBeenCalled();

  await act(async () => points(POINTS));
  await waitFor(() => expect(onPlan).toHaveBeenCalledOnce());
  expect(onPlan).toHaveBeenCalledWith(
    { origin: { kind: "point", id: "ath-airport" }, vehicle: TESLA, socFrom: 20, socTo: 80 },
    "auto",
  );

  // Later renders do not plan again.
  await user.type(fields().to, "5");
  expect(onPlan).toHaveBeenCalledOnce();
});

it("holds the button while a plan is being worked out", async () => {
  stubApi(LOADED);
  renderWithProviders(<Planner busy />);
  const { go } = await loaded();
  expect(go).toBeDisabled();
  expect(go.closest("form")).toHaveAttribute("aria-busy", "true");
});

it("lets other sections choose a point or a model and plan with it", async () => {
  stubApi(LOADED);
  const ref = createRef<PlannerHandle>();
  const onPlan = vi.fn<(query: PlanQuery, trigger: string) => void>();
  renderWithProviders(<Planner ref={ref} onPlan={onPlan} />);
  const { point, car } = await loaded();

  act(() => ref.current?.plan({ point: "pir-port", vehicle: KONA_ID }));
  expect(point).toHaveValue("pir-port");
  expect(car).toHaveValue("Hyundai Kona Electric 64 kWh");
  expect(onPlan).toHaveBeenCalledExactlyOnceWith(
    { origin: { kind: "point", id: "pir-port" }, vehicle: KONA, socFrom: 20, socTo: 80 },
    "user",
  );

  // A point that is not offered is ignored, not swapped for another.
  act(() => ref.current?.plan({ point: "nowhere" }));
  expect(point).toHaveValue("pir-port");
  expect(onPlan).toHaveBeenLastCalledWith(expect.objectContaining({ origin: { kind: "point", id: "pir-port" } }), "user");
});

it("plans with a model from outside the fleet, given whole or by its id, and says it is not one of ours", async () => {
  const ZOE = vehicle("cat-zoe", "Renault", "Zoe", "R110", { dc_max_kw: null });
  const EQA = vehicle("cat-eqa", "Mercedes", "EQA", "250", { dc_curve: null });
  const fetchMock = stubApi({ ...LOADED, "/vehicles/cat-eqa": EQA });
  const ref = createRef<PlannerHandle>();
  const onPlan = vi.fn<(query: PlanQuery, trigger: string) => void>();
  renderWithProviders(<Planner ref={ref} onPlan={onPlan} />);
  const { car } = await loaded();

  // Given whole, as the vehicle field gives it: planned at once. It has no DC, and the hint says so.
  act(() => ref.current?.plan({ vehicle: ZOE }));
  expect(car).toHaveValue("Renault Zoe R110");
  expect(onPlan).toHaveBeenLastCalledWith(expect.objectContaining({ vehicle: ZOE }), "user");
  const zoeNote = `${el("planner.search.unchecked", { name: "Renault Zoe R110" })} ${el("planner.search.noDc")}`;
  expect(screen.getByText(zoeNote)).toBeInTheDocument();
  expect(car).toHaveAccessibleDescription(`${el("planner.search.help")} ${zoeNote}`);

  // By its id: fetched first. Its curve is made from its max DC figure, so its minutes are estimates.
  await act(async () => ref.current?.plan({ vehicle: "cat-eqa" }));
  await waitFor(() => expect(onPlan).toHaveBeenLastCalledWith(expect.objectContaining({ vehicle: EQA }), "user"));
  expect(car).toHaveValue("Mercedes-Benz EQA 250");
  expect(fetchMock.mock.calls.map(([url]) => String(url))).toContain("/api/v1/vehicles/cat-eqa");
  expect(
    screen.getByText(
      `${el("planner.search.unchecked", { name: "Mercedes-Benz EQA 250" })} ${el("planner.search.estimated")}`,
    ),
  ).toBeInTheDocument();

  // An id the API does not know is ignored, not swapped for another.
  await act(async () => ref.current?.plan({ vehicle: "nothing" }));
  await waitFor(() => expect(onPlan).toHaveBeenCalledTimes(3));
  expect(onPlan).toHaveBeenLastCalledWith(expect.objectContaining({ vehicle: EQA }), "user");

  // Back on one of ours with DC: nothing to add.
  act(() => ref.current?.plan({ vehicle: KONA_ID }));
  expect(car).toHaveAccessibleDescription(el("planner.search.help"));
});

describe("a plan asked for from another section that cannot go ahead", () => {
  it("moves the focus to the first battery field to fix", async () => {
    stubApi(LOADED);
    const ref = createRef<PlannerHandle>();
    const onPlan = vi.fn();
    const user = userEvent.setup();
    renderWithProviders(<Planner ref={ref} onPlan={onPlan} />);
    const { from, to } = await loaded();
    await user.clear(to);
    await user.type(to, "10");
    await user.tab();

    act(() => ref.current?.plan({ point: "pir-port" }));
    expect(onPlan).not.toHaveBeenCalled();
    expect(from).toHaveFocus();
    expect(fields().alert).toHaveTextContent(el("planner.errSoc"));
  });

  it("moves the focus to the retry when the other list did not load", async () => {
    stubApi({ "/handover/points": POINTS, "/vehicles": 500 });
    const ref = createRef<PlannerHandle>();
    const onPlan = vi.fn();
    renderWithProviders(<Planner ref={ref} onPlan={onPlan} />);
    const retry = await screen.findByRole("button", { name: el("common.retry") });

    act(() => ref.current?.plan({ point: "pir-port" }));
    expect(onPlan).not.toHaveBeenCalled();
    expect(retry).toHaveFocus();
    expect(fields().point).toHaveValue("pir-port");
  });

  it("moves the focus to the point when the list is still on its way", async () => {
    stubApi({ "/handover/points": POINTS, "/vehicles": never });
    const ref = createRef<PlannerHandle>();
    renderWithProviders(<Planner ref={ref} />);
    await screen.findByRole("option", { name: "Λιμάνι Πειραιά" });

    act(() => ref.current?.plan({ point: "pir-port" }));
    expect(fields().point).toHaveFocus();
    expect(fields().car).toHaveAttribute("placeholder", el("planner.loadingCars"));
  });

  it("moves the focus to the point when the location fails", async () => {
    stubGeolocation((_ok, fail) => fail({ code: 1 } as GeolocationPositionError));
    stubApi(LOADED);
    const ref = createRef<PlannerHandle>();
    const user = userEvent.setup();
    renderWithProviders(<Planner ref={ref} />);
    const { point } = await loaded();
    await user.selectOptions(point, GEO_OPTION);
    await user.tab();

    await act(async () => ref.current?.plan({ vehicle: KONA_ID }));
    await waitFor(() => expect(point).toHaveFocus());
    expect(fields().alert).toHaveTextContent(el("planner.errGeo"));
  });
});

it("reports when it starts and stops looking for the location", async () => {
  let answer: PositionCallback | undefined;
  stubGeolocation((ok) => {
    answer = ok;
  });
  stubApi(LOADED);
  const onLocatingChange = vi.fn<(locating: boolean) => void>();
  const user = userEvent.setup();
  renderWithProviders(<Planner onLocatingChange={onLocatingChange} />);
  const { point, go } = await loaded();

  await user.selectOptions(point, GEO_OPTION);
  await user.click(go);
  expect(onLocatingChange).toHaveBeenLastCalledWith(true);
  await act(async () => answer?.(at(40.6401, 22.9444)));
  expect(onLocatingChange).toHaveBeenLastCalledWith(false);
  expect(onLocatingChange).toHaveBeenCalledTimes(2);
});
