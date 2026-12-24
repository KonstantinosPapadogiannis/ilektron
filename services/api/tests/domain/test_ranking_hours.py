"""Whether a station is open for the whole charging window (features.md §M2, ADR 0026),
and its week as the slip shows it (Φ4-T4).

The shapes are the registry's own (OCPI ``opening_times``): 24/7, weekday periods with
``23:59`` as the end of the day, split days, exceptional closings and openings in UTC.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from ilektron_api.domain.ranking.hours import Period, WeeklyHours, opening_status, weekly_hours

ATHENS = ZoneInfo("Europe/Athens")
# Monday 21 December 2026; Athens is UTC+2 in winter.
MONDAY = datetime(2026, 12, 21, tzinfo=ATHENS)


def at(day: int, clock: str) -> datetime:
    """Local Athens time on day ``day`` of that week (0 = Monday), as UTC."""
    hours, minutes = (int(x) for x in clock.split(":"))
    local = MONDAY + timedelta(days=day, hours=hours, minutes=minutes)
    return local.astimezone(UTC)


def week(begin: str, end: str, days: range = range(1, 8)) -> dict[str, Any]:
    return {
        "twentyfourseven": False,
        "regular_hours": [{"weekday": d, "period_begin": begin, "period_end": end} for d in days],
        "exceptional_closings": [],
        "exceptional_openings": [],
    }


def test_no_hours_at_all_is_unknown() -> None:
    assert opening_status(None, "Europe/Athens", at(0, "10:00"), at(0, "11:00")) == "unknown"
    empty = {"twentyfourseven": False, "regular_hours": []}
    assert opening_status(empty, "Europe/Athens", at(0, "10:00"), at(0, "11:00")) == "unknown"


def test_always_open_unless_an_exceptional_closing_overlaps() -> None:
    hours: dict[str, Any] = {"twentyfourseven": True, "regular_hours": []}
    assert opening_status(hours, "Europe/Athens", at(3, "22:30"), at(3, "23:30")) == "open"
    # The registry's own closing for Christmas Eve, 23:00 to midnight in Athens.
    hours["exceptional_closings"] = [
        {"period_begin": "2026-12-24T21:00:00.263000Z", "period_end": "2026-12-24T22:00:00.263000Z"}
    ]
    assert opening_status(hours, "Europe/Athens", at(3, "22:30"), at(3, "23:30")) == "closed"
    assert opening_status(hours, "Europe/Athens", at(3, "21:00"), at(3, "22:30")) == "open"


def test_the_window_must_fit_inside_the_days_hours() -> None:
    hours = week("08:00", "21:00", range(1, 6))
    assert opening_status(hours, "Europe/Athens", at(0, "08:00"), at(0, "21:00")) == "open"
    assert opening_status(hours, "Europe/Athens", at(0, "20:30"), at(0, "21:30")) == "closed"
    assert opening_status(hours, "Europe/Athens", at(0, "07:30"), at(0, "08:30")) == "closed"
    assert opening_status(hours, "Europe/Athens", at(5, "10:00"), at(5, "11:00")) == "closed"


def test_the_hours_are_local_to_the_station() -> None:
    hours = week("08:00", "21:00")
    # 06:30-07:00 UTC is 08:30-09:00 in Athens and in Sofia (same rules), 07:30 in Lisbon.
    start = datetime(2026, 12, 21, 6, 30, tzinfo=UTC)
    end = start + timedelta(minutes=30)
    assert opening_status(hours, "Europe/Athens", start, end) == "open"
    assert opening_status(hours, "Europe/Sofia", start, end) == "open"
    assert opening_status(hours, "Europe/Lisbon", start, end) == "closed"


def test_a_missing_or_unknown_zone_means_athens() -> None:
    hours = week("08:00", "21:00")
    start = datetime(2026, 12, 21, 6, 30, tzinfo=UTC)
    end = start + timedelta(minutes=30)
    assert opening_status(hours, None, start, end) == "open"
    assert opening_status(hours, "Mars/Olympus_Mons", start, end) == "open"


@pytest.mark.parametrize("end_of_day", ["23:59", "24:00"])
def test_the_end_of_one_day_meets_the_start_of_the_next(end_of_day: str) -> None:
    hours = week("00:00", end_of_day)
    assert opening_status(hours, "Europe/Athens", at(0, "23:30"), at(1, "00:30")) == "open"


def test_a_split_day_is_closed_between_its_periods() -> None:
    hours = week("08:00", "14:00", range(1, 6))
    hours["regular_hours"] += [
        {"weekday": d, "period_begin": "17:00", "period_end": "21:00"} for d in range(1, 6)
    ]
    assert opening_status(hours, "Europe/Athens", at(1, "13:00"), at(1, "15:00")) == "closed"
    assert opening_status(hours, "Europe/Athens", at(1, "17:30"), at(1, "18:00")) == "open"


def test_a_period_that_begins_where_it_ends_is_unknown_that_day() -> None:
    # Read both ways in the registry: closed (a butcher's Sunday), all day (a hotel).
    hours = week("07:30", "21:30", range(1, 7))
    hours["regular_hours"].append({"weekday": 7, "period_begin": "00:00", "period_end": "00:00"})
    assert opening_status(hours, "Europe/Athens", at(6, "10:00"), at(6, "11:00")) == "unknown"
    assert opening_status(hours, "Europe/Athens", at(0, "10:00"), at(0, "11:00")) == "open"
    assert opening_status(hours, "Europe/Athens", at(0, "22:00"), at(0, "23:00")) == "closed"


def test_a_window_surely_closed_in_part_is_closed_even_next_to_an_unknown_day() -> None:
    hours = week("07:30", "20:30", range(1, 7))
    hours["regular_hours"].append({"weekday": 7, "period_begin": "00:00", "period_end": "00:00"})
    # Saturday 20:30 to midnight is closed; Sunday is unknown.
    assert opening_status(hours, "Europe/Athens", at(5, "20:00"), at(6, "01:00")) == "closed"
    assert opening_status(hours, "Europe/Athens", at(5, "20:00"), at(5, "20:30")) == "open"


def test_an_exceptional_opening_adds_time() -> None:
    hours = week("08:00", "21:00", range(1, 6))
    hours["exceptional_openings"] = [
        {"period_begin": "2026-12-26T08:00:00Z", "period_end": "2026-12-26T10:00:00Z"}
    ]
    assert opening_status(hours, "Europe/Athens", at(5, "10:30"), at(5, "11:30")) == "open"
    assert opening_status(hours, "Europe/Athens", at(5, "11:30"), at(5, "12:30")) == "closed"


def test_a_window_must_end_after_it_starts() -> None:
    hours = week("08:00", "21:00")
    with pytest.raises(ValueError, match="end"):
        opening_status(hours, "Europe/Athens", at(0, "11:00"), at(0, "10:00"))
    with pytest.raises(ValueError, match="end"):
        opening_status(hours, "Europe/Athens", at(0, "11:00"), at(0, "11:00"))


# --- the week as the slip shows it ------------------------------------------------------

ALWAYS = WeeklyHours(always=True, regular=())


def test_a_week_without_regular_hours_is_unknown() -> None:
    assert weekly_hours(None) is None
    assert weekly_hours({"twentyfourseven": False, "regular_hours": []}) is None
    # Exceptional openings are dates, not a week.
    only_dates = {
        "twentyfourseven": False,
        "exceptional_openings": [
            {"period_begin": "2026-12-26T08:00:00Z", "period_end": "2026-12-26T10:00:00Z"}
        ],
    }
    assert weekly_hours(only_dates) is None


def test_a_station_open_all_week_is_always_open_whatever_its_exceptions() -> None:
    closing = {"period_begin": "2026-12-24T21:00:00Z", "period_end": "2026-12-24T22:00:00Z"}
    assert weekly_hours({"twentyfourseven": True}) == ALWAYS
    assert weekly_hours({"twentyfourseven": True, "exceptional_closings": [closing]}) == ALWAYS


@pytest.mark.parametrize("end_of_day", ["23:59", "24:00"])
def test_every_day_from_midnight_to_its_end_is_always_open(end_of_day: str) -> None:
    # 300 of the 932 visible locations with regular hours (24/12/2026).
    assert weekly_hours(week("00:00", end_of_day)) == ALWAYS


def test_periods_that_cover_the_week_between_them_are_always_open() -> None:
    hours = week("08:00", "02:00")  # each night runs into the next day, Sunday's into Monday
    hours["regular_hours"] += [
        {"weekday": d, "period_begin": "02:00", "period_end": "08:00"} for d in range(1, 8)
    ]
    assert weekly_hours(hours) == ALWAYS


def test_a_week_with_a_gap_lists_its_periods_by_day_and_time() -> None:
    hours = {
        "twentyfourseven": False,
        "regular_hours": [
            {"weekday": 6, "period_begin": "08:00", "period_end": "20:00"},
            {"weekday": 1, "period_begin": "17:00", "period_end": "21:00"},
            {"weekday": 1, "period_begin": "08:00", "period_end": "14:00"},
        ],
    }
    assert weekly_hours(hours) == WeeklyHours(
        always=False,
        regular=(
            Period(weekday=1, begin="08:00", end="14:00"),
            Period(weekday=1, begin="17:00", end="21:00"),
            Period(weekday=6, begin="08:00", end="20:00"),
        ),
    )


def test_six_whole_days_are_not_always_open() -> None:
    assert weekly_hours(week("00:00", "23:59", range(1, 7))) == WeeklyHours(
        always=False, regular=tuple(Period(d, "00:00", "23:59") for d in range(1, 7))
    )


def test_a_night_past_midnight_keeps_its_own_end() -> None:
    hours = week("18:00", "02:00", range(5, 7))
    assert weekly_hours(hours) == WeeklyHours(
        always=False, regular=(Period(5, "18:00", "02:00"), Period(6, "18:00", "02:00"))
    )


@pytest.mark.parametrize(
    "period",
    [
        # Read both ways in the registry (22 periods at 4 locations): closed, or all day.
        {"weekday": 7, "period_begin": "00:00", "period_end": "00:00"},
        {"weekday": 7, "period_begin": "8:00", "period_end": "21:00"},
        {"weekday": 7, "period_begin": "08:00", "period_end": "25:00"},
        {"weekday": 7, "period_begin": "08:00"},
        {"weekday": 8, "period_begin": "08:00", "period_end": "21:00"},
        {"weekday": "7", "period_begin": "08:00", "period_end": "21:00"},
        "Sundays 08:00-21:00",
    ],
    ids=["begins-where-it-ends", "short-hour", "hour-25", "no-end", "weekday-8",
         "weekday-text", "not-a-period"],
)  # fmt: skip
def test_a_week_with_a_period_it_cannot_read_is_unknown(period: object) -> None:
    hours = week("08:00", "21:00", range(1, 7))
    hours["regular_hours"].append(period)
    assert weekly_hours(hours) is None
