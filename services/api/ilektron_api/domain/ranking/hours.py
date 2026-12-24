"""Whether a station is open for a whole charging window (features.md §M2, ADR 0026).

The registry's ``opening_times`` are OCPI's: ``twentyfourseven``, ``regular_hours`` per
ISO weekday in the station's local time, ``exceptional_closings`` and
``exceptional_openings`` in UTC. ``23:59`` (and OCPI's ``24:00``) is the end of the day,
so one day's last period meets the next day's first. A period that begins where it ends
is read both ways in the registry (a butcher's closed Sunday, a hotel's whole day), so
that day is unknown; so is a station with no hours at all. The ranking keeps unknown
stations and says so; it drops closed ones.

The slip shows a station's week (Φ4-T4): always open, its periods, or nothing when the
week cannot be read, since a day left out of a list of hours reads as a closed day.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

OpeningStatus = Literal["open", "closed", "unknown"]
DEFAULT_ZONE = "Europe/Athens"
_DAY = 24 * 60
_WEEK = 7 * _DAY

Span = tuple[datetime, datetime]


@dataclass(frozen=True, order=True)
class Period:
    """One opening period as the registry gives it: an ISO weekday (1 is Monday) and
    local ``HH:MM`` times; an end before the begin runs past midnight."""

    weekday: int
    begin: str
    end: str


@dataclass(frozen=True)
class WeeklyHours:
    """A station's week: ``always`` when it is open every minute of it, its periods
    otherwise."""

    always: bool
    regular: tuple[Period, ...]


def zone_of(name: str | None) -> ZoneInfo:
    """The station's own zone; Europe/Athens when it names none, or one we do not know."""
    try:
        return ZoneInfo(name or DEFAULT_ZONE)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo(DEFAULT_ZONE)


def _minutes(clock: object) -> int | None:
    """Minutes after midnight for ``HH:MM``; ``23:59`` and ``24:00`` end the day."""
    if not isinstance(clock, str) or len(clock) != 5 or clock[2] != ":":
        return None
    try:
        hours, minutes = int(clock[:2]), int(clock[3:])
    except ValueError:
        return None
    if (hours, minutes) in ((23, 59), (24, 0)):
        return _DAY
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        return None
    return hours * 60 + minutes


def _span(period: object) -> Span | None:
    """An exceptional period's UTC instants; None when unreadable."""
    if not isinstance(period, Mapping):
        return None
    try:
        begin = datetime.fromisoformat(period["period_begin"])
        end = datetime.fromisoformat(period["period_end"])
    except (KeyError, TypeError, ValueError):
        return None
    if begin.tzinfo is None or end.tzinfo is None or end <= begin:
        return None
    return begin, end


def _gaps(spans: Iterable[Span], start: datetime, end: datetime) -> list[Span]:
    """The parts of ``start`` to ``end`` that no span covers."""
    gaps: list[Span] = []
    cursor = start
    for begin, finish in sorted(spans):
        if finish <= cursor:
            continue
        if begin > cursor:
            gaps.append((cursor, min(begin, end)))
        cursor = finish
        if cursor >= end:
            break
    if cursor < end:
        gaps.append((cursor, end))
    return [(b, e) for b, e in gaps if b < e]


def opening_status(
    opening_times: Mapping[str, Any] | None,
    time_zone: str | None,
    start: datetime,
    end: datetime,
) -> OpeningStatus:
    """``open`` when the station is open from ``start`` to ``end`` (aware datetimes),
    ``closed`` when part of that is surely shut, ``unknown`` when the hours cannot say."""
    if end <= start:
        raise ValueError("the window must end after it starts")
    if opening_times is None:
        return "unknown"
    for closing in opening_times.get("exceptional_closings") or ():
        span = _span(closing)
        if span is not None and span[0] < end and start < span[1]:
            return "closed"
    if opening_times.get("twentyfourseven"):
        return "open"
    regular = opening_times.get("regular_hours") or []
    spans = [s for s in map(_span, opening_times.get("exceptional_openings") or ()) if s]
    if not regular and not spans:
        return "unknown"
    zone = zone_of(time_zone)
    unclear: list[Span] = []
    day = start.astimezone(zone).date() - timedelta(days=1)  # a period may run past midnight
    while day <= end.astimezone(zone).date():
        midnight = datetime(day.year, day.month, day.day, tzinfo=zone)
        for period in regular:
            if not isinstance(period, Mapping) or period.get("weekday") != day.isoweekday():
                continue
            begin = _minutes(period.get("period_begin"))
            finish = _minutes(period.get("period_end"))
            if begin is None or finish is None or begin == finish:
                unclear.append((midnight, midnight + timedelta(days=1)))
                continue
            if finish < begin:
                finish += _DAY
            opens, closes = timedelta(minutes=begin), timedelta(minutes=finish)
            spans.append((midnight + opens, midnight + closes))
        day += timedelta(days=1)
    gaps = _gaps(spans, start, end)
    if not gaps:
        return "open"
    if any(_gaps(unclear, b, e) for b, e in gaps):
        return "closed"
    return "unknown"


def _period(raw: object) -> tuple[Period, tuple[int, int]] | None:
    """The period and the minutes of the week it covers; None when unreadable."""
    if not isinstance(raw, Mapping):
        return None
    weekday, begin, end = raw.get("weekday"), raw.get("period_begin"), raw.get("period_end")
    if isinstance(weekday, bool) or not isinstance(weekday, int) or not 1 <= weekday <= 7:
        return None
    if not isinstance(begin, str) or not isinstance(end, str):
        return None
    opens, closes = _minutes(begin), _minutes(end)
    if opens is None or closes is None or opens == closes:
        return None
    if closes < opens:
        closes += _DAY
    start = (weekday - 1) * _DAY
    return Period(weekday, begin, end), (start + opens, start + closes)


def _covers_week(spans: Iterable[tuple[int, int]]) -> bool:
    """Whether the spans, in minutes from Monday 00:00, cover the whole week; Sunday's
    night runs into Monday."""
    pieces: list[tuple[int, int]] = []
    for begin, end in spans:
        if end > _WEEK:
            pieces += [(begin, _WEEK), (0, end - _WEEK)]
        else:
            pieces.append((begin, end))
    cursor = 0
    for begin, end in sorted(pieces):
        if begin > cursor:
            return False
        cursor = max(cursor, end)
    return cursor >= _WEEK


def weekly_hours(opening_times: Mapping[str, Any] | None) -> WeeklyHours | None:
    """The station's week; None without regular hours, or with a period it cannot read."""
    if opening_times is None:
        return None
    if opening_times.get("twentyfourseven"):
        return WeeklyHours(always=True, regular=())
    periods: set[Period] = set()
    spans: list[tuple[int, int]] = []
    for raw in opening_times.get("regular_hours") or ():
        read = _period(raw)
        if read is None:
            return None
        periods.add(read[0])
        spans.append(read[1])
    if not periods:
        return None
    if _covers_week(spans):
        return WeeklyHours(always=True, regular=())
    return WeeklyHours(always=False, regular=tuple(sorted(periods)))
