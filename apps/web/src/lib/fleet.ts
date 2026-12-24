/** The fleet the home page plans for, ported from the approved mockup (design/mockup-approved/app.js). */
import type { Locale } from "@/i18n";
import type { Vehicle } from "@/lib/api/types";

/** Open EV Data UUIDs of the models whose entry was checked against the manufacturer's spec sheet. */
export const FLEET = [
  "f971d26b-2207-45d1-869b-6721d0b38a9b", "65ab6616-4b88-49fb-9563-2e51e0c66d83",
  "cfe2ae21-4c85-5f4f-0603-52980ce580f2", "438d036a-66dd-4dd0-8d0c-eeaa4e1e82cb",
  "776644a5-1ec8-cb13-92d1-ac9d10c36826", "bc318a9b-d468-c4f5-17d2-09ad143e453a",
  "b58bc94d-d929-ad71-d95b-08b877bf76ba", "b9e7c949-6ebd-4dc4-99f1-407805f8bb88",
  "3eeb9402-b4af-2db7-6c0a-93490753db61", "733c8dff-3281-4e5f-acef-a481f931711e",
  "f84478bc-3d6d-4fa6-9853-08ef9e9f6849", "8c8b6921-b0d7-41bd-8f45-fff68ed8b34a",
  "12bf535a-a2fb-55cf-cd1a-4433104a0108", "468bac3a-0cc5-4fc8-bd76-e635897463cb",
  "6d89611f-5622-f983-8949-fc6dedaf4b1a", "005874fa-8049-4ee7-925c-d46134d024d4",
  "32d73f44-3116-4fa0-ae7e-1067116094e5", "ffbc06b2-c096-4278-b367-977dc336e794",
  "dbd87e96-697f-4cf9-a2b8-1c3f57c54f8b", "a368aa50-fa4e-4842-b363-8b7a7e13977d",
  "91a05bbc-978f-4e36-9d36-5e59bee46c8d", "9a8e280a-5f21-9a8d-0f82-9623f72f1ae0",
  "de8dda4a-9233-4e50-8c2f-664db4bd8bcf",
] as const;

/** The model the planner starts on, as in the mockup. */
export const DEFAULT_VEHICLE = "f971d26b-2207-45d1-869b-6721d0b38a9b";

/** The fleet section's comparison, as in the mockup: Tesla Model Y against Dacia Spring Electric 45. */
export const COMPARE = [DEFAULT_VEHICLE, "005874fa-8049-4ee7-925c-d46134d024d4"] as const;

/**
 * Makes as their makers write them, where Open EV Data spells them otherwise. The database keeps the
 * source's spelling; the page shows these. smart is lowercase as smart writes it, and Opel / Vauxhall
 * is Opel, the name it is sold under in Greece. Recorded in design/mockup-car-logos-all/logos.json.
 */
const BRAND_NAMES: ReadonlyMap<string, string> = new Map([
  ["Skoda", "Škoda"],
  ["Mercedes", "Mercedes-Benz"],
  ["Mini", "MINI"],
  ["Maxus", "MAXUS"],
  ["Omoda", "OMODA"],
  ["Opel / Vauxhall", "Opel"],
  ["Vinfast", "VinFast"],
  ["Voyah", "VOYAH"],
]);

/** A make as its maker writes it: "Skoda" → "Škoda". */
export function brandName(brand: string): string {
  return BRAND_NAMES.get(brand) ?? brand;
}

export function vehicleName(v: Pick<Vehicle, "brand" | "model" | "variant">): string {
  return [brandName(v.brand), v.model, v.variant].filter(Boolean).join(" ");
}

/** Vehicles sorted by full name and grouped by brand as its maker writes it, for the planner's <optgroup>s. */
export function groupByBrand(vehicles: readonly Vehicle[], locale: Locale): [string, Vehicle[]][] {
  const groups = new Map<string, Vehicle[]>();
  const sorted = [...vehicles].sort((a, b) => vehicleName(a).localeCompare(vehicleName(b), locale));
  for (const v of sorted) {
    const brand = brandName(v.brand);
    const list = groups.get(brand);
    if (list) list.push(v);
    else groups.set(brand, [v]);
  }
  return [...groups];
}
