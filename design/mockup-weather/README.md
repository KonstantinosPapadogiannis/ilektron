# Mockup M19: the forecast on the slip and on the handover point page (Φ4β-T2)

Plain HTML/CSS/JS on top of `../mockup-approved/styles.css`. It adds no colour and no new font.
It is for approval only. T3 ports it to React (`apps/web/src/components/Slip/`) after the
owner approves the look, the copy and the band limits. Research behind it: `../research/weather.md`.

```sh
cd design && python3 -m http.server 8751 --bind 127.0.0.1
# http://127.0.0.1:8751/mockup-weather/?state=cold|hot|mild|unavailable&lang=el|en
node design/tools/shot-weather.cjs docs/evidence/phi4b-weather-t2          # 16 shots + overflow
AXE=…/axe-core/axe.min.js node design/tools/audit-weather.cjs docs/evidence/phi4b-weather-t2/audit.json
```

The grey bar at the top and the dashed note on the point page belong to the mockup, not the
product. They say where each state's data comes from.

## The four states and their data

Every state uses the same real plan: `docs/evidence/phi4b-weather/plan-1.json`, asked from
ath-airport for a Tesla Model Y Long Range AWD Launch Series on 24/12/2026 at 17:53 UTC. Its six
options and its map are the real ones. Only the `weather` object changes from state to state.

| State | `weather` | Where it comes from |
|---|---|---|
| mild | 11.0 °C at 18:00 UTC, issued 17:14:59 UTC | Real. plan-1 as the API returned it. |
| cold | 1.9 °C at 29/12 06:00 UTC, issued 17:14:59 UTC | Real forecast, combined with the plan. It is the step for 29/12 in the same MET answer for station 1's cell (37.93, 23.93), read from our Redis cache: `docs/evidence/phi4b-weather-t2/met-steps-37.93-23.93.json`. The live plan always asks for "now", so in the app the date is always today. |
| hot | 41.0 °C | **Test value**, not a forecast. It is the hot case of `tests/domain/test_weather_advice.py`, because in December no forecast for Greece reaches 35 °C. Time and issue time are copied from mild. |
| unavailable | `status: "unavailable"` | The answer when MET doesn't respond, refuses (403/429), or has no step within 3 hours. |

Advice keys and their order are the ones `advice.py` returns: cold gives (precondition, cabin,
slower), hot gives (cabin).

## Where the badge sits

- **Slip, on the yellow stub, under the plan's facts.** A dashed line separates it, because the
  forecast is a condition of the plan, not one of its numbers.
- **Mild:** one more printed fact. The figure is set like 20 → 80%.
- **Cold or hot:** a black panel, because it is the only part of the stub that asks the user to
  do something. «Slower» comes first, then the actions as a list with the brand's yellow square.
- **Unavailable:** said once, in a dashed box like the slip's other empty places. Nothing else
  on the slip changes.
- **The issue time and «Δεδομένα καιρού: MET Norway»** always sit next to the value. The link
  goes to `source.license_url`. There is no logo, and nothing implies a relationship with
  MET, Yr or NRK.
- **Handover point page `/handover/:point`:** the page itself is Φ5 and is not designed here.
  The mockup shows only the badge's place: the right column of the page's top, next to the
  name and the «Πλάνο φόρτισης από εδώ» button. On white the stub's dashed line becomes a 2 px
  ink rule. The point page drops the precondition advice (there is no station to navigate to),
  and its unavailable box drops the line about the plan's numbers.
- **Mobile (≤ 860 px):** the stub goes full width above the list, as it already does live, so
  the forecast comes before the stations.

## Display rules

- **Degrees:** whole degrees, half away from zero (1.9 → 2, −2.5 → −3), with a real minus
  sign (U+2212), never «−0», and a narrow no-break space before °C.
- **Times** are shown in Europe/Athens time. Today's appear as «στις 20:00» / "at 20:00".
  Another day's appear as «Τρί 29/12, 08:00» / "Tue 29 Dec, 08:00". The issue time follows
  the same rule.
- **Map:** the map is a still of the live slip's map for plan-1 (from
  `docs/evidence/f4-t4/slip/slip-live-el-1440.png`, our own screenshot), with its zoom buttons
  and credit painted out. The credit is redrawn in HTML. The live map fits its markers to any
  height; the still can't, so on desktop it fades out at the top and bottom, and on mobile it
  is cropped.

## Copy (for approval)

Approved as it stands on 24/12/2026. In the app `weather.slipTimes` is `weather.slipTimes.cold`,
next to the heat's own line (decision 5).

