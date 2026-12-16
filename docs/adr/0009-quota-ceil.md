# 0009. Fleet quota rounds up

Status: Proposed. Implemented in Φ11; legal interpretation to be verified.

## Context
The 25 % zero-emission quota for company fleets yields fractional vehicle counts.

## Decision
`required = ceil(0.25 × N)`. The ≥ 4 vehicle threshold is stored as an unverified
rule; N = 3 returns "out of scope, to be verified".

## Consequences
- Golden tests: N = 12 → 3, N = 4 → 1, N = 5 → 2.
- Every result carries the label "for information; to be checked by an
  accountant or lawyer" and the rule key and version it used.
