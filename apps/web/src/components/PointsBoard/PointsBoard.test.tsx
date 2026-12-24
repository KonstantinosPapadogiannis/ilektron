import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import i18n from "@/i18n";
import type { HandoverPoint } from "@/lib/api/types";
import { never, problem, stubApi, testPoint } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { PointsBoard } from "./PointsBoard";

const el = (key: string, options?: object) => i18n.t(key, { lng: "el", ...options });

// Test data shaped like the reference board; not live values. The four-digit count checks the number format.
const POINTS: HandoverPoint[] = [
  testPoint({
    id: "ath-airport",
    name: "Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»",
    name_en: "Athens International Airport",
    stations: 116,
    dc_stations: 28,
    dc_50kw_plus: 17,
  }),
  testPoint({ id: "pir-port", name: "Λιμάνι Πειραιά", stations: 1204, dc_stations: 97, dc_50kw_plus: 5 }),
];

const ATH_TILES = [
  ["1", "1", "6"],
  ["", "2", "8"],
  ["", "1", "7"],
];

const board = () => screen.getByRole("table");
const status = () => board().querySelector("[aria-live]");
/** The points' rows: the header and the status row have no plan button. */
const rows = () => within(board()).queryAllByRole("row").filter((row) => within(row).queryByRole("button"));
const row = (i: number) => rows()[i]!;
/** What each counter's tiles show, counter by counter. */
const tiles = (r: HTMLElement) =>
  [...r.querySelectorAll(".num > [aria-hidden]")].map((counter) => [...counter.children].map((tile) => tile.textContent));

async function loaded() {
  await waitFor(() => expect(rows()).toHaveLength(POINTS.length));
}

