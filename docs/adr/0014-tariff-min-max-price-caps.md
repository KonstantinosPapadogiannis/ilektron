# 0014. `min_price`/`max_price` as tariff-level session caps

Status: Accepted. Implemented in Φ2. Amended 25/12/2026: the limits hold exact amounts,
and the `incl_vat` ones the total in cents (ADR 0030).

## Context
`features.md` §M1 says "the FLAT is charged once; `min_price`/`max_price` apply",
which reads as if the caps belonged to the FLAT component. OCPI 2.2.1
(`mod_tariffs.asciidoc`, confirmed against the upstream spec) defines `min_price`
and `max_price` as optional fields on the **`Tariff` object itself** (sibling of
`elements`, `currency`), each a `Price` object with `excl_vat` and optionally
`incl_vat`. They cap the whole session, independently of which dimensions were
billed — a FLAT-only tariff is simply the most common example that needs one.

## Decision
- `min_price`/`max_price` are read from `tariff["min_price"]`/`tariff["max_price"]`
  (each `{"excl_vat": ..., "incl_vat": ...}`, either key optional), never from a
  price component.
- Applied once, after the full breakdown (ENERGY/TIME/PARKING_TIME/FLAT) is summed;
  ADR 0030 says what is rounded, and when:
  - If `excl_vat` is present: the exact net total, before any rounding, is clamped to
    `max(min_price.excl_vat, min(net, max_price.excl_vat))` — min wins over max if a
    tariff sets a `min_price` above its own `max_price` (a misconfigured tariff, not
    ours to interpret further).
  - If `incl_vat` is present: the same clamp is applied to the VAT-inclusive total
    once it is rounded to the cent, independently of the net clamp (the spec notes
    the two can bind at different points because VAT is split across components),
    and the clamped total is rounded to the cent again, since a limit may carry four
    decimals.
  - The `excl_vat` clamp, when it changes the net total, scales every component's
    `amount` (and therefore the VAT computed from it) by the same ratio `capped_net /
    raw_net`, so the breakdown still sums exactly to the capped net (in cents, by ADR
    0030's largest remainder) and `vat` scales with it. This keeps the per-component
    numbers proportionally truthful; a `CAP` adjustment line would otherwise need its
    own (arbitrary) VAT treatment, and dropping components would misrepresent what was
    actually billed for. A raw net of exactly 0 with a `min_price.excl_vat` floor is the
    one case the ratio can't express (nothing to scale up from): the floor amount
    becomes a single `CAP` line with `vat_rate=None`.
  - The `incl_vat` clamp is evaluated independently, *after* the `excl_vat` clamp, and
    only ever adjusts `total` (the VAT-inclusive figure); it does not rewrite `net`,
    `vat`, or the breakdown, since the spec treats the two bases as separate checks
    that can bind at different points — forcing them into one shared breakdown would
    invent a VAT split the tariff never declared. `total` can therefore differ from
    `net + vat` by design when (and only when) an `incl_vat` cap is active; this is
    surfaced to callers, not hidden.
- Only `min_price`/`max_price` are new; `tax_included`, `tariff_alt_text` and
  `energy_mix` from the `Tariff` object are out of scope (no golden case needs them).

## Consequences
- Golden case (plan's dual-tariff work, `docs/evidence/f2-t2/`): a tariff with
  `min_price.excl_vat = 5.00` and a 2 kWh session at 0.45 €/kWh (net 0.90 €) bills
  net 5.00 €.
- The spec's tariff_6 (`max_price` 10.00 € excl. and 11.00 € incl. VAT, FLAT 0.50 €,
  ENERGY 0.25 €/kWh) covers the proportional-scaling path since 25/12/2026: 50 kWh
  bills ENERGY 9.62 € and FLAT 0.38 €, net 10.00 €, VAT 1.04 €, total 11.00 €, so
  `total` is below `net + vat` while the `incl_vat` cap binds
  (`test_tariffs_rounding.py`, `test_tariffs_ocpi_examples.py`).
