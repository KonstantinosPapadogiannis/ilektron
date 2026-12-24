import { screen, waitFor, within } from "@testing-library/react";
import userEvent, { type UserEvent } from "@testing-library/user-event";
import { useState } from "react";

import i18n from "@/i18n";
import type { Vehicle } from "@/lib/api/types";
import { DEFAULT_VEHICLE, FLEET } from "@/lib/fleet";
import { SEARCH_LIMIT } from "@/lib/vehicleSearch";
import { never, stubApi, testVehicle, vehicleList, type Reply } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { VehicleSearch } from "./VehicleSearch";

const el = (key: string, options?: object) => i18n.t(key, { lng: "el", ...options });

// Test data, not catalogue values. The checked ones carry fleet ids, so the field lists them as checked.
const v = (id: string, brand: string, model: string, variant: string | null, over: Partial<Vehicle> = {}) =>
  testVehicle({ id, brand, model, variant, usable_kwh: 60, dc_max_kw: 100, ...over });

const TESLA = v(DEFAULT_VEHICLE, "Tesla", "Model Y", "Long Range AWD", { usable_kwh: 75, dc_max_kw: 250 });
const KONA = v(FLEET[1], "Hyundai", "Kona Electric", "64 kWh");
const IONIQ = v(FLEET[2], "Hyundai", "Ioniq 5", "84 kWh");
/** In name order, as the planner passes them. */
const CHECKED = [IONIQ, KONA, TESLA];

const KONA_39 = v("cat-kona", "Hyundai", "Kona Electric", "39 kWh", { release_year: 2019 });
const ZOE = v("cat-zoe", "Renault", "Zoe", "R110", { usable_kwh: 52, dc_max_kw: null, release_year: 2020 });
const EQA = v("cat-eqa", "Mercedes", "EQA", "250", { usable_kwh: 66.5, release_year: 2021 });
const LEAF = v("cat-leaf", "Nissan", "Leaf", "e+", { dc_max_kw: null, dc_curve: [{ soc: 0, kw: 46 }] });

/** GET /vehicles?query=…: the answer for a query, as a reply or a function of it; the rest answer none. */
function stubSearch(answers: Record<string, Reply | (() => Reply | Promise<Reply>)>) {
  return stubApi({
    "/vehicles": (url) => {
      const answer = answers[url.searchParams.get("query") ?? ""];
      if (answer === undefined) return vehicleList([]);
      return typeof answer === "function" ? answer() : answer;
    },
  });
}

/** The field as the planner holds it: the chosen vehicle, inside a form with a button after it. */
function Field({ onChange, onSubmit }: { onChange: (v: Vehicle) => void; onSubmit: (v: Vehicle | null) => void }) {
  const [value, setValue] = useState<Vehicle | null>(TESLA);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(value);
      }}
    >
      <VehicleSearch
        id="t-car"
        fleet={CHECKED}
        pending={false}
        failed={false}
        value={value}
        onChange={(next) => {
          setValue(next);
          onChange(next);
        }}
      />
      <button type="submit">after</button>
    </form>
  );
}

function renderField(route = "/") {
  const onChange = vi.fn<(v: Vehicle) => void>();
  const onSubmit = vi.fn<(v: Vehicle | null) => void>();
  const view = renderWithProviders(<Field onChange={onChange} onSubmit={onSubmit} />, { route });
  return { onChange, onSubmit, user: userEvent.setup(), ...view };
}

const input = () => screen.getByRole<HTMLInputElement>("combobox");
const listbox = () => screen.getByRole("listbox", { hidden: true });
const status = () => within(input().closest<HTMLElement>(".search")!).getByRole("status");
const options = () => within(listbox()).queryAllByRole("option");
/** A row's make and model, as the reader sees them, apart from the figures. */
const rowName = (o: HTMLElement) => `${o.querySelector(".brand")?.textContent} ${o.querySelector(".model")?.textContent}`;
const names = () => options().map(rowName);
/** The groups' names: each is labelled by its head row. */
const heads = () =>
  within(listbox())
    .queryAllByRole("group")
    .map((g) => {
      const head = g.querySelector('[role="presentation"]');
      expect(g).toHaveAttribute("aria-labelledby", head?.id);
      return head?.textContent;
    });
const pop = () => listbox().parentElement!;
const activeRow = () => {
  const id = input().getAttribute("aria-activedescendant");
  return id ? document.getElementById(id) : null;
};

