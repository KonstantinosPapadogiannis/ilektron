# 0031. The N1 rule at night: the night is not silence, nor does it clear one

Status: Accepted. Option A approved 25/12/2026 (decision 2 of Φ5); implemented 25/12/2026
in cfcd013.

## Context
Rule N1 (plan, decision N1) shows an operator's EVSEs as "no recent update" once none of
them has changed for more than two hours. It applied between 07:00 and 23:00 Europe/Athens
only. Outside those hours `is_stale()` returned `False` for every operator, because at night
an honest operator can go hours without a single change: nobody plugs in.

That also covered the operators that were already stale. At 23:00 every one of them was let
go at once, and until 07:00 their EVSEs read as their last status, mostly «Διαθέσιμο».
The Φ5-T1 mockup found 332 chargers at 23:17 on 24/12 from operators silent since before
21:00 (open decision 2, `design/mockup-map-station/README.md`). The collector's history
shows the same on every night it covers (`docs/evidence/f5-d2-night-stale/`):

- on 23/12 at 23:00 the rule hid 459 AVAILABLE EVSEs on 336 stations; a minute later it
  showed them as available, and at 07:00 it hid 708 at once;
- on 25/12 at 02:36, 461 of the 8,250 AVAILABLE EVSEs belonged to operators silent since
  before 21:00, and 340 of the 3,591 stations of `?status=available` were theirs;
- 437 of those 461 belonged to the 21 operators without a single status change since the
  collector started (17/12). BLINK accounts for 246, on 192 stations.

The mockup asked for «No recent update» with the clock at 22:59 for this reason.

## Options
- **A. The night is not silence, nor does it clear one.** By night an operator is stale if
  it never changed or its last change is before 21:00, two hours before the most recent
  23:00. Whoever is stale at 23:00 stays stale until it sends a change. Whoever is not
  stale at 23:00 is not made stale by the night.
- **B. At night, only the operators that never changed.** This hides the 437 of 25/12
  02:36 but shows the other 24 as live, though the last changes of their five operators
  were between 01:12 and 18:59 on 24/12 (AcroVolt and DALAST the largest). An operator
  that changes once in the morning and then stops would read as live all night.
- **C. A longer threshold at night**, for example six hours instead of two. It has a number
  we have no data for (N1 asks for the thresholds to be reviewed after 24 hours of
  collection). It is also not continuous at 23:00: with six hours, an operator quiet for
  between two and six hours is stale at 22:59 and free at 23:01. On 23/12 that was DALAST
  (quiet since 19:31) and ENGAIA (since 20:52).

## Decision
Option A. In `ilektron_common.staleness.is_stale(last_change_at, now)`:

- by day, 07:00 to 23:00 Athens with both edges included, as before: stale if
  `last_change_at` is null or `now - last_change_at > 2 h`;
- by night, after 23:00 and before 07:00: stale if `last_change_at` is null or
  `last_change_at < (the most recent 23:00 Athens) - 2 h`. The most recent 23:00 is the same
  day's after 23:00, and the previous day's before 07:00.

It needs no new threshold. Both sides ask the same question at 23:00: at 23:00 the day rule
asks for a change at or after 21:00, and so does the night rule from 23:00:01. A change during the
night unmasks the operator until 07:00, as the transition writes `last_change_at`. At
07:00 the day rule takes over again unchanged.

**The clock change.** 07:00 and 23:00 are Athens wall-clock times, compared with
`now.astimezone(ATHENS).time()`, not `timetz()`, so that no offset enters the comparison.
The rest is done in UTC: the most recent 23:00 is converted to UTC before the two hours are
subtracted, and day-rule ages are UTC differences, so subtracting two times in one
`ZoneInfo` (which Python does on the wall clock) never happens. Athens changes its clocks
at 03:00 or 04:00, never at 23:00 or 07:00, so neither boundary is ambiguous or skipped.
On 25/10/2026 the night is nine hours long and on 28/03/2027 seven; the tests pin both
(`packages/py-common/tests/test_staleness.py`). Naive datetimes are still refused.

## Consequences
- At night the map, the summary, `?status=available`, the live status and the network
  page show the EVSEs of operators quiet since before 21:00 as `UNKNOWN`. On 25/12 at
  02:36 that would have been 461 AVAILABLE EVSEs and 340 stations. The station page's
  «χωρίς πρόσφατη ενημέρωση» copy, which says «εδώ και πάνω από δύο ώρες», stays true:
  after 23:00 such an operator has been quiet for more than two hours.
- Nothing changes at 23:00. Without a row changing, `effective_status` now changes in two
  cases: at 07:00, and by day once an operator passes two quiet hours. ADR 0015's summary
  cache can trail N1 by up to a minute at those times, and ADR 0017's `/v1/status` ETag
  changes then. Both ADRs are amended to say so.
- At 07:00 the day rule still hides operators that changed after 21:00 but not after
  05:00. On 24/12 that was 252 AVAILABLE EVSEs; 190 of them were PlugQ Roaming's, whose
  last change was at 04:24. Neither rule changes this. It belongs to the threshold review
  of N1.
- The rule stays per operator, as N1 says. It is one pure function, and its one consumer
  on the read path is `effective_status` (ADR 0012).
- The evidence compares the old and the new rule on two nights rebuilt from
  `status_events`. The check on the live API at a real night is still to come, in a later
  commit (`docs/evidence/f5-d2-night-stale/README.md`).
