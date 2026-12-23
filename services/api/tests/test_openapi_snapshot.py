from __future__ import annotations

from pathlib import Path

from ilektron_api.main import create_app
from ilektron_api.openapi_export import openapi_json
from ilektron_common.settings import Settings

SNAPSHOT = Path(__file__).resolve().parents[3] / "apps/web/src/lib/api/openapi.json"


def test_committed_openapi_matches_the_app(settings: Settings) -> None:
    # The web client's types are generated from this file; if it is stale they are too.
    assert SNAPSHOT.read_text(encoding="utf-8") == openapi_json(create_app(settings)), (
        "apps/web/src/lib/api/openapi.json is out of date: run `make api-types`"
    )
