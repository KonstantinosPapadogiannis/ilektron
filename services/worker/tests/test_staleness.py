"""The N1 stale rule, pure function: no network, no database."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from ilektron_worker.collector.staleness import STALE_AFTER, is_stale

ATHENS = ZoneInfo("Europe/Athens")


def _at(hour: int, minute: int = 0) -> datetime:
    """A moment on an arbitrary weekday, in Athens local time."""
    return datetime(2026, 12, 17, hour, minute, tzinfo=ATHENS)


def test_fresh_change_inside_the_day_is_not_stale() -> None:
    last_change = _at(10, 0)
    now = last_change + timedelta(hours=1, minutes=59)
    assert is_stale(last_change, now) is False


def test_over_two_hours_inside_the_day_is_stale() -> None:
    last_change = _at(10, 0)
    now = last_change + STALE_AFTER + timedelta(seconds=1)
    assert is_stale(last_change, now) is True


def test_exactly_two_hours_is_not_yet_stale() -> None:
    last_change = _at(10, 0)
    now = last_change + STALE_AFTER
    assert is_stale(last_change, now) is False


def test_no_change_ever_is_stale_during_the_day() -> None:
    assert is_stale(None, _at(12, 0)) is True


def test_outside_the_day_window_a_quiet_operator_is_not_stale() -> None:
    # Quiet since before 07:00 and it is now 05:00: outside the window, never flagged.
    last_change = _at(1, 0)
    now = _at(5, 0)
    assert is_stale(last_change, now) is False


def test_no_change_ever_outside_the_window_is_not_stale() -> None:
    assert is_stale(None, _at(23, 30)) is False


def test_a_gap_that_started_before_the_window_still_counts_once_inside_it() -> None:
    # Last change at 05:30 (before the window). By 08:00 the real gap is 2h30, and
    # 08:00 is inside 07:00-23:00, so it is stale even though the window itself only
    # opened half an hour earlier.
    last_change = _at(5, 30)
    now = _at(8, 0)
    assert is_stale(last_change, now) is True


def test_the_window_boundaries_are_inclusive() -> None:
    # A change 3h before the window opens: the gap is already over 2h, but outside
    # the window it is never flagged; at the window's own edges it is checked.
    last_change = _at(4, 0)
    assert is_stale(last_change, _at(6, 59)) is False
    assert is_stale(last_change, _at(7, 0)) is True
    assert is_stale(last_change, _at(23, 0)) is True


def test_naive_datetimes_are_rejected() -> None:
    import pytest

    with pytest.raises(ValueError, match="aware"):
        is_stale(datetime(2026, 12, 17, 10, 0), datetime(2026, 12, 17, 12, 1))  # noqa: DTZ001
