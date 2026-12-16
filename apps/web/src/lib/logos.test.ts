import { existsSync } from "node:fs";
import { resolve } from "node:path";

import { AIRPORT_CODES, CAR_LOGOS, NET_LOGOS, airportCode, brandKey, carLogoSrc, networkLogo } from "./logos";

const publicDir = `${resolve(import.meta.dirname, "../../public")}/`;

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

describe("carLogoSrc", () => {
  it("returns the SVG for makes we have", () => {
    expect(carLogoSrc("Citroën")).toBe("/logos/cars/citroen.svg");
    expect(carLogoSrc("Mercedes-Benz")).toBe("/logos/cars/mercedes.svg");
  });

  it("returns null for makes without an official logo on file", () => {
    for (const make of ["BYD", "Cupra", "Lexus", "XPeng", "NIO", "Leapmotor", "", null, undefined]) {
      expect(carLogoSrc(make)).toBeNull();
    }
  });

  it("has a file for every make in the set", () => {
    for (const key of CAR_LOGOS) {
      expect(existsSync(`${publicDir}logos/cars/${key}.svg`), key).toBe(true);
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
