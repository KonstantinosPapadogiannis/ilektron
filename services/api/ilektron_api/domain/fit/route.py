"""The part of a route a car drives: up to the first ferry, where the fit stops at the
port (features.md §M3). OSRM's car profile marks a crossing as a step of mode ``ferry``
(Πειραιάς → Ηράκλειο is one 328 km step named «Πειραιάς - Ηράκλειο», ADR 0028).

Coordinates are (lon, lat), as OSRM and GeoJSON give them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import asin, cos, radians, sin, sqrt

Coordinate = tuple[float, float]


@dataclass(frozen=True)
class Step:
    mode: str
    metres: float
    seconds: float
    coordinates: tuple[Coordinate, ...]
    name: str = ""


@dataclass(frozen=True)
class Ferry:
    name: str
    port: Coordinate  # where the crossing starts
    metres: float


@dataclass(frozen=True)
class Land:
    metres: float
    seconds: float
    coordinates: tuple[Coordinate, ...]
    ferry: Ferry | None


def land(steps: Sequence[Step]) -> Land:
    metres = seconds = 0.0
    line: list[Coordinate] = []
    for step in steps:
        if step.mode == "ferry":
            port = step.coordinates[0] if step.coordinates else (line[-1] if line else (0, 0))
            return Land(metres, seconds, tuple(line), Ferry(step.name, port, step.metres))
        metres += step.metres
        seconds += step.seconds
        for point in step.coordinates:
            if not line or line[-1] != point:
                line.append(point)
    return Land(metres, seconds, tuple(line), None)


def _metres(a: Coordinate, b: Coordinate) -> float:
    (lon1, lat1), (lon2, lat2) = a, b
    h = (
        sin(radians(lat2 - lat1) / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lon2 - lon1) / 2) ** 2
    )
    return 2 * 6_371_008.8 * asin(sqrt(h))


def cut(line: Sequence[Coordinate], share: float) -> tuple[Coordinate, ...]:
    """The first ``share`` (0 < share ≤ 1) of the line by length."""
    if not 0 < share <= 1:
        raise ValueError("share must be in (0, 1]")
    if share == 1 or len(line) < 2:
        return tuple(line)
    lengths = [_metres(a, b) for a, b in pairwise(line)]
    left = sum(lengths) * share
    kept: list[Coordinate] = [line[0]]
    for (a, b), length in zip(pairwise(line), lengths, strict=True):
        if length >= left:
            t = left / length if length else 0.0
            kept.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            return tuple(kept)
        kept.append(b)
        left -= length
    return tuple(kept)
