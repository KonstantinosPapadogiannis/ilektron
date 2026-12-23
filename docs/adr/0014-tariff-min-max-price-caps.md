# 0014. `min_price`/`max_price` as tariff-level session caps

Status: Accepted. Implemented in Φ2.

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
- Applied once, after the full breakdown (ENERGY/TIME/PARKING_TIME/FLAT) is summed,
  before the final `ROUND_HALF_UP`:
  - If `excl_vat` is present: the net total is clamped to
    `max(min_price.excl_vat, min(net, max_price.excl_vat))` — min wins over max if a
    tariff sets a `min_price` above its own `max_price` (a misconfigured tariff, not
    ours to interpret further).
  - If `incl_vat` is present: the same clamp is applied to the VAT-inclusive total,
    independently of the net clamp (the spec notes the two can bind at different
    points because VAT is split across components).
  - The `excl_vat` clamp, when it changes the net total, scales every component's
    `amount` (and therefore the VAT computed from it) by the same ratio
    `capped_net / raw_net`, so the breakdown still sums exactly to the capped net and
    `vat` scales with it. This keeps the per-component numbers proportionally
    truthful; a `CAP` adjustment line would otherwise need its own (arbitrary) VAT
    treatment, and dropping components would misrepresent what was actually billed
    for. A raw net of exactly 0 with a `min_price.excl_vat` floor is the one case the
    ratio can't express (nothing to scale up from): the floor amount becomes a single
    `CAP` line with `vat_rate=None`.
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
- A future `max_price` golden case must cover the proportional-scaling path the
  same way.
