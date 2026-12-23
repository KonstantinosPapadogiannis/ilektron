# Vehicle corrections: progress

Research behind `config/vehicles_corrections.yaml` (task A of the planner search work).
**Status on 24/12/2026: the Audi sample is waiting for Konstantinos's OK. Nothing has been
applied: no corrections file, no importer change, the database is as Φ4-T1 left it.**

A "1C" row is one where the source gives `dc_max_kw == usable_kwh` with a curve not marked
as generic. No Audi document read so far gives such a figure: it looks like the battery
size copied into the power field.

## Rules

- Values come only from the maker's own pages, data sheets and press releases, read in the
  document itself, not in a search summary. EV Database, Fastned and ABRP are for
  cross-checking only.
- A site that refuses us (403) or a page that is gone (404) is recorded, not worked around.
- `(u)` marks a value not confirmed by an official document.

## Progress

| Brand | 1C rows | State |
|---|---|---|
| Audi | 28 | Researched, sample waiting for the OK. 27 of 28 have an official DC figure |
| Mercedes 49, Tesla 40, Volkswagen 25, Opel / Vauxhall 19, Hyundai 19, Skoda 18, Porsche 18, Kia 16, BMW 14, Volvo 13, Polestar 11, the other 38 brands | 398 | Not started |
| Corsa-e, Mokka-e (pending in the source) | - | Not started |
| The 12 rows of `vehicles_extra.yaml` without a curve | - | Not started |

## Audi

| 1C row | Year | In the source | Source kW | Official name | Usable kWh | Official DC kW | Official time (min) | Curve | Same car, its kW | Sources |
|---|---|---|---|---|---|---|---|---|---|---|
| `c488cfd1` | 2021 | 50 / quattro | 64.7 | e-tron 50 quattro | 64.7 (u) | 120 | 80 % in ~30 | twin | `b79ce407`, 120 | A1 |
| `bd0a861a` | 2021 | sportback 50 / quattro | 64.7 | e-tron Sportback 50 quattro | 64.7 (u) | 120 | not found | twin of the SUV | `f813b472`, 150 | A2 |
| `b297de72` | 2019 | 55 / quattro | 86.5 | e-tron 55 quattro | 86.5 | 150 | 5-80 in 30 | chart | `a9a177bf`, 155 | A3 A4 |
| `db79089d` | 2019 | e-tron 55 / quattro | 86.5 | e-tron 55 quattro | 86.5 | 150 | 5-80 in 30 | chart | `a9a177bf`, 155 | A3 A4 |
| `9d12d960` | 2020 | 55 / quattro | 86.5 | e-tron 55 quattro | 86.5 | 150 | 5-80 in 30 | chart | `99c63b50`, 155 | A3 A4 |
| `55908d1b` | 2020 | e-tron Sportback 55 / quattro | 86.5 | e-tron Sportback 55 quattro | 86.5 | 150 | 5-80 in 30 | chart, same battery | `61ba8028`, 155 | A5 |
| `81ec5eab` | 2020 | sportback 55 / quattro | 86.5 | e-tron Sportback 55 quattro | 86.5 | 150 | 5-80 in 30 | chart, same battery | `61ba8028`, 155 | A5 |
| `9b04a7f1` | 2020 | s | 86.5 | e-tron S | 86.5 | 150 | 5-80 in ~30 | chart, same battery | `cfaf82d8`, 188 | A6 A7 |
| `f55f84e8` | 2021 | s | 86.5 | e-tron S | 86.5 | 150 | 5-80 in ~30 | chart, same battery | none | A6 A7 |
| `82395464` | 2020 | s sportback | 86.5 | e-tron S Sportback | 86.5 | 150 | 5-80 in ~30 | chart, same battery | `d5719a82`, 149 | A7 A8 |
| `86fde515` | 2021 | s sportback | 86.5 | e-tron S Sportback | 86.5 | 150 | 5-80 in ~30 | chart, same battery | none | A7 A8 |
| `bf30bc91` | 2021 | etron 35 | 52 | Q4 35 e-tron | 51.5 | 100 | not found | twin | `0ae12bf4`, 100 | A9 |
| `1fbd3517` | 2021 | sportbacketron 35 | 52 | Q4 Sportback 35 e-tron | 51.5 | 100 | not found | twin | `3e99e8b9`, 100 | A9 |
| `cb46e201` | 2022 | sportbacketron 45 / quattro | 76.6 | Q4 Sportback 45 e-tron quattro | 76.6 | 135 (u) | not found | none yet | none | - |
| `5b43a58f` | 2023 | etron 45 | 77 | Q4 45 e-tron | 77 | 135 | 10-80 in ~28 | fitted | `103ea134`, 135 | A10 |
| `5409ff78` | 2023 | etron 45 / quattro | 77 | Q4 45 e-tron quattro | 77 | 175 | 10-80 in ~28 | fitted | `22e9874b`, 150 | A10 A11 |
| `5c8679af` | 2023 | etron 55 / quattro | 77 | Q4 55 e-tron quattro | 77 | 175 | 10-80 in ~28 | fitted | `80a8992c`, 175 | A10 A12 |
| `cf863d9c` | 2023 | sportbacketron 45 | 77 | Q4 Sportback 45 e-tron | 77 | 135 | 10-80 in ~28 | fitted | `d5d31894`, 150 | A10 |
| `e6243d3c` | 2023 | sportbacketron 45 / quattro | 77 | Q4 Sportback 45 e-tron quattro | 77 | 175 | 10-80 in ~28 | fitted | `e767341e`, 150 | A10 |
| `663ff6d3` | 2023 | sportbacketron 55 / quattro | 77 | Q4 Sportback 55 e-tron quattro | 77 | 175 | 10-80 in ~28 | fitted | `a368aa50`, 175 | A10 |
| `79dbb8f4` | 2022 | etron 50 / quattro | 89 | Q8 50 e-tron | 89 | 150 | 10-80 in ~28 | fitted | `e3656381`, 155 | A13 A14 |
| `21576aad` | 2022 | etron sportback 50 / quattro | 89 | Q8 Sportback 50 e-tron | 89 | 150 | 10-80 in ~28 | fitted | `396f3574`, 155 | A13 A15 |
| `070b1895` | 2022 | etron 55 / quattro | 106 | Q8 55 e-tron | 106 | 170 | 10-80 in ~31 | chart, same battery | `a29d1b2b`, 168 | A13 A14 |
| `ce9e5c81` | 2022 | etron sportback 55 / quattro | 106 | Q8 Sportback 55 e-tron | 106 | 170 | 10-80 in ~31 | chart, same battery | `f987998c`, 168 | A13 A15 |
| `685585ca` | 2023 | etron | 106 | SQ8 e-tron | 106 | 170 | 10-80 in ~31 | chart | `4e07cf56`, 168 | A16 |
| `2f6a6d3c` | 2023 | etron sportback | 106 | SQ8 Sportback e-tron | 106 | 170 | 10-80 in ~31 | chart | `6cd3fde1`, 168 | A16 |
| `7b1c3e1c` | 2021 | gt quattro | 85 | e-tron GT quattro | 84 | 270 | 5-80 in 22.5 | fitted | `c945af76`, 268 | A17 A18 |
| `8423c5ad` | 2021 | gt rs | 85 | RS e-tron GT | 84 | 270 | 5-80 in 22.5 | fitted | `1bc9503b`, 268 | A17 A18 |