it("lists each point with its code, its counts and a plan button", async () => {
  const fetchMock = stubApi({ "/handover/points": POINTS });
  const onPlan = vi.fn();
  const user = userEvent.setup();
  renderWithProviders(<PointsBoard onPlan={onPlan} />);

  const section = screen.getByRole("region", { name: el("points.title") });
  expect(section).toHaveAttribute("id", "points");
  expect(within(section).getByText(/ σε ακτίνα 10 χλμ\. /)).toBeInTheDocument();
  expect(within(section).getByRole("img", { name: el("points.photoAlt") })).toHaveAttribute("src", "/img/piraeus.jpg");
  expect(board()).toHaveAccessibleName(el("points.boardLabel"));
  expect(within(board()).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(
    ["colPoint", "colAll", "colDc", "colFast", "colAction"].map((col) => el(`points.${col}`)),
  );

  await loaded();
  // The counts are for the radius the text quotes.
  expect(fetchMock.mock.calls.map(([url]) => String(url))).toEqual(["/api/v1/handover/points?radius_km=10"]);
  expect(board()).toHaveAttribute("aria-busy", "false");
  expect(status()).toBeNull();

  const [ath, pir] = [row(0), row(1)];
  const code = ath.querySelector(".code");
  expect(code).toHaveTextContent("ATH");
  expect(code).toHaveAttribute("aria-hidden", "true");
  expect(within(ath).getAllByRole("cell")[0]).toHaveTextContent("Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»");
  expect(pir.querySelector(".code")).toBeNull();

  // Each count is read out in words and drawn on tiles, right-aligned on blank ones.
  expect(within(ath).getByText("116 φορτιστές")).toHaveClass("sr-only");
  expect(within(ath).getByText("28 με DC")).toHaveClass("sr-only");
  expect(within(ath).getByText("17 DC από 50 kW")).toHaveClass("sr-only");
  expect(tiles(ath)).toEqual(ATH_TILES);
  expect(within(pir).getByText("1.204 φορτιστές")).toBeInTheDocument();
  expect(tiles(pir)).toEqual([
    ["1", "2", "0", "4"],
    ["", "9", "7"],
    ["", "", "5"],
  ]);

  const go = within(pir).getByRole("button", { name: el("points.goLabel", { name: "Λιμάνι Πειραιά" }) });
  expect(go).toHaveTextContent(el("points.go"));
  await user.click(go);
  expect(onPlan).toHaveBeenCalledWith("pir-port");
});

it("draws ghost rows while the points are on their way", () => {
  stubApi({ "/handover/points": never });
  renderWithProviders(<PointsBoard onPlan={vi.fn()} />);

  expect(board()).toHaveAttribute("aria-busy", "true");
  expect(status()).toHaveTextContent(el("points.loading"));
  expect(board().querySelectorAll(".ghost")).toHaveLength(4);
  expect(board().querySelector(".ghosts")).toHaveAttribute("aria-hidden", "true");
  expect(within(board()).queryByRole("button")).not.toBeInTheDocument();
});

it("says the board is blank when the points fail, and tries again on request", async () => {
  let requests = 0;
  stubApi({ "/handover/points": () => (++requests === 1 ? problem(500) : POINTS) });
  const user = userEvent.setup();
  renderWithProviders(<PointsBoard onPlan={vi.fn()} />);

  const retry = await within(board()).findByRole("button", { name: el("common.retry") });
  expect(status()).toHaveTextContent(el("points.failTitle"));
  expect(status()).toHaveTextContent(el("points.failText"));
  // Nothing is coming: the ghost rows stay, still.
  expect(board()).toHaveAttribute("aria-busy", "false");
  expect(board().querySelectorAll(".ghost")).toHaveLength(4);

  await user.click(retry);
  await loaded();
  expect(requests).toBe(2);
  expect(board().querySelector(".ghost")).toBeNull();
  expect(tiles(row(0))).toEqual(ATH_TILES);
});

it("keeps the board blank, with the same message, when there are no points", async () => {
  stubApi({ "/handover/points": [] });
  renderWithProviders(<PointsBoard onPlan={vi.fn()} />);

  await waitFor(() => expect(status()).toHaveTextContent(el("points.failTitle")));
  expect(board()).toHaveAttribute("aria-busy", "false");
  expect(within(board()).getByRole("button", { name: el("common.retry") })).toBeEnabled();
});

it("uses the English names, texts and number format under /en", async () => {
  await i18n.changeLanguage("en");
  stubApi({ "/handover/points": POINTS });
  renderWithProviders(<PointsBoard onPlan={vi.fn()} />, { route: "/en" });
  await loaded();

  expect(screen.getByRole("region", { name: "Where are you handing over today?" })).toBeInTheDocument();
  expect(screen.getByText(/ within 10 km\. /)).toBeInTheDocument();
  expect(board()).toHaveAccessibleName("Chargers per handover point");
  expect(within(row(0)).getAllByRole("cell")[0]).toHaveTextContent("Athens International Airport");
  expect(within(row(0)).getByRole("button", { name: "Charging plan for Athens International Airport" })).toHaveTextContent(
    "Plan",
  );
  // No English name: the Greek one stands.
  expect(within(row(1)).getAllByRole("cell")[0]).toHaveTextContent("Λιμάνι Πειραιά");
  expect(within(row(1)).getByText("1,204 chargers")).toBeInTheDocument();
  expect(within(row(1)).getByText("5 DC from 50 kW")).toBeInTheDocument();
  await i18n.changeLanguage("el");
});

describe("the counters", () => {
  let seen: ((isIntersecting: boolean) => void) | undefined;

  beforeEach(() => {
    seen = undefined;
    vi.stubGlobal(
      "IntersectionObserver",
      class {
        constructor(callback: IntersectionObserverCallback) {
          seen = (isIntersecting) =>
            callback([{ isIntersecting } as IntersectionObserverEntry], this as unknown as IntersectionObserver);
        }
        observe() {}
        unobserve() {}
        disconnect() {}
        takeRecords() {
          return [];
        }
      },
    );
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("read zero until the board is in view, then spin to their counts", async () => {
    stubApi({ "/handover/points": POINTS });
    renderWithProviders(<PointsBoard onPlan={vi.fn()} />);
    await loaded();

    // The words carry the count from the start; the tiles wait to be seen.
    expect(within(row(0)).getByText("116 φορτιστές")).toBeInTheDocument();
    expect(tiles(row(0))).toEqual([
      ["0", "0", "0"],
      ["", "0", "0"],
      ["", "0", "0"],
    ]);

    vi.useFakeTimers();
    act(() => seen?.(false));
    act(() => vi.advanceTimersByTime(500));
    expect(board().querySelector(".flipping")).toBeNull();

    act(() => seen?.(true));
    act(() => vi.advanceTimersByTime(1));
    const first = row(0).querySelector(".flap");
    expect(first).toHaveClass("flipping");
    expect(first).toHaveTextContent("1");

    // The units tile of 116 turns 8 times, 70 ms apart, then lands on its digit without a flip.
    const units = () => row(0).querySelectorAll(".flap")[2];
    act(() => vi.advanceTimersByTime(558));
    expect(units()).toHaveTextContent("8");
    expect(units()).toHaveClass("flipping");
    act(() => vi.advanceTimersByTime(1));
    expect(units()).toHaveTextContent("6");
    expect(units()).not.toHaveClass("flipping");

    // The last row starts 80 ms after the one above it and its last tile turns longest.
    act(() => vi.advanceTimersByTime(3000));
    expect(tiles(row(0))).toEqual(ATH_TILES);
    expect(tiles(row(1))[0]).toEqual(["1", "2", "0", "4"]);
    expect(board().querySelector(".flipping")).toBeNull();
  });

  it("stand still under reduced motion", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: query === "(prefers-reduced-motion: reduce)" }));
    stubApi({ "/handover/points": POINTS });
    renderWithProviders(<PointsBoard onPlan={vi.fn()} />);
    await loaded();

    expect(tiles(row(0))).toEqual(ATH_TILES);
    act(() => seen?.(true));
    expect(board().querySelector(".flipping")).toBeNull();
  });
});