async function typeIn(user: UserEvent, text: string) {
  await user.clear(input());
  await user.keyboard(text);
}

/** The queries the field sent, in order. */
const queries = (fetchMock: ReturnType<typeof stubApi>) =>
  fetchMock.mock.calls.map(([url]) => new URL(String(url), "http://localhost").searchParams.get("query"));

it("is closed on the chosen vehicle, and describes how it works", () => {
  stubSearch({});
  renderField();
  expect(input()).toHaveValue("Tesla Model Y Long Range AWD");
  expect(input()).toHaveAccessibleName(el("planner.car"));
  expect(input()).toHaveAccessibleDescription(el("planner.search.help"));
  expect(input()).toHaveAttribute("aria-autocomplete", "list");
  expect(input()).toHaveAttribute("aria-controls", listbox().id);
  expect(input()).toHaveAttribute("aria-expanded", "false");
  expect(input()).not.toHaveAttribute("aria-activedescendant");
  expect(pop()).not.toBeVisible();
  expect(status()).toBeEmptyDOMElement();
});

it("opens the checked models on Down, moves with the arrows and chooses with Enter", async () => {
  stubSearch({});
  const { user, onChange } = renderField();
  await user.tab();
  // The field selects its text on focus, so typing replaces the name.
  expect(input().selectionStart).toBe(0);
  expect(input().selectionEnd).toBe(input().value.length);

  await user.keyboard("{ArrowDown}");
  expect(input()).toHaveAttribute("aria-expanded", "true");
  expect(screen.getByText(el("planner.search.prompt"))).toBeVisible();
  expect(heads()).toEqual([el("planner.search.checked")]);
  expect(names()).toEqual(["Hyundai Ioniq 5 84 kWh", "Hyundai Kona Electric 64 kWh", "Tesla Model Y Long Range AWD"]);
  expect(status()).toHaveTextContent(el("planner.search.count", { count: 3 }));
  expect(activeRow()).toBe(options()[0]);
  expect(options()[0]).toHaveClass("active");
  expect(options().map((o) => o.getAttribute("aria-selected"))).toEqual(["false", "false", "true"]);

  await user.keyboard("{ArrowDown}{ArrowDown}{ArrowDown}");
  expect(activeRow()).toBe(options()[2]); // stops at the last row
  await user.keyboard("{ArrowUp}");
  expect(activeRow()).toBe(options()[1]);
  await user.keyboard("{Enter}");

  expect(onChange).toHaveBeenCalledExactlyOnceWith(KONA);
  expect(input()).toHaveValue("Hyundai Kona Electric 64 kWh");
  expect(input()).toHaveAttribute("aria-expanded", "false");
  expect(input()).not.toHaveAttribute("aria-activedescendant");
  expect(input()).toHaveFocus();
});

it("opens without moving on Alt+Down, at the last row on Up, and closes on Escape", async () => {
  stubSearch({});
  const { user, onChange } = renderField();
  await user.tab();
  await user.keyboard("{Alt>}{ArrowDown}{/Alt}");
  expect(input()).toHaveAttribute("aria-expanded", "true");
  expect(activeRow()).toBeNull();
  await user.keyboard("{Escape}");
  expect(pop()).not.toBeVisible();

  await user.keyboard("{ArrowUp}");
  expect(activeRow()).toBe(options()[2]);
  await user.keyboard("kon{Escape}");
  expect(input()).toHaveValue("Tesla Model Y Long Range AWD");
  expect(pop()).not.toBeVisible();
  expect(onChange).not.toHaveBeenCalled();
});

it("searches the catalogue after the last key, for one row more than it shows", async () => {
  // The API finds the checked Kona too: it is listed once, with the checked models.
  const fetchMock = stubSearch({ "hyundai kona": vehicleList([KONA, KONA_39]) });
  const { user, onChange } = renderField();
  await user.tab();
  await user.keyboard("hyundai kona");

  await waitFor(() => expect(names()).toEqual(["Hyundai Kona Electric 64 kWh", "Hyundai Kona Electric 39 kWh"]));
  // One request, for the words as they stand once the typing stopped.
  expect(queries(fetchMock)).toEqual(["hyundai kona"]);
  const url = new URL(String(fetchMock.mock.calls[0]?.[0]), "http://localhost");
  expect(url.pathname).toBe("/api/v1/vehicles");
  expect(url.searchParams.get("limit")).toBe(String(SEARCH_LIMIT + 1));

  expect(heads()).toEqual([el("planner.search.checked"), el("planner.search.catalogue")]);
  expect(screen.getByText(el("planner.search.prompt"))).not.toBeVisible();
  expect(status()).toHaveTextContent(el("planner.search.count", { count: 2 }));
  expect(activeRow()).toBeNull();

  await user.keyboard("{ArrowDown}{ArrowDown}{Enter}");
  expect(onChange).toHaveBeenCalledExactlyOnceWith(KONA_39);
  expect(input()).toHaveValue("Hyundai Kona Electric 39 kWh");
});

