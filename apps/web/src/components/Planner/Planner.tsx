import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useId, useImperativeHandle, useMemo, useRef, useState, type FormEvent, type Ref } from "react";
import { flushSync } from "react-dom";
import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import { fetchVehicle, useFleetVehicles, useHandoverPoints } from "@/lib/api/queries";
import type { Vehicle } from "@/lib/api/types";
import { hasDc } from "@/lib/charging";
import { DEFAULT_VEHICLE, vehicleName } from "@/lib/fleet";
import {
  checkSoc,
  DEFAULT_POINT,
  GEO_OPTION,
  getPosition,
  inGreece,
  parseSoc,
  pointName,
  roundCoord,
  SOC,
  type LatLon,
  type PlanQuery,
  type SocCheck,
} from "@/lib/planner";
import { estimated, isChecked } from "@/lib/vehicleSearch";
import forms from "@/styles/forms.module.css";

import styles from "./Planner.module.css";
import { VehicleSearch } from "./VehicleSearch";

type Message = "planner.errSoc" | "planner.errSocRange" | "planner.errGeo" | "planner.errGeoOut";

/** Values for planner.errSocRange. */
const SOC_RANGE = { fromMin: SOC.from.min, fromMax: SOC.from.max, toMin: SOC.to.min, toMax: SOC.to.max };

function socMessage(check: SocCheck): Message | null {
  if (check.error === "range") return "planner.errSocRange";
  if (check.error === "order") return "planner.errSoc";
  return null;
}

/** The user's choice while it is still offered, else the preferred default, else the first option. */
function pick(choice: string, offered: readonly string[], preferred: string): string {
  if (offered.includes(choice)) return choice;
  if (offered.includes(preferred)) return preferred;
  return offered[0] ?? "";
}

/** "auto": the first plan, made on load; "user": a submit or a call through the handle. */
export type PlanTrigger = "auto" | "user";

/** What other sections may change before planning, e.g. a point on the board or a model in the fleet. */
export interface PlanChange {
  point?: string;
  /** A model by its id, or the whole model; either may be from outside the fleet. */
  vehicle?: string | Vehicle;
}

export interface PlannerHandle {
  /** Selects `change` in the form, if offered, and plans as if the user had pressed the button. */
  plan(change?: PlanChange): void;
}

interface PlannerProps {
  ref?: Ref<PlannerHandle>;
  onPlan?: (query: PlanQuery, trigger: PlanTrigger) => void;
  /** Plans once with the defaults as soon as the points and models are in, as the mockup does. */
  autoPlan?: boolean;
  /** A plan is being worked out: the button waits. */
  busy?: boolean;
  onLocatingChange?: (locating: boolean) => void;
}

