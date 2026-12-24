# 0024. The planner's vehicle search: the whole catalogue in one field

Status: Accepted. The search mockup (`design/mockup-planner-search/`) was approved by Konstantinos on
24/12/2026, its logos with Task B on the same day. On 24/12/2026 he also approved the copy for a car
without DC charging, which the mockup did not have.

## Context
The planner offered the fleet's 23 checked models in a `<select>`. The catalogue has 901 (ADR 0022,
0023), and a rental fleet may run any of them. A `<select>` cannot hold 901 models, and it cannot
search them. The approved mockup replaces it with a search over the API, in the shape of the ARIA 1.2
editable combobox.

Three gaps came with it:
- The web writes some makes as their makers do (Mercedes-Benz, Škoda, MINI; ADR 0023, Task B). The
  catalogue writes Mercedes, Skoda and Mini, so «Mercedes-Benz EQA» found nothing.
- A model outside the fleet was not something the planner could plan with: `PlanQuery` held only an
  id, and the slip looked the car up in the fleet's list.
- 34 rows have no DC charging (`dc_max_kw` null, ADR 0023). `charging.ts` assumed 50 kW for them,
  so they would have shown minutes they can never reach.

## Decision
**The field** (`components/Planner/VehicleSearch.tsx`) follows `combobox.js` and `combobox.css`:
- The input is the combobox and the list its listbox. Each group (checked by us, then the Open EV Data
  catalogue) is a `role=group` named by its head.
- The search goes out 180 ms after the last key: `GET /v1/vehicles?query=…&limit=21`. The list shows
  20 rows, and the 21st only says there are more.
- The checked models are matched in the browser, by the API's own rule (`lib/vehicleSearch.ts`). They
  are also listed when the API found them, and they are never listed twice.
- The counts go to an `sr-only` live region. The list is `aria-busy` while it loads. Skeleton rows
  show only when there are no rows to keep.
- An error shows no rows, keeps the chosen car and offers «Ξαναδοκιμάστε». That button is the next
  stop of the Tab key.
- Keys:
  - Down, Alt+Down and Up open the list.
  - Enter chooses a row when the list is open. When it is closed, Enter submits the form.
  - Escape and Tab close the list and keep the car as it was.
  - Focus selects the text, so typing replaces it.
- All its text is in `i18n` (`planner.search.*`). A test holds it word for word to the mockup's.

**The makers' spellings are searched too.** Migration 0007 adds `vehicle_brand_name()`, the same
pairs as `BRAND_NAMES` in `fleet.ts`. It rebuilds `search_key` with the maker's spelling after the
catalogue's. A test reads `fleet.ts` and compares the two maps.

**The logos** come from `CarLogo` (`components/CarLogo/`), shared with the fleet table: the file,
its box at a scale (0.72 in the list), `slotMargin()` and its look (light, multiply or a tint).
- The tint filters (`LogoTints`) move from the fleet section to the layout, so every logo on the page
  finds them.
- The active row is painted `--signal`, so a multiplied logo loses its white box there too.

**The planner plans with the car itself.** `PlanQuery.vehicle` is the `Vehicle`, not its id:
- The slip names the car from the query, whatever list it came from.
- `PlannerHandle.plan()` takes a fleet id, a catalogue id or a whole `Vehicle`. For an id outside the
  fleet it fetches `GET /v1/vehicles/{id}` once (`fetchVehicle`, cached for the session). An unknown
  id is ignored.

**A car without DC charging has no DC minutes.**
- `DEFAULT_DC_KW` is gone. `hasDc()` is true when the row has a curve or a DC maximum.
  `chargeMinutes()` and `curveSamples()` return `null` without DC.
- The search row says «μόνο AC» in place of «N kW DC».
- When such a car is chosen, the note under the field adds «Δεν έχει γρήγορη φόρτιση (DC): φορτίζει
  μόνο σε φορτιστές AC.». The note says first that the car is not checked.
- The fleet table lists such a model last, with «μόνο AC» in place of its time. No fleet car is one
  today, so the table is unchanged.
- A row with no curve but a DC maximum is still marked an estimate (`estimated()`).

**`groupByBrand()` is removed.** The `<select>`'s option groups were its only use.

## Consequences
- The planner can send any of the 901 ids to `POST /v1/handover/plan` (Φ4-T4). The endpoint has to
  answer for a car without DC: it can rank only AC chargers, or say there is no DC plan. It must never
  assume a power.
- A query is one request per pause in typing. Queries are cached by TanStack Query and not retried:
  the error state's button retries.
- `fetchVehicle` keeps a car for the session (`staleTime: Infinity`). The catalogue changes only on
  import (ADR 0022).
- The hint under the battery fields («Πάνω από το 80% η φόρτιση DC πέφτει απότομα…») still shows for an
  AC-only car. It is general advice and was left as approved.
- Evidence: `docs/evidence/f4-planner-search/`.
