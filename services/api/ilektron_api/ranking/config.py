"""``config/ranking.yaml``: the losses, weights and road data the ranking assumes (M2,
ADR 0026).

The API reads it once at start-up and checks it strictly, since we write it: an unknown
key, a loss of the whole energy or more, bands that do not rise from 0 kW, a negative
weight or a source that is not an https URL stops the API rather than skewing every
ranking.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Any

import yaml
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from ilektron_api.domain.ranking.charging import LossBand, Losses

Fraction = Annotated[float, Field(ge=0, lt=1)]
HttpsUrl = Annotated[str, Field(pattern=r"^https://\S+$")]
Text = Annotated[str, Field(min_length=1)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Source(_Strict):
    title: Text
    publisher: Text
    url: HttpsUrl
    published: date


class AcBand(_Strict):
    from_kw: float = Field(ge=0)
    fraction: Fraction
    note: str | None = None


class DcLoss(_Strict):
    fraction: Fraction
    note: str | None = None


class LossConfig(_Strict):
    source: Source
    ac: tuple[AcBand, ...] = Field(min_length=1)
    dc: DcLoss

    @model_validator(mode="after")
    def _bands_rise_from_zero(self) -> LossConfig:
        powers = [band.from_kw for band in self.ac]
        if powers[0] != 0:
            raise ValueError("the first AC band must start at 0 kW")
        if any(high <= low for low, high in pairwise(powers)):
            raise ValueError("the AC bands must rise in from_kw")
        return self

    def to_losses(self) -> Losses:
        bands = tuple(LossBand(band.from_kw, band.fraction) for band in self.ac)
        return Losses(ac=bands, dc=self.dc.fraction)


class Weights(_Strict):
    vot_eur_h: Decimal = Field(ge=0)
    detour_eur_km: Decimal = Field(ge=0)


class RoadData(_Strict):
    source: Text
    licence: Text
    licence_url: HttpsUrl
    as_of: AwareDatetime


class RankingConfig(_Strict):
    losses: LossConfig
    weights: Weights
    road_data: RoadData


def load_ranking_config(path: Path) -> RankingConfig:
    doc: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    return RankingConfig.model_validate(doc)