export function Planner({ ref, onPlan, autoPlan = false, busy = false, onLocatingChange }: PlannerProps) {
  const { t } = useTranslation();
  const locale = useLocale();
  const id = useId();
  const client = useQueryClient();
  const points = useHandoverPoints();
  const vehicles = useFleetVehicles();
  // The checked models in name order, as the vehicle field lists them.
  const fleet = useMemo(
    () => vehicles.data && [...vehicles.data].sort((a, b) => vehicleName(a).localeCompare(vehicleName(b), locale)),
    [vehicles.data, locale],
  );

  const [pointChoice, setPointChoice] = useState("");
  // Any model in the catalogue; until one is chosen, the default among the checked ones.
  const [vehicleChoice, setVehicleChoice] = useState<Vehicle | null>(null);
  const [from, setFrom] = useState(String(SOC.from.initial));
  const [to, setTo] = useState(String(SOC.to.initial));
  const [message, setMessage] = useState<Message | null>(null);
  const [locating, setLocating] = useState(false);
  const autoPlanned = useRef(false);
  const form = useRef<HTMLFormElement>(null);
  const retryButton = useRef<HTMLButtonElement>(null);

  // "My location" is offered once the points are in, as in the mockup.
  const pointIds = points.data ? [...points.data.map((p) => p.id), GEO_OPTION] : [];
  const point = pick(pointChoice, pointIds, DEFAULT_POINT);
  const vehicle = vehicleChoice ?? fleet?.find((v) => v.id === DEFAULT_VEHICLE) ?? fleet?.[0] ?? null;
  const soc = checkSoc(parseSoc(from), parseSoc(to));

  // A failed refetch keeps the data it already had, so only a query with nothing to show counts as failed.
  const pointsFailed = points.isError && !points.data;
  const vehiclesFailed = vehicles.isError && !vehicles.data;
  const loadFailed = pointsFailed || vehiclesFailed;
  // A message about the user's own input wins; the lists' failure shows when there is none.
  const showFail = !message && loadFailed;
  const failText = pointsFailed && vehiclesFailed ? "planner.failBoth" : pointsFailed ? "planner.failPoints" : "planner.failCars";

  const ready = Boolean(points.data && vehicles.data);

  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const chosenId = `${id}-chosen`;
  const describedBy = (invalid: boolean) => (invalid ? `${errorId} ${hintId}` : hintId);

  // What the hint says about the chosen model, when it is not one of ours or cannot take DC.
  const chosenNote = vehicle
    ? [
        !isChecked(vehicle) && t("planner.search.unchecked", { name: vehicleName(vehicle) }),
        !isChecked(vehicle) && estimated(vehicle) && t("planner.search.estimated"),
        !hasDc(vehicle) && t("planner.search.noDc"),
      ]
        .filter(Boolean)
        .join(" ")
    : "";

  function retry() {
    if (pointsFailed) void points.refetch();
    if (vehiclesFailed) void vehicles.refetch();
  }

  function changeSoc(nextFrom: string, nextTo: string) {
    setFrom(nextFrom);
    setTo(nextTo);
    setMessage(socMessage(checkSoc(parseSoc(nextFrom), parseSoc(nextTo))));
  }

  function locate(on: boolean) {
    setLocating(on);
    onLocatingChange?.(on);
  }

  /**
   * A plan the user asked for that cannot go ahead moves the focus to the reason: the field to fix or the retry.
   * The board and the fleet list plan through here from far down the page, so this is what they see happen.
   */
  function showWhy(target: "soc_from" | "soc_to" | "point" | "lists") {
    const field = (name: string) => form.current?.querySelector<HTMLInputElement | HTMLSelectElement>(`[name="${name}"]:not(:disabled)`);
    if (target !== "lists") return field(target)?.focus();
    const retry = retryButton.current;
    // While the retry is running, the list that did load shows the choice and the other one says it is loading.
    (retry && !retry.disabled ? retry : (field("point") ?? field("vehicle")))?.focus();
  }

  async function plan(change: PlanChange, trigger: PlanTrigger) {
    if (locating) return;
    const user = trigger === "user";
    // A plan the user asked for puts its message on the page at once, so the focus can move to it.
    const say = (next: Message | null) => (user ? flushSync(() => setMessage(next)) : setMessage(next));
    // A point that is not offered (yet), or a model the API does not know, is ignored rather than
    // planned with something else.
    const chosenPoint = change.point && pointIds.includes(change.point) ? change.point : point;
    const asked = change.vehicle;
    let chosenVehicle = typeof asked === "object" ? asked : asked ? (fleet?.find((v) => v.id === asked) ?? null) : null;
    // A model outside the checked ones, named by its id, comes from the API; it waits only for that.
    if (typeof asked === "string" && !chosenVehicle) chosenVehicle = await fetchVehicle(client, asked).catch(() => null);
    chosenVehicle ??= vehicle;
    if (chosenPoint !== point) setPointChoice(chosenPoint);
    if (chosenVehicle && chosenVehicle.id !== vehicle?.id) setVehicleChoice(chosenVehicle);

    const invalid = socMessage(soc);
    say(invalid);
    if (invalid || !chosenPoint || !chosenVehicle) {
      if (user) showWhy(invalid ? (soc.fromInvalid ? "soc_from" : "soc_to") : "lists");
      return;
    }

    const rest = { vehicle: chosenVehicle, socFrom: parseSoc(from), socTo: parseSoc(to) };
    if (chosenPoint !== GEO_OPTION) {
      onPlan?.({ origin: { kind: "point", id: chosenPoint }, ...rest }, trigger);
      return;
    }

    let pos: LatLon;
    locate(true);
    try {
      pos = await getPosition();
    } catch {
      say("planner.errGeo");
      if (user) showWhy("point");
      return;
    } finally {
      locate(false);
    }
    if (!inGreece(pos)) {
      say("planner.errGeoOut");
      if (user) showWhy("point");
      return;
    }
    onPlan?.({ origin: { kind: "geo", lat: roundCoord(pos.lat), lon: roundCoord(pos.lon) }, ...rest }, trigger);
  }

  // No dependency list: the handle and the effect below must see this render's choices.
  useImperativeHandle(ref, () => ({ plan: (change = {}) => void plan(change, "user") }));

  useEffect(() => {
    if (!autoPlan || autoPlanned.current || !ready) return;
    autoPlanned.current = true;
    void plan({}, "auto");
  });

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    void plan({}, "user");
  }

  return (
    <form ref={form} className={styles.planner} noValidate aria-busy={locating || busy} onSubmit={submit}>
      <div className={`${forms.field} ${styles.point}`}>
        <label htmlFor={`${id}-point`}>{t("planner.point")}</label>
        <select
          id={`${id}-point`}
          name="point"
          required
          disabled={!points.data}
          aria-busy={points.isPending}
          aria-describedby={pointsFailed ? errorId : undefined}
          className={pointsFailed ? styles.off : undefined}
          value={point}
          onChange={(e) => setPointChoice(e.target.value)}
        >
          {points.isPending && <option value="">{t("planner.loadingPoints")}</option>}
          {pointsFailed && <option value="">{t("planner.notLoaded")}</option>}
          {points.data?.map((p) => (
            <option key={p.id} value={p.id}>
              {pointName(p, locale)}
            </option>
          ))}
          {points.data && <option value={GEO_OPTION}>{t("planner.myLocation")}</option>}
        </select>
      </div>

      <VehicleSearch
        id={`${id}-car`}
        className={`${styles.car} ${vehiclesFailed ? styles.off : ""}`}
        fleet={fleet}
        pending={vehicles.isPending}
        failed={vehiclesFailed}
        value={vehicle}
        onChange={setVehicleChoice}
        describedBy={[vehiclesFailed && errorId, chosenNote && chosenId].filter(Boolean).join(" ") || undefined}
      />

      <div className={`${forms.field} ${styles.from}`}>
        <label htmlFor={`${id}-from`}>{t("planner.from")}</label>
        <div className={styles.soc}>
          <input
            id={`${id}-from`}
            name="soc_from"
            type="number"
            inputMode="numeric"
            min={SOC.from.min}
            max={SOC.from.max}
            step={SOC.step}
            value={from}
            aria-invalid={soc.fromInvalid}
            aria-describedby={describedBy(soc.fromInvalid)}
            onChange={(e) => changeSoc(e.target.value, to)}
          />
          <span aria-hidden="true">%</span>
        </div>
      </div>

      <div className={`${forms.field} ${styles.to}`}>
        <label htmlFor={`${id}-to`}>{t("planner.to")}</label>
        <div className={styles.soc}>
          <input
            id={`${id}-to`}
            name="soc_to"
            type="number"
            inputMode="numeric"
            min={SOC.to.min}
            max={SOC.to.max}
            step={SOC.step}
            value={to}
            aria-invalid={soc.toInvalid}
            aria-describedby={describedBy(soc.toInvalid)}
            onChange={(e) => changeSoc(from, e.target.value)}
          />
          <span aria-hidden="true">%</span>
        </div>
      </div>

      <div className={styles.hint}>
        <p id={hintId}>{t("planner.socHint")}</p>
        {chosenNote && (
          <p id={chosenId} className={styles.chosen}>
            {chosenNote}
          </p>
        )}
      </div>
      {/* One live region from the start, so a message that appears in it is announced. */}
      <div className={`${styles.error} ${showFail ? styles.fail : ""}`}>
        {showFail && (
          <svg className={styles.mark} viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">
            <circle cx="10" cy="10" r="10" />
            <path d="M10 4.5v7" stroke="#fff" strokeWidth="2.4" />
            <circle cx="10" cy="15" r="1.4" fill="#fff" />
          </svg>
        )}
        <p id={errorId} role="alert">
          {message && t(message, SOC_RANGE)}
          {showFail && (
            <>
              <b>{t(failText)}</b> {t("planner.failWhy")}
            </>
          )}
        </p>
        {showFail && (
          <button
            ref={retryButton}
            type="button"
            className={`btn btn--line ${styles.small}`}
            disabled={points.isFetching || vehicles.isFetching}
            onClick={retry}
          >
            {t("common.retry")}
          </button>
        )}
      </div>
      {/* Flat grey until it can work; yellow with a spinner while a plan or the location is on its way. */}
      <button
        className={`btn btn--signal ${styles.go} ${locating || busy ? styles.working : ""}`}
        type="submit"
        disabled={locating || busy || !ready}
      >
        {(locating || busy) && <span className={styles.spin} aria-hidden="true" />}
        {locating ? t("planner.locating") : busy ? t("slip.computing") : t("planner.go")}
      </button>
    </form>
  );
}
