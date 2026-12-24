# Vehicle corrections: progress

Research behind `config/vehicles_corrections.yaml` (task A of the planner search work).
**Status on 24/12/2026: Konstantinos approved the Audi sample and its six proposals. The
importer applies the file (ADR 0023). All 50 brands with "1C" rows are done, see Progress.** Every
entry of the file carries its own source; the sections below hold what the file cannot say.

A "1C" row is one where the source gives `dc_max_kw == usable_kwh` with a curve not marked
as generic. No Audi document read so far gives such a figure: it looks like the battery
size copied into the power field.

## Rules

- Values come only from the maker's own pages, data sheets and press releases, read in the
  document itself, not in a search summary. EV Database, Fastned and ABRP are for
  cross-checking only.
- A site that refuses us (403) or a page that is gone (404) is recorded, not worked around.
- `(u)` marks a value not confirmed by an official document.

Approved on 24/12/2026:

1. A second copy of a car is hidden, and the row that stays is corrected.
2. Without an official curve, one is worked out from the official kW and time, and marked an
   estimate.
3. The source's 291 formula curves get the same mark, in every brand.
4. An official chart also covers a sister model with the same battery, kW and time, with a
   note.
5. An official page that is gone may be cited from web.archive.org, with a note.
6. The rows with kW = kWh that the source already marks as generic (120) are corrected too.

## Progress

| Brand | 1C rows | State |
|---|---|---|
| Audi | 28 | Done: 38 rows corrected, 31 copies hidden |
| Mercedes | 49 | Done: 75 rows corrected, 17 copies hidden |
| smart | 9 | Done: 31 rows corrected, 14 copies hidden |
| Volkswagen | 25 | Done: 43 rows corrected, 17 copies hidden |
| Skoda | 18 | Done: 23 rows corrected, 17 copies hidden |
| CUPRA | 5 | Done: 8 rows corrected, 4 copies hidden |
| SEAT | 1 | Done: 1 row corrected, 2 copies hidden |
| Porsche | 18 | Done: 36 rows corrected, 15 copies hidden |
| Tesla | 40 | Partly: 38 rows corrected, 17 copies hidden, 19 rows without a confirmed power |
| Opel / Vauxhall | 19 | Done: 19 rows corrected, no copies |
| Peugeot | 9 | Done: 46 rows corrected, 21 copies hidden, 1 power not confirmed |
| Fiat | 9 | Done: 13 rows corrected, 6 copies hidden |
| Citroën | 5 | Done: 30 rows corrected, 7 copies hidden |
| Abarth | 3 | Done: 6 rows corrected, 2 copies hidden |
| Jeep | 2 | Done: 2 rows corrected, 3 copies hidden |
| DS | 1 | Done: 7 rows corrected, 2 copies hidden |
| Maserati | 1 | Done: 3 rows corrected, 1 copy hidden |
| Hyundai | 19 | Done: 25 rows corrected, 11 copies hidden |
| Kia | 16 | Done: 25 rows corrected, 15 copies hidden |
| Genesis | 5 | Done: 7 rows corrected, 3 copies hidden |
| BMW | 14 | Done: 32 rows corrected, 17 copies hidden |
| Mini | 5 | Done: 9 rows corrected, 4 copies hidden |
| Renault | 11 | Done: 25 rows corrected (12 of them without DC), 23 copies hidden |
| Dacia | 3 | Done: 5 rows corrected, 2 copies hidden |
| Nissan | 5 | Done: 18 rows corrected, 14 copies hidden |
| Mitsubishi | 0 | Done: 3 rows corrected, no copies |
| Volvo | 13 | Done: 31 rows corrected, 12 copies hidden |
| Polestar | 11 | Done: 12 rows corrected, 7 copies hidden |
| Lotus | 2 | Done: 6 rows corrected, 1 copy hidden |
| Zeekr | 3 | Done: 8 rows corrected, 3 copies hidden |
| Ford | 10 | Done: 32 rows corrected (1 of them without DC), 3 copies hidden |
| MG | 10 | Done: 17 rows corrected, 16 copies hidden |
| Maxus | 1 | Done: 1 row corrected, 1 copy hidden, the EV80 not confirmed |
| Toyota | 4 | Done: 19 rows corrected, 6 copies hidden |
| Lexus | 3 | Done: 5 rows corrected, 1 copy hidden |
| Subaru | 1 | Done: 1 row corrected, 1 copy hidden |
| Honda | 2 | Done: 2 rows corrected, no copies; the second Honda e is pending in the source |
| BYD | 9 | Done: 10 rows corrected, 11 copies hidden |
| NIO | 6 | Done: 10 rows corrected, 11 copies hidden |
| XPENG | 4 | Done: 9 rows corrected, 4 copies hidden |
| GWM | 3 | Done: 6 rows corrected, 3 copies hidden |
| ORA | 3 | Done: no maker's source found, 3 copies hidden |
| Hongqi | 3 | Done: kW confirmed, 3 copies hidden |
| Voyah | 2 | Done: kW and time confirmed, 2 copies hidden |
| Vinfast | 3 | Done: 4 rows corrected, 2 copies hidden |
| Fisker | 4 | Done: 2 rows corrected, 4 copies hidden |
| Jaguar | 4 | Done: 4 rows corrected, 3 copies hidden |
| Lucid | 2 | Done: 1 row corrected, 5 copies hidden |
| Elaris | 1 | Done: 1 row corrected, 1 copy hidden |
| SsangYong | 1 | Done: 1 row corrected, 1 copy hidden |
| e.GO Mobile | 1 | Not confirmed: no maker's page left; marked as an estimate |
| MAN | 0 | Done: 1 row corrected |
| Corsa-e, Mokka-e (pending in the source) | - | Not added: the Mokka-e of 2021 is already `91b69192`; no official consumption of the Corsa-e could be opened |
| The 12 rows of `vehicles_extra.yaml` without a curve | - | Done: all 12 have the maker's DC time and a fitted, marked curve |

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
| `cb46e201` | 2022 | sportbacketron 45 / quattro | 76.6 | Q4 Sportback 45 e-tron quattro | 76.6 | 135 | 5-80 in 36 | fitted | none | A19 |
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

