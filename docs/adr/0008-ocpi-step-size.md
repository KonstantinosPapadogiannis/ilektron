# 0008. OCPI `step_size` rounding

Status: Accepted. Implemented in Φ2. Amended 25/12/2026: one step for TIME and
PARKING_TIME together, parking priced from the end of charging, and amounts in cents
(ADR 0030). See also ADR 0013 (period splitting within a dimension).

## Context
OCPI 2.2.1 says billing is rounded up to `step_size` but is ambiguous when several
tariff elements with different steps apply to one dimension during a session.
The "step_size" section of the CDR module (mod_cdrs, the same in 2.2.1, its
"release-2.2.1-bugfixes" text and 2.3.0) settles most of it: the step is taken into
account "once per session for ENERGY and once for PARKING_TIME and TIME combined",
on the session's total of that unit, with the step of the last relevant price
component.

## Decision
Per dimension, round the session total up to the `step_size` of the last element
that was active for that dimension (Wh for ENERGY, seconds for TIME and PARKING).
Amounts stay exact until the engine returns them, in cents (ADR 0030).

- TIME and PARKING_TIME share the session's one time step. When a PARKING_TIME
  component prices any of the parking, the step rounds the parking total alone, with
  the step of the last priced parking period, and the charging time is billed as it
  is: "the charging duration is not rounded up, as it is followed by another time
  based period". With no priced parking, the step rounds the charging total.
- Parking starts when charging ends (`start_at` + `minutes`), and each parking minute
  is priced by the element active at that minute.
- A minute with no active component for a dimension is not billed, and the rounding
  remainder goes to the last period that has one.
- Where the spec's worked examples disagree, we follow the "release-2.2.1-bugfixes"
  text of mod_tariffs, which agrees with mod_cdrs. The original 2.2.1 text rounded
  the whole session's time (0.383 € for tariff_14's example 1, 0.78 € for its
  free-parking example), and 2.3.0 prints a breakdown for the free-parking example
  that does not add up.

## Consequences
- Golden test: 30.2 kWh with step 1000 Wh bills 31 kWh.
- The spec's examples are tests (`services/api/tests/domain/test_tariffs_ocpi_examples.py`).
  On tariff_14, 10 minutes of charging from 16:55 and 2 of parking cost 0.55 €, the
  parking billed as 15 minutes; 12 minutes of charging from 19:40 and 20 of parking
  cost 0.73 €, because parking is free after 20:00 and only its 8 paid minutes round
  up to 15. The CDR module's 21 minutes of charging at 1.00 €/h and 16 of parking at
  2.00 €/h cost 1.02 €.
- No live tariff changes price (checked 25/12/2026): none has time restrictions, and
  where TIME meets a PARKING_TIME component, TIME is free (tariffs 6 and 7) or steps
  in 60 seconds over whole minutes (106).
- Checked against 2–3 official price lists before prices are shown publicly
  (`docs/data/tariff-validation.md`).
