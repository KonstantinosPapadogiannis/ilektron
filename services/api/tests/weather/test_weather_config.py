"""The shipped ``config/weather.yaml`` (M19, ADR 0029)."""

from __future__ import annotations

from pathlib import Path

from ilektron_api.weather.config import load_weather_config

REPO_FILE = Path(__file__).resolve().parents[4] / "config" / "weather.yaml"


def test_the_repo_file_holds_the_limits_approved_on_2026_12_24() -> None:
    config = load_weather_config(REPO_FILE)

    assert (config.cold_max_c, config.hot_min_c) == (5, 35)
    assert config.limits_status == "approved"
    assert config.source.name == "MET Norway"
    assert config.source.license_url == "https://api.met.no/doc/License"
