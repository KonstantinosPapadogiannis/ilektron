# Decision 1 of Φ5: time charged per hour, amounts in cents (25/12/2026)

The Φ5-T1 mockup found that the API charged OCPI `TIME` and `PARKING_TIME` per minute,
while OCPI 2.2.1 defines both per hour (open decision 1 in
`design/mockup-map-station/README.md`). The owner approved the fix on 25/12/2026, before
any Φ5 UI code. It is three commits:

- `a51d144` prices both dimensions per hour, with the step in whole seconds (ADR 0013).
  The spec's worked examples are tests.
- `5457ad6` applies one step to `TIME` and `PARKING_TIME` combined, and prices parking
  from the end of charging (ADR 0008).
- `d72c51a` works every amount out exactly and rounds what it returns half up to the
  cent (new ADR 0030; ADRs 0008 and 0014 amended).

This folder checks the fix on every tariff the API can price today and on the dev API
itself, before and after. Everything ran on the night of 24 to 25/12/2026 against the dev
stack: the API (uvicorn `--reload` on the working tree), the dev database fed by the
project's collector from the live MYFAH feed, and OSRM, through Caddy (`:8740/api`).
Times in the files are UTC.

## The files

| File | What |
|---|---|
| `snapshot.sh`, `snapshot.json` | The 110 tariffs on connectors at 23:15:01Z on 24/12, as the cost router passes them to the engine, with the visible stations and connectors they price. None has `min_price` or `max_price` |
| `sweep.py`, `before.json`, `after.json` | Every tariff priced over six fixed sessions from Monday 28/12/2026, Athens time (AC for 60 and 180 minutes, DC for 30 minutes with and without 20 minutes parked, a night session, a 15-minute one): 660 estimates each. `before.json` on the engine of e514412, the last commit before the fix; `after.json` on d72c51a |
| `compare.py`, `compare.txt` | The four checks below |
| `live.sh`, `before/`, `after/` | The same 36 requests to the dev API before (23:17:13Z) and after (00:03:48Z) the fix, all HTTP 200, with every body: 28 estimates on 14 connectors chosen for their tariffs, six rankings (Marousi, Heraklion and Athens, each for a Mercedes B 250 e and a Tesla Model Y) and two handover plans from the Athens airport |
| `rounding.py`, `rounding.txt` | Committed with d72c51a: half-cent ties, 30,000 random cases against an independent exact derivation, and the time per estimate |
| `tariff-order.sh`, `tariff-order.txt` | A side finding of `live.sh`, below: the order of each connector's tariffs before and after a sync |
| `duplicate-tariffs.sh`, `duplicate-tariffs.txt` | A second side finding, below: connectors that list one tariff twice, with an estimate and a plan from the dev API |
| `lint.txt`, `test.txt`, `test-int.txt` | `make lint`, `make test` (573 unit and 304 web tests) and `make test-int` (342) on d72c51a, all green |

## What compare.txt shows

1. Both sweeps made again from `snapshot.json`: `before.json` equals the engine of
   e514412, loaded from git, in 660 of 660 estimates, and `after.json` the working tree in
   660 of 660.
2. `after.json` follows from `before.json` by the rules of the fix alone: every `TIME` and
   `PARKING_TIME` line divided by 60, then rounded as ADR 0030 says. 0 differences in 660.
3. 30 of 660 totals changed, all on the five tariffs whose estimates carry a time charge
   above zero: Fortisis 8, 10, 11 and 13 and Joltie 106, on 34 visible stations. Tariff 8
   (`FLAT` 1.01 €, `TIME` 2.544 €/h), 10 kWh in 60 minutes: 153.65 → 3.55 €. The other
   630 totals are the same to the cent, and 626 of them now return the net and the VAT in
   cents too (tariff 1, 30 kWh: net 12.7350 → 12.74 €, VAT 0.7641 → 0.76 €, total 13.50 €
   both times).
