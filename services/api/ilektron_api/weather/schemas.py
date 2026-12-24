"""The ``weather`` field of the plan and the fit (M19 stage 1, ADR 0029)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class WeatherSourceOut(BaseModel):
    name: str
    attribution: str = Field(description="Shown next to the temperature (CC BY 4.0).")
    license_url: str


class WeatherOut(BaseModel):
    """The forecast where and when the planner charges. It changes no time or cost."""

    status: Literal["ok", "unavailable", "beyond_horizon"] = Field(
        description="unavailable: MET gave no current forecast; beyond_horizon: the charge"
        " is past the forecast's reach. Both carry no figures."
    )
    temp_c: float | None = Field(description="Air temperature, °C.")
    at: datetime | None = Field(description="The forecast step used: the closest to the charge.")
    forecast_updated_at: datetime | None = Field(description="When MET issued the forecast.")
    band: Literal["cold", "mild", "hot"] | None = Field(
        description="The band of temp_c in whole degrees, halves away from zero, as shown."
    )
    advice: list[str] = Field(description="i18n keys, in order.")
    limits_status: Literal["pending", "approved"] = Field(
        description="Whether the band limits are approved yet (config/weather.yaml)."
    )
    source: WeatherSourceOut
