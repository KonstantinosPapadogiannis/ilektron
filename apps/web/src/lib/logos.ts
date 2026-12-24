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
  /** White, or coloured by the page or the reader's colour scheme: render with `filter: brightness(0)`. */
  light?: true;
  /** Drawn on opaque white: render with `mix-blend-mode: multiply`, so the white takes the colour behind it. */
  multiply?: true;
  /** No colour of its own, or white: render filled with the maker's colour (sRGB hex). */
  tint?: string;
  /**
   * The <img> box in CSS px. Every mark gets the same visual area (about 30 × 30, at most 56 × 32), and the
   * box keeps the file's own margin around it: measured by design/tools/logo-bounds.cjs. Where that margin
   * is wide the box is larger than CAR_SLOT; slotMargin() keeps it to the slot.
   */
  w: number;
  h: number;
}

/**
 * Keyed by brandKey(). Each make's own file from its maker's site, as delivered but for five edits (Škoda,
 * Citroën, MAXUS, Polestar, Mitsubishi) and SsangYong, which is KGM's file: see LOGOS.md. Sono and e.GO
 * have none and show their name alone. Boxes from design/mockup-car-logos-all/bounds.json.
 */
export const CAR_LOGOS = {
  abarth: { file: "abarth.png", w: 30.5, h: 30.5 },
  alfa: { file: "alfa.png", w: 36.5, h: 30.5 },
  alpine: { file: "alpine.png", light: true, w: 42.5, h: 21.5 },
  audi: { file: "audi.svg", light: true, w: 51, h: 17.5 },
  bmw: { file: "bmw.svg", w: 30, h: 31 },
  byd: { file: "byd.svg", light: true, w: 56.5, h: 19 },
  cadillac: { file: "cadillac.svg", w: 48, h: 19 },
  chevrolet: { file: "chevrolet.svg", w: 56, h: 56 },
  citroen: { file: "citroen.png", w: 26, h: 32 },
  cupra: { file: "cupra.svg", light: true, w: 60, h: 10 },
  dacia: { file: "dacia.png", w: 30, h: 30 },
  dongfeng: { file: "dongfeng.png", light: true, w: 56, h: 8 },
  ds: { file: "ds.png", light: true, w: 69, h: 19 },
  elaris: { file: "elaris.svg", w: 56, h: 12.5 },
  fiat: { file: "fiat.png", w: 36.5, h: 28 },
  fisker: { file: "fisker.svg", w: 35.5, h: 35.5 },
  ford: { file: "ford.svg", w: 48.5, h: 19.5 },
  genesis: { file: "genesis.svg", w: 57, h: 11.5 },
  gwm: { file: "gwm.png", w: 64.5, h: 17.5 },
  honda: { file: "honda.png", w: 58, h: 11.5 },
  hongqi: { file: "hongqi.png", w: 35, h: 31 },
  hyundai: { file: "hyundai.svg", tint: "#002C5F", w: 42, h: 21.5 },
  jaguar: { file: "jaguar.svg", w: 56.5, h: 7 },
  jeep: { file: "jeep.png", light: true, w: 47.5, h: 19 },
  kgm: { file: "kgm.svg", w: 56, h: 9 },
  kia: { file: "kia.svg", w: 56, h: 13 },
  lancia: { file: "lancia.png", w: 30, h: 30 },
  leapmotor: { file: "leapmotor.png", w: 35.5, h: 35.5 },
  lexus: { file: "lexus.svg", w: 35.5, h: 25.5 },
  lotus: { file: "lotus.svg", w: 56, h: 12.5 },
  lucid: { file: "lucid.svg", light: true, w: 45, h: 20.5 },
  man: { file: "man.webp", w: 40, h: 23 },
  maserati: { file: "maserati.svg", light: true, w: 24, h: 33 },
  maxus: { file: "maxus.png", light: true, w: 39.5, h: 32 },
  mazda: { file: "mazda.svg", light: true, w: 33, h: 27 },
  mercedes: { file: "mercedes.svg", light: true, w: 31, h: 30 },
  mg: { file: "mg.svg", w: 30, h: 30 },
  mini: { file: "mini.svg", w: 45.5, h: 21 },
  mitsubishi: { file: "mitsubishi.svg", w: 32.5, h: 28 },
  nio: { file: "nio.svg", light: true, w: 31, h: 29 },
  nissan: { file: "nissan.png", multiply: true, w: 39.5, h: 39.5 },
  omoda: { file: "omoda.png", w: 56, h: 7 },
  opel: { file: "opel.svg", w: 32, h: 28 },
  ora: { file: "ora.png", light: true, w: 44, h: 20.5 },
  peugeot: { file: "peugeot.png", multiply: true, w: 38, h: 38 },
  polestar: { file: "polestar.svg", w: 56, h: 13.5 },
  porsche: { file: "porsche.png", multiply: true, w: 47.5, h: 47.5 },
  renault: { file: "renault.svg", w: 24.5, h: 32 },
  seat: { file: "seat.svg", w: 31.5, h: 31 },
  skoda: { file: "skoda.svg", tint: "#0E3A2F", w: 56, h: 7.5 },
  skywell: { file: "skywell.svg", w: 56, h: 10 },
  smart: { file: "smart.svg", multiply: true, w: 38.5, h: 38.5 },
  ssangyong: { file: "ssangyong.svg", w: 56, h: 9 },
  subaru: { file: "subaru.webp", multiply: true, w: 64.5, h: 17.5 },
  tesla: { file: "tesla.svg", light: true, w: 48, h: 48 },
  toyota: { file: "toyota.svg", w: 37.5, h: 37.5 },
  vinfast: { file: "vinfast.webp", w: 56, h: 11 },
  volkswagen: { file: "volkswagen.png", multiply: true, w: 30, h: 30 },
  volvo: { file: "volvo.svg", light: true, w: 30, h: 30 },
  voyah: { file: "voyah.png", w: 56, h: 16 },
  xpeng: { file: "xpeng.svg", light: true, w: 56.5, h: 7.5 },
  zeekr: { file: "zeekr.svg", light: true, w: 56, h: 7 },
} as const satisfies Record<string, CarLogoEntry>;

