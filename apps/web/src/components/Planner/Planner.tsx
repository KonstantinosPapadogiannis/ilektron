import { useId, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import { useLocale } from "@/i18n/useLocale";
import { useFleetVehicles, useHandoverPoints } from "@/lib/api/queries";
import { DEFAULT_VEHICLE, groupByBrand, vehicleName } from "@/lib/fleet";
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
import forms from "@/styles/forms.module.css";

import styles from "./Planner.module.css";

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

export function Planner({ onPlan }: { onPlan?: (query: PlanQuery) => void }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const id = useId();
  const points = useHandoverPoints();
  const vehicles = useFleetVehicles();

  const [pointChoice, setPointChoice] = useState("");
  const [vehicleChoice, setVehicleChoice] = useState("");
  const [from, setFrom] = useState(String(SOC.from.initial));
  const [to, setTo] = useState(String(SOC.to.initial));
  const [message, setMessage] = useState<Message | null>(null);
  const [locating, setLocating] = useState(false);

  // "My location" is offered once the points are in, as in the mockup.
  const pointIds = points.data ? [...points.data.map((p) => p.id), GEO_OPTION] : [];
  const point = pick(pointChoice, pointIds, DEFAULT_POINT);
  const vehicle = pick(vehicleChoice, vehicles.data?.map((v) => v.id) ?? [], DEFAULT_VEHICLE);
  const soc = checkSoc(parseSoc(from), parseSoc(to));

  // A failed refetch keeps the data it already had, so only a query with nothing to show counts as failed.
  const pointsFailed = points.isError && !points.data;
  const vehiclesFailed = vehicles.isError && !vehicles.data;
  const loadFailed = pointsFailed || vehiclesFailed;
  const shown = message ? t(message, SOC_RANGE) : loadFailed ? t("common.loadFail") : "";

  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy = (invalid: boolean) => (invalid ? `${errorId} ${hintId}` : hintId);

  function retry() {
    if (pointsFailed) void points.refetch();
    if (vehiclesFailed) void vehicles.refetch();
  }

  function changeSoc(nextFrom: string, nextTo: string) {
    setFrom(nextFrom);
    setTo(nextTo);
    setMessage(socMessage(checkSoc(parseSoc(nextFrom), parseSoc(nextTo))));
  }

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (locating) return;
    const invalid = socMessage(soc);
    setMessage(invalid);
    if (invalid || !point || !vehicle) return;

    const rest = { vehicleId: vehicle, socFrom: parseSoc(from), socTo: parseSoc(to) };
    if (point !== GEO_OPTION) {
      onPlan?.({ origin: { kind: "point", id: point }, ...rest });
      return;
    }

    let pos: LatLon;
    setLocating(true);
    try {
      pos = await getPosition();
    } catch {
      setMessage("planner.errGeo");
      return;
    } finally {
      setLocating(false);
    }
    if (!inGreece(pos)) {
      setMessage("planner.errGeoOut");
      return;
    }
    onPlan?.({ origin: { kind: "geo", lat: roundCoord(pos.lat), lon: roundCoord(pos.lon) }, ...rest });
  }

  return (
    <form className={styles.planner} noValidate aria-busy={locating} onSubmit={submit}>
      <div className={`${forms.field} ${styles.point}`}>
        <label htmlFor={`${id}-point`}>{t("planner.point")}</label>
        <select
          id={`${id}-point`}
          name="point"
          required
          disabled={pointsFailed}
          value={point}
          onChange={(e) => setPointChoice(e.target.value)}
        >
          {points.isPending && <option value="">{t("planner.loadingPoints")}</option>}
          {pointsFailed && <option value="" />}
          {points.data?.map((p) => (
            <option key={p.id} value={p.id}>
              {pointName(p, locale)}
            </option>
          ))}
          {points.data && <option value={GEO_OPTION}>{t("planner.myLocation")}</option>}
        </select>
      </div>

      <div className={`${forms.field} ${styles.car}`}>
        <label htmlFor={`${id}-car`}>{t("planner.car")}</label>
        <select
          id={`${id}-car`}
          name="vehicle"
          required
          disabled={vehiclesFailed}
          value={vehicle}
          onChange={(e) => setVehicleChoice(e.target.value)}
        >
          {vehicles.isPending && <option value="">{t("planner.loadingCars")}</option>}
          {vehiclesFailed && <option value="" />}
          {vehicles.data &&
            groupByBrand(vehicles.data, locale).map(([brand, list]) => (
              <optgroup key={brand} label={brand}>
                {list.map((v) => (
                  <option key={v.id} value={v.id}>
                    {vehicleName(v)}
                  </option>
                ))}
              </optgroup>
            ))}
        </select>
      </div>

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

      <p className={styles.hint} id={hintId}>
        {t("planner.socHint")}
      </p>
      <div className={styles.error}>
        <p id={errorId} role="alert">
          {shown}
        </p>
        {!message && loadFailed && (
          <button
            type="button"
            className={`btn btn--line ${styles.retry}`}
            disabled={points.isFetching || vehicles.isFetching}
            onClick={retry}
          >
            {t("common.retry")}
          </button>
        )}
      </div>
      <button className={`btn btn--signal ${styles.go}`} type="submit" disabled={locating}>
        {t("planner.go")}
      </button>
    </form>
  );
}