4. The dev API. The 30 estimates of each run, alternative tariffs included, equal the
   engine the API ran on the tariffs of `snapshot.json`: e514412 before, the working tree
   after. Before the fix none of the 34 stations reached a top 20. After it, one of them
   comes first in three of the eight queries:
   - the airport plan for the B 250 e: Metropolitan Expo (tariff 8), 5.21 €;
   - Heraklion for the B 250 e: three tariff 8 stations in the first three places, 5.21 €;
   - Athens for the Model Y: The Fixers (tariff 106), 9.12 €.

   They take 11 more places in the top 20s, and two queries are unchanged. The ranking
   orders by price plus time at 20 €/h. The stations considered and those excluded are
   the same in both runs. The 14 options at the 34 stations are priced as the engine
   prices them, and the 143 other options found in both runs with the same connector, kWh
   and minutes kept their price.

## Side finding: the main price of a connector with two tariffs changes between syncs

Connector 7307 (DEI Blue, two tariffs) returned 17.10 € before and 19.20 € after, though
neither tariff changed. The dynamic feed lists a connector's tariffs in a different order
from one sync to the next, the collector stores that order as `connector_tariffs.position`,
and `POST /v1/cost/estimate` returns position 0 as `net` and `total`.

`tariff-order.sh` saved the order of every connector's tariffs before and after dynamic
sync 854 (00:17:46Z), which rewrote 592 of the 9,281 links. 296 of the 757 connectors with
two or more tariffs changed order, and 290 of them got another tariff first. No connector
with one tariff changed. The range (`range_net`, `range_total`) and the ranking, which
takes the higher price, do not depend on the order.

`tariff-order.txt` also counts 30 of those 757 connectors that list one tariff twice, and
`duplicate-tariffs.txt` shows them. All 30 are at the four hubs of ZAP Taxi Club (AIA HUB,
OAKA Hub, PPA Hub, Village Rentis HUB). The feed gives each of them three tariffs, two of
them identical, and the collector keeps one row per tariff content, so two positions point
to tariff 90. The estimate then repeats tariff 90 in `alternatives`, and the handover plan
reports `tariffs: 3` for two prices at AIA HUB, its first option for the Model Y.

Nothing is changed here. Both bear on how the API and the station page show a connector
with two tariffs (N3), which is for the owner to decide.

**Resolved 25/12/2026:** the owner approved option A, done in `1b5780b`. The estimate puts
the dearest tariff on top and the collector links a repeated tariff once (ADR 0032,
`docs/evidence/f5-multi-tariff/`).

## Not proven here

- That the prices match the operators' official price lists (decision 12,
  `docs/data/tariff-validation.md`). Tariff 10 charges 0.05 € an hour and nothing else;
  read per minute it would be 3 € an hour. The engine reads it as OCPI defines it.
- The paid parking of tariffs 37 and 38 (PlugQ) and 106 (Joltie) never applies. Their
  first element prices `PARKING_TIME` at 0 with no restrictions, and the engine, like
  OCPI, takes each component from the first element that has it.
- The caps: no live tariff has `min_price` or `max_price`. `rounding.txt` and the unit
  tests cover them.
- The rankings and plans price a session that starts when the request is made, 46 minutes
  apart, so a status or a drive time can differ between the runs. `compare.py` compares
  prices only for the same connector, kWh and minutes.

## Rerun

```sh
make dev                                                     # the API on the working tree
uv run python docs/evidence/f5-d1-time-charge/sweep.py after
uv run python docs/evidence/f5-d1-time-charge/compare.py     # REV defaults to e514412
uv run python docs/evidence/f5-d1-time-charge/rounding.py
docs/evidence/f5-d1-time-charge/live.sh after                # "before" needs the API on e514412
docs/evidence/f5-d1-time-charge/tariff-order.sh | tee docs/evidence/f5-d1-time-charge/tariff-order.txt
docs/evidence/f5-d1-time-charge/duplicate-tariffs.sh | tee docs/evidence/f5-d1-time-charge/duplicate-tariffs.txt
PYTEST_ADDOPTS=--tb=short make --no-print-directory lint test test-int
```

`snapshot.sh` writes the tariffs of the day it runs, so after it the sweeps and the
comparison describe that day, not this one.
