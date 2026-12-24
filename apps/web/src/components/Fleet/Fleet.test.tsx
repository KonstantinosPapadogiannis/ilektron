import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import i18n from "@/i18n";
import type { Vehicle } from "@/lib/api/types";
import type { CurvePoint } from "@/lib/charging";
import { COMPARE } from "@/lib/fleet";
import { never, problem, stubApi, testVehicle, vehicleList } from "@/test/api";
import { renderWithProviders } from "@/test/providers";

import { Fleet } from "./Fleet";

const el = (key: string, options?: object) => i18n.t(key, { lng: "el", ...options });

function vehicle(
  id: string,
  [brand, model, variant]: [string, string, string | null],
  usable_kwh: number,
  consumption_kwh_100km: number,
  dc_max_kw: number | null,
  curve?: { points: CurvePoint[]; estimate: boolean },
): Vehicle {
  return testVehicle({
    id,
    brand,
    model,
    variant,
    usable_kwh,
    consumption_kwh_100km,
    dc_max_kw,
    dc_curve: curve?.points ?? null,
    dc_curve_is_default: curve?.estimate ?? false,
  });
}

// Test data, not live values. On the reference session (20→80% on 150 kW) a flat curve takes
// 36 × kWh / kW minutes: 12 for the smart, 16.7 for the Citroën, 43.2 for the XPENG, which has
// no DC figure here and falls back to 50 kW. They arrive slowest first and are listed quickest first.
const XPENG = vehicle("t-xpeng", ["XPENG", "G6", "RWD"], 60, 20, null);
const CITROEN = vehicle("t-c4", ["Citroën", "e-C4", null], 46.3, 15, 100);
const SMART = vehicle("t-smart", ["smart", "#1", "Pure"], 40, 12, 120, {
  points: [
    { soc: 0, kw: 120 },
    { soc: 100, kw: 120 },
  ],
  estimate: true,
});
const MODELS = [XPENG, CITROEN, SMART];

// 18 minutes against 30: three times the battery, five times the power.
const TESLA = vehicle(COMPARE[0], ["Tesla", "Model Y", "Long Range AWD"], 75, 16.7, 250);
const DACIA = vehicle(COMPARE[1], ["Dacia", "Spring Electric 45", null], 25, 14.6, 30);

const section = () => screen.getByRole("region", { name: el("fleet.title") });
const table = () => screen.getByRole("table");
const status = () => table().querySelector("[aria-live]");
/** The models' rows: the header and the status row have no plan button. */
const rows = () => within(table()).queryAllByRole("row").filter((row) => within(row).queryByRole("button"));
const row = (i: number) => rows()[i]!;
const cells = (r: HTMLElement) => within(r).getAllByRole("cell");
/** By id, not by name: the name changes with the language. */
const compare = () => document.querySelector("#fleet .compare");

async function loaded(count = MODELS.length) {
  await waitFor(() => expect(rows()).toHaveLength(count));
}

