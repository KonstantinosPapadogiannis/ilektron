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

export interface CarLogoEntry {
  file: string;
  /** White original: render with `filter: brightness(0)` on white. */
  light?: true;
  /** No colour of its own, or white: render filled with the maker's colour (sRGB hex). */
  tint?: string;
  /**
   * The <img> box in CSS px. Every mark gets the same visual area (about 30 × 30, at most 56 × 32), and the
   * box keeps the file's own margin around it: measured by design/tools/logo-bounds.cjs.
   */
  w: number;
  h: number;
}

/**
 * Keyed by brandKey(). The maker's own file where we have one, kept as delivered (Citroën's emblem is cut
 * from its file, see LOGOS.md); tesla, volvo, opel, polestar, nissan, ford and fiat are still simple-icons files.
 */
export const CAR_LOGOS = {
  bmw: { file: "bmw.svg", w: 30, h: 31 },
  volkswagen: { file: "volkswagen.png", w: 30, h: 30 },
  kia: { file: "kia.svg", w: 56, h: 13 },
  hyundai: { file: "hyundai.svg", tint: "#002C5F", w: 42, h: 21.5 },
  peugeot: { file: "peugeot.png", w: 38, h: 38 },
  mg: { file: "mg.svg", w: 30, h: 30 },
  skoda: { file: "skoda.svg", tint: "#0E3A2F", w: 56, h: 7.5 },
  renault: { file: "renault.svg", w: 24.5, h: 32 },
  dacia: { file: "dacia.png", w: 30, h: 30 },
  toyota: { file: "toyota.svg", w: 37.5, h: 37.5 },
  jeep: { file: "jeep.png", light: true, w: 47.5, h: 19 },
  mercedes: { file: "mercedes.svg", light: true, w: 31, h: 30 },
  audi: { file: "audi.svg", light: true, w: 51, h: 17.5 },
  mini: { file: "mini.svg", w: 45.5, h: 21 },
  smart: { file: "smart.svg", w: 38.5, h: 38.5 },
  citroen: { file: "citroen.png", w: 26, h: 32 },
  tesla: { file: "tesla.svg", w: 30, h: 30 },
  volvo: { file: "volvo.svg", w: 30, h: 30 },
  opel: { file: "opel.svg", w: 38, h: 38 },
  polestar: { file: "polestar.svg", w: 30, h: 30 },
  nissan: { file: "nissan.svg", w: 33, h: 33 },
  ford: { file: "ford.svg", w: 49, h: 49 },
  fiat: { file: "fiat.svg", w: 30, h: 30 },
} as const satisfies Record<string, CarLogoEntry>;

export type CarMake = keyof typeof CAR_LOGOS;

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

export interface CarLogo extends Omit<CarLogoEntry, "file"> {
  src: string;
}

/** Logo for a car make, with how to draw it; null when we have none. */
export function carLogo(brand: string | null | undefined): CarLogo | null {
  if (!brand) return null;
  const key = brandKey(brand);
  if (!Object.hasOwn(CAR_LOGOS, key)) return null;
  const { file, ...look }: CarLogoEntry = CAR_LOGOS[key as CarMake];
  return { src: `${import.meta.env.BASE_URL}logos/cars/${file}`, ...look };
}

/** The id of the SVG filter that fills a logo with a tint colour; the fleet table renders the filters. */
export const tintFilterId = (hex: string) => `car-tint-${hex.slice(1).toLowerCase()}`;

/** Every tint colour in CAR_LOGOS, once. */
export const CAR_TINTS: readonly string[] = [
  ...new Set(Object.values(CAR_LOGOS as Record<string, CarLogoEntry>).flatMap((e) => (e.tint ? [e.tint] : []))),
];

/** IATA code for an airport handover point; null for other kinds of point. */
export function airportCode(pointSlug: string): string | null {
  return AIRPORT_CODES[pointSlug] ?? null;
}
