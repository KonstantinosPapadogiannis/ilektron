"""A row of ``vehicles`` before it is written, and the checks that every source of rows
shares: Open EV Data, ``vehicles_extra.yaml`` and ``vehicles_corrections.yaml``."""

from __future__ import annotations

import math
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

# What a car's figures can be. Outside these the source has a typo (DS 3 Crossback
# 81.1 kWh/100 km, Artega Karo 7.2) and M2/M3 would compute nonsense from it.
USABLE_KWH_MAX = 250.0
CONSUMPTION_RANGE = (10.0, 40.0)
OBC_KW_MAX = 22.0
YEAR_RANGE = (2000, 2035)


class VehiclesError(ValueError):
    """The download, its checksum or one of our own files is wrong; nothing is written."""


@dataclass(frozen=True)
class CurvePoint:
    soc: float
    kw: float


@dataclass(frozen=True)
class VehicleRow:
    id: uuid.UUID
    brand: str
    model: str
    variant: str | None
    release_year: int | None
    usable_kwh: float
    consumption_kwh_100km: float
    obc_kw: float | None
    ac_phases: int | None
    ac_ports: tuple[str, ...]
    dc_max_kw: float | None
    dc_ports: tuple[str, ...]
    dc_curve: tuple[CurvePoint, ...] | None
    dc_curve_is_default: bool
    source: str
    source_url: str

    @property
    def label(self) -> str:
        name = " ".join(p for p in (self.brand, self.model, self.variant) if p)
        return f"{name} ({self.release_year})" if self.release_year else name


def text_or_none(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def number_or_none(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    f = float(value)
    return f if math.isfinite(f) else None


def parse_curve(points: Any, dc_max_kw: float | None) -> tuple[CurvePoint, ...] | None:
    """The curve sorted by SoC, or None if it has fewer than two usable points, repeats
    a SoC, leaves 0-100 % or exceeds the car's own DC maximum."""
    if not isinstance(points, list):
        return None
    out: list[CurvePoint] = []
    for p in points:
        if not isinstance(p, Mapping):
            return None
        soc, kw = (
            number_or_none(p.get("percentage", p.get("soc"))),
            number_or_none(p.get("power", p.get("kw"))),
        )
        if soc is None or kw is None or not 0 <= soc <= 100 or kw <= 0:
            return None
        if dc_max_kw is not None and kw > dc_max_kw:
            return None
        out.append(CurvePoint(soc=soc, kw=kw))
    out.sort(key=lambda c: c.soc)
    if len(out) < 2 or len({c.soc for c in out}) != len(out):
        return None
    return tuple(out)
