# Decision 3 of Φ5: a wrong pin or a wrong address, kept as a hand-checked doubt (25/12/2026)

The owner approved option A on 25/12/2026. The list is checked by hand. A station whose pin
is not where it is gets a warning and is left out of every automatic pick. A station whose
pin is right but whose address or town is wrong gets a softer note and stays in every
pick. A note lifts by itself when the feed changes the value it was checked against. No
emails are sent to the operators, and «Greece» as a town is not part of this decision.

`review.md` in this folder is the hand check that produced the list: 38 candidates, one wrong
point, three wrong addresses. This README covers what was built from it and the proof that
it works:

- `d253b24`: the worker keeps `config/position_doubts.yaml` as open `data_quality_issues`;
- `6d9376b`: the API shows `doubt` and leaves a doubtful point out;
- ADR 0033 records the design;
- the map and station mockup shows both notes (`design/mockup-map-station/`).

Everything below ran on 25/12/2026 between 10:20Z and 10:35Z against the dev stack: the API
(uvicorn `--reload` on the working tree, through Caddy at `:8740/api`) and the dev
database fed by the collector from the live MYFAH feed.

## The files

| File | What |
|---|---|
| `live.sh` | What the API says about the four stations: each station's page and its search result, the handover points' counts at 15 km, and a plan from Heraklion airport at 15 km for a Volkswagen ID.3 58 kWh, from 20 to 80 %. The plan uses the 15 km radius because the wrong Kokkonis pin falls inside it |
| `before.json` | `live.sh before`, with the worker still running the code from before `d253b24` |
| `worker-restart.log` | The worker's log after `docker restart ilektron-worker-1`: the static sync, then the doubts |
| `issues-after-restart.txt` | The four open rows in `data_quality_issues` |
| `after.json` | `live.sh after`, taken more than 60 s later, once the points' cache had expired |
| `within-15km.txt` | Which of the four stations lie within 15 km of a handover point |
| `tests-worker-and-domain.txt`, `tests-api.txt` | The tests for this decision, verbose |
| `mockup/*.png`, `mockup/mockup-notes.txt` | The two notes in the mockup, and the check of each shot (`design/tools/shot-doubts.cjs`) |

## What the live stack shows

The worker's first static sync after the restart got `304 Not Modified`. The doubts were
checked anyway, since they run after every static sync, whatever its outcome:

```
"msg": "position doubts", "held": 4, "opened": 4, "closed": 0, "not_held": 0
```

All four checked values (point to the metre, address and town) still match the database, so
all four opened. Each row carries `name_in_feed`, `checked` 2026-12-25 and the reason and
evidence from the list.

| | Before | After |
|---|---|---|
| Kokkonis Mercedes Benz, `/stations/{id}` and `/search` | `doubt: null` | `doubt: "position"` |
| VW Kapageridis, ROLOI CAFEE, G065 AB Melissia, `/stations/{id}` and `/search` | `doubt: null` | `doubt: "address"` |
| `her-airport` at 15 km: stations, DC, DC 50 kW or more | 91, 25, 19 | 90, 25, 19 |
| The other 9 points at 15 km | | unchanged |
| Plan from `her-airport` at 15 km: `stations_considered` | 91 | 91 |
| The same plan: `excluded.position_doubt` | 0 | 1 |
| The same plan: the six options | `GR-HEC-SR162`, `GR-HEC-SR290`, `GR-PPC-Scs42398-L`, `GR-HEC-SR085`, `GR-PPC-Scs42869-L`, `GR-NRG-S46` | the same six |

How to read the rows:

- **Heraklion airport.** The station counted out is Kokkonis, whose pin is 14.74 km from the
  airport. Its one connector is AC (T2, 22 kW), so the DC counts do not move.
- **Melissia.** G065 AB Melissia lies 11.69 km from `larissis` and 11.88 km from `syntagma`,
  and both counts are unchanged: an address doubt still counts.
