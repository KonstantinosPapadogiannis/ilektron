"""The N1 stale rule, pure function: no network, no database."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from ilektron_common.staleness import STALE_AFTER, is_stale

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


def test_no_change_ever_is_stale_at_night_too() -> None:
    assert is_stale(None, _at(23, 30)) is True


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


# ---- the night rule (ADR 0031): the night does not count as silence, nor clear it ----


def _utc(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


@pytest.mark.parametrize(
    "now", [_at(22, 59), _at(23, 0), _at(23, 1)], ids=["22:59", "23:00", "23:01"]
)
def test_an_operator_quiet_since_20_30_stays_stale_across_23_00(now: datetime) -> None:
    assert is_stale(_at(20, 30), now) is True


@pytest.mark.parametrize("now", [_at(23, 0), _at(23, 1)], ids=["23:00", "23:01"])
def test_the_rule_is_continuous_at_23_00(now: datetime) -> None:
    # Both sides ask the same question at 23:00: has the operator changed since 21:00?
    assert is_stale(_at(20, 59), now) is True
    assert is_stale(_at(21, 0), now) is False


def test_a_change_during_the_night_unmasks_the_operator() -> None:
    assert is_stale(_at(1, 0), _at(2, 0)) is False


def test_at_night_the_threshold_is_21_00_of_the_evening_before() -> None:
    now = _at(2, 0)  # 17/12; the most recent 23:00 was on 16/12
    assert is_stale(datetime(2026, 12, 16, 20, 59, tzinfo=ATHENS), now) is True
    assert is_stale(datetime(2026, 12, 16, 21, 0, tzinfo=ATHENS), now) is False


def test_no_change_ever_is_still_stale_after_midnight() -> None:
    assert is_stale(None, _at(3, 0)) is True


def test_at_07_00_the_day_rule_takes_over_again() -> None:
    last_change = datetime(2026, 12, 16, 22, 0, tzinfo=ATHENS)
    assert is_stale(last_change, _at(6, 59)) is False
    assert is_stale(last_change, _at(7, 0)) is True


@pytest.mark.parametrize(
    ("last_change", "before_seven", "at_seven"),
    [
        # 25/10/2026: EEST ends at 04:00, so the morning is EET (UTC+2); 22:00 EEST = 19:00Z.
        (_utc(2026, 10, 24, 19), _utc(2026, 10, 25, 4, 59), _utc(2026, 10, 25, 5)),
        # 28/3/2027: EEST starts at 03:00, so the morning is EEST (UTC+3); 22:00 EET = 20:00Z.
        (_utc(2027, 3, 27, 20), _utc(2027, 3, 28, 3, 59), _utc(2027, 3, 28, 4)),
    ],
    ids=["2026-10-25-eet", "2027-03-28-eest"],
)
def test_07_00_follows_the_clock_change(
    last_change: datetime, before_seven: datetime, at_seven: datetime
) -> None:
    assert is_stale(last_change, before_seven) is False
    assert is_stale(last_change, at_seven) is True


@pytest.mark.parametrize(
    ("threshold", "now"),
    [
        # 21:00 EEST on 24/10 = 18:00Z; asked before and after the clocks go back.
        (_utc(2026, 10, 24, 18), _utc(2026, 10, 24, 23, 30)),  # 02:30 EEST
        (_utc(2026, 10, 24, 18), _utc(2026, 10, 25, 4, 30)),  # 06:30 EET
        # 21:00 EET on 27/3 = 19:00Z; asked before and after the clocks go forward.
        (_utc(2027, 3, 27, 19), _utc(2027, 3, 28, 0, 30)),  # 02:30 EET
        (_utc(2027, 3, 27, 19), _utc(2027, 3, 28, 3, 30)),  # 06:30 EEST
    ],
    ids=["2026-10-25-02:30", "2026-10-25-06:30", "2027-03-28-02:30", "2027-03-28-06:30"],
)
def test_the_night_threshold_on_the_nights_the_clocks_change(
    threshold: datetime, now: datetime
) -> None:
    assert is_stale(threshold - timedelta(minutes=1), now) is True
    assert is_stale(threshold, now) is False


def test_naive_datetimes_are_rejected() -> None:
    with pytest.raises(ValueError, match="aware"):
        is_stale(datetime(2026, 12, 17, 10, 0), datetime(2026, 12, 17, 12, 1))  # noqa: DTZ001