### Beyond the 28 rows

The rest of Audi was checked with the same documents:

- the rows that stay were corrected too (19 had a wrong maximum), and so were the 7 with
  kW = kWh that the source marks as generic;
- 2021's Q4 45 e-tron quattro (`231b2a4e`) goes from 135 to 125 kW: the launch press kit
  gives 125 for every model with that battery, and 135 came in March 2022 (A19);
- the 2024 GTs had the wrong names: `1cc5ae76` is the S e-tron GT, `72539c24` the RS e-tron GT
  and `47a273c3` the RS e-tron GT performance (97 kWh, 320 kW, 10-80 % in 18 minutes, A20).

### Not confirmed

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
| A19 | Release 14518 of 3/3/2022, gone from audi.com: `https://web.archive.org/web/20260213041631/https://www.audi-mediacenter.com/en/press-releases/higher-charging-capacity-and-expanded-online-features-for-the-audi-q4-e-tron-14518` |
| A20 | `https://press.audi.co.uk/releases/894` |

## Mercedes

- Every EQ car charges slower or faster than the source says: the EQA and EQB take 100 kW
  (source 66.5 to 113), the EQC 110 (125), the EQE and the small EQS 170 (89 to 173), the
  large EQS 200 (107.8 to 204).
- **The source leaves the series out of the name** ("250", "suv 350"). The battery tells the
  EQE from the EQS; the EQA and the EQB share one, so those rows were told apart by their
  consumption, which equals the right-named row's to the first decimal.
- The EQS SUV of 2022 has 108.4 kWh usable (Austrian release and US release), not 107.8.
- The eVito Tourer 90 kWh takes 50 kW as standard and 110 as an option; the rows say 110.
- **No DC**: the B 250 e and the first eVito Tourer (41.4 kWh installed). The source gives
  them its default 150 kW, or 35.

Not confirmed:

- EQA 250+ and EQB 250+: no official charge time found, so their curve is the source's shape
  under 100 kW.
- EQE 350 4MATIC: usable 90.6 kWh in two years and 89 in one; Mercedes's pages name both sizes.
- EQS 500 4MATIC (2022): no data sheet found; its figures are those of the EQS 450+ and 580
  4MATIC of the same battery.
- EQE 350+ and EQE SUV: the British brochures give whole numbers (96 and 90 kWh).
- 41 kWh eVito Tourer: 41.4 kWh is the installed size. The source gives 35 and 41 as usable.

Refused (403), left alone: `tax.mercedes-benz.co.uk`, and the EQA, EQB, EQV and G-Class
brochures of `tools.mercedes-benz.co.uk`.

## smart

- **The EQ and electric drive cars (fortwo, cabrio, forfour) have no DC charging.** The source
  gives them 100 or 150 kW in 20 rows. smart's table of technical data lists a 4.6 or 22 kW
  onboard charger and AC times only; that page is gone and was read in its archived copy.
- One row stays per body, year and charger: 15 of the 20.
- #1 and #3: 130 kW for the Pro and Pure (47 kWh), 150 for the others (62 kWh), 30 minutes for
  all. #5: 400 kW and 18 minutes, except the Pro (150 kW, 30 minutes).

Not confirmed:

- The usable 16.7 kWh of the EQ cars is the source's; smart gives 17.6 for the battery.
- Pulse, Pure+ and the #5 Summit Edition are not columns in the tables read; smart gives them
  the consumption of the BRABUS and the Pro+, whose figures they take.