| Key | el | en |
|---|---|---|
| `weather.label.slip` | Πρόγνωση στον σταθμό 1 | Forecast at station 1 |
| `weather.label.point` | Πρόγνωση στο σημείο | Forecast at the point |
| `weather.today` | στις {{time}} | at {{time}} |
| `weather.issued` | Έκδοση πρόγνωσης: {{time}} | Forecast issued {{time}} |
| `weather.source` | Δεδομένα καιρού: MET Norway | Weather data: MET Norway |
| `weather.band.cold` / `.hot` (icon name) | Κρύο / Ζέστη | Cold / Hot |
| `weather.advice.cold.slower` | Με χαμηλή θερμοκρασία η φόρτιση μπορεί να αργήσει. | In the cold, charging may take longer. |
| `weather.slipTimes` (slip only, after «slower») | Οι χρόνοι φόρτισης στο φύλλο δεν λαμβάνουν υπόψη το κρύο. | The charging times on this slip don’t account for the cold. |
| `weather.advice.cold.precondition` | Βάλτε τον σταθμό στην πλοήγηση του αυτοκινήτου, ώστε να ζεσταθεί η μπαταρία πριν φτάσετε, αν το μοντέλο το υποστηρίζει. | Set the station as the destination in the car’s navigation so the battery warms up before you arrive, if the model supports it. |
| `weather.advice.cold.cabin` | Προθερμάνετε την καμπίνα όσο το αυτοκίνητο είναι ακόμη στον φορτιστή, πριν την παράδοση. | Warm up the cabin while the car is still plugged in, before the handover. |
| `weather.advice.hot.cabin` | Δροσίστε την καμπίνα όσο το αυτοκίνητο είναι ακόμη στον φορτιστή, πριν την παράδοση. | Cool the cabin while the car is still plugged in, before the handover. |
| `weather.unavailable.title` | Πρόγνωση καιρού μη διαθέσιμη | Weather forecast unavailable |
| `weather.unavailable.text` (slip only) | Οι χρόνοι και το κόστος του πλάνου δεν εξαρτώνται από αυτήν. | The plan’s times and costs don’t depend on it. |
| `weather.beyondHorizon` (not drawn, see 6) | Η πρόγνωση φτάνει ως 9 ημέρες μπροστά. | Forecasts reach 9 days ahead. |
| `weather.sample` (offline mode, see 7) | δείγμα | sample |

## Open decisions (answered on 24/12/2026, see the end)

1. **Band limits:** cold ≤ 5 °C, hot ≥ 35 °C (`config/weather.yaml`, `limits_status: pending`).
   No maker publishes a charge curve per temperature, and none of the five products studied
   publishes a threshold. In the cached forecast for the airport cell, 5 of the 89 steps over 9
   days are cold (all early mornings, 29–31/12) and none are hot.
2. **Band on the rounded value.** The band is computed on the same whole degrees the badge
   shows, so «5 °C» is always cold. Today 5.4 °C shows as «5 °C» but its band is mild. This is a
   small backend change in T3.
3. **Slip label** «Πρόγνωση στον σταθμό 1», which ties the badge to row 1 and marker 1.
4. **The point page needs its own forecast,** for the point now. That means a new field or
   endpoint with the point's altitude. It is built with the page in Φ5, not in T3.
5. **Heat and speed:** the plan's "why" says heat also limits power, but the backend has no
   `weather.advice.hot.slower`. Add one («Με υψηλή θερμοκρασία η φόρτιση μπορεί να αργήσει.»),
   or leave heat with the cabin advice only, as the mockup shows?
6. **beyond_horizon** has copy but isn't drawn: the plan always departs now, so it can't happen
   in the UI today.
7. **Offline mode** (stored answer) labels the badge «δείγμα» / "sample" like the rest of the
   stored answer.
8. **On mobile** the forecast comes before the list, like the whole stub. The alternative is to
   move it below the list on mobile only.

### The answers (24/12/2026), built in Φ4β-T3

1. Approved: `limits_status: approved`.
2. Approved: the band is that of the whole degree shown, halves away from zero.
3. Approved.
4. With the page, in Φ5, as the T3 task said.
5. Yes, in the words above, with the slip's line for the heat as well: «Οι χρόνοι φόρτισης στο
   φύλλο δεν λαμβάνουν υπόψη τη ζέστη.» / "The charging times on this slip don’t account for the
   heat." The statement comes first, the cabin advice after it as an action.
6. Not asked; kept as proposed. Should the API answer `beyond_horizon`, the badge draws the
   dashed box with `weather.beyondHorizon` between the title and the text.
7. Not asked; kept as proposed: with the offline mode.
8. Before the list, as drawn.

The badge: `apps/web/src/components/Slip/SlipWeather.tsx`; evidence in
`docs/evidence/phi4b-weather-t3/`.
