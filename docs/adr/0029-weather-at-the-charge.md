# 0029. Weather at the charge (M19, stage 1): MET Norway, qualitative only

Status: Accepted. The API was decided in Φ4β-T1 (24/12/2026). The band limits (≤ 5 °C cold,
≥ 35 °C hot) are a product choice; the owner approved them on 24/12/2026 with the badge's
mockup (Φ4β-T2, `design/mockup-weather/`), together with banding the shown whole degree and
the heat's "slower" advice. `config/weather.yaml` says `limits_status: approved` and the
answer repeats it. The badge is in the planner's slip since Φ4β-T3.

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
- The band is that of the whole degree the badge shows, halves away from zero: 34.5 °C is
  shown as 35 °C and is hot, 5.4 °C is shown as 5 °C and is cold. `temp_c` stays as MET
  gives it; the badge rounds it the same way.
- Advice keys: cold → `weather.advice.cold.precondition` (the station in the navigation, "if
  the model supports it": plan §6, point 26), `.cold.cabin`, `.cold.slower`; hot →
  `weather.advice.hot.cabin`, `.hot.slower`; mild → none. `slower` comes last in both: the
  badge states it, then lists the others as actions. The words are in
  `apps/web/src/i18n/{el,en}.json`, as approved with the mockup
  (`design/mockup-weather/README.md`).
- `POST /v1/handover/plan`: at the first option's station and `arrive_at`; with no option, at
  the origin now. `POST /v1/itineraries/fit`: at the first stop and its `arrive_at`; `null`
  when it fits without a stop. So each answer asks for at most one forecast.
- Charge time, cost and consumption do not change: integration tests compare a plan and a
  fit with and without a forecast and find them equal but for `weather`.
- Env `test` builds no MET client (`NoForecasts`): no test reaches the network.

### The badge (Φ4β-T3, apps/web/src/components/Slip/SlipWeather.tsx)
- In the slip's yellow stub, under the facts, after a dashed rule, as in the mockup. Mild: one
  more printed figure, the temperature and when. Cold or hot: a black panel with the band's
  icon, the "slower" statement and the slip's own line (its charging times do not account
  for the cold or the heat), then the actions. Unavailable or beyond the horizon: a dashed
  box that says so; the plan's times and costs do not depend on it.
- Degrees in whole numbers with U+2212 for minus and U+202F before °C; the step's time and
  the issue time in Europe/Athens, "at 20:00" on the plan's day, the date too otherwise.
- The source line, «Δεδομένα καιρού: MET Norway», links to `source.license_url` (the
  CC BY 4.0 credit). No MET or Yr logo, and nothing that suggests a relationship with MET,
  Yr or NRK.
- Under 860 px the stub, badge included, sits above the list of options.
- No badge while the plan is being computed, and none when it has no options: there is no
  station 1 then, and the forecast the API returns is for the origin at the time of asking,
  which the badge's heading («Πρόγνωση στον σταθμό 1») would misname.

## Consequences
- The planner never fails because of the weather; it says "unavailable" instead.
- A forecast may be up to 3 hours behind MET's newest; `forecast_updated_at` says when MET
  issued it.
- Stage 2 (numeric adjustment) needs published coefficients first (plan Φ4β).
- Open: altitude once a sourced `altitude_m` exists; the offline "sample" answer (plan Φ4β)
  comes with the offline mode; the badge on the handover point's page (`/handover/:point`,
  copy `weather.label.point` already approved) comes with that page in Φ5.
