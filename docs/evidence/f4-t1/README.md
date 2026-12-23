# Φ4-T1: the vehicle catalogue (ADR 0022)

Open EV Data at its last commit, pinned by SHA-256, plus `config/vehicles_extra.yaml`,
imported by the worker into `vehicles` (migration 0006) and served by
`GET /v1/vehicles?ids=&ids=`, `GET /v1/vehicles?query=` and `GET /v1/vehicles/{id}`.
The web reads the generated `VehicleOut` type, and the fleet section shows live data.
Run on 23/12/2026 against the dev stack (`make dev`: API with `--reload`, database at
0006, filled by the worker's import at startup).

- `import-details.txt`: `make vehicles ARGS=--details`. 1,321 entries in the pinned
  file; 1,258 imported from Open EV Data and 12 from the extra file; 0 deleted; skipped
  `not_a_car` 39, `pending_in_source` 22, `consumption_out_of_range` 2; `obc_kw` set to
  NULL on 47. Every model left out or nulled is listed by name.
- `catalogue.sql` → `catalogue.txt`: the figures the ADR quotes, on the dev database.
  Open EV Data: 63 brands, 395 rows with the source's generic curve, 674 without a
  variant, 47 without an on-board charger figure, none without a DC maximum or a curve.
  Extra: 5 brands, 12 rows, none with a curve or a year, one (Leapmotor B10) without an
  on-board charger figure. 1,270 rows, 832 kB with indexes. EXPLAIN ANALYZE of the
  search for «id3»: a sequential scan of 1,270 rows, 14 found, 4.8 ms; 12 runs gave 4.4
  to 5.7 ms.
- `live.sh` → `live.txt`: through Caddy (:8740).
  - §1: the 23 FLEET ids of `fleet.ts` in one request, `ids` repeated: 23 items,
    `missing` empty, in the order asked; `DEFAULT_VEHICLE` (Tesla Model Y) and
    `COMPARE[1]` (Dacia Spring) present.
  - §2: ids joined by commas give 422 `validation_failed`.
  - §3: «id3» and «ID.3» give the same five Volkswagen ID.3 rows. «τέσλα» gives Tesla.
    «urban cruiser», «dolphin surf» and «frontera» give the extra rows. «inster» gives
    the two Open EV Data rows.
  - §4: one row of each source with its `source_url`; an unknown id gives 404
    `not_found` with its `instance`, and a bad id 422.
  - §5: `/v1/sources` lists Open EV Data, "MIT (with attribution requirement)", with
    the attribution text its licence asks for.
  - §6: the served OpenAPI document equals the committed one apart from `servers`.
  - §7: medians of 15 through Caddy: 23 ids 4.6 ms, «id3» 5.4 ms, «τέσλα» 6.4 ms, one
    vehicle 3.7 ms.
- `test.txt`: 233 Python unit tests, 199 web tests, all passed.
- `test-int.txt`: 206 integration tests against Postgres (`ilektron_test`) and Redis
  (db 15), all passed. Among them: the vehicles endpoints, the import against the real
  schema, the rate-limit policy of each new operation and its one SQL statement.
- `lint.txt`: `make lint` (API types up to date, ruff, ruff format, mypy, web
  typecheck), exit 0, and `mypy --strict` on the router, the import and the model.
- Screenshots, `design/tools/shot-home.cjs` against the real API (no fixture):
  - `live-1440-fleet.png`: the fleet table with the 23 models from the API.
  - `live-390-fleet.png`: the same at 390 px.
  - `live-1440-footer.png`: the footer, with the N7 line «Προδιαγραφές οχημάτων: Open EV
    Data (κατάλογος έως 04/2025), άδεια MIT.»
  - `live-en-1440-footer.png`: the same in English.

  The script reported no horizontal overflow. `/api/v1/vehicles` answered 200.
  `/api/v1/handover/points` answered 404, as expected until T2, so the planner still
  shows its error state.

## The plan's T1, point by point

| T1 asks | State | Evidence |
|---|---|---|
| Import Open EV Data at its last commit, pinned | Done: commit `32d7dc5`, SHA-256 checked, and another body stops the import | `test_a_wrong_digest_writes_nothing`; `import-details.txt` |
| MIT with a visible attribution, in `SOURCES` and the README | Done | `live.txt` §5; the README's data-sources table; `live-1440-footer.png` |
| N7 in the UI, with approved copy | Done in the footer's `dataLegal`, in both languages, as approved on 23/12/2026 | `live-1440-footer.png`, `live-en-1440-footer.png` |
| `config/vehicles_extra.yaml`, each row with an official brochure | Done: 12 rows from 5 makers, each with `source_url` and `notes` | `catalogue.txt`; `live.txt` §3, §4 |
| `vehicles`, migration 0006, ADR 0022 | Done | `test_migrations.py` in `test-int.txt`; [ADR 0022](../../adr/0022-vehicle-catalogue.md) |
| The worker's import | Done: once at startup, `make vehicles` by hand, one transaction under an advisory lock | `test_vehicles_import_integration.py`; `import-details.txt` |
| `GET /v1/vehicles?query=&ids=` and `GET /v1/vehicles/{id}` | Done, with `POLICY_OF`, a `read` policy and their `_probes` | `test_vehicles_integration.py`; `live.txt` §1–§4 |
| `Vehicle` from `schema.d.ts`; `useFleetVehicles` sends one `ids` per model | Done | `Planner.test.tsx` checks `getAll("ids")` equals `FLEET`; `lint.txt` |
| All 23 FLEET ids, `DEFAULT_VEHICLE` and `COMPARE` exist | Done | `test_vehicles_import.py` reads them from `fleet.ts`; `live.txt` §1 |

## Found on the way
- **Search, first version.** A plain substring match on the folded key found «BYD 3»
  for «id3»: the fold turns «BYD» into «bid», so its key held «id3». The key is now
  words after spaces, and each word of the query has to start where a word of the key
  starts (ADR 0022). `test_a_word_matches_from_the_start_of_a_word_only` holds it, and
  §3 shows «id3» finding only the ID.3.
- **Hyundai Inster.** It was on the list of models to add, but Open EV Data has it
  already («INSTER Standard Range», «INSTER Long Range»), so the extra file does not
  repeat it.
- **Fixture mode of the screenshot scripts.** This commit brings `design/tools/fixture.cjs`
  up to the new `/vehicles` body. Its `/networks` and `/meta` answers predate the Φ3
  shapes (`{items}`, `sync_status`), so `shot-home.cjs --fixture` still logs errors for
  those two queries. That was so before this task too. It is left for a separate fix,
  before the next mockup comparison that uses fixture mode.
