"""The weather of one charge: a forecast from the cache, read at the charge's time."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from fastapi import Request

from ilektron_api.domain.weather.advice import Forecast, Weather, weather_at
from ilektron_api.weather.config import WeatherConfig
from ilektron_api.weather.schemas import WeatherOut, WeatherSourceOut


class Forecasts(Protocol):
    async def forecast(self, lat: float, lon: float, now: datetime) -> Forecast | None: ...


class NoForecasts:
    """Tests (env ``test``): always unavailable, and no request leaves the machine."""

    async def forecast(self, lat: float, lon: float, now: datetime) -> Forecast | None:
        return None


class WeatherService:
    def __init__(self, forecasts: Forecasts, config: WeatherConfig) -> None:
        self._forecasts = forecasts
        self._config = config
        self._limits = config.limits()

    async def at(self, lat: float, lon: float, when: datetime, now: datetime) -> WeatherOut:
        if when - now > self._limits.horizon:  # nothing is asked of MET then
            return self._out(Weather("beyond_horizon"))
        forecast = await self._forecasts.forecast(lat, lon, now)
        return self._out(weather_at(forecast, when, now, self._limits))

    def _out(self, w: Weather) -> WeatherOut:
        source = self._config.source
        return WeatherOut(
            status=w.status,
            temp_c=w.temp_c,
            at=w.at,
            forecast_updated_at=w.forecast_updated_at,
            band=w.band,
            advice=list(w.advice),
            limits_status=self._config.limits_status,
            source=WeatherSourceOut(
                name=source.name, attribution=source.attribution, license_url=source.license_url
            ),
        )


def get_weather(request: Request) -> WeatherService:
    service: WeatherService = request.app.state.weather
    return service
