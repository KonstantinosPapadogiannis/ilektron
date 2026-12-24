# 0023. Vehicle corrections: the makers' figures over Open EV Data

Status: Accepted. The Audi sample and the six rules under Decision approved by Konstantinos on
24/12/2026.

## Context
Open EV Data is frozen (ADR 0022) and has errors a planner cannot live with. Of its 1,258
rows, 426 (50 makes) give the battery size as the DC maximum, with a curve not marked as
generic: an Audi e-tron 55 charges at 86.5 kW instead of 150, which doubles its charge
time. Many of them are a second copy of a car the source also has right, under a broken
name ("55 / quattro"). Another 291 rows carry a curve that follows one of two formulas
(the peak to 50 %, then 0.6 or 0.5 of it at 80 % and 0.3 or 0.2 at 100 %), also unmarked.

## Decision
**A corrections file**, `config/vehicles_corrections.yaml`, keyed by the source's id and
applied after `normalize_vehicle`. An entry corrects a row (name, year, usable kWh,
on-board charger, DC maximum, curve) or, with `duplicate_of`, names the row of the same car
that stays; the copy is not imported. The source file itself is never edited.

**Only the maker's own documents are a source**: pages, data sheets, press releases, read in
the document and not in a search result. Every entry has `source_url` (https) and
`retrieved`. EV Database, Fastned, ABRP and Wikipedia are refused by the loader. A page that
is gone may be cited from web.archive.org, and `notes` then says so. A site that answers
403 is left alone. A figure without a source is not written: the row stays as it is, marked
an estimate.

**Where a corrected curve comes from** (`dc_curve_basis`):

| Basis | Curve | Marked an estimate |
|---|---|---|
| `official` | Read off a chart the maker publishes, for this car or a sister model with the same battery and DC maximum | No |
| `twin` | Another row of the source with the same DC maximum | Only if that row's is |
| `fitted` | From the official peak and the official charge time | Yes |
| `scaled` | The row's own shape under the official peak, when the maker gives no time | Yes |

The fitted curve holds the peak up to some SoC and then falls in a straight line to 20 % of
it at 100 %; that SoC is solved so that the time equals the maker's. Where the time is
longer than that shape allows even with the peak held only to the SoC the maker starts from
(a short peak, as on 250 kW cars), the fall bends: steep first, then flat.

**A car without DC charging** gets `dc_max_kw: null`: the row loses its DC port, maximum and
curve. The source gives 100 or 150 kW to cars that charge on AC only (smart EQ fortwo and
forfour, B 250 e, the first eVito Tourer). A maker rarely writes "no DC", so `notes` is
required and says what it does list.

**`dc_curve_is_default` now means "an estimate"**, the site's «εκτιμώμενη καμπύλη». Besides
the source's 395 it is set on the fitted and scaled curves, on the 291 formula curves and on
every row still giving its battery as its power.

**The extra file gets the same fitted curve.** None of its makers publishes a curve, so a row
there may carry `charge_time` (the maker's own DC time) instead of `dc_curve`, together with
`dc_max_kw`; the importer fits the curve as above and marks it an estimate. Before, those
rows had no curve and the planner charged them at their peak all the way.

**Strict loading, as for the extra file.** An unknown id or key, a repeated key, a chart of
another battery or maximum, a twin with another maximum, a copy of a hidden row or a new DC
maximum without a basis stops the import before anything is written. Tests apply the repo's
own file to the whole pinned catalogue (kept compressed beside its licence, 85 kB), and hold
every corrected curve within 15 % of the maker's time, and every fleet car visible and with DC.

## Consequences
- The catalogue has fewer rows than the source: a hidden copy is deleted by the import.
  That is safe while nothing references `vehicles`, the limit ADR 0022 already sets.
- Fleet cars whose curve is a formula now show the estimate mark.
- `charge_minutes` leaves out charging losses, so an official chart comes out faster than
  the maker's own time (Audi e-tron 55, 5–80 %: 26.8 against 30 minutes).
- A row without DC is new to the planner: `charging.ts` assumes a default power when the
  maximum is null, so the model search has to say that such a car has no fast charging. No
  fleet car is one.
- The maker's charts are images, and stay out of the repo; the file holds their points,
  page and SHA-256.
- Research and progress, brand by brand: `docs/research/vehicle-corrections.md`.
