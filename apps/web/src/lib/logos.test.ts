import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

import { brandName } from "./fleet";
import {
  AIRPORT_CODES,
  CAR_LOGOS,
  CAR_SLOT,
  CAR_TINTS,
  NET_LOGOS,
  airportCode,
  brandKey,
  carLogo,
  networkLogo,
  scaledBox,
  slotMargin,
  tintFilterId,
  type CarLogoEntry,
  type CarMake,
} from "./logos";

const publicDir = `${resolve(import.meta.dirname, "../../public")}/`;
const logosMd = readFileSync(resolve(import.meta.dirname, "../../../../LOGOS.md"), "utf8");

/** The mockup's record of every make in the database (logos.json) and the boxes measured for it (bounds.json). */
const mockup = resolve(import.meta.dirname, "../../../../design/mockup-car-logos-all");
const record = JSON.parse(readFileSync(`${mockup}/logos.json`, "utf8")) as {
  makes: { key: string; name: string; db: string[]; file: string | null; treatment: string; tint?: string }[];
};
const bounds = JSON.parse(readFileSync(`${mockup}/bounds.json`, "utf8")) as {
  rows: { key: string; mark: { cx: number; cy: number }; shown: { w: number; h: number }; box: { w: number; h: number } }[];
};
const entries = Object.entries(CAR_LOGOS) as [CarMake, CarLogoEntry][];

describe("brandKey", () => {
  it("lowercases and keeps the first word", () => {
    expect(brandKey("Volkswagen")).toBe("volkswagen");
    expect(brandKey("MINI")).toBe("mini");
    expect(brandKey("Mercedes-Benz")).toBe("mercedes");
    expect(brandKey("Lynk & Co")).toBe("lynk");
    expect(brandKey("DS/Citroën")).toBe("ds");
  });

  it("strips accents", () => {
    expect(brandKey("Citroën")).toBe("citroen");
    expect(brandKey("Škoda")).toBe("skoda");
  });
});

describe("carLogo", () => {
  it("returns the file, its box and how to draw it", () => {
    expect(carLogo("Citroën")).toEqual({ src: "/logos/cars/citroen.png", w: 26, h: 32 });
    expect(carLogo("Mercedes-Benz")).toEqual({ src: "/logos/cars/mercedes.svg", light: true, w: 31, h: 30 });
    expect(carLogo("Škoda")).toEqual({ src: "/logos/cars/skoda.svg", tint: "#0E3A2F", w: 56, h: 7.5 });
    expect(carLogo("Tesla")).toEqual({ src: "/logos/cars/tesla.svg", light: true, w: 48, h: 48 });
    expect(carLogo("Porsche")).toEqual({ src: "/logos/cars/porsche.png", multiply: true, w: 47.5, h: 47.5 });
    expect(carLogo("Opel / Vauxhall")).toEqual({ src: "/logos/cars/opel.svg", w: 32, h: 28 });
  });

  it("returns null for makes without a logo on file", () => {
    for (const make of ["Sono", "e.GO Mobile", "Lynk & Co", "constructor", "", null, undefined]) {
      expect(carLogo(make)).toBeNull();
    }
  });

  it("draws every make in the database by its maker's file, as the mockup records it", () => {
    expect(entries.map(([key]) => key)).toEqual(record.makes.filter((m) => m.file).map((m) => m.key).sort());
    for (const make of record.makes) {
      const box = bounds.rows.find((r) => r.key === make.key)?.box;
      if (make.file) {
        expect(CAR_LOGOS[make.key as CarMake], make.key).toEqual({
          file: make.file,
          ...(make.treatment === "light" ? { light: true } : {}),
          ...(make.treatment === "multiply" ? { multiply: true } : {}),
          ...(make.treatment === "tint" ? { tint: make.tint } : {}),
          ...box,
        });
      }
      // Found by the data's spelling (the fleet table) and by the maker's (the planner's search) alike.
      for (const spelling of make.db) {
        expect(brandName(spelling), spelling).toBe(make.name);
        expect(carLogo(spelling)?.src ?? null, spelling).toBe(make.file && `/logos/cars/${make.file}`);
        expect(carLogo(make.name), spelling).toEqual(carLogo(spelling));
      }
    }
  });

  it("draws the white originals black, the ones on white multiplied, and tints only Hyundai and Škoda", () => {
    const keys = (has: (e: CarLogoEntry) => unknown) => entries.filter(([, e]) => has(e)).map(([key]) => key);
    expect(keys((e) => e.light)).toEqual([
      "alpine", "audi", "byd", "cupra", "dongfeng", "ds", "jeep", "lucid", "maserati",
      "maxus", "mazda", "mercedes", "nio", "ora", "tesla", "volvo", "xpeng", "zeekr",
    ]);
    expect(keys((e) => e.multiply)).toEqual(["nissan", "peugeot", "porsche", "smart", "subaru", "volkswagen"]);
    expect(Object.fromEntries(entries.filter(([, e]) => e.tint).map(([key, e]) => [key, e.tint]))).toEqual({
      hyundai: "#002C5F",
      skoda: "#0E3A2F",
    });
    expect(keys((e) => [e.light, e.multiply, e.tint].filter(Boolean).length > 1)).toEqual([]);
    expect(CAR_TINTS).toEqual(["#002C5F", "#0E3A2F"]);
    expect(tintFilterId("#0E3A2F")).toBe("car-tint-0e3a2f");
  });

  it("keeps every mark inside the slot when its box is centred in it", () => {
    expect(bounds.rows).toHaveLength(entries.length);
    for (const { key, mark, shown } of bounds.rows) {
      const { w, h } = CAR_LOGOS[key as CarMake];
      // The boxes are rounded to the half pixel.
      const left = (CAR_SLOT.w - w) / 2 + mark.cx * w - shown.w / 2;
      const top = (CAR_SLOT.h - h) / 2 + mark.cy * h - shown.h / 2;
      expect(left, key).toBeGreaterThanOrEqual(-0.5);
      expect(left + shown.w, key).toBeLessThanOrEqual(CAR_SLOT.w + 0.5);
      expect(top, key).toBeGreaterThanOrEqual(-0.5);
      expect(top + shown.h, key).toBeLessThanOrEqual(CAR_SLOT.h + 0.5);
    }
  });

  it("keeps a box larger than the slot to the slot, by negative margins", () => {
    expect(slotMargin({ w: 30, h: 30 })).toBe("0px 0px");
    expect(slotMargin({ w: 56, h: 56 })).toBe("-12px 0px");
    expect(slotMargin({ w: 69, h: 19 })).toBe("0px -6.5px");
    expect(slotMargin(CAR_LOGOS.maserati)).toBe("-0.5px 0px");
    for (const [key, e] of entries) {
      const [y, x] = slotMargin(e).split(" ").map(parseFloat) as [number, number];
      // The margin box: the box itself where it fits the slot, the slot where it does not.
      expect([e.w + 2 * x, e.h + 2 * y], key).toEqual([Math.min(e.w, CAR_SLOT.w), Math.min(e.h, CAR_SLOT.h)]);
    }
  });

  it("scales a box and the slot together, as the planner's list draws them at 0.72", () => {
    expect(scaledBox(CAR_LOGOS.porsche, 0.72)).toEqual({ w: 34, h: 34 });
    expect(slotMargin(scaledBox(CAR_LOGOS.porsche, 0.72), 0.72)).toBe("-5.48px 0px");
    expect(slotMargin(scaledBox(CAR_LOGOS.subaru, 0.72), 0.72)).toBe("0px -2.84px");
    expect(scaledBox(CAR_LOGOS.hyundai)).toEqual({ w: 42, h: 21.5 });
  });

  it("has a file for every make, named after it, and no other file", () => {
    for (const [key, e] of entries) {
      expect(e.file.split(".")[0]).toBe(key);
      expect(existsSync(`${publicDir}logos/cars/${e.file}`), e.file).toBe(true);
    }
    expect(readdirSync(`${publicDir}logos/cars`).sort()).toEqual(entries.map(([, e]) => e.file).sort());
  });

  it("serves every file as recorded in LOGOS.md", () => {
    for (const [, { file }] of entries) {
      const sha = createHash("sha256").update(readFileSync(`${publicDir}logos/cars/${file}`)).digest("hex");
      const line = logosMd.split("\n").find((l) => l.startsWith(`| ${file} |`));
      expect(line, file).toBeDefined();
      expect(line!.split("|").at(-2)!.trim(), file).toBe(sha.slice(0, 16));
    }
  });
});

