from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from ilektron_api.domain.ranking.charging import LossBand, Losses
from ilektron_api.ranking.config import load_ranking_config

REPO_FILE = Path(__file__).resolve().parents[3] / "config" / "ranking.yaml"


def test_the_repo_file_holds_the_adac_losses_and_the_brief_weights() -> None:
    config = load_ranking_config(REPO_FILE)

    assert config.losses.to_losses() == Losses(
        ac=(LossBand(0, 0.242), LossBand(4.1, 0.128), LossBand(11, 0.070)), dc=0.10
    )
    assert config.losses.source.publisher == "ADAC"
    assert config.losses.source.published == date(2026, 8, 6)
    assert config.losses.source.url.startswith("https://www.adac.de/")
    assert config.weights.vot_eur_h == Decimal(20)
    assert config.weights.detour_eur_km == Decimal(0)
    assert config.road_data.licence == "ODbL 1.0"
    assert config.road_data.as_of == datetime(2026, 12, 15, 21, 21, 14, tzinfo=UTC)


def _variant(tmp_path: Path, old: str, new: str) -> Path:
    text = REPO_FILE.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{old!r} must occur once in the repo file"
    path = tmp_path / "ranking.yaml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param("fraction: 0.242", "fraction: 1.0", id="a loss of all the energy"),
        pytest.param("fraction: 0.242", "fraction: -0.1", id="a negative loss"),
        pytest.param("fraction: 0.10", "fraction: 1.5", id="a DC loss above one"),
        pytest.param("- from_kw: 0\n", "- from_kw: 2.3\n", id="bands not starting at 0 kW"),
        pytest.param("- from_kw: 11\n", "- from_kw: 4.1\n", id="bands not rising"),
        pytest.param("vot_eur_h: 20", "vot_eur_h: -1", id="a negative value of time"),
        pytest.param("detour_eur_km: 0", "detour_eur_km: -0.2", id="a negative km cost"),
        pytest.param("weights:\n", "weight:\n", id="an unknown key"),
        pytest.param(
            "url: https://www.adac.de", "url: http://www.adac.de", id="a plain http source"
        ),
        pytest.param(
            'as_of: "2026-12-15T21:21:14Z"', 'as_of: "2026-12-15T21:21:14"', id="naive date"
        ),
    ],
)
def test_a_bad_file_is_refused(tmp_path: Path, old: str, new: str) -> None:
    with pytest.raises(ValidationError):
        load_ranking_config(_variant(tmp_path, old, new))


def test_an_empty_file_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "ranking.yaml"
    path.write_text("", encoding="utf-8")

    with pytest.raises(ValidationError):
        load_ranking_config(path)


# --- config/fit.yaml (M3, ADR 0028) ---


def test_the_fit_defaults_are_the_briefs() -> None:
    from ilektron_api.itineraries.config import load_fit_config

    config = load_fit_config(Path(__file__).parents[3] / "config" / "fit.yaml")
    assert (config.soc_min_pct, config.margin_pct) == (10, 15)  # features.md §M3
    assert config.corridor_km == 3  # AFIR Article 2(3)(a)
    assert config.corridor_source.url.endswith("CELEX:32023R1804")


@pytest.mark.parametrize(
    "change",
    [{"stop_soc_to_pct": 10}, {"corridor_km": 0}, {"margin_pct": -1}, {"surprise": 1}],
    ids=["stop-at-floor", "no-corridor", "negative-margin", "unknown-key"],
)
def test_a_bad_fit_config_stops_the_api(change: dict[str, object]) -> None:
    from pydantic import ValidationError

    from ilektron_api.itineraries.config import FitConfig, load_fit_config

    doc = load_fit_config(Path(__file__).parents[3] / "config" / "fit.yaml").model_dump()
    with pytest.raises(ValidationError):
        FitConfig.model_validate({**doc, **change})
