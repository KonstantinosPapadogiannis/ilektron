import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

import {
  AIRPORT_CODES,
  CAR_LOGOS,
  CAR_TINTS,
  NET_LOGOS,
  airportCode,
  brandKey,
  carLogo,
  networkLogo,
  tintFilterId,
} from "./logos";

const publicDir = `${resolve(import.meta.dirname, "../../public")}/`;
const logosMd = readFileSync(resolve(import.meta.dirname, "../../../../LOGOS.md"), "utf8");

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
    expect(carLogo("Citroën")).toEqual({ src: "/logos/cars/citroen.png", w: 49, h: 31.5 });
    expect(carLogo("Mercedes-Benz")).toEqual({ src: "/logos/cars/mercedes.svg", light: true, w: 31, h: 30 });
    expect(carLogo("Škoda")).toEqual({ src: "/logos/cars/skoda.svg", tint: "#0E3A2F", w: 56, h: 7.5 });
    expect(carLogo("Tesla")).toEqual({ src: "/logos/cars/tesla.svg", w: 30, h: 30 });
  });

  it("returns null for makes without a logo on file", () => {
    for (const make of ["BYD", "Cupra", "Lexus", "XPeng", "NIO", "Leapmotor", "constructor", "", null, undefined]) {
      expect(carLogo(make)).toBeNull();
    }
  });

  it("marks exactly the white originals, and tints only Hyundai and Škoda", () => {
    const entries = Object.entries(CAR_LOGOS) as [string, { light?: true; tint?: string }][];
    expect(entries.filter(([, e]) => e.light).map(([key]) => key).sort()).toEqual(["audi", "jeep", "mercedes"]);
    expect(Object.fromEntries(entries.filter(([, e]) => e.tint).map(([key, e]) => [key, e.tint]))).toEqual({
      hyundai: "#002C5F",
      skoda: "#0E3A2F",
    });
    expect(CAR_TINTS).toEqual(["#002C5F", "#0E3A2F"]);
    expect(tintFilterId("#0E3A2F")).toBe("car-tint-0e3a2f");
  });

  it("fits every box in the 56 px slot", () => {
    for (const [key, e] of Object.entries(CAR_LOGOS)) {
      expect(e.w, key).toBeGreaterThan(0);
      expect(e.w, key).toBeLessThanOrEqual(56);
    }
  });

  it("has a file for every make, named after it, and no other file", () => {
    for (const [key, e] of Object.entries(CAR_LOGOS)) {
      expect(e.file.split(".")[0]).toBe(key);
      expect(existsSync(`${publicDir}logos/cars/${e.file}`), e.file).toBe(true);
    }
    expect(readdirSync(`${publicDir}logos/cars`).sort()).toEqual(Object.values(CAR_LOGOS).map((e) => e.file).sort());
  });

  it("serves every file as recorded in LOGOS.md", () => {
    for (const { file } of Object.values(CAR_LOGOS)) {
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
