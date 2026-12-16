/**
 * Official network and car-maker logos in public/logos/, ported from the approved mockup.
 * Provenance and licences are in LOGOS.md.
 *
 * Usage rules: a network logo is shown only next to that network's station data;
 * a car logo is decorative (alt="") next to the model name. Never a "partners" section.
 */

export interface NetworkLogoEntry {
  file: string;
  /** Light-on-dark original: render with `filter: brightness(0)` on white. */
  light: boolean;
  /** Brand names as they appear in the data, besides the slug itself. */
  names: readonly string[];
}

/** Keyed by brand slug, which is also the file's basename. */
export const NET_LOGOS = {
  nrg: { file: "nrg.svg", light: false, names: ["nrg incharge"] },
  deiblue: { file: "deiblue.svg", light: true, names: ["DEI Blue", "ΔΕΗ blue"] },
  chargespot: { file: "chargespot.svg", light: false, names: ["Chargespot"] },
  joltie: { file: "joltie.svg", light: false, names: ["Joltie"] },
  eko: { file: "eko.png", light: false, names: ["EKO Charge&Go", "ΕΚΟ"] },
  blink: { file: "blink.svg", light: true, names: ["Blink", "Blink Charging"] },
  evloader: { file: "evloader.png", light: false, names: ["EV Loader"] },
  lidl: { file: "lidl.svg", light: false, names: ["Lidl", "Lidl Hellas"] },
  electrip: { file: "electrip.svg", light: true, names: ["electrip"] },
  evziiin: { file: "evziiin.png", light: true, names: ["EVziiin"] },
  fortizo: { file: "fortizo.webp", light: false, names: ["Fortizo"] },
  chargeplus: { file: "chargeplus.png", light: false, names: ["ChargePlus", "Charge Plus"] },
} as const satisfies Record<string, NetworkLogoEntry>;

export type NetworkSlug = keyof typeof NET_LOGOS;

/** Makes that have an SVG in public/logos/cars/<key>.svg. */
export const CAR_LOGOS: ReadonlySet<string> = new Set([
  "tesla", "volkswagen", "kia", "hyundai", "mg", "peugeot", "skoda", "volvo", "renault", "bmw", "dacia", "toyota",
  "opel", "jeep", "mercedes", "audi", "mini", "smart", "citroen", "polestar", "nissan", "ford", "fiat",
]);

/** IATA codes for the airport handover points, by point slug. */
export const AIRPORT_CODES: Readonly<Record<string, string>> = {
  "ath-airport": "ATH",
  "skg-airport": "SKG",
  "her-airport": "HER",
  "cha-airport": "CHQ",
  "rho-airport": "RHO",
};

const stripAccents = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "");

/** First word of a make, lowercase and without accents: "Citroën" → "citroen", "Mercedes-Benz" → "mercedes". */
export function brandKey(brand: string): string {
  return stripAccents(String(brand)).toLowerCase().split(/[\s/-]/)[0] ?? "";
}

const compact = (s: string) => stripAccents(s).toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

const NET_BY_NAME = new Map<string, NetworkSlug>(
  (Object.entries(NET_LOGOS) as [NetworkSlug, NetworkLogoEntry][]).flatMap(([slug, entry]) =>
    [slug, ...entry.names].map((name) => [compact(name), slug] as const),
  ),
);

export interface NetworkLogo {
  slug: NetworkSlug;
  src: string;
  light: boolean;
}

/** Logo for a network, looked up by slug or brand name; null when we have none. */
export function networkLogo(brand: string | null | undefined): NetworkLogo | null {
  if (!brand) return null;
  const slug = NET_BY_NAME.get(compact(brand));
  if (!slug) return null;
  const entry = NET_LOGOS[slug];
  return { slug, src: `${import.meta.env.BASE_URL}logos/networks/${entry.file}`, light: entry.light };
}

/** Logo path for a car make; null when we have none. */
export function carLogoSrc(brand: string | null | undefined): string | null {
  if (!brand) return null;
  const key = brandKey(brand);
  return CAR_LOGOS.has(key) ? `${import.meta.env.BASE_URL}logos/cars/${key}.svg` : null;
}

/** IATA code for an airport handover point; null for other kinds of point. */
export function airportCode(pointSlug: string): string | null {
  return AIRPORT_CODES[pointSlug] ?? null;
}
