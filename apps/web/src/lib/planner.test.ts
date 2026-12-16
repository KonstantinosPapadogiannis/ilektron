import { checkSoc, getPosition, inGreece, parseSoc, pointName, roundCoord } from "./planner";

describe("checkSoc", () => {
  it.each([
    // from, to, error, fromInvalid, toInvalid
    [20, 80, null, false, false],
    [0, 10, null, false, false],
    [95, 100, null, false, false],
    [80, 80, "order", true, true],
    [90, 40, "order", true, true],
    [-5, 80, "range", true, false],
    [96, 100, "range", true, false],
    [20, 5, "range", false, true],
    [20, 105, "range", false, true],
    [99, 50, "range", true, false],
    [-5, 120, "range", true, true],
    [Number.NaN, 80, "range", true, false],
    [20, Number.NaN, "range", false, true],
  ] as const)("%s%% to %s%%", (from, to, error, fromInvalid, toInvalid) => {
    expect(checkSoc(from, to)).toEqual({ error, fromInvalid, toInvalid });
  });
});

it("parseSoc reads an empty field as NaN, not 0", () => {
  expect(parseSoc("20")).toBe(20);
  expect(parseSoc("0")).toBe(0);
  expect(parseSoc("")).toBeNaN();
  expect(parseSoc("  ")).toBeNaN();
  expect(parseSoc("abc")).toBeNaN();
});

it("pointName falls back to Greek when there is no English name", () => {
  const airport = { id: "ath-airport", name: "Αεροδρόμιο Αθηνών", name_en: "Athens Airport" };
  expect(pointName(airport, "el")).toBe("Αεροδρόμιο Αθηνών");
  expect(pointName(airport, "en")).toBe("Athens Airport");
  expect(pointName({ ...airport, name_en: null }, "en")).toBe("Αεροδρόμιο Αθηνών");
});

it.each([
  [37.9838, 23.7275, true], // Athens
  [35.3387, 25.1442, true], // Heraklion
  [39.6243, 19.9217, true], // Corfu
  [34, 19, true],
  [42, 30, true],
  [33.99, 25, false],
  [51.5074, -0.1278, false], // London
  [30.0444, 31.2357, false], // Cairo
])("inGreece(%s, %s) is %s", (lat, lon, inside) => {
  expect(inGreece({ lat, lon })).toBe(inside);
});

it("roundCoord keeps five decimals", () => {
  expect(roundCoord(37.9838096)).toBe(37.98381);
  expect(roundCoord(23.7275388)).toBe(23.72754);
  expect(roundCoord(-0.1234567)).toBe(-0.12346);
});

describe("getPosition", () => {
  it("rejects when the browser has no geolocation", async () => {
    expect(navigator.geolocation).toBeUndefined();
    await expect(getPosition()).rejects.toThrow("Geolocation is not available");
  });

  it("resolves with the device's coordinates, without asking for GPS accuracy", async () => {
    const getCurrentPosition = vi.fn<Geolocation["getCurrentPosition"]>((ok) =>
      ok({ coords: { latitude: 37.9838, longitude: 23.7275 } } as GeolocationPosition),
    );
    await expect(getPosition({ getCurrentPosition } as unknown as Geolocation)).resolves.toEqual({
      lat: 37.9838,
      lon: 23.7275,
    });
    expect(getCurrentPosition).toHaveBeenCalledWith(
      expect.any(Function),
      expect.any(Function),
      expect.objectContaining({ enableHighAccuracy: false }),
    );
  });

  it("rejects when the user refuses", async () => {
    const refused = { code: 1, message: "User denied Geolocation" } as GeolocationPositionError;
    const geo = { getCurrentPosition: (_ok: PositionCallback, fail?: PositionErrorCallback | null) => fail?.(refused) };
    await expect(getPosition(geo as unknown as Geolocation)).rejects.toBe(refused);
  });
});