- The 4.6 kW charger of the 2017 cars comes from the table of the later EQ cars.

## Volkswagen

- The ID.3, ID.4 and ID.5 take 100 to 135 kW until 2022 (source 118 to 175), 115 to 175 kW
  after the change of 2023, and 185 kW as GTX (ID.3) with the 79 kWh battery.
- The first ID.3 and ID.4 with 45 or 52 kWh came with 50 kW; 100 kW was an option. The rows
  say 100, with a note.
- The e-up! and the e-Golf take 40 kW. The e-up! of 2020 is slower in its own time (80 % in an
  hour) than the first one (30 minutes for a battery half as large).
- ID.7: 175 kW with 77 kWh and 200 kW with 86 kWh. ID. Buzz: 170 kW in 2022, then 185 (short
  wheelbase) and 200 kW (long).
- Two rows named only "pro 4motion" and "gtx" (2023) are taken for the ID.5, and one "pro
  4motion" (2022) for the ID.4, from their consumption.

Not confirmed:

- ID. Buzz NWB Pure (59 kWh, 165 kW): no Volkswagen document found. The row is unchanged.
- ID.3 Pro S of 2023: the guide gives 30 minutes but no kW. The source's 170 kW stays, which is
  CUPRA's figure for the same battery and time.
- ID.3 Pure and ID.5 Pure of 2024: the 25 minutes are said for the ID.4 Pure of 2025, with the
  same battery and kW.
- 28 minutes for the 175 kW cars of 2023 is the ID.7's figure for the same battery.
- The rows "ID.3 58 kWh" and "ID.3 77 kWh" of 2020 (130 kW) keep the source's measured curve,
  whose time agrees with the official one; Volkswagen's peak was 100 and 125 kW.
- e-up! and e-Golf: Volkswagen gives gross sizes (18.7 and 24.2 kWh); the usable ones are the
  source's.

Gone (404), read in the archived copy: the pages on the battery system, the ID.5's data and the
ID.4 Pro 4MOTION.

## Skoda

- Enyaq iV: 110 kW (50), 120 (60) and 135 (80, 80x, RS); the source has 50, 124, 143 and 175.
  Since the 2024 model year the 85 takes 135 kW, and the 85x and RS 175, all in 28 minutes.
- **Elroq 85: 135 kW.** Skoda's first sheet (October 2024) said 175; its sheets since December
  2024 say 135.
- The CITIGOe iV takes 40 kW. The hour to 80 % comes from SEAT's table for the Mii electric, the
  same car.

Not confirmed: Enyaq 50 of 2024 (52 kWh, 145 kW), no Skoda document found; the row is
unchanged. The five rows of 2020 with a DC option in their name (50, 100 or 125 kW) are
unchanged too.

## CUPRA

- Born: 120 kW with 58 kWh, 135 (2022) and 170 kW (2024) with 77, 165 with 59, 185 for the VZ.
- **Tavascan VZ: 135 kW**, like the Endurance; the source has 175.

Not confirmed: the Born with 45 kWh takes 100 kW in CUPRA's catalogue of 2021 and 110 in the
Polish one. The row says 100 and is unchanged, like the other three that already had a curve of
their own.

## SEAT

- One Mii electric stays out of three rows: 40 kW, 80 % in an hour.

## Porsche

- Taycan until 2023: 225 kW with the Performance Battery and 270 with the Plus, 22.5 minutes from
  5 to 80 % for both. Taycan of 2024: 270 and 320 kW, 18 minutes from 10 to 80 %.
- Macan: 270 kW, 21 minutes from 10 to 80 %, in all four versions.
- 18 of the 36 rows had no "Taycan" in their name. "Plus" in the source stands for the
  Performance Battery Plus and stays as the short form.

Not confirmed: the usable 71 and 83.7 kWh of the first Taycan are the source's; Porsche's sheets
give the gross 79.2 and 93.4.

## Tesla

- **Refused:** six pages of tesla.com (the V3 Supercharger announcement, the 2019 Model S/X one, and
  Model 3 and Model Y pages for Greece, Hong Kong and Macau) answered "Access Denied" to the visible
  browser. They are not read through an archive either, because they still exist.
- Read instead: Tesla's annual reports of 2012 to 2021, its quarterly updates of 2019 and 2020, and
  its applications for certification to the EPA.
- **Model S and X until 2016: 120 kW.** The annual reports of 2014 and 2015 give "up to 120 kW" for
  the Superchargers of the time. That is the charger's power, not each car's, and every entry says
  so. The curves are estimates.