it("says when the catalogue has more than it shows", async () => {
  const many = Array.from({ length: SEARCH_LIMIT + 1 }, (_, i) => v(`cat-${i}`, "Renault", `Model ${i}`, null));
  stubSearch({ renault: vehicleList(many) });
  const { user } = renderField();
  await typeIn(user, "renault");

  await waitFor(() => expect(options()).toHaveLength(SEARCH_LIMIT));
  const more = el("planner.search.more", { count: SEARCH_LIMIT });
  expect(screen.getByText(more)).toBeVisible();
  expect(status()).toHaveTextContent(`${el("planner.search.count", { count: SEARCH_LIMIT })} ${more}`);
});

it("shows each row's logo, year, battery and fast charging, or AC only", async () => {
  stubSearch({ x: vehicleList([EQA, ZOE, LEAF]) });
  const { user } = renderField();
  // A query none of the checked models match, so the rows are the catalogue's alone.
  await typeIn(user, "x");
  await waitFor(() => expect(names()).toEqual(["Mercedes-Benz EQA 250", "Renault Zoe R110", "Nissan Leaf e+"]));
  const [eqa, zoe, leaf] = options() as [HTMLElement, HTMLElement, HTMLElement];

  // The maker's spelling, and its curve made from its max DC figure marked as an estimate.
  expect(eqa.querySelector(".meta")).toHaveTextContent(`2021${el("fleet.curveEst")}`);
  expect(eqa.querySelector(".nums")).toHaveTextContent(`66,5kWh100${el("planner.search.dc")}`);
  // No DC at all: AC only, and no curve to call an estimate.
  expect(zoe.querySelector(".meta")).toHaveTextContent(/^2020$/);
  expect(zoe.querySelector(".nums")).toHaveTextContent(`52kWh${el("common.acOnly")}`);
  // A curve of its own but no max figure: the curve's peak.
  expect(leaf.querySelector(".meta")).toBeNull();
  expect(leaf.querySelector(".nums")).toHaveTextContent(`60kWh46${el("planner.search.dc")}`);

  // The fleet table's logos at 0.72: Renault's 24.5 × 32 is 18 × 23; Nissan's, drawn on white, multiplies.
  expect(zoe.querySelector("img")).toHaveStyle({ width: "18px", height: "23px" });
  expect(zoe.querySelector("img")).toHaveAttribute("alt", "");
  expect(leaf.querySelector("img")).toHaveClass("multiply");
});

it("says nothing matched, without rows", async () => {
  stubSearch({});
  const { user } = renderField();
  await typeIn(user, "zzz");

  const none = el("planner.search.none", { query: "zzz" });
  await waitFor(() => expect(status()).toHaveTextContent(none));
  expect(within(pop()).getByText(none)).toBeVisible();
  expect(within(pop()).getByText(el("planner.search.noneWhy"), { exact: false })).toBeVisible();
  expect(listbox()).not.toBeVisible();
  expect(input()).toHaveAttribute("aria-expanded", "false");
});

it("says the search failed, keeps the vehicle, and retries from its button, reached with Tab", async () => {
  let fail = true;
  const fetchMock = stubSearch({ zoe: () => (fail ? 500 : vehicleList([ZOE])) });
  const { user, onChange } = renderField();
  await typeIn(user, "zoe");

  await waitFor(() => expect(status()).toHaveTextContent(el("planner.search.fail")));
  expect(within(pop()).getByText(el("planner.search.failWhy", { name: "Tesla Model Y Long Range AWD" }))).toBeVisible();
  expect(listbox()).not.toBeVisible();

  // Tab goes on to the retry button, inside the field, and the list stays open.
  await user.tab();
  const retry = within(pop()).getByRole("button", { name: el("common.retry") });
  expect(retry).toHaveFocus();
  expect(pop()).toBeVisible();

  fail = false;
  await user.keyboard("{Enter}");
  expect(input()).toHaveFocus();
  await waitFor(() => expect(names()).toEqual(["Renault Zoe R110"]));
  expect(queries(fetchMock)).toEqual(["zoe", "zoe"]);
  expect(onChange).not.toHaveBeenCalled();
});