- **The plan.** It counted Kokkonis under `position_doubt`, because the ID.3 could have
  charged at its T2 connector. Before, it had been among the 91 considered but not in the top
  six, so the options are the same.

## Tests

Every new API test failed before the code was written, for the reason it tests:

- the field `doubt` was missing;
- `GR-DOUBT` was ranked and routed;
- `GR-B` was still a stop;
- the point count was 3 instead of 2.

The tests now pass:

| Set | Result |
|---|---|
| Worker list and reconcile, scheduler, ranking domain (`tests-worker-and-domain.txt`) | 38 passed |
| API integration for the doubts (`tests-api.txt`) | 10 passed |
| `make test` | 617 Python and 304 web tests passed |
| `make test-int` | 372 passed |
| `make lint` (ruff, mypy, web typecheck, API types up to date) | clean |

A test that passes proves little unless it fails when the code is wrong. Each of these
deliberate breakages, undone afterwards and checked with `cmp`, failed at least one test:

| Breakage | Tests that failed |
|---|---|
| Worker: every issue gets the same reason | 2 |
| Worker: an open issue is not updated when seen again | 1 |
| Worker: issues of other kinds are closed too | 1 |
| API: an address doubt wins over a position doubt | 1 (stations) |
| API: a resolved doubt still counts | 3 (stations, rank, handover points) |
| API: an address doubt also leaves the point counts | 1 (handover points) |

## In the mockup

The mockup reads the four from `fixtures/position-doubts.json`, because its saved API pages
are from 24/12, before the field `doubt` existed. The note sits in three places: under the
address on the station's page, on the map's card, and in a row of «Κοντινοί σταθμοί» on a
neighbour's page. Kokkonis shows the first note, with the same yellow bar and weight as
before. Melissia shows the second, which is quieter: regular weight and a thin grey bar,
because that station is still used as usual.

`mockup-notes.txt` lists the 24 shots: 2 kinds, 3 places, el and en, 1440 and 390 px. In each
one the shot holds exactly one note, with the text and style of its kind. Nothing
overflows, the console is clean, and axe 4.14.1 finds nothing (WCAG 2.0, 2.1 A and AA, 2.2
AA). 24 shots, 0 bad.

## Not proven here

- **A doubt closing by itself on the live feed.** The feed did not change any of the four
  stations during the session. The closing on a moved point, a new address or town, a
  station gone and an entry taken off the list is proven by the worker's integration tests
  only.
- **A doubtful station disappearing from the live options.** Kokkonis was not in the top
  six before. That a doubtful point is never offered and never routed is proven by the
  rank, plan and itinerary integration tests (`GR-DOUBT`, `GR-B`).
- **The itinerary fit on the live stack.** It runs through the same screen as the rank and
  is covered by `test_a_stop_whose_point_is_in_doubt_is_left_out`.
- **The note in the app.** The Φ5 UI is not built. The two texts are approved, and only the
  mockup shows them.
- **The points' cache.** For up to 60 s after the worker opens or closes a doubt, the
  handover points' list may still show the old counts (ADR 0015). That is why `after.json`
  was taken more than 60 s after the restart.

## Rerun

From the repo root, with the dev stack up:

```sh
d=docs/evidence/f5-d3-position-doubts
$d/live.sh before
docker restart ilektron-worker-1
docker logs -f ilektron-worker-1 2>&1 | grep -m1 '"position doubts"'
sleep 65
$d/live.sh after
```

Once the doubts are open, a second run of `live.sh before` gives the after state. To see the
before state again, take the entries out of `config/position_doubts.yaml` and restart the
worker. That closes them with `removed_from_list`.

The mockup's shots, with the two servers of `design/mockup-map-station/README.md` up:

```sh
AXE=…/axe-core/axe.min.js node design/tools/shot-doubts.cjs docs/evidence/f5-d3-position-doubts/mockup
```