- From 2017 on the reports give no power, except "our 250 kilowatt V3 Supercharger technology" in the
  report of the first quarter of 2019, without the cars that reach it. The EPA applications give
  amperes only (525 A for Model 3 and Y, 800 A for the Model Y of 2026).
- 15 rows got their name back ("3 long range dual motor" is the Model 3 Long Range AWD).

**Not confirmed, 19 rows with the battery's kWh as their power.** They are marked as estimates:

| Model | Rows |
|---|---|
| Model 3 | `e91fb713`, `3921eadc`, `8fcdaebc`, `288b13a3`, `cc612db3`, `f76a386f`, `2614cb47`, `fbffc80f`, `c890e0d4` |
| Model Y | `14433632`, `5933d23f`, `e3421e57` |
| Model S | `318c1a44`, `88fcf97d` |
| Model X | `dccc3e63`, `ded4839c`, `d3530b47`, `9e7ca4a1`, `8ae10a6e` |

The Model X P100D of 2017 (`03660dee`, 100 kW in the source) belongs with them. What would settle
all of them: Tesla's own pages, opened and saved by a person.

## Peugeot, Citroën, Opel / Vauxhall, Fiat, DS, Abarth, Jeep, Maserati

- **One table covers most of Peugeot.** Peugeot UK lists usable kWh, DC maximum and minutes from 20 to
  80 per cent for its electric range (`peugeot.co.uk/news/drive-electric-on-uk-motorways-…-2026`). The
  rest comes from the releases on `media.stellantis.com` and from price lists.
- **Same battery, same figures.** The brands share their batteries: 50 kWh (46.3 usable), 54 kWh
  (50.8 usable) and 75 kWh in the vans (68 usable). Each brand states 100 kW and its own time.
- **The measured curves of the source agree with the makers' times**, so sister models take them and
  are not marked as estimates: the e-208 (`de7bac96`) for the ë-C4, Corsa Electric and others, the
  e-2008 (`9d101a26`) for the Mokka-e, the DS 3 Crossback (`430ca2cd`) for the other two DS 3
  Crossbacks, the e-Partner (`0079aec6`) for the small vans and the 50 kWh large vans, the e-Expert
  (`35acc9cb`) for the 75 kWh vans. The 54 kWh cars have no measured curve and stay estimates.
- 18 of the 19 Opel rows had no model name ("life m 50kwh"). Length, battery and year gave it back.
- The American Fiat 500e of 2013 has no DC charging in its user's guide. The source gave it 40 kW.
- The DS N°8 Long Range charges at 160 kW, not 200.

**Not confirmed:**