/** The logo slot in CSS px: as wide as the widest mark and as tall as the tallest. */
export const CAR_SLOT = { w: 56, h: 32 } as const;

/**
 * The CSS margin that keeps a logo's box to CAR_SLOT: negative where the box is larger, so the file's own
 * transparent margin overflows the slot, centred, and the row keeps its height. The mark stays in the slot.
 * With `scale`, the box is already scaled and so is the slot: the planner's list draws logos at 0.72.
 */
export function slotMargin({ w, h }: Pick<CarLogoEntry, "w" | "h">, scale = 1): string {
  const margin = (slot: number, size: number) => Math.round(Math.min(0, (slot * scale - size) / 2) * 100) / 100;
  return `${margin(CAR_SLOT.h, h)}px ${margin(CAR_SLOT.w, w)}px`;
}

/** A logo's box drawn at `scale`, to the whole pixel; at 1 the box as measured. */
export function scaledBox({ w, h }: Pick<CarLogoEntry, "w" | "h">, scale = 1): { w: number; h: number } {
  return scale === 1 ? { w, h } : { w: Math.round(w * scale), h: Math.round(h * scale) };
}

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

/** The id of the SVG filter that fills a logo with a tint colour; LogoTints renders the filters, once a page. */
export const tintFilterId = (hex: string) => `car-tint-${hex.slice(1).toLowerCase()}`;

/** Every tint colour in CAR_LOGOS, once. */
export const CAR_TINTS: readonly string[] = [
  ...new Set(Object.values(CAR_LOGOS as Record<string, CarLogoEntry>).flatMap((e) => (e.tint ? [e.tint] : []))),
];

/** IATA code for an airport handover point; null for other kinds of point. */
export function airportCode(pointSlug: string): string | null {
  return AIRPORT_CODES[pointSlug] ?? null;
}
