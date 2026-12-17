"""The N1 stale rule (plan, decision N1): a pure function, no I/O.

An operator's EVSEs show "no recent update" instead of their real status once no EVSE
of that operator has changed for more than two hours, but only while it is checked
during the 07:00-23:00 window (Europe/Athens) -- outside it a quiet night is normal and
never flagged. The gap itself is measured on real elapsed time, so a silence that began
before 07:00 still counts once ``now`` is inside the window. Thresholds are to be
revisited after 24h of live collection (plan, decision N1).
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

ATHENS = ZoneInfo("Europe/Athens")
WINDOW_START = time(7, 0)
WINDOW_END = time(23, 0)
STALE_AFTER = timedelta(hours=2)


def is_stale(last_change_at: datetime | None, now: datetime) -> bool:
    """Whether an operator's EVSEs should show "no recent update" at ``now``.

    ``last_change_at`` is the last time any EVSE of the operator changed status, or
    ``None`` if it never has. Both arguments must be timezone-aware.
    """
    if now.tzinfo is None or (last_change_at is not None and last_change_at.tzinfo is None):
        raise ValueError("is_stale needs aware datetimes")

    local_now = now.astimezone(ATHENS).timetz()
    if not (WINDOW_START <= local_now <= WINDOW_END):
        return False

    if last_change_at is None:
        return True

    return now - last_change_at > STALE_AFTER