it("lists the models quickest first, with their figures, curves and minutes", async () => {
  const fetchMock = stubApi({ "/vehicles": vehicleList(MODELS) });
  const onPlan = vi.fn();
  const user = userEvent.setup();
  renderWithProviders(<Fleet onPlan={onPlan} />);

  expect(section()).toHaveAttribute("id", "fleet");
  expect(within(section()).getByRole("img", { name: el("fleet.photoAlt") })).toHaveAttribute("src", "/img/airport-rental.jpg");
  expect(table()).toHaveAccessibleName(el("fleet.listLabel"));
  expect(within(table()).getAllByRole("columnheader").map((h) => h.textContent)).toEqual([
    "Μοντέλο",
    "Μπαταρία",
    "Μέγ. DC",
    "Καμπύλη DC",
    "20→80% σε 150 kW",
  ]);

  await loaded();
  expect(fetchMock.mock.calls.map(([url]) => decodeURIComponent(String(url)))).toEqual([
    expect.stringMatching(/^\/api\/v1\/vehicles\?ids=f971d26b-2207-45d1-869b-6721d0b38a9b&ids=/),
  ]);
  expect(table()).toHaveAttribute("aria-busy", "false");
  expect(status()).toBeNull();
  expect(rows().map((r) => within(r).getByRole("button").textContent)).toEqual(["#1 Pure", "e-C4", "G6 RWD"]);

  // An estimated curve: dashed, and labelled as one.
  const [smart, citroen, xpeng] = [row(0), row(1), row(2)];
  expect(cells(smart)[0]).toHaveTextContent(/^smart#1 Pure$/);
  expect(smart.querySelector("img")).toHaveAttribute("src", "/logos/cars/smart.svg");
  expect(smart.querySelector("img")).toHaveAttribute("alt", "");
  expect(cells(smart)[1]).toHaveTextContent("40kWh");
  expect(cells(smart)[2]).toHaveTextContent("120kW");
  expect(smart.querySelector("polyline")).toHaveAttribute("stroke-dasharray", "4 3");
  expect(cells(smart)[3]).toHaveTextContent(el("fleet.curveEst"));
  // The curve is an image to screen readers, named by the kW it shows across the session.
  expect(within(smart).getByRole("img", { name: "Ισχύς DC: 120 kW στο 20%, 120 kW στο 50%, 120 kW στο 80%" })).toBe(
    smart.querySelector("svg"),
  );
  expect(within(smart).getByText("12 λεπτά, +200 χλμ. αυτονομία")).toHaveClass("sr-only");
  expect(smart.querySelector(".time [aria-hidden]")).toHaveTextContent(/^12λεπτά, \+200 χλμ\.$/);

  expect(citroen.querySelector("img")).toHaveAttribute("src", "/logos/cars/citroen.png");
  expect(cells(citroen)[1]).toHaveTextContent("46,3kWh");
  expect(citroen.querySelector("polyline")).not.toHaveAttribute("stroke-dasharray");
  expect(within(citroen).queryByText(el("fleet.curveEst"))).not.toBeInTheDocument();
  expect(within(citroen).getByText("17 λεπτά, +185 χλμ. αυτονομία")).toBeInTheDocument();

  // No DC figure: a dash, and the 50 kW the model assumes.
  expect(xpeng.querySelector("img")).toHaveAttribute("src", "/logos/cars/xpeng.svg");
  expect(cells(xpeng)[2]).toHaveTextContent(/^–$/);
  // Its curve lies on the baseline and says nothing the dash has not said.
  expect(xpeng.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  expect(within(xpeng).queryByRole("img")).not.toBeInTheDocument();
  expect(within(xpeng).getByText("43 λεπτά, +180 χλμ. αυτονομία")).toBeInTheDocument();

  // Few models: nothing to unfold, and without the two compared models no comparison.
  expect(within(section()).queryByRole("button", { name: /μοντέλα/ })).not.toBeInTheDocument();
  expect(compare()).toBeNull();
  expect(section().querySelector(".compareBlank")).toBeNull();

  await user.click(within(citroen).getByRole("button", { name: el("fleet.planLabel", { name: "Citroën e-C4" }) }));
  expect(onPlan).toHaveBeenCalledWith("t-c4");
});

it("draws each logo in its own box, a white one dark, one on white multiplied and an uncoloured one in its maker's colour", async () => {
  const HYUNDAI = vehicle("t-ioniq5", ["Hyundai", "Ioniq 5", null], 74, 17, 230);
  const AUDI = vehicle("t-q4", ["Audi", "Q4 e-tron", null], 77, 18, 175);
  const PORSCHE = vehicle("t-taycan", ["Porsche", "Taycan", null], 89, 20, 270);
  const SONO = vehicle("t-sion", ["Sono", "Sion", null], 47, 18, 75);
  stubApi({ "/vehicles": vehicleList([HYUNDAI, AUDI, CITROEN, PORSCHE, SONO]) });
  renderWithProviders(<Fleet onPlan={vi.fn()} />);
  await loaded(5);
  const slot = (brand: string) => rows().find((r) => within(r).queryByText(brand))!.querySelector(".logo")!;
  const logo = (brand: string) => slot(brand) as HTMLImageElement;
  const look = (img: HTMLImageElement) => ({
    width: img.style.width,
    height: img.style.height,
    margin: img.style.margin,
    filter: img.style.filter,
  });

  expect(logo("Hyundai")).toHaveAttribute("src", "/logos/cars/hyundai.svg");
  expect(look(logo("Hyundai"))).toEqual({ width: "42px", height: "21.5px", margin: "0px", filter: 'url("#car-tint-002c5f")' });
  expect(logo("Audi")).toHaveClass("logo", "light");
  expect(look(logo("Audi"))).toEqual({ width: "51px", height: "17.5px", margin: "0px", filter: "" });
  expect(logo("Citroën")).not.toHaveClass("light");
  expect(look(logo("Citroën"))).toEqual({ width: "26px", height: "32px", margin: "0px", filter: "" });
  // The crest is drawn on white: multiplied, and its box, wider than the slot is tall, kept to the slot.
  expect(logo("Porsche")).toHaveAttribute("src", "/logos/cars/porsche.png");
  expect(logo("Porsche")).toHaveClass("logo", "multiply");
  expect(look(logo("Porsche"))).toEqual({ width: "47.5px", height: "47.5px", margin: "-7.75px 0px", filter: "" });
  // A make with no logo on file keeps an empty slot, so its name lines up with the others.
  expect(slot("Sono").tagName).toBe("SPAN");
  expect(slot("Sono")).toBeEmptyDOMElement();

  // The fill a tinted logo refers to is in the section, once, and out of the accessibility tree.
  const fills = section().querySelectorAll("filter#car-tint-002c5f > feFlood");
  expect(fills).toHaveLength(1);
  expect(fills[0]).toHaveAttribute("flood-color", "#002C5F");
  expect(fills[0]!.closest("svg")).toHaveAttribute("aria-hidden", "true");
});

it("writes each make as its maker writes it, where the data spells it otherwise", async () => {
  const SKODA = vehicle("t-enyaq", ["Skoda", "Enyaq", "85"], 77, 17, 135);
  const MERCEDES = vehicle("t-eqa", ["Mercedes", "EQA", "250+"], 70.5, 17, 100);
  const MINI = vehicle("t-cooper", ["Mini", "Cooper", "E"], 36.6, 14, 75);
  stubApi({ "/vehicles": vehicleList([SKODA, MERCEDES, MINI, SMART]) });
  renderWithProviders(<Fleet onPlan={vi.fn()} />);
  await loaded(4);
  const byModel = (model: string) => rows().find((r) => within(r).getByRole("button").textContent === model)!;

  for (const [model, brand, file] of [
    ["Enyaq 85", "Škoda", "skoda.svg"],
    ["EQA 250+", "Mercedes-Benz", "mercedes.svg"],
    ["Cooper E", "MINI", "mini.svg"],
    ["#1 Pure", "smart", "smart.svg"],
  ] as const) {
    const r = byModel(model);
    expect(r.querySelector(".brand")).toHaveTextContent(new RegExp(`^${brand}$`));
    expect(within(r).getByRole("button")).toHaveAccessibleName(el("fleet.planLabel", { name: `${brand} ${model}` }));
    expect(r.querySelector("img")).toHaveAttribute("src", `/logos/cars/${file}`);
  }
});

it("compares the Model Y with the Dacia Spring on the same charger", async () => {
  stubApi({ "/vehicles": vehicleList([DACIA, TESLA, ...MODELS]) });
  renderWithProviders(<Fleet onPlan={vi.fn()} />);
  await loaded(5);

  expect(compare()).toHaveTextContent(
    "Στον ίδιο φορτιστή των 150 kW, ένα Tesla Model Y πάει από 20% σε 80% σε 18 λεπτά. " +
      "Ένα Dacia Spring Electric 45, με μπαταρία 3 φορές μικρότερη, θέλει 30 λεπτά, γιατί δεν δέχεται πάνω από 30 kW.",
  );
  expect([...compare()!.querySelectorAll("b")].map((b) => b.textContent)).toEqual([
    "Tesla Model Y",
    "18 λεπτά",
    "Dacia Spring Electric 45",
    "30 λεπτά",
  ]);
});

it("leaves the comparison out when the figures do not bear it out", async () => {
  stubApi({ "/vehicles": vehicleList([TESLA, { ...DACIA, dc_max_kw: 150 }]) });
  renderWithProviders(<Fleet onPlan={vi.fn()} />);
  await loaded(2);

  expect(compare()).toBeNull();
  expect(section().querySelector(".compareBlank")).toBeNull();
});

it("prints the names in the comparison as text", async () => {
  stubApi({ "/vehicles": vehicleList([TESLA, { ...DACIA, model: "Spring <img src=x>" }]) });
  renderWithProviders(<Fleet onPlan={vi.fn()} />);
  await loaded(2);

  expect(compare()?.querySelector("img")).toBeNull();
  expect(compare()).toHaveTextContent("Ένα Dacia Spring <img src=x>, με μπαταρία");
});

it("lists twelve models until asked for all of them, and folds them back", async () => {
  const many = Array.from({ length: 14 }, (_, i) => vehicle(`t-${i}`, ["Kia", `EV${i}`, null], 40 + i, 15, 100));
  stubApi({ "/vehicles": vehicleList(many) });
  const user = userEvent.setup();
  renderWithProviders(<Fleet onPlan={vi.fn()} />);
  await loaded(12);

  const more = within(section()).getByRole("button", { name: el("fleet.more", { count: 14 }) });
  expect(more).toHaveTextContent("Όλα τα μοντέλα (14)");
  expect(more).toHaveAttribute("aria-expanded", "false");
  expect(document.getElementById(more.getAttribute("aria-controls")!)).toHaveAttribute("role", "rowgroup");

  await user.click(more);
  await loaded(14);
  expect(more).toHaveTextContent(el("fleet.less"));
  expect(more).toHaveAttribute("aria-expanded", "true");
  expect(row(13)).toHaveTextContent("EV13");

  // Folding the list pulls the button up the page; it is scrolled back into view.
  more.scrollIntoView = vi.fn();
  await user.click(more);
  await loaded(12);
  expect(more).toHaveAttribute("aria-expanded", "false");
  expect(more).toHaveFocus();
  expect(more.scrollIntoView).toHaveBeenCalledWith({ block: "nearest" });
});

it("draws ghost rows and a blank comparison while the models are on their way", () => {
  stubApi({ "/vehicles": never });
  renderWithProviders(<Fleet onPlan={vi.fn()} />);

  expect(table()).toHaveAttribute("aria-busy", "true");
  expect(status()).toHaveTextContent(el("fleet.loading"));
  expect(table().querySelectorAll(".ghost")).toHaveLength(4);
  expect(table().querySelector(".ghosts")).toHaveAttribute("aria-hidden", "true");
  expect(within(section()).queryByRole("button")).not.toBeInTheDocument();

  const blank = section().querySelector(".compareBlank");
  expect(blank).toHaveAttribute("aria-hidden", "true");
  expect(blank).toHaveClass("busy");
  expect(blank?.querySelectorAll(".blank")).toHaveLength(4);
});

it("says the list is blank when the models fail, and tries again on request", async () => {
  let requests = 0;
  stubApi({ "/vehicles": () => (++requests === 1 ? problem(500) : vehicleList([DACIA, TESLA])) });
  const user = userEvent.setup();
  renderWithProviders(<Fleet onPlan={vi.fn()} />);

  const retry = await within(table()).findByRole("button", { name: el("common.retry") });
  expect(status()).toHaveTextContent(el("fleet.failTitle"));
  expect(status()).toHaveTextContent(el("fleet.failText"));
  // Nothing is coming: the ghost rows and the blank lines stay, still.
  expect(table()).toHaveAttribute("aria-busy", "false");
  expect(table().querySelectorAll(".ghost")).toHaveLength(4);
  expect(section().querySelector(".compareBlank")).not.toHaveClass("busy");

  await user.click(retry);
  await loaded(2);
  expect(requests).toBe(2);
  expect(table().querySelector(".ghost")).toBeNull();
  expect(compare()).toHaveTextContent(/Tesla Model Y/);
});

it("keeps the list blank, with the same message, when there are no models", async () => {
  stubApi({ "/vehicles": vehicleList([]) });
  renderWithProviders(<Fleet onPlan={vi.fn()} />);

  await waitFor(() => expect(status()).toHaveTextContent(el("fleet.failTitle")));
  expect(table()).toHaveAttribute("aria-busy", "false");
  expect(within(table()).getByRole("button", { name: el("common.retry") })).toBeEnabled();
});

it("uses the English texts and number format under /en", async () => {
  await i18n.changeLanguage("en");
  stubApi({ "/vehicles": vehicleList([{ ...DACIA, usable_kwh: 30 }, TESLA, CITROEN, SMART]) });
  renderWithProviders(<Fleet onPlan={vi.fn()} />, { route: "/en" });
  await loaded(4);

  expect(screen.getByRole("region", { name: "Every model charges differently" })).toBeInTheDocument();
  expect(table()).toHaveAccessibleName("Electric models for fleets");
  expect(within(table()).getAllByRole("columnheader")[4]).toHaveTextContent("20→80% at 150 kW");
  expect(compare()).toHaveTextContent(
    "On the same 150 kW charger, a Tesla Model Y goes from 20% to 80% in 18 minutes. " +
      "A Dacia Spring Electric 45, with a battery 2.5 times smaller, needs 36 minutes, because it can’t take more than 30 kW.",
  );

  const citroen = rows().find((r) => within(r).queryByText("e-C4"))!;
  expect(within(citroen).getByRole("button", { name: "Charging plan for Citroën e-C4" })).toBeInTheDocument();
  expect(cells(citroen)[1]).toHaveTextContent("46.3kWh");
  expect(within(citroen).getByRole("img", { name: "DC power: 100 kW at 20%, 100 kW at 50%, 100 kW at 80%" })).toBeInTheDocument();
  expect(within(citroen).getByText("17 minutes, +185 km of range")).toHaveClass("sr-only");
  expect(citroen.querySelector(".time [aria-hidden]")).toHaveTextContent(/^17min, \+185 km$/);
  expect(within(rows()[0]!).getByText("estimated curve")).toBeInTheDocument();
  await i18n.changeLanguage("el");
});