describe("networkLogo", () => {
  it("finds a logo by slug or by brand name", () => {
    expect(networkLogo("deiblue")).toEqual({ slug: "deiblue", src: "/logos/networks/deiblue.svg", light: true });
    expect(networkLogo("DEI Blue")?.slug).toBe("deiblue");
    expect(networkLogo("ΔΕΗ Blue")?.slug).toBe("deiblue");
    expect(networkLogo("nrg incharge")?.slug).toBe("nrg");
    expect(networkLogo("EKO Charge&Go")).toEqual({ slug: "eko", src: "/logos/networks/eko.png", light: false });
    expect(networkLogo("Charge Plus")?.slug).toBe("chargeplus");
    expect(networkLogo("BLINK")?.light).toBe(true);
  });

  it("returns null for networks without a logo", () => {
    expect(networkLogo("Protergia")).toBeNull();
    expect(networkLogo("")).toBeNull();
    expect(networkLogo(null)).toBeNull();
  });

  it("marks exactly the light-on-dark originals", () => {
    const light = Object.entries(NET_LOGOS)
      .filter(([, e]) => e.light)
      .map(([slug]) => slug);
    expect(light.sort()).toEqual(["blink", "deiblue", "electrip", "evziiin"]);
  });

  it("has a file for every network, named after its slug", () => {
    for (const [slug, e] of Object.entries(NET_LOGOS)) {
      expect(e.file.split(".")[0]).toBe(slug);
      expect(existsSync(`${publicDir}logos/networks/${e.file}`), e.file).toBe(true);
    }
  });
});

describe("airportCode", () => {
  it("maps airport points to IATA codes", () => {
    expect(airportCode("ath-airport")).toBe("ATH");
    expect(airportCode("cha-airport")).toBe("CHQ");
    expect(Object.keys(AIRPORT_CODES)).toHaveLength(5);
  });

  it("returns null for points that are not airports", () => {
    expect(airportCode("piraeus-port")).toBeNull();
  });
});