| What | Rows |
|---|---|
| DC power of the Partner Tepee Electric (20.5 kW in the source; Peugeot gives 95 A and 30 minutes) | `c8bdf356` |
| DC power of the E-Berlingo Multispace (40 kW is the source's) and the first Partner Electric (50 kW) | `6eb8f457`, `e60a8ec6` |
| Usable kWh of the 51 kWh battery: 48.1 in the source, 51.0 in Peugeot UK's table, which looks like the full size | e-208 and Corsa Electric 51 kWh |
| Usable kWh of the 50 kWh vans of 2024: 46.3 here, 42 net of 49 in Peugeot Germany's price list of 2026 | 2024 vans |
| Usable kWh of the Abarth 500e: 42.2 is the full size | `a7805129` |
| That the 24 kWh Fiat 500e was sold as a 3+1 | `344cffa8` |
| The e-308's time: 25 or 30 minutes, depending on the document | e-308 |
| "Combi" in the name of the Vivaro-e | five Vivaro-e rows |

Two hidden rows were not kW = kWh copies: the E-3008 `b3cc5188` and the Avenger `28b17ead` repeat a
row that stays.

## Hyundai, Kia, Genesis

- **"350 kW" in their papers is the charger, not the car.** The car's own peak appears only in some
  price lists and data sheets, mostly Swiss, Austrian, German and Irish ones.
- **The source is often a little high.** IONIQ 5 with 77.4 kWh: 220 kW, not 233. Kona 65: 102, not 105.
  EV6: 240, not 250, and 258, not 263, after the 2024 facelift. EV3 and EV4: 128 and 101 kW, not 135
  and 100. The EV9 GT-Line takes 210 kW, not 240. The Niro EV takes 72 kW, not 80.
- **Measured curves that stay:** both IONIQ Electric, the 64 kWh Kona, e-Niro and e-Soul, and the
  IONIQ 5 with 72.6 kWh. Their times are within 10 per cent of the makers'.
- The Niro EV had 68.4 kWh in the source: Kia gives 64.8. The EV4 sedan had 72.8 kWh: Kia lists the
  same 81.4 kWh battery as in the hatchback, so it takes the hatchback's 78.
- Two cars had the size of the whole battery as usable: the EV6 `776644a5` (77.4, now 74) and the
  IONIQ 5 `5cefadb7` (72.6, now 70). The usable figure is the source's, from its other rows of the
  same battery; Hyundai and Kia publish only the whole one.
- The 77.4 kWh IONIQ 5 `b58bc94d` belongs to model year 2022, not 2021.
- Names: the version "7,2 kW-AC" is gone, because the AC power has its own field.

**Not confirmed:**

| What | Rows |
|---|---|
| Peak of the 72.6 kWh IONIQ 5 (221 kW is measured by the source; 18 minutes are official) | `5cefadb7`, `9390ea3e`, `8e7d5173` |
| Peak of every Genesis with 77.4 or 87.2 kWh (233 and 230 kW are the source's; the times are official) | all seven |
| Peak of the Soul EV: 50 kW is the charger's; Kia's 25 and 23 minutes at 100 kW point higher | `add28704`, `cdeb8e37` |
| Peak of the 39 kWh e-Niro: 50 kW here, 77 in Kia France's sheet, which its own 54 minutes contradict | `66cb7bea`, `a70e902d`, `63cd9718` |
| Peak of the 64 kWh Kona: 75 kW in Hyundai Switzerland's lists, 77 measured and in Kia France's sheet | four rows |
| Peak of the 38.3 kWh IONIQ Electric: 46 kW measured, 70 in Hyundai Switzerland's list, which its own 54 minutes contradict | `3038b11b` |
| IONIQ 6: 221 kW in the data sheet, "up to 232" in the press kit | `757a6759`, `43e5be03` |
| That "39kwh" and "64kwh" without a model are the e-Niro and the e-Soul (from the consumption) | `a70e902d`, `fc4c7ba6` |

**Refused or gone:** the German IONIQ 5 price list of May 2021 is blocked by the firewall of
hyundai.news. Hyundai Austria's Kona sheet is gone from its site; the archived copy is used.

## BMW, Mini

- **BMW publishes everything we need.** Its specification sheets give the net battery, the DC peak and
  the time. BMW moved its press site to `newsroom.bmwgroup.com`; the old `press.bmwgroup.com`
  addresses of older cars lead to its front page.
- **The source is a little high** for the i4 (207 kW, now 205), the i5 (206, now 205) and two i7 (200,
  now 195), and a little low for the X1 and X2 family (128, now 130).
- **Its formula curves are too fast.** For the i4, the i5 and the i7 they reach 80 per cent 20 to 50
  per cent sooner than BMW says, so these cars now have an estimate that keeps to BMW's time.
- **Curves of the source that stay:** the i3 60 Ah and 120 Ah, the i3s 120 Ah of 2019, the MINI Cooper
  SE and Aceman SE of 2024, the Countryman SE ALL4 and the Cooper SE Convertible.
- Years: the i3 94 Ah belongs to 2016, not 2013. The i3s 94 Ah belongs to 2017, not 2019.
- AC power: the i5 M60 and the iX M70 take 22 kW as standard; the iX M60 takes 11, not 22. The i5
  xDrive40 Touring had 136 kW AC in the source.
- The Cooper SE Convertible had the size of the whole battery, 32.6 kWh, as usable; it is now 28.9.
- "JCW" is written out, as MINI does: John Cooper Works Electric, John Cooper Works Aceman.

**Not confirmed:**

| What | Rows |
|---|---|
| Peak of the i3 60 Ah: the sheet names only a 50 kW charger and "under 30 minutes"; 47 kW is the source's | `e67dc450` |
| Peak of the i4 of 2021: 210 kW "initially" in the first sheet, 205 in the later papers (used here) | `6d89611f`, `fbae9c10` |
| Peak of the iX xDrive50 and M60 of 2021 and 2022: 195 kW here, 200 in some BMW papers | `a1842597`, `5076b1d4` |
| Usable kWh of the i4 eDrive35: 67 is the source's, between BMW's 66.0 and 67.1 | `f11e225b` |
| Usable kWh of the first Cooper SE: 28.9 is the source's; the release gives only the whole battery | `d8c11860`, `cfaef60d`, `ed659e92` |
| Peak of the Aceman E: 70 kW in the sheet, 75 in the release | `be22705a` |

**Refused or gone:** the i7 page of BMW Germany and the first Cooper SE release; archived copies are
used. One hidden row was not a kW = kWh copy: `01c7b5f8`, the i3 94 Ah again.

## Renault, Dacia, Nissan, Mitsubishi

- **Twelve Renaults have no DC charging at all.** The source gave them up to 150 kW. They are the Zoe
  before the facelift (Q210, R240, R90, Q90 and the R110 Z.E. 40 of 2018), the Twingo Electric, the
  Kangoo Z.E. 33 and the Renault 5 "five" with 95 hp. Renault says so itself: the first CCS on a Zoe
  came with the Z.E. 50 (German release of 15/01/2020), and the 5 "five" is listed with rapid
  charging "indisponible" (Renault Belgium). Their DC power is now empty.
- The Zoe Q210 and Q90 charge at 43 kW AC. The importer keeps at most 22 kW for the on-board charger,
  so 22 is stored, with a note.
- **Measured curves of the source that stay:** the Zoe R110 Z.E. 40, R110 and R135 Z.E. 50 of 2019,
  the Leaf 24 and 30 kWh, the e-NV200 24 and 40 kWh. They agree with the official time.
- **Measured curves that go:** the Leaf 40 kWh (35 minutes, while Nissan says about 60 from 20 to 80
  per cent) and the Dacia Spring of 2021 (34 kW and 18 per cent too fast; Dacia says 30 kW).
- The Dacia Spring takes 6.6 kW AC, not 11. DC is an option in many markets.
- `1c13fba9` was a "Kangoo ZE 2011" with 33 kWh. That battery came in 2017. `daa3573d`, the e-NV200
  with 40 kWh, belongs to 2018, not 2014.
- The Leaf e+ needs 45 minutes on a 100 kW CHAdeMO charger and 90 on the usual 50 kW one.

**Not confirmed:**

| What | Rows |
|---|---|
| Usable kWh of the Leaf 24 and 30 kWh and the e-NV200 24 kWh: 22 and 28 come from other rows of the source; Nissan publishes the whole battery | Leaf, e-NV200 |
| Usable kWh of the Kangoo Z.E. 33 (31) and of the i-MiEV (14.5, whole battery 16) | `1c13fba9`, i-MiEV |
| Time of the Megane EV40: Renault gives no per cent, only 150 km of 300 in 27 minutes; the curve uses 0 to 50 in 27 | Megane EV40 |
| Window of the Ariya: 20 to 80 per cent in the German brochure, 0 to 80 for the same minutes in the Swiss list | Ariya |
| Usable kWh of the e-NV200 40 kWh: 37 or 38 | `daa3573d` |
| AC power by market: the Ariya 2WD has 7.4 kW as standard in the UK; the Scenic 11 or 22 | Ariya, Scenic |

**Refused or gone:** the Megane FAQ and the R5 page of Renault Ireland (404), the first Irish R5 data
sheet and the Swiss Zoe price list (410). `nissannews.com` gives only its menus and
`mitsubishi-motors.com` did not answer. Hidden rows that were not kW = kWh copies: `f86de6eb`,
`0df343c3`, `fdd890a5`, `5d224876`, `3a5aec49`, `19cbc943`, `46e4f46b`, `30b30afb`, `e47a090c`,
`5de7571c`, `d7947cd1`, `3b649ae3`, `a3b8ef1d`, `74f2c3a5`, `2644bfd3`, `018ec1b8`.

## Volvo, Polestar, Lotus, Zeekr

- **No official curve.** All four publish a peak or a charger power and a 10 to 80 per cent time.
  The formula curves of the source are 18 to 45 per cent faster than Volvo's times.
- **Volvo's names.** Half the rows had no model ("recharge twin motor"). The model was read from the
  consumption where it is clear: `68b5d90d` (22 kWh/100 km) and `07943307` (22.4) are XC40s,
  `b3ebf92b`, `ca710efd` and `85355f77` repeat the C40 rows.
- The EX30 with the small battery takes 134 kW (the source had 148), the others 153 (it had 158 for
  the Twin Motor). The 82 kWh cars take 200 kW, not 205.
- The three XC40 rows with rear-wheel drive or 82 kWh move from 2022 to 2023: both came with the
  model year announced in January 2023.
- **Measured curves that stay:** the Polestar 2 Long Range of 2021 (33 minutes, the manual says 35).
  **Measured curves that go:** the XC40 P8 of 2020 (27 minutes from 10 to 80, while Volvo says 40
  minutes to 80 per cent) and the Eletre S of 2024 (100 kW; Lotus says 350).
- The Emeya peaks at 402 kW, measured by Lotus. The Zeekr 7X takes up to 480 kW; its time is the
  one at a 360 kW charger.
- The Polestar 4 has 11 kW AC as standard; the 22 kW of the source is an option.

**Not confirmed:**

| What | Rows |
|---|---|
| Peak of the 69 kWh cars: Volvo names only the charger (130, 150 or 200 kW); 135, 136, 150 and 180 kW are the source's | `1157c375`, `f149d723`, `9c06a428`, `aee1ea2c`, `68b5d90d`, `547c3b9b`, `5aec618c` |
| Peak of the Polestar 2 Standard Range of 2021: the manual gives 150 kW for the model as a whole | `ed3df6d6` |
| EX90 Single Motor: nothing published for its battery was found; the row stays as it was, marked as an estimate | `6d511b8a` |
| 10 to 80 per cent of the ES90 Twin: 22 minutes on the page, 20 in the release | `73c432ec`, `65119b95` |
| Usable kWh of the Emeya, the Zeekrs and the ES90: the source's | Emeya, Zeekr, ES90 |
| 10 to 80 per cent of the 7X: the site of today says 10.5 minutes for the 75 kWh and 15 for the 100 kWh car | `399a401a`, `c4f6d361`, `b8840491` |

**Refused or gone:** the specification tables of Volvo's old newsroom now lead to the list of press
releases; the archived Belgian table is used. The Polestar 2 page of 2023 comes from the archive too.
One hidden row was not a kW = kWh copy: `a746d26e`, the XC40 P8 of 2020 again.

## Ford, MG, Maxus, Toyota, Lexus, Subaru, Honda

- **No official curve.** All give a peak and a time, except for the first MG ZS EV and the Honda e (time only).
- **Measured curves that go, because the maker's own time is much longer:** the Mustang Mach-E
  Extended Range and GT of 2022 (30 minutes from 10 to 80 per cent, Ford says 45), the UX 300e of
  2023 (63, Lexus says 80), the Solterra.
- **Measured curves that stay:** the Mach-E Standard Range of 2022, the MG5 of 2020, the ZS EV of 2022
  and its Standard Range, the Proace and the Proace City.
- The Mach-E of 2024 takes 150 kW with the Standard Range too, and needs 32 to 36 minutes.
- The Focus Electric of 2013 has no DC charging. Ford calls it new for the car of 2017.
- The British ZS EV takes 76 kW DC and 7 kW AC, the European one 92 and 11. Both are kept.
- The ZS EV Long Range and Standard Range of the source move to 2021, the year of the renewed car; the
  MG5 with 61.1 kWh too.
- The Proace and Proace City with 50 kWh have 46.3 kWh usable, like the Peugeots with the same battery.
- 71.4 kWh is the whole battery of the bZ4X, the RZ and the Solterra; 64 is the usable part.

**Not confirmed:**

| What | Rows |
|---|---|
| 10 to 80 per cent of the bZ4X: Toyota UK gives 30, 45 and 35 minutes in three press packs; the latest is used | `32d73f44`, `0ba6ae1c` |
| Usable kWh of the Mach-E Extended Range: 88 in the sheets of 2020 and 2024, 91 in the price list of 2023; each row keeps its own | Mach-E |
| Mach-E Standard Range of 2024: only the sheet of model year 2025 was found | `13eb81e6`, `00ad1272` |
| Peak of the first ZS EV: MG gives none; 50 kW is what its 40 minutes need | `4d83b382` |
| Peak of the MG5 of July 2021: that of the same battery in the European car | `e129a076` |
| kW and time of the ZS EV Standard Range: nothing published for it was found | `8b0195b6` |
| Peak of the Honda e: Honda gives 31 minutes at a 50 kW charger and 30 at 100 kW, so 50 kW is used | `f5ae893b` |
| EV80: no page of the maker was found; the row stays as it was | `2ae110f8` |

**Refused or gone:** `media.ford.com` is retired, so its sheets come from the archive; a support page
of ford.com answered 403 and is not used. The brochures of `mg.co.uk` lead to its media centre and
the EV80 page of `maxus.se` is gone. Hidden rows that were not kW = kWh copies: `95f31d11`,
`19a3be79`, `648346fc`, `87057bdd`, `10efce79`, `188ee036`.

## BYD, NIO, XPENG, GWM, ORA, Hongqi, Voyah, Vinfast, Elaris, SsangYong, Fisker, Lucid, Jaguar, e.GO Mobile, MAN

- **Measured curves of the source are too fast for almost every brand of this group.** Against the
  maker's own time they take 15 to 50 per cent less: BYD Seal U, Atto 3 and Dolphin 60.4, NIO,
  ORA, XPENG, Elaris, Hongqi, Lucid and above all Fisker. Where the maker gives kW and a time the
  curve is fitted to them; where it gives no time, the curve stays.
- **Measured curves that stay:** the Dolphin 44.9 (26 minutes, BYD says 28), the Voyah Free and the
  NIO ET5 Touring with 75 kWh (within 15 per cent).
- **The I-Pace of 2018:** Jaguar gives 0 to 80 per cent in about 40 minutes at 100 kW. With 84 kWh
  usable that would need the full 100 kW all the way, so the measured curve (47 minutes) is only
  put under the official peak and marked as an estimate.
- BYD writes its model names in capitals (DOLPHIN, SEAL, SEAL U, ATTO 3, TANG). They are stored in
  title case, like the other makers' names: Dolphin, Seal, Seal U, Atto 3, Tang.
- NIO: the price lists give one figure per battery, 140 kW and 30 minutes for 75 kWh, 125 kW and
  40 minutes for 100 kWh. The 100 kWh battery of the ET5 Touring also comes as a 180 kW version.
  The copies without a model are named by their consumption.
- GWM ORA 03 and 07 from the German technical data, 15 to 80 per cent. The older ORA Funky Cat
  rows have no page of the maker left.
- Fisker has closed. Its specification sheet is gone and comes from the archive.
- MAN eTGE from the TGE catalogue published by MAN Georgia (`man.com.ge`), the only maker's
  document with its DC power that was found.
- Where the maker gives a time but no peak (BYD Atto 3, Vinfast, SsangYong, Fisker), the kW of the
  source stays with the official time.

**Not confirmed:**

| What | Rows |
|---|---|
| Seal 61.4 kWh Comfort: not in the European brochure; only its name is corrected | `c2832ebc` |
| NIO EL8: no charging figures on its page | `dc8f4b5e`, `8b6d4f7c` |
| Usable kWh of the NIO 75 kWh rows (70.5, 73.5 and 75 in the source) | NIO |
| XPENG P5: the archived page has no charging figures | `e02242d9` |
| ORA Funky Cat: kWh, kW and time; 48 and 63 kWh look like the whole battery | `2df555af`, `ea6ca8a9`, `b5f82608` |
| Hongqi E-HS9: 130 kW of the 120 kWh car, the times and the usable kWh | Hongqi |
| Voyah Free: the source gives 100 kWh usable, Voyah 106 kWh; the row is marked as an estimate | `2a891d9e` |
| Fisker Ocean Sport and Ultra | `9102f0d4`, `817bc60e` |
| Lucid Air Pure and Touring: kW and usable kWh; the times of the Dream Edition | Lucid |
| I-Pace EV320 and the I-Pace of 2023: the newest brochure found is that of 2021 | `755da8dd`, `b29c57a4` |
| e.GO e.wave X: `e-go-mobile.com` now leads to an unrelated site and the archive holds only "Coming Soon" | `ca7bb6f1` |

**Refused or gone:** a guessed NIO EL8 page answered 403 and was not tried again. 404: the ATTO 3
pages of `byd.com`, `press.bydauto.be/byd-seal-u`, the Seal U release on `media.byd.com`,
`ora-motor.de/technische-daten`, `hongqi.no/e-hs9/`. Gone, so the archive was used:
`gwmora.co.uk`, the Fisker specification sheet, `xpeng.com/nl/p5`, `e-go-mobile.com`. Hidden rows
that were not kW = kWh copies: BYD `45793ab3`, `1a97f551`, `352427b1`; NIO `49bbef13`,
`4ca4e2f6`, `236b5856`, `db9d93ce`, `e6ef34ba`; Voyah `4e77364e`.

## Corsa-e, Mokka-e and the extra file

- The source holds both cars as pending, so the importer skips them: Corsa-e `53d07b75` and
  Mokka-e `ded613d2`, both of 2021 with 46.3 kWh. The Mokka-e of 2021 is already imported as
  `91b69192`, so adding it would only make a copy.
- **The Corsa-e is not added.** Opel's releases give 50 kWh, 100 kW and 80 per cent in
  30 minutes, and the 50 kWh battery has 46.3 kWh usable in Peugeot UK's table. The extra file
  also needs the WLTP consumption. Opel Austria's summary of March 2020 gives only the range,
  337 km. The Corsa-e press kit, two more Opel releases and `opel.ie` answered 403 on
  24/12/2026, and were not tried again. The Corsa Electric of 2023 with the same battery
  (`b8c4197e`) stays in the catalogue.
- **The 12 extra rows** now have `charge_time`, and the importer fits their curve to it (ADR
  0023):

| Rows | Time | Source |
|---|---|---|
| BYD Dolphin Surf, both | 10 to 80 per cent, 30 min | BYD Europe's launch release; BYD Spain gives 29 and 31 |
| BYD Atto 2 45.1 kWh, 65 kW | 30 to 80 per cent, 28 min | BYD Spain |
| BYD Atto 2 64.8 kWh, 155 kW | 10 to 80 per cent, 25 min | BYD Spain |
| Leapmotor B10 | 30 to 80 per cent, 19 min | the B10 page of Leapmotor UK |
| Alfa Romeo Junior Elettrica, both | 20 to 80 per cent, 24 min | the table of the Irish product guide; its text says 27 |
| Opel Frontera Electric 44 / 54 kWh | 20 to 80 per cent, 26 / 28 min | Opel Ireland's price and specification guide |
| Toyota Urban Cruiser, all three | 10 to 80 per cent, 45 min | Toyota Belgium's brochure |

**Not confirmed:** the 24 or 27 minutes of the Junior. The table's 24 is used.
