"""``config/weather.yaml`` (M19, ADR 0029), checked strictly at start-up."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field, model_validator

from ilektron_api.domain.weather.advice import Limits
from ilektron_api.ranking.config import HttpsUrl, Text, _Strict


class WeatherSource(_Strict):
    name: Text
    endpoint: HttpsUrl
    license_url: HttpsUrl
    attribution: Text


class WeatherConfig(_Strict):
    cold_max_c: float = Field(ge=-30, le=20)
    hot_min_c: float = Field(ge=20, le=50)
    limits_status: Literal["pending", "approved"]
    source: WeatherSource
    min_interval_hours: int = Field(ge=3, le=24)  # never under the terms' 3 hours
    horizon_days: int = Field(ge=1, le=9)
    max_step_gap_hours: int = Field(ge=1, le=6)
    timeout_s: float = Field(gt=0, le=10)

    @model_validator(mode="after")
    def _ordered(self) -> WeatherConfig:
        if self.cold_max_c >= self.hot_min_c:
            raise ValueError("cold_max_c must be below hot_min_c")
        return self

    def limits(self) -> Limits:
        return Limits(
            cold_max_c=self.cold_max_c,
            hot_min_c=self.hot_min_c,
            horizon=timedelta(days=self.horizon_days),
            max_gap=timedelta(hours=self.max_step_gap_hours),
        )


def load_weather_config(path: Path) -> WeatherConfig:
    doc: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    return WeatherConfig.model_validate(doc)
