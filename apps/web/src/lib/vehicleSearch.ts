/**
 * The planner's vehicle search over the whole catalogue, ported from the approved mockup
 * (design/mockup-planner-search/combobox.js). The checked models (FLEET) come first, then the catalogue.
 */
import type { Vehicle } from "@/lib/api/types";
import { FLEET, vehicleName } from "@/lib/fleet";

/** Catalogue rows shown for a query. The search asks for one more, only to know there are more. */
export const SEARCH_LIMIT = 20;
/** The search goes out this long after the last key. */
export const SEARCH_DEBOUNCE_MS = 180;

const CHECKED: ReadonlySet<string> = new Set(FLEET);

export const isChecked = (v: Pick<Vehicle, "id">) => CHECKED.has(v.id);

/** The model and its version, without the make: "Kona Electric 64 kWh". */
export const modelName = (v: Pick<Vehicle, "model" | "variant">) => [v.model, v.variant].filter(Boolean).join(" ");

/**
 * Whether the minutes for this model rest on an estimated curve: the source's own flag, or a curve made up
 * from the max DC figure alone. A model without DC has no curve to estimate (ADR 0023, 0024).
 */
export const estimated = (v: Pick<Vehicle, "dc_curve" | "dc_curve_is_default" | "dc_max_kw">) =>
  v.dc_curve_is_default || (v.dc_curve === null && v.dc_max_kw !== null);

const stripAccents = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "");
const words = (s: string) =>
  stripAccents(s)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();

/**
 * The API's rule (ADR 0022), for the checked models, which are filtered here: every word of the query
 * starts where a word of the name starts, its letters free to run on across spaces. The name has the make
 * both as the catalogue and as its maker writes it (migration 0007).
 */
export function matches(v: Pick<Vehicle, "brand" | "model" | "variant">, query: string): boolean {
  const key = ` ${words(`${v.brand} ${vehicleName(v)}`)}`;
  const ws = stripAccents(query)
    .toLowerCase()
    .split(/\s+/)
    .map((w) => w.replace(/[^a-z0-9]/g, ""))
    .filter(Boolean);
  return ws.length > 0 && ws.every((w) => new RegExp(` ${w.split("").join(" ?")}`).test(key));
}

export interface SearchRows {
  /** Checked models that match, in name order. */
  checked: Vehicle[];
  /** The catalogue's first SEARCH_LIMIT matches, in the API's order, without the checked ones listed above. */
  catalogue: Vehicle[];
  /** The catalogue has more matches than it shows. */
  more: boolean;
}

/**
 * The rows for an answer of SEARCH_LIMIT + 1 catalogue items. A checked model is listed when it matches
 * here or the API found it, so it shows even when it falls outside the catalogue's page.
 */
export function searchRows(fleet: readonly Vehicle[], items: readonly Vehicle[], query: string): SearchRows {
  const page = items.slice(0, SEARCH_LIMIT);
  const found = new Set(page.map((v) => v.id));
  const inFleet = new Set(fleet.map((v) => v.id));
  return {
    checked: fleet.filter((v) => matches(v, query) || found.has(v.id)),
    catalogue: page.filter((v) => !inFleet.has(v.id)),
    more: items.length > SEARCH_LIMIT,
  };
}