it("closes on Shift+Tab from a failed search, putting the vehicle back", async () => {
  stubSearch({ zoe: 500 });
  const { user } = renderField();
  await typeIn(user, "zoe");
  await waitFor(() => expect(status()).toHaveTextContent(el("planner.search.fail")));
  await user.tab({ shift: true });
  expect(input()).not.toHaveFocus();
  expect(input()).toHaveValue("Tesla Model Y Long Range AWD");
  expect(pop()).not.toBeVisible();
});

it("shows grey rows for the first answer, then keeps the last rows while the next loads", async () => {
  stubSearch({ r: never, re: vehicleList([ZOE]), ren: never });
  const { user, container } = renderField();
  const skeleton = () => container.querySelector(".skel");

  await typeIn(user, "r");
  await waitFor(() => expect(status()).toHaveTextContent(el("planner.search.searching")));
  expect(skeleton()).toBeVisible();
  expect(skeleton()).toHaveAttribute("aria-hidden", "true");
  expect(listbox()).not.toBeVisible();

  await user.keyboard("e");
  await waitFor(() => expect(names()).toEqual(["Renault Zoe R110"]));
  expect(skeleton()).not.toBeVisible();

  await user.keyboard("n");
  await waitFor(() => expect(status()).toHaveTextContent(el("planner.search.searching")));
  expect(names()).toEqual(["Renault Zoe R110"]);
  expect(listbox()).toHaveAttribute("aria-busy", "true");
  expect(skeleton()).not.toBeVisible();
});

it("chooses a row on a click, keeping the focus in the field", async () => {
  stubSearch({});
  const { user, onChange } = renderField();
  await user.click(input());
  expect(input()).toHaveAttribute("aria-expanded", "true");
  expect(activeRow()).toBeNull();

  await user.click(options()[1]!);
  expect(onChange).toHaveBeenCalledExactlyOnceWith(KONA);
  expect(input()).toHaveFocus();
  expect(input()).toHaveValue("Hyundai Kona Electric 64 kWh");
  expect(pop()).not.toBeVisible();
});

it("closes and puts the chosen vehicle back when the focus leaves the field", async () => {
  stubSearch({ kona: vehicleList([KONA_39]) });
  const { user, onChange } = renderField();
  await typeIn(user, "kona");
  await waitFor(() => expect(options().length).toBeGreaterThan(0));

  await user.tab();
  expect(screen.getByRole("button", { name: "after" })).toHaveFocus();
  expect(input()).toHaveValue("Tesla Model Y Long Range AWD");
  expect(pop()).not.toBeVisible();

  await typeIn(user, "kona");
  await waitFor(() => expect(options().length).toBeGreaterThan(0));
  await user.click(document.body);
  expect(input()).toHaveValue("Tesla Model Y Long Range AWD");
  expect(pop()).not.toBeVisible();
  expect(onChange).not.toHaveBeenCalled();
});

it("sends the form on Enter while closed, with the chosen vehicle", async () => {
  stubSearch({});
  const { user, onSubmit } = renderField();
  await user.tab();
  await user.keyboard("{Enter}");
  expect(onSubmit).toHaveBeenCalledExactlyOnceWith(TESLA);
});

it("uses the English texts and number format under /en", async () => {
  await i18n.changeLanguage("en");
  stubSearch({ zoe: vehicleList([{ ...ZOE, usable_kwh: 52.4 }]) });
  const { user } = renderField("/en");
  await user.tab();
  await user.keyboard("{ArrowDown}");
  expect(input()).toHaveAccessibleDescription(
    "Type a make or model. Use the up and down arrows to move through the list and Enter to choose.",
  );
  expect(heads()).toEqual(["Checked by us"]);
  expect(status()).toHaveTextContent("3 models.");

  await typeIn(user, "zoe");
  await waitFor(() => expect(names()).toEqual(["Renault Zoe R110"]));
  expect(heads()).toEqual(["Open EV Data catalogue, not checked by us"]);
  expect(options()[0]?.querySelector(".nums")).toHaveTextContent("52.4kWhAC only");
  expect(status()).toHaveTextContent("1 model.");
  await i18n.changeLanguage("el");
});
