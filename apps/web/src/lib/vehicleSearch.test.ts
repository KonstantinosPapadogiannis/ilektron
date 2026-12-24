import { testVehicle } from "@/test/api";

import { DEFAULT_VEHICLE, FLEET } from "./fleet";
import { estimated, isChecked, matches, modelName, SEARCH_LIMIT, searchRows } from "./vehicleSearch";

// Test data, not catalogue values: only the names and the DC fields matter here.
const v = (id: string, brand: string, model: string, variant: string | null = null) =>
  testVehicle({ id, brand, model, variant });

describe("matches", () => {
  const enyaq = v("enyaq", "Skoda", "Enyaq", "85");
  const eqa = v("eqa", "Mercedes", "EQA", "250+");
  const corsa = v("corsa", "Opel / Vauxhall", "Corsa Electric");
  const ioniq = v("ioniq", "Hyundai", "Ioniq 5", "84 kWh AWD");
  const c4 = v("c4", "Citroën", "ë-C4");

  it("finds a make by the catalogue's spelling and by its maker's", () => {
    expect(matches(enyaq, "skoda")).toBe(true);
    expect(matches(enyaq, "Škoda enyaq")).toBe(true);
    expect(matches(eqa, "mercedes eqa")).toBe(true);
    expect(matches(eqa, "mercedes-benz")).toBe(true);
    expect(matches(eqa, "benz")).toBe(true);
    expect(matches(corsa, "opel corsa")).toBe(true);
    expect(matches(corsa, "vauxhall")).toBe(true);
  });

  it("takes every word from the start of a word of the name, in any order", () => {
    expect(matches(ioniq, "hyundai 84")).toBe(true);
    expect(matches(ioniq, "awd ioniq")).toBe(true);
    expect(matches(ioniq, "ion")).toBe(true);
    expect(matches(ioniq, "niq")).toBe(false);
    expect(matches(ioniq, "hyundai kona")).toBe(false);
  });

  it("lets the letters of a word run on across the name's spaces and dashes", () => {
    expect(matches(ioniq, "ioniq5")).toBe(true);
    expect(matches(v("208", "Peugeot", "e-208"), "e208")).toBe(true);
    expect(matches(eqa, "eqa250")).toBe(true);
  });

  it("ignores case, accents and punctuation, in the query and in the name", () => {
    expect(matches(c4, "citroen e-c4")).toBe(true);
    expect(matches(c4, "CITROËN EC4")).toBe(true);
    expect(matches(eqa, "  eqa   250+ ")).toBe(true);
  });

  it("matches nothing for a query without letters or digits", () => {
    expect(matches(eqa, "")).toBe(false);
    expect(matches(eqa, "  ")).toBe(false);
    expect(matches(eqa, "+ -")).toBe(false);
  });
});

describe("searchRows", () => {
  const kona = v(FLEET[1], "Hyundai", "Kona Electric", "64 kWh");
  const ioniq = v(FLEET[2], "Hyundai", "Ioniq 5", "84 kWh");
  const tesla = v(DEFAULT_VEHICLE, "Tesla", "Model Y", "Long Range AWD");
  const fleet = [ioniq, kona, tesla];
  const catalogue = (n: number) => Array.from({ length: n }, (_, i) => v(`cat-${i}`, "Hyundai", `Model ${i}`));

  it("lists the checked models that match first, then the page without them", () => {
    const [first, ...rest] = catalogue(3);
    const rows = searchRows(fleet, [first!, kona, ...rest], "hyundai");
    expect(rows.checked.map((x) => x.id)).toEqual([ioniq.id, kona.id]);
    expect(rows.catalogue.map((x) => x.id)).toEqual(["cat-0", "cat-1", "cat-2"]);
    expect(rows.more).toBe(false);
  });

  it("shows SEARCH_LIMIT catalogue rows of the one more it asks for, and says there are more", () => {
    const rows = searchRows(fleet, catalogue(SEARCH_LIMIT + 1), "hyundai");
    expect(rows.catalogue).toHaveLength(SEARCH_LIMIT);
    expect(rows.catalogue.at(-1)?.id).toBe(`cat-${SEARCH_LIMIT - 1}`);
    expect(rows.more).toBe(true);
    expect(searchRows(fleet, catalogue(SEARCH_LIMIT), "hyundai").more).toBe(false);
  });

  it("lists a checked model the API found, though its name does not match here", () => {
    // The API also searches words this page does not hold, so its answer counts too.
    const rows = searchRows(fleet, [tesla], "juniper");
    expect(rows.checked).toEqual([tesla]);
    expect(rows.catalogue).toEqual([]);
  });

  it("dedupes against the fleet it is given", () => {
    const rows = searchRows([kona], [kona, ioniq], "hyundai");
    expect(rows.checked).toEqual([kona]);
    expect(rows.catalogue).toEqual([ioniq]);
  });
});

describe("isChecked", () => {
  it("holds for the fleet's models only", () => {
    expect(FLEET.every((id) => isChecked({ id }))).toBe(true);
    expect(isChecked({ id: "cat-0" })).toBe(false);
  });
});

describe("modelName", () => {
  it("joins the model and its version, without the make", () => {
    expect(modelName({ model: "Kona Electric", variant: "64 kWh" })).toBe("Kona Electric 64 kWh");
    expect(modelName({ model: "e-208", variant: null })).toBe("e-208");
  });
});

describe("estimated", () => {
  const curve = [{ soc: 0, kw: 100 }];

  it("holds for the source's estimated curves and for curves made from the max DC figure", () => {
    expect(estimated({ dc_curve: curve, dc_curve_is_default: true, dc_max_kw: 100 })).toBe(true);
    expect(estimated({ dc_curve: null, dc_curve_is_default: false, dc_max_kw: 100 })).toBe(true);
  });

  it("does not hold for a curve of its own, nor for a model without DC", () => {
    expect(estimated({ dc_curve: curve, dc_curve_is_default: false, dc_max_kw: 100 })).toBe(false);
    expect(estimated({ dc_curve: null, dc_curve_is_default: false, dc_max_kw: null })).toBe(false);
  });
});