Curve column:

- **chart**: read off a charging chart Audi publishes for that model (5 rows).
- **chart, same battery**: the chart of a sister model with the same battery, official kW
  and official time (8 rows).
- **twin**: the curve of the same car elsewhere in the source; its maximum equals the
  official one (4 rows). For the two e-tron 50 rows it is the SUV's curve, because the
  Sportback's own twin says 150 kW.
- **fitted**: an estimate from two official numbers, the peak and the charge time (10
  rows). The peak holds up to some SoC, then falls in a straight line to 20 % of itself at
  100 %; that SoC is solved so that the time equals Audi's.

### What the sample showed

1. **The 1C rows double the charge time.** 10-80 % comes out at 55.8 minutes for cars
   Audi gives 28 to 31 (`docs/evidence/f4-vehicle-corrections/audi-times.txt`).
2. **25 of the 28 are a second copy of a car already in the source** (same model, same
   year). The copies share 23 rows. Only `f55f84e8`, `86fde515` and `cb46e201` stand alone.
3. **19 of those 25 copies have a wrong maximum too**, from 149 instead of 150 to 188
   instead of 150. Only 6 agree with Audi.
4. **Many curves not marked as generic look generated.** Of the 437 such curves outside the
   1C rows, across all brands, 291 have one of two shapes: flat to 50 %, then 0.6 or 0.5 of
   the peak at 80 %.
5. **The official charts give shorter times than Audi quotes**: 26.8 against 30 minutes for
   the e-tron 55 (5-80 %), 30.2 against 31 for the SQ8 (10-80 %). The sum in `charging.ts`
   ignores charging losses, which may explain part of it.

### Not confirmed

- `cb46e201` Q4 Sportback 45 e-tron quattro (2022), 135 kW: Audi release 14518 (3/3/2022)
  is 404 on audi.com and audi-mediacenter.com. The 135 kW was seen only in a search summary.
  Audi UK gives 135 kW for the 40 and the 50 quattro with the same battery, not for the 45.
