"""``config/fit.yaml``: the defaults of the EV fit (M3, ADR 0028), checked strictly at
start-up like ``config/ranking.yaml``."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import Field, model_validator

from ilektron_api.ranking.config import Source, _Strict


class FitConfig(_Strict):
    soc_min_pct: int = Field(ge=0, le=50)
    margin_pct: int = Field(ge=0, le=100)
    corridor_km: int = Field(ge=1, le=20)
    corridor_source: Source
    stop_soc_to_pct: int = Field(ge=1, le=100)

    @model_validator(mode="after")
    def _stop_above_floor(self) -> FitConfig:
        if self.stop_soc_to_pct <= self.soc_min_pct:
            raise ValueError("stop_soc_to_pct must be above soc_min_pct")
        return self


def load_fit_config(path: Path) -> FitConfig:
    doc: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    return FitConfig.model_validate(doc)
