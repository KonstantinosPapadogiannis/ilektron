# How EV planners show weather at a charge

Research for M19 (Φ4β-T2), 2026-12-24. The question: when a planner knows the weather,
does it show the driver the temperature at the charger, when, from which source, and
what to do about it? The answer decides the weather badge in the slip and on the
handover point page.

Method: each product was opened with Playwright on 2026-12-24 (desktop 1440 px), with
cookies declined or only the necessary ones accepted, no login, nothing bought. Where a
product's planner lives only in its phone app or car, its official help pages were read
instead. The screenshots and page texts are kept locally in `artifacts/research-weather/`
(git-ignored): the repo is public and they are third-party pages. Each finding below
names its URL.

## A Better Routeplanner (ABRP)

- **Visited:** abetterrouteplanner.com, web planner without an account. Vehicle Tesla
  Model Y Long Range AWD 2025, Athens → Thessaloniki. The plan gave one charging stop
  (Σούρπη, 16 → 76 %, 25 min).
- **What the plan shows:** the plan card and the plan table (waypoint, arrival and
  departure SoC, cost, charge card, charge duration, distance, drive duration, arrival,
  departure). **No temperature anywhere** in either.
- **Where the weather is:** Settings → Routing → Weather, with three modes. *Seasonal*
  is the default and uses historical averages. *Manual* takes a temperature (20 °C by
  default), road conditions and wind. *Real-time* opens a Premium upsell ("Weather
  forecasts: wind, rain & temperature in your predictions", 14-day trial).
- **Help pages:** abrp.featurebase.app articles on seasonal weather and on real-time
  weather (Premium, improves predicted consumption). Neither shows how a forecast
  appears in a plan.
- **Reading:** the weather is an input that changes the numbers silently. A driver
  cannot see which temperature the plan assumed, or why a stop got longer.

## Tesla navigation (Trip Planner)

- **Visited:** the Model 3 owner's manual, section *Cold Weather Best Practices*.
  tesla.com answered 403 to our browser, so the page was read from its
  web.archive.org copy (2026 snapshot). Not worked around in any other way.
- **What the car shows:** a blue snowflake on the touchscreen when part of the battery's
  energy is unavailable because the battery is cold; that part of the battery meter turns
  blue. The manual says regenerative braking, acceleration and charging may be limited,
  and the icon goes away once the battery is warm.
- **What it tells you to do:** navigate to the charger with Trip Planner so the battery
  heats on the way, ideally 30–45 minutes before arrival; on a shorter drive,
  precondition before setting off. Scheduled preconditioning; when unplugged it runs only
  above 20 % charge. The Model Y manual adds that third-party fast chargers chosen as a
  destination also trigger it.
- **Reading:** the state is one icon plus a plain consequence, and the advice is tied to
  an action the driver can take (put the charger in the navigation). Tesla shows a
  battery state, not a forecast: it never names an outside temperature or a time.

## Google Maps EV routing (built-in and Android Auto)

- **Visited:** support.google.com/maps/answer/9773205 (EV routing with Google built-in),
  support.google.com/androidauto/answer/6348322 (EV section expanded), and the Google
  blog post of March 2026 on EV routing in 350+ Android Auto cars.
- **What the plan shows:** battery on arrival, charging stops with charging time.
  No weather is displayed.
- **Where the weather is:** the blog says the battery predictions combine traffic, road
  elevation and weather. The Android Auto help carries a single caveat: traffic and
  weather conditions may increase battery usage more than predicted.
- **Reading:** weather is used silently and surfaces only as a general caveat note, with
  no value, time or source.

## Zapmap

- **Visited:** zapmap.com/app/route-plan (route planner page) and Zapmap's hot-weather
  guide.
- **What the planner takes:** car model, EV range, routing mode (autoroute, suggest
  chargers, show all chargers). No weather or temperature input or output.
- **Advice elsewhere:** the guide gives general advice (batteries work best around
  20–25 °C; precondition to cool the car before setting off). It is an article, not part
  of the plan. The feature table on evplannercompared.com (seen through a web search, not
  visited) shows "–" for Zapmap and Tesla on "adjusts for weather and temperature", ◐
  for ABRP and ● for Google Maps.

## Electroverse (Octopus)

- **Visited:** electroverse.com (home and app pages) and its guide *How to use the
  Electroverse route planner* (updated November 2026). The planner is in the app, behind
  a login, so the guide was read instead.
- **What the plan shows:** inputs are vehicle, start, destination, waypoints, start and
  end charge, "Electroverse only" and avoid tolls. The result shows arrival charge,
  number of stops, charging time and distance, then hands the route to a navigation app.
  No weather. The road-trip checklist page doesn't mention it either.
- **Elsewhere:** a SpeakEV forum thread asks whether it accounts for temperature; no
  answer was seen. The evplannercompared.com table gives Electroverse ○ for weather;
  its legend was not in the snippet, so we don't read it either way.

## Summary

| Product | Shows temperature at the charge | Time of forecast | Source named | Advice |
|---|---|---|---|---|
| ABRP | no (input in settings, real-time is Premium) | no | no | no |
| Tesla | no (battery state icon) | no | – | yes, tied to navigation |
| Google Maps | no (caveat note only) | no | no | no |
| Zapmap | no | no | no | in a separate article |
| Electroverse | no | no | no | no |

## What follows for us

1. **Show the forecast, where and when it applies.** Nobody in the set does. The slip
   names the place (the station of option 1, or the first stop of a fit) and the time
   (its arrival), then the temperature. The badge is never a free-floating number.
2. **A forecast is not a measurement.** The wording says «πρόγνωση», the time is the
   forecast's, and the issue time (`forecast_updated_at`) is shown next to it, like a
   timetable printed at a given hour.
3. **Name the source next to the value.** «Δεδομένα καιρού: MET Norway», linked to the
   licence (CC BY 4.0, ADR 0029). No Yr or MET logo, nothing that suggests a relationship.
4. **Advice is an action, not a mood** (Tesla). In the cold: put the station in the
   navigation so the battery warms, *if the model supports it*; warm the cabin while
   plugged in. In the heat: cool the cabin while plugged in. One line each.
5. **Say plainly what the weather does to the numbers.** Unlike ABRP and Google, our
   charge time and cost do **not** change with the forecast (ADR 0029). So the cold note
   says the charge may take longer, and does not pretend the minutes already include it.
6. **Mild weather is quiet.** Show the value, place and time, and nothing else: no advice,
   no colour. The cold and hot bands are the only ones that ask for attention.
7. **Unavailable is said once, in its place.** When MET does not answer, or the arrival is
   past the 9-day horizon, the badge turns into one plain line and the rest of the slip
   is unaffected. No spinner that never ends, no blank.
8. **Never hide it behind settings or a paywall** (ABRP). The badge is part of the plan
   for everyone.
