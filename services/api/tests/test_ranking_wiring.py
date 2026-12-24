"""The API's start-up wires the ranking (M2, ADR 0026): the roads come from the OSRM the
settings name, the assumptions from ``config/ranking.yaml``, and the HTTP client the roads
use is closed when the API stops."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from ilektron_api.main import create_app
from ilektron_api.ranking.roads import OsrmRouter
from ilektron_common.settings import Settings


def test_the_roads_default_to_the_osrm_compose_publishes() -> None:
    assert Settings(_env_file=None).osrm_url == "http://127.0.0.1:8714"  # type: ignore[call-arg]


async def test_the_api_routes_on_the_configured_osrm_and_closes_its_client(
    settings: Settings,
) -> None:
    app = create_app(settings.model_copy(update={"osrm_url": "http://osrm.test:5000/"}))

    async with app.router.lifespan_context(app):
        roads = app.state.road_router
        client = app.state.osrm_client
        assert isinstance(roads, OsrmRouter)
        assert roads.base_url == "http://osrm.test:5000"
        assert app.state.ranking_config.weights.vot_eur_h == Decimal(20)
        assert not client.is_closed

    assert client.is_closed


async def test_without_its_ranking_file_the_api_does_not_start(
    settings: Settings, tmp_path: Path
) -> None:
    app = create_app(settings.model_copy(update={"config_dir": tmp_path}))

    with pytest.raises(FileNotFoundError):
        async with app.router.lifespan_context(app):
            pass
