# 0008. OCPI `step_size` rounding

Status: Accepted. Implemented in Φ2. See also ADR 0013 (period splitting within a dimension).

## Context
OCPI 2.2.1 says billing is rounded up to `step_size` but is ambiguous when several
tariff elements with different steps apply to one dimension during a session.

## Decision
Per dimension, round the session total up to the `step_size` of the last element
that was active for that dimension (Wh for ENERGY, seconds for TIME and PARKING).
Money stays `Decimal`; ROUND_HALF_UP to 2 decimals only on the final amount.

## Consequences
- Golden test: 30.2 kWh with step 1000 Wh bills 31 kWh.
- Checked against 2–3 official price lists before prices are shown publicly
  (`docs/data/tariff-validation.md`).
