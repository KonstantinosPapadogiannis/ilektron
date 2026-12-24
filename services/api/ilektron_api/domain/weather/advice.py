"""The temperature at a charge, its band and the advice (M19 stage 1, ADR 0029).

Stage 1 is qualitative: nothing here changes a charge time, a cost or a consumption.
The band limits are a product choice (``config/weather.yaml``), applied to the whole
degree the badge shows, and the advice is given as i18n keys, so the words live with the
rest of the UI's copy.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

Band = Literal["cold", "mild", "hot"]
Status = Literal["ok", "unavailable", "beyond_horizon"]

ADVICE: dict[Band, tuple[str, ...]] = {
    # Preconditioning: "if the model supports it", since Open EV Data does not say which
    # do (plan §6, point 26).
    "cold": (
        "weather.advice.cold.precondition",
        "weather.advice.cold.cabin",
        "weather.advice.cold.slower",
    ),
    # "slower" comes last in both bands: the badge states it, then lists the actions.
    "hot": ("weather.advice.hot.cabin", "weather.advice.hot.slower"),
    "mild": (),
}


@dataclass(frozen=True)
class Limits:
    cold_max_c: float
    hot_min_c: float
    horizon: timedelta
    max_gap: timedelta


@dataclass(frozen=True)
class Step:
    time: datetime
    temp_c: float


@dataclass(frozen=True)
class Forecast:
    updated_at: datetime
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Weather:
    status: Status
    temp_c: float | None = None
    at: datetime | None = None
    forecast_updated_at: datetime | None = None
    band: Band | None = None
    advice: tuple[str, ...] = ()


def shown_degrees(temp_c: float) -> int:
    """Whole degrees as the badge shows them: halves away from zero (``round`` goes to even)."""
    return int(Decimal(str(temp_c)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def band_of(temp_c: float, limits: Limits) -> Band:
    """The band of the degree the badge shows, so 34.5 °C, shown as 35 °C, reads as hot."""
    shown = shown_degrees(temp_c)
    if shown <= limits.cold_max_c:
        return "cold"
    if shown >= limits.hot_min_c:
        return "hot"
    return "mild"


def pick_step(steps: Sequence[Step], at: datetime, max_gap: timedelta) -> Step | None:
    """The step closest to ``at`` (the earlier on a tie), if it is within ``max_gap``."""
    best: Step | None = None
    for step in steps:
        if best is None or abs(step.time - at) < abs(best.time - at):
            best = step
    if best is None or abs(best.time - at) > max_gap:
        return None
    return best


def weather_at(forecast: Forecast | None, at: datetime, now: datetime, limits: Limits) -> Weather:
    if forecast is None:
        return Weather("unavailable")
    if at - now > limits.horizon:
        return Weather("beyond_horizon")
    step = pick_step(forecast.steps, at, limits.max_gap)
    if step is None:
        # Times before the first step are not asked (the charge is now or later), so a
        # miss is past the forecast's end.
        return Weather("beyond_horizon")
    band = band_of(step.temp_c, limits)
    return Weather(
        "ok",
        temp_c=step.temp_c,
        at=step.time,
        forecast_updated_at=forecast.updated_at,
        band=band,
        advice=ADVICE[band],
    )
