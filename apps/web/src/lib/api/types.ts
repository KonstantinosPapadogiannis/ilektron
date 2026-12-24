/**
 * The shapes the home page reads. Endpoints the API serves take their types from
 * `schema.d.ts`, which `make api-types` generates from the API's OpenAPI document, so a
 * change on the server breaks the typecheck here instead of the page in the browser.
 */
import type { components } from "./schema";

type Schemas = components["schemas"];

/** GET /stations/summary. */
export type StationsSummary = Schemas["SummaryOut"];
/** One of the strongest stations in the summary, strongest first, capped at 5. */
export type PowerfulStation = Schemas["PowerfulStationOut"];
/** GET /networks: every brand with its station count. */
export type Network = Schemas["NetworkOut"];
/** GET /meta: the latest sync run per feed and the data sources with their licences. */
export type Meta = Schemas["MetaOut"];

/**
 * GET /handover/points?radius_km=: a point from config/handover_points.yaml, its
 * OpenStreetMap source, and the stations, DC stations and DC 50 kW+ stations within the radius.
 */
export type HandoverPoint = Schemas["HandoverPointOut"];

/** One model: Open EV Data's UUID, its specs and curve, and where they come from. */
export type Vehicle = Schemas["VehicleOut"];
/** GET /vehicles?ids=&ids=: the models found, in the order asked, and the ids that were not. */
export type VehicleList = Schemas["VehicleList"];

/** POST /handover/plan: from a handover point or from coordinates, never both. */
export type PlanRequest = Schemas["PlanRequest"];
/**
 * The plan: the rank of the chargers around the origin (ADR 0026), from the point when there is
 * one, and the range the charge adds.
 */
export type HandoverPlan = Schemas["HandoverPlanOut"];
/** One charger on the slip, best first: its station, connector, drive, charge and price. */
export type PlanOption = Schemas["RankOptionOut"];
/** The forecast where and when the plan charges (M19, ADR 0029); it changes no time or cost. */
export type Weather = Schemas["WeatherOut"];
export type PlanStation = Schemas["RankStationOut"];
/** A station's week: always open, its periods, or null when the registry's week cannot be read. */
export type StationHours = Schemas["StationHoursOut"];
/** One opening period: ISO weekday (1 is Monday), local HH:MM; an end before the start is past midnight. */
export type HoursPeriod = Schemas["HoursPeriodOut"];

/** POST /enquiries: the contact form, with the time token from GET /enquiries/token. */
export type EnquiryRequest = Schemas["EnquiryRequest"];
/** What the form fills in; the token is added when it is sent. */
export type EnquiryForm = Omit<EnquiryRequest, "form_token">;
export type FleetSize = NonNullable<EnquiryRequest["fleet_size"]>;
/** GET /enquiries/token. */
export type EnquiryToken = Schemas["EnquiryTokenOut"];