- e-tron 50: Audi gives 71 kWh. No official net figure found for the source's 64.7.
- GT: Audi's own net figures differ, 84 (audi.com, 2021), 85.2 (Audi UK, 02/2021) and 83.7
  (RS data sheet, 05/2024). The table uses 84.
- e-tron S: 86 kWh net in the UK sheet of 05/2022, against 86.5 for the same battery in
  release 115. The table uses 86.5.
- Q4 45 rear-wheel drive: 135 kW in the release for the 2023 update, 175 kW in the data
  sheets of 05/2025 and 02/2026. The rows are 2023, so 135.
- "Q4 Sportback 45 e-tron quattro" follows Audi's pattern; the exact string was not in the
  documents read.

### Sources (all opened on 23 and 24/12/2026)

UK = `https://press.audi.co.uk/assets/documents/original/`,
Q8 = `https://www.audi.com/en/the-audi-q8-e-tron-until-2025-15069/`,
GT = `https://www.audi.com/en/emotive-design-and-revolutionary-technologythe-audi-e-tron-gt-quattro-and-the-audi-rs-e-tron-gt-2021-13655/`

| Id | Document |
|---|---|
| A1 | UK `8945-AudiUK00022750Newetron50quattrowill.pdf` |
| A2 | UK `8961-AudiUK00027801Electrifieddrivingwitha.pdf` |
| A3 | `https://press.audi.co.uk/releases/109` |
| A4 | `https://press.audi.co.uk/releases/115` (22/4/2020), with the chart "Charging performance Audi e-tron 55 quattro", 08/19 |
| A5 | UK `29906-AudietronSportback55quattroUKTechnicalDataMay2022.pdf` |
| A6 | UK `29905-AudietronSquattro503PSUKTechnicalDataMay2022pdf.pdf` |
| A7 | UK `8951-AudiUK00025791Dynamicagileandelectric.pdf` |
| A8 | `https://media.audi.com/is/content/audi/nemo/me/brochures/en/e-tron-s-sportback.pdf` |
| A9 | `https://www.audi.com/en/electric-suvs-in-the-premium-compact-segment-the-audi-q4-e-tron-and-the-q4-sportback-e-tron-13887/download` |
| A10 | `https://press.audi.co.uk/releases/867` |
| A11 | `https://uploads.audi-mediacenter.com/system/production/car_motorizations/1292/file_en/e14d3bf3b5d821e3d7be3c0bb58de427379bf403/eTD-Audi-Q4-45-e-tron-quattro-210kW_240718.pdf` |
| A12 | UK `38586-AudiQ455etronquattroTechDataUKAugust2024.pdf` |
| A13 | Q8 `more-battery-capacity-and-higher-charging-power-battery-15072` |
| A14 | Q8 `the-facts-15071` |
| A15 | Q8 `increased-efficiency-and-range-sharpened-design-the-new-audi-q8-e-tron-15070` |
| A16 | `https://www.audi.ie/en/stories/technology/intelligent-thermal-management-for-fast-charging/`, with the chart "Charging curve of the Audi SQ8 e-tron" |
| A17 | GT `facts-and-figures-13657` |
| A18 | GT `battery-and-thermal-management-13784` |

## Proposed format of `config/vehicles_corrections.yaml`

Keyed by the Open EV Data id. The curve is shortened here; the full 21 points are in
`docs/evidence/f4-vehicle-corrections/audi-curves.json`.

```yaml
corrections:
  a29d1b2b-3466-c468-abe2-3978f0afaa6f:
    model: Q8 55 e-tron
    variant: null
    dc_max_kw: 170                # source: 168
    dc_curve: [{soc: 0, kw: 126.6}, {soc: 55, kw: 168.2}, {soc: 80, kw: 105.5}, {soc: 100, kw: 11}]
    dc_curve_basis: official      # official | twin (with dc_curve_from) | fitted
    charge_time: {from: 10, to: 80, minutes: 31}
    source_url: https://www.audi.com/en/the-audi-q8-e-tron-until-2025-15069/more-battery-capacity-and-higher-charging-power-battery-15072
    retrieved: 2026-12-24
    notes: >
      Curve from Audi's chart of the SQ8 e-tron, same 106 kWh battery, kW and time
      (https://www.audi.ie/en/stories/technology/intelligent-thermal-management-for-fast-charging/).

  070b1895-3d80-4717-bc4c-23569a82fc4d:
    duplicate_of: a29d1b2b-3466-c468-abe2-3978f0afaa6f   # not imported
```
