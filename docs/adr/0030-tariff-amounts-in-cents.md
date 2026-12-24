# 0030. Tariff amounts: exact inside the engine, in cents at its output

Status: Accepted. Implemented 25/12/2026, with decision 1 of Φ5.

## Context
OCPI leaves rounding to us. The `Tariff` object has no rounding parameter, and
mod_tariffs ("release-2.2.1-bugfixes", the same in 2.3.0) says price rounding "has to
be done according to rules and restrictions set by applicable laws, contracts between
the parties using OCPI and the currency used. The OCPI specification stays out of these
matters."

Until this decision the engine rounded `total` alone, `ROUND_HALF_UP` to 2 decimals
(ADR 0008), and returned `net`, `vat` and the breakdown lines unrounded. An hour on
tariff 8 (Fortisis: FLAT 1.01 €, TIME 2.544 €/h) came out as net 3.5540 € with a TIME
line of 2.5440 €; 10.4 kWh at DEI Blue's 0.4245 €/kWh as net 4.41480 €, VAT
0.264888 €, total 4.68 €. A screen shows cents, so it would either print those digits
or round each figure on its own, and then net and VAT need not add up to the total, nor
the lines to the net.

The engine also worked in `Decimal` with Python's default 28 significant digits, which
is not exact where an amount has no finite decimal expansion. An energy split between
time-of-use periods takes `minutes / total_minutes` of the energy: 24.5 kWh in 11
minutes from 16:50, at 0.61 €/kWh until 17:00 and 0.17 €/kWh after, costs exactly
13.965 €, and the engine got 13.96499999999999999999999999 € and rounded it down to
13.96 €. A seeded search finds 114 such totals among 1,804 exact half-cent ties of that
kind, and none among 5,350 ties of charging and parking per hour, which the engine
already divided by 3600 once (`docs/evidence/f5-d1-time-charge/rounding.txt`).

The brief (`brief/features.md`, «Κοινοί κανόνες») asks for "`Decimal` all the way;
`ROUND_HALF_UP` only on the final amount, to 2 decimals".

## Decision
- Inside the engine every amount is an exact `fractions.Fraction`. Prices, VAT rates,
  kWh, steps and limits are read through their decimal text (`Fraction(str(x))`), so a
  value is the number its digits say, and nothing is rounded on the way.
- The engine returns whole cents, `ROUND_HALF_UP` (a half cent goes up):
  - `net` is the exact net, after the `excl_vat` limits of ADR 0014, rounded;
  - `total` is the exact net plus the exact VAT, rounded once: the cent closest to what
    the session costs;
  - `vat` is `total − net`, so net and VAT add up to the total;
  - the breakdown lines add up to `net` by the largest remainder method: each line is
    floored to the cent, and the cents still missing go one each to the lines with the
    largest remainders, the earlier line on a tie (lines come as ENERGY, TIME,
    PARKING_TIME, FLAT, CAP). Each line is within a cent of its exact amount.
- The `incl_vat` limits of ADR 0014 hold the rounded total, and the held total is
  rounded again, since an OCPI `Price` may carry four decimals. They still change
  `total` only.
- `price_capped` keeps its meaning: the `excl_vat` limits changed the exact net, or the
  `incl_vat` limits changed the total in cents.
- Every amount is a `Decimal` with two places, `0.00` included, so the API always prints
  cents.
- Against the brief, this keeps the rule's purpose (no binary float, nothing rounded
  before the end, and the total is still one final amount rounded once) and departs from
  its letter twice: `Fraction` inside, since no number of digits makes 1/11 of the
  energy exact in `Decimal`; and net, VAT and lines in cents next to the total, since
  they are shown and have to add up.
- Rejected:
  - Rounding net and VAT each on its own and adding them: the total drifts from the
    cost. For DEI Blue's 10.4 kWh, 4.41 € and 0.26 € make 4.67 €, though the session
    costs 4.679688 €; this decision gives net 4.41 €, VAT 0.27 €, total 4.68 €.
  - Rounding each line and adding the rounded lines into the net: the net drifts by up
    to half a cent per line. Three lines of 0.005 € make 0.03 €, the exact 0.015 € rounds
    to 0.02 €.
  - More `Decimal` digits: they narrow the miss, they do not remove it.

## Consequences
- Tests: `services/api/tests/domain/test_tariffs_rounding.py` holds every amount in
  cents, net and VAT adding up to the total, lines adding up to the net (largest
  remainder and its tie), the exact half cent above, a capped breakdown and a
  four-decimal `incl_vat` floor, and checks the three identities over 4 tariffs × 3
  energies × 5 durations × 3 parking times. `test_tariffs_ocpi_examples.py` holds the
  spec's simple, start fee, minimum price and maximum price examples, in cents.
- Totals stay as they were, except an exact half cent that 28 digits used to miss and a
  four-decimal `incl_vat` limit that binds. Net, VAT and lines are now cents: DEI Blue's 30 kWh shows net 12.74 €, VAT 0.76 €, total
  13.50 € (net 12.735 € and VAT 0.7641 € before; `docs/data/tariff-validation.md`), and
  tariff 8's hour TIME 2.54 €, FLAT 1.01 €, net 3.55 €.
- In the evidence run the engine misses none of the 1,804 ties, and an independent exact
  derivation agrees with it on net, VAT, total and every line for 30,000 seeded random
  tariffs and sessions, 5,434 of them capped.
- An estimate takes longer: 174 µs instead of 132 µs for an energy-only tariff, 438 µs
  instead of 368 µs for one with two periods, in the same run. The per-minute period
  split still costs the most, and the ranking memoizes estimates per tariff and session.
- No live tariff has a `min_price` or `max_price` (0 of 122 in the database,
  25/12/2026), so only tests hold the cap paths.
- A line can be up to a cent away from its own exact amount, by design: a client that
  recomputes a line from the tariff has to round the same way, and the lines always add
  up to the net.
