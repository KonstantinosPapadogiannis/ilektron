"""Bands, advice and the forecast step (M19 stage 1, ADR 0029)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ilektron_api.domain.weather.advice import (
    ADVICE,
    Forecast,
    Limits,
    Step,
    band_of,
    pick_step,
    weather_at,
)

LIMITS = Limits(cold_max_c=5, hot_min_c=35, horizon=timedelta(days=9), max_gap=timedelta(hours=3))
NOW = datetime(2026, 12, 24, 17, 30, tzinfo=UTC)


def _hourly(start: datetime, hours: int, temp: float = 10.0) -> list[Step]:
    return [Step(start + timedelta(hours=h), temp + h) for h in range(hours)]


@pytest.mark.parametrize(
    ("temp", "band"),
    [
        (-3.0, "cold"),
        (5.0, "cold"),
        (5.4, "cold"),  # shown as 5 °C
        (5.5, "mild"),  # shown as 6 °C
        (20.0, "mild"),
        (34.4, "mild"),  # shown as 34 °C
        (34.5, "hot"),  # shown as 35 °C: halves go away from zero, not to the even 34
        (35.0, "hot"),
        (41.0, "hot"),
    ],
)
def test_band_limits_are_inclusive_on_the_shown_degree(temp: float, band: str) -> None:
    assert band_of(temp, LIMITS) == band


def test_a_negative_half_rounds_away_from_zero() -> None:
    limits = Limits(cold_max_c=-3, hot_min_c=35, horizon=LIMITS.horizon, max_gap=LIMITS.max_gap)
    assert band_of(-2.5, limits) == "cold"  # shown as -3 °C, not -2 °C
    assert band_of(-2.4, limits) == "mild"


def test_advice_keys_per_band() -> None:
    assert ADVICE["cold"] == (
        "weather.advice.cold.precondition",
        "weather.advice.cold.cabin",
        "weather.advice.cold.slower",
    )
    assert ADVICE["hot"] == ("weather.advice.hot.cabin", "weather.advice.hot.slower")
    assert ADVICE["mild"] == ()


def test_pick_step_takes_the_closest() -> None:
    steps = _hourly(datetime(2026, 12, 24, 17, tzinfo=UTC), 5)
    at = datetime(2026, 12, 24, 19, 29, tzinfo=UTC)
    assert pick_step(steps, at, LIMITS.max_gap) == steps[2]
    at = datetime(2026, 12, 24, 19, 31, tzinfo=UTC)
    assert pick_step(steps, at, LIMITS.max_gap) == steps[3]


def test_pick_step_on_a_tie_takes_the_earlier() -> None:
    steps = _hourly(datetime(2026, 12, 24, 17, tzinfo=UTC), 2)
    at = datetime(2026, 12, 24, 17, 30, tzinfo=UTC)
    assert pick_step(steps, at, LIMITS.max_gap) == steps[0]


def test_pick_step_none_when_too_far_from_any_step() -> None:
    six_hourly = [Step(datetime(2026, 12, 30, h, tzinfo=UTC), 10.0) for h in (0, 6, 12, 18)]
    assert pick_step(six_hourly, datetime(2026, 12, 30, 3, tzinfo=UTC), LIMITS.max_gap)
    late = datetime(2026, 12, 30, 21, 1, tzinfo=UTC)
    assert pick_step(six_hourly, late, LIMITS.max_gap) is None
    assert pick_step([], NOW, LIMITS.max_gap) is None


def _forecast(temp: float) -> Forecast:
    return Forecast(
        updated_at=datetime(2026, 12, 24, 17, 14, 58, tzinfo=UTC),
        steps=tuple(_hourly(datetime(2026, 12, 24, 17, tzinfo=UTC), 48, temp)),
    )


def test_weather_at_reads_the_step_and_bands_it() -> None:
    w = weather_at(_forecast(2.0), NOW + timedelta(minutes=20), NOW, LIMITS)
    assert w.status == "ok"
    assert w.temp_c == 3.0  # the 18:00 step: 2 + 1
    assert w.at == datetime(2026, 12, 24, 18, tzinfo=UTC)
    assert w.forecast_updated_at == datetime(2026, 12, 24, 17, 14, 58, tzinfo=UTC)
    assert w.band == "cold"
    assert w.advice == ADVICE["cold"]


def test_weather_keeps_the_reading_and_bands_the_shown_degree() -> None:
    w = weather_at(_forecast(4.4), NOW + timedelta(minutes=20), NOW, LIMITS)
    assert w.temp_c == pytest.approx(5.4)  # the 18:00 step, as MET gives it
    assert w.band == "cold"  # shown as 5 °C, at the limit


def test_weather_beyond_the_horizon_is_nothing() -> None:
    w = weather_at(_forecast(20.0), NOW + timedelta(days=9, minutes=1), NOW, LIMITS)
    assert w.status == "beyond_horizon"
    assert (w.temp_c, w.at, w.band, w.advice) == (None, None, None, ())


def test_weather_past_the_last_step_is_beyond_the_horizon() -> None:
    w = weather_at(_forecast(20.0), NOW + timedelta(days=3), NOW, LIMITS)
    assert w.status == "beyond_horizon"


def test_no_forecast_is_unavailable() -> None:
    w = weather_at(None, NOW, NOW, LIMITS)
    assert w.status == "unavailable"
    assert w.temp_c is None
