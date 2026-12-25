# 0032. A connector with several tariffs: the dearest on top, each tariff once

Status: Accepted. Option A approved 25/12/2026; implemented 25/12/2026 in 1b5780b.

## Context
Decision N3 (plan) shows a connector with two tariffs that the data does not tell apart as
a range «από–έως», and has M1 price both. Φ2-T2 (`docs/evidence/f2-t2/`) gave
`POST /v1/cost/estimate` the fields `multiple_tariffs`, `range_net`, `range_total` and
`alternatives`. It kept the top-level fields (`tariff_id`, `net`, `vat`, `total`,
`vat_declared`, `high_vat_energy_flag`, `breakdown`) on the tariff at
`connector_tariffs.position` 0, so that a client reading only `total` kept working.

`position` is the order in which the dynamic feed lists a connector's tariffs, and that
order changes between syncs (`docs/evidence/f5-d1-time-charge/`):
- dynamic sync 854 rewrote 592 of the 9,281 links;
- 296 of the 757 connectors with two or more tariffs changed order, and 290 of them got
  another tariff first;
- no connector with one tariff changed.

So DEI Blue connector 7307 priced the same session at 17.10 € before that sync and at
19.20 € after it, though neither tariff had changed. On 25/12 at 09:04Z, connectors 72 and
145, with the same two tariffs in opposite order, gave 19.20 € and 17.10 € for 30 kWh in
45 minutes (`docs/evidence/f5-multi-tariff/before/live.txt`).

The connectors with more than one tariff on 25/12:

| Operator | Connectors | What the data says |
|---|---:|---|
| DEI Blue | 701 + 4 | Two `AD_HOC_PAYMENT` tariffs with no dates and no text: 0.57 and 0.64 €/kWh with VAT of 6 %. On the 4, 0.56 and 0.63 €/kWh with VAT of 4 %. |
| ZAP Taxi Club | 30, on four hubs | Two tariffs of type `DEFAULT`, which OCPI does not define: 0.53 and 0.55 €/kWh with VAT. One of them is listed twice. |
| PlugQ Roaming | 19, on two stations | Two `AD_HOC_PAYMENT` tariffs with no dates. |
| EVZIIIN | 1 | One `DEFAULT` tariff without a stated VAT and one `AD_HOC_PAYMENT` tariff. |

OCPI 2.2.1 says of `Connector.tariff_ids`: "Multiple tariffs are possible, but only one of
each Tariff.type can be active at the same time." Tariffs of one type may coexist only if
their `start_date_time` to `end_date_time` periods do not overlap. DEI Blue and PlugQ break
this, and ZAP uses a type outside the standard (the collector keeps it as text, flagged).
Neither the data nor its order says which tariff applies.

ZAP Taxi Club lists one tariff twice on all 30 of its connectors. The collector keeps one
`tariffs` row per content, so two positions linked the same tariff. The estimate then
repeated it in `alternatives`, and the handover plan from the airport reported `tariffs: 3`
for two prices at AIA HUB, its first option for the Model Y.

The range, `multiple_tariffs` and the ranking, which takes the dearest (ADR 0026), never
depended on the order. Only the estimate's top-level fields did, and what is shown from
them: the M1 breakdown in the station page's mockup.

## Options
- **A. The dearest for the session on top.** The top-level fields are the tariff with the
  highest total for this session; `alternatives` run from the cheapest. The order of the
  feed stops mattering. It agrees with the ranking and never understates a budget. The
  fields keep their shape; their meaning changes from "first in the feed" to "dearest".
- **B. The cheapest on top.** It matches the «από» of the range, but it is the optimistic
  figure, and it disagrees with the ranking: the list would rank a station at 19.20 € and
  its page show 17.10 €.
- **C. A stable order by our `tariff_id`.** It no longer changes between syncs, but the
  choice has no meaning. The id follows the tariff's content, so a new price makes a new
  id, and the top can jump.
- **D. No top-level price when the tariffs differ.** `net`, `total`, `breakdown` and
  `tariff_id` would be `null`, and the price only in the range and `alternatives`. It is
  the most honest and fits N3, but it breaks every client that reads only `total`.

In all four, a tariff listed twice on one connector is linked once: one tariff is one price.

## Decision
Option A.

- **The collector** (`_apply_dynamic`, `services/worker/ilektron_worker/collector/swap.py`)
  links each tariff once per connector, at positions 0, 1, ... in the order the feed first
  lists them. It counts the repeats it drops in `sync_runs.counts` as
  `tariff_links_duplicates`, so the record keeps that the feed sends them. The swap deletes
  every link a file does not want, so the first sync after the change removes the repeats
  an earlier sync wrote.
- **`POST /v1/cost/estimate`** puts on top the tariff with the highest `total` for this
  session, the lower `tariff_id` on a tie. `alternatives` hold the others, from the lowest
  `total`, the lower id first on a tie. The range is unchanged. `total` is the figure the
  ranking compares: with VAT where the tariff states it, and `vat_declared` says when it
  does not.
- The response keeps its shape. The description of `CostEstimateOut` in the OpenAPI says
  what the top-level fields are now. Only our own code reads them so far: there is no Φ5
  UI and no MCP cost tool yet.
- No database constraint on `(connector_id, tariff_id)`: the collector is the only writer
  of `connector_tariffs`, and a constraint would need a migration for no reader's sake.

## Consequences
- On the dev stack, the first sync with the new collector (dynamic sync 911, 25/12 09:17Z)
  dropped 30 repeated links and left no connector linking a tariff twice. Connectors 72
  and 145 then both gave 19.20 €, and the same held for each pair with the same tariffs in
  opposite order (`docs/evidence/f5-multi-tariff/`).
- The top-level price no longer changes between syncs. It changes when a tariff's price
  changes, or when the session makes another tariff the dearer one: a tariff with a start
  fee is the dearer for a short charge and the cheaper for a long one
  (`test_the_dearest_is_the_dearest_for_this_session`).
- A client that reads only `total` gets the price the ranking ranks by. The UI shows the
  range with the N3 note anyway (display rule 4 of `design/mockup-map-station/README.md`),
  and the station page's breakdown is the dearest tariff's.
- `position` keeps the feed's first-listing order, which still changes between syncs.
  Nothing reads a meaning from it; the station's answer lists the tariffs in that order.
- The ranking's `tariffs` counts different tariffs: 2 at AIA HUB.
- Which of DEI Blue's two tariffs applies stays unknown. Decision 12 of Φ5, checking the
  prices against the operators' published price lists (`docs/data/tariff-validation.md`),
  may answer it; until then both are shown.
