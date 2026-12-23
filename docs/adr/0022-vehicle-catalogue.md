# 0022. The vehicle catalogue: Open EV Data at a pinned commit, and an extra file

Status: Accepted. Decided in Φ4-T1 (23/12/2026); the N7 wording, the OBC rule and the
rows of the extra file approved by Konstantinos the same day.

## Context
M2 (charging minutes) and M3 (does a trip fit) need each model's usable battery,
consumption, AC and DC limits and DC curve (plan §2.3, `vehicles`). The plan names Open
EV Data (KilowattApp/open-ev-data). The web's fleet section and planner already ask for
23 of its UUIDs (`apps/web/src/lib/fleet.ts`), so a row's id has to be the source's.

Open EV Data was archived on 4/5/2025; its data file says `updated_at` 2025-04-12. Its
licence is "MIT License with Attribution Requirement" (© 2024 Tijs Teulings): any public
use must show "Open EV Data (https://github.com/KilowattApp/open-ev-data)" where credits
are shown. Models launched since are not in it.

## Decision
**One pinned file.** The worker fetches `data/ev-data.json` at commit
`32d7dc59e7b8b7391572ca1e132a1517be9a3b5e`, the last one, and checks its SHA-256
(`c1b6e45b…99b66`, 1,496,835 bytes). Another body is an error, never a new catalogue: the
import stops and the rows already there stay. It runs once at worker startup (the
source cannot change, so there is no interval job) and by hand with `make vehicles`
(`ARGS=--details` lists every model left out or nulled). A failure is logged, never
fatal to the worker.

**Cleaning, with the counts of the pinned file** (1,321 entries, 1,258 rows):
- skipped, with a reason: `not_a_car` 39 (the source's `vehicle_type`: 32 motorbikes
  and 7 microcars, among them the Twizy, the Microlino and the e.GO Life),
  `pending_in_source` 22 (entries the source itself marks unfinished, e.g. Honda e,
  Mazda MX-30, Lightyear 0), `consumption_out_of_range` 2 (outside 10–40 kWh/100 km:
  DS Crossback E-Tense 81.1, Artega Karo Range Plus 7.2). Also checked, none in this
  file: no name, a bad UUID, a battery outside 0–250 kWh, an unknown port. An id that
  repeats stops the import.
- nulled: `obc_kw` 47. An on-board charger above 22 kW is the battery size copied into
  the field (BMW i5 136, Kia EV9 160), so it is NULL, not a guess. A curve with fewer
  than two points, a repeated SoC, a SoC outside 0–100 % or a power above the car's own
  DC maximum is dropped (none in this file). A year outside 2000–2035, phases other
  than 1–3 and a blank variant become NULL.
- kept as the source says: 395 rows carry the source's generic curve
  (`dc_curve_is_default`), which the fleet table labels "εκτιμώμενη καμπύλη"; 674 have
  no variant.

The 23 FLEET ids, the planner's default and the comparison's Dacia all survive; a unit
test reads them from `fleet.ts` itself, and the live check finds 23 of 23.

**The plan's columns, split.** `ports` is two arrays, `ac_ports` (type1, type2) and
`dc_ports` (ccs, chademo, tesla_ccs, tesla_suc), in the source's own names; M2 maps them
to the registry's connector standards in T3. `release_year` and `ac_phases` are added
because M2 needs the phases to cap AC power and the picker needs the year to tell
variants apart. `source` is `open-ev-data` or `extra`, and `source_url` the pinned file
or the brochure.

**The extra file** (`config/vehicles_extra.yaml`) holds models the catalogue lacks, read
in the same import and checked strictly, since we write it: a bad row, or an id already
in Open EV Data, stops the import. Every row has `source_url`, an official page or
brochure of the maker or its importer; a row without one is not added without asking.
Decided on 23/12/2026:
- `usable_kwh` is the capacity the brochure gives. Only Toyota says net; the others may
  mean gross, which makes their range a few per cent optimistic.
- Where the brochure names no connector, the ports are type2 and ccs, the EU-market
  standard, and `notes` says so.
- Where a maker gives one consumption for a range and it differs by country, the higher
  one (BYD Atto 2: 17.4 in Poland, 16 in Germany and Spain).
- `release_year` and `dc_curve` stay empty: no brochure gives them. Without a curve, M2
  (T3) is to charge at `dc_max_kw`.

Twelve rows: BYD Dolphin Surf (2) and Atto 2 (2), Leapmotor B10, Alfa Romeo Junior
Elettrica (2), Opel Frontera Electric (2) and Toyota Urban Cruiser (3). The Hyundai
Inster was on the list but is in Open EV Data already ("INSTER Standard Range", "INSTER
Long Range"), so it is not repeated.

**Writes.** One transaction under `pg_advisory_xact_lock`: every row is upserted by id,
and a row in neither source any more is deleted. Deleting is safe only while nothing
references `vehicles`. Once `saved_vehicles` (Φ6) or `fleet_vehicles` (Φ11) point here,
it has to give way to marking a row withdrawn.

**Reads.** `GET /v1/vehicles?ids=A&ids=B` (at most 100, the parameter repeated as in
`/v1/status`) answers in the order asked, with the unknown ids in `missing`.
`GET /v1/vehicles?query=` searches the name; exactly one of the two is given.
`GET /v1/vehicles/{id}` answers one row or 404 `not_found`. All three are public, under
the `read` limit, one statement each (ADR 0019).

**Search.** `search_key` is a generated column: `search_fold` (ADR 0018) of brand, model
and variant, then words of letters and digits, each after one space (`" volkswagen id 3
pro s"`). The query is folded the same way and split into words; each must start where
a word of the key starts, with an optional space between any two of its characters, as
a regular expression (`"id3"` is `' i ?d ?3'`). So «id3», «ID.3» and «id 3» meet, and
«τέσλα» finds Tesla. A plain substring match was tried first and found «BYD 3» for
«id3», because the fold turns its key into `bid3`; the live check showed it. Every word
must match, results are sorted by brand, model and variant, and a query of only
punctuation finds nothing. No index: 1,270 rows, 832 kB, and a sequential scan with the
filter takes 4.4 to 5.7 ms (EXPLAIN ANALYZE of «id3» on the dev database, 12 runs). The
source is frozen, so the table does not grow; pg_trgm's GIN index can serve a regular
expression if the extra file ever makes it large.

**Attribution.** `/v1/sources` lists Open EV Data with its licence and the required
text, the README names it, and the footer says «Προδιαγραφές οχημάτων: Open EV Data
(κατάλογος έως 04/2025), άδεια MIT.» / "Vehicle specs: Open EV Data (catalogue up to
04/2025), MIT licence." (N7), so a reader knows newer models may be missing.

## Consequences
- The catalogue does not grow by itself. A newer model enters through the extra file,
  with its brochure, or through a fork of the source in a later ADR.
- The curves are the source's. The fleet table labels the 395 generic ones as
  estimates, and any other place that draws a curve has to do the same. The 12 extra
  rows have no curve until a maker publishes one.
- `dc_curve` is `jsonb`. asyncpg through SQLAlchemy decodes it, so the API and the
  worker read a list, not a string; a test checks it is stored as a JSON array.
- PG16 cannot change a generated column's expression in place. A new `search_key` rule
  is a migration that drops and adds the column.
- The web reads the generated `VehicleOut` type; the hand-written `Vehicle` is gone.
