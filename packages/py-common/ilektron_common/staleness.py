"""The N1 stale rule (plan, decision N1; the night, ADR 0031): a pure function, no I/O.

An operator's EVSEs show "no recent update" instead of their real status once no EVSE
of that operator has changed for more than two hours. The night does not count as
silence, but it does not clear a silence that was already there either:

- by day, 07:00-23:00 Europe/Athens with both edges included, the operator is stale if
  it never changed or its last change is more than two hours before ``now``;
- by night, after 23:00 and before 07:00, it is stale if it never changed or its last
  change is before 21:00, two hours before the most recent 23:00.

Both sides ask the same question at 23:00, a change during the night unmasks the
operator until 07:00, and at 07:00 the day rule takes over again. Thresholds are to be
revisited after 24h of live collection (plan, decision N1).
"""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

ATHENS = ZoneInfo("Europe/Athens")
WINDOW_START = time(7, 0)
WINDOW_END = time(23, 0)
STALE_AFTER = timedelta(hours=2)


def is_stale(last_change_at: datetime | None, now: datetime) -> bool:
    """Whether an operator's EVSEs should show "no recent update" at ``now``.

    ``last_change_at`` is the last time any EVSE of the operator changed status, or
    ``None`` if it never has. Both arguments must be timezone-aware.

    Inside 07:00-23:00 Athens time (edges included) the operator is stale once
    ``now - last_change_at`` exceeds two hours. Outside it the threshold stays where it
    was at the most recent 23:00 Athens (the same day after 23:00, the day before
    before 07:00): stale if ``last_change_at`` is before that 23:00 minus two hours.
    Every subtraction is done in UTC, so the clock changes (03:00/04:00 local) do not
    move it; 23:00 itself is never ambiguous in Athens.
    """
    if now.tzinfo is None or (last_change_at is not None and last_change_at.tzinfo is None):
        raise ValueError("is_stale needs aware datetimes")

    if last_change_at is None:
        return True

    now_utc = now.astimezone(UTC)
    last_change_utc = last_change_at.astimezone(UTC)
    # .time(), not .timetz(): a time carrying a ZoneInfo compares as naive, a fixed
    # offset would not; the comparison is meant to be on the local wall clock.
    local_now = now.astimezone(ATHENS)
    if WINDOW_START <= local_now.time() <= WINDOW_END:
        return now_utc - last_change_utc > STALE_AFTER

    night_of = local_now.date()
    if local_now.time() < WINDOW_START:
        night_of -= timedelta(days=1)
    last_window_end = datetime.combine(night_of, WINDOW_END, tzinfo=ATHENS).astimezone(UTC)
    return last_change_utc < last_window_end - STALE_AFTER
