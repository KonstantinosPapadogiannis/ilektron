# 0029. Weather at the charge (M19, stage 1): MET Norway, qualitative only

Status: Accepted for the API. Decided in Φ4β-T1 (24/12/2026). The band limits (≤ 5 °C cold,
≥ 35 °C hot) are a product choice and are **pending** approval with the badge's mockup
(Φ4β-T2); `config/weather.yaml` says `limits_status: pending` and the answer repeats it. No UI
yet: the badge waits for an approved mockup.

## Context
Temperature changes DC charging speed and consumption, but no maker publishes a curve per
temperature (plan §6, point 25). The no-invented-numbers rule allows a qualitative first
stage: show the forecast where and when the planner charges, with advice, and change no
figure. The source is MET Norway Locationforecast 2.0 (free, CC BY 4.0 / NLOD 2.0; terms in
plan §1.6). Open-Meteo is out: it is paid for commercial use.

## Decision

### The request (weather/client.py)
- `GET …/locationforecast/2.0/compact?lat=&lon=`, User-Agent
  `ilektron/<package version> https://github.com/KonstantinosPapadogiannis/ilektron`, no email.
- Coordinates rounded to 2 decimals, halves away from zero (about 1 km): nearby charges
  share one request, and the position sent is no more precise than the forecast needs.
- `altitude` only when a sourced altitude exists. `config/handover_points.yaml` has no
  `altitude_m` today, so it is never sent; the client accepts one for when a source is added.
- Read: `properties.meta.updated_at` and each step's `data.instant.details.air_temperature`,
  checked against a stored real answer of 24/12/2026 (plan §6, point 27 closed): 89 steps,
  hourly then 6-hourly, to 2027-01-03.
- Any status but 200/304, a timeout (2 s, `timeout_s`), an HTTP error or a body that is not
  `compact` is `WeatherUnavailable`. httpx's INFO log is already off (ADR 0026), so no URL
  with a position reaches the log.

### The cache (weather/cache.py), Redis db 0 of the existing compose service
- One entry per rounded place, `weather:met:{lat}:{lon}`, kept 10 days, with the forecast,
  `Last-Modified`, MET's `Expires` and `checked_at` (our last 200 or 304).
- Before `Expires`: served, no request.
- Before every request a lock `weather:met:lock:{place}` is taken with SET NX EX 3 h, failed
  requests included, so the same request never goes out twice within 3 hours, across API
  processes. Live, `Expires` was 13–30 minutes ahead, so the 3-hour rule is what decides.
- After `Expires` with the lock free: a request with `If-Modified-Since`; 304 renews, 200
  replaces. With the lock held: the entry, only while `now − checked_at < 3 h`.
- A failed refresh, no entry, or Redis down gives no forecast. An entry MET has not
  confirmed in the last 3 hours is never served as current. With Redis down nothing is
  asked of MET, since the 3-hour rule could not be kept.

### The answer (domain/weather/advice.py, weather/service.py)
- The forecast step closest to the charge's time (the earlier on a tie), only within 3 hours
  of it (half the 6-hourly spacing). A charge more than 9 days ahead asks MET nothing; one
  past the last step is `beyond_horizon` too.
- `weather`: `status` (ok | unavailable | beyond_horizon), `temp_c`, `at` (the step),
  `forecast_updated_at`, `band` (cold | mild | hot), `advice` (i18n keys), `limits_status`,
  `source` {name, attribution "Data from MET Norway", license_url}. Without a forecast every
  figure is null and `advice` is empty.
- Advice keys: cold → `weather.advice.cold.precondition` (the station in the navigation, "if
  the model supports it": plan §6, point 26), `.cold.cabin`, `.cold.slower`; hot →
  `weather.advice.hot.cabin`; mild → none. The words come in T2 with the mockup.
- `POST /v1/handover/plan`: at the first option's station and `arrive_at`; with no option, at
  the origin now. `POST /v1/itineraries/fit`: at the first stop and its `arrive_at`; `null`
  when it fits without a stop. So each answer asks for at most one forecast.
- Charge time, cost and consumption do not change: integration tests compare a plan and a
  fit with and without a forecast and find them equal but for `weather`.
- Env `test` builds no MET client (`NoForecasts`): no test reaches the network.

## Consequences
- The planner never fails because of the weather; it says "unavailable" instead.
- A forecast may be up to 3 hours behind MET's newest; `forecast_updated_at` says when MET
  issued it.
- Stage 2 (numeric adjustment) needs published coefficients first (plan Φ4β).
- Open: altitude once a sourced `altitude_m` exists; the offline "sample" answer (plan Φ4β)
  comes with the offline mode.
