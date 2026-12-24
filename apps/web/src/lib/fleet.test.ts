import { testVehicle } from "@/test/api";

import { brandName, groupByBrand, vehicleName } from "./fleet";

describe("brandName", () => {
  it("writes the makes as their makers write them", () => {
    expect(brandName("Skoda")).toBe("Škoda");
    expect(brandName("Mercedes")).toBe("Mercedes-Benz");
    expect(brandName("Mini")).toBe("MINI");
    expect(brandName("Maxus")).toBe("MAXUS");
    expect(brandName("Omoda")).toBe("OMODA");
    expect(brandName("Opel / Vauxhall")).toBe("Opel");
    expect(brandName("Vinfast")).toBe("VinFast");
    expect(brandName("Voyah")).toBe("VOYAH");
  });

  it("leaves every other make as the data spells it", () => {
    for (const make of ["smart", "Citroën", "Tesla", "BMW", "CUPRA", "XPENG", "Opel", "Škoda", "skoda", "constructor", ""]) {
      expect(brandName(make)).toBe(make);
    }
  });
});

describe("vehicleName", () => {
  it("joins the make, as its maker writes it, the model and the variant", () => {
    expect(vehicleName({ brand: "Mercedes", model: "EQA", variant: "250+" })).toBe("Mercedes-Benz EQA 250+");
    expect(vehicleName({ brand: "Citroën", model: "e-C4", variant: null })).toBe("Citroën e-C4");
  });
});

describe("groupByBrand", () => {
  it("groups the models under their make as its maker writes it, sorted by full name", () => {
    const v = (id: string, brand: string, model: string) => testVehicle({ id, brand, model });
    const vehicles = [v("enyaq", "Skoda", "Enyaq"), v("one", "smart", "#1"), v("cooper", "Mini", "Cooper E"), v("elroq", "Skoda", "Elroq"), v("eqa", "Mercedes", "EQA")];

    expect(groupByBrand(vehicles, "el").map(([brand, list]) => [brand, list.map((x) => x.id)])).toEqual([
      ["Mercedes-Benz", ["eqa"]],
      ["MINI", ["cooper"]],
      ["Škoda", ["elroq", "enyaq"]],
      ["smart", ["one"]],
    ]);
  });
});
