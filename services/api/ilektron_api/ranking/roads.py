"""The roads from an origin to the stations around it: OSRM's table service, one source
and many destinations (ADR 0026), the way back from those stations to an end, and the
route itself with its steps, ferries included (ADR 0028).

A ranking without roads would be a ranking by straight line, which M2 does not promise,
so any failure of OSRM fails the whole answer (``RoadsUnavailable``, a 503). Only a
destination OSRM finds no road to is left out, as unreachable.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from ilektron_api.domain.fit.route import Step
from ilektron_api.domain.ranking.rank import Leg

# One table of 1 x 1,129 took 1.07 s on the Greece graph; 12 tables of up to 100 asked
# at once took 0.11 s, since OSRM answers each request on its own thread.
CHUNK = 100
TIMEOUT_S = 3.0


class RoadsUnavailable(Exception):
    """OSRM gave no table: it was down, slow, or answered with an error."""


@dataclass(frozen=True)
class Place:
    lat: float
    lon: float


class RoadRouter(Protocol):
    async def legs(self, origin: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]:
        """The road to every stop, by its key; None where there is none."""
        ...


def _number(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise RoadsUnavailable("the table holds something other than a number")
    return float(value)


def _row(body: Mapping[str, Any], key: str, size: int) -> list[object]:
    rows = body.get(key)
    row = rows[0] if isinstance(rows, list) and rows else None
    if not isinstance(row, list) or len(row) != size:
        raise RoadsUnavailable(f"no {key} for {size} destinations")
    return row


def _column(body: Mapping[str, Any], key: str, size: int) -> list[object]:
    rows = body.get(key)
    if not isinstance(rows, list) or len(rows) != size:
        raise RoadsUnavailable(f"no {key} for {size} sources")
    if not all(isinstance(row, list) and len(row) == 1 for row in rows):
        raise RoadsUnavailable(f"{key} is not one column")
    return [row[0] for row in rows]


def _read(body: object, stops: Sequence[str], *, back: bool = False) -> dict[str, Leg | None]:
    if not isinstance(body, dict) or body.get("code") != "Ok":
        code = body.get("code") if isinstance(body, dict) else None
        raise RoadsUnavailable(f"OSRM answered {code!r}")
    read = _column if back else _row
    durations = read(body, "durations", len(stops))
    distances = read(body, "distances", len(stops))
    legs: dict[str, Leg | None] = {}
    for stop, duration, distance in zip(stops, durations, distances, strict=True):
        seconds, metres = _number(duration), _number(distance)
        legs[stop] = None if seconds is None or metres is None else Leg(seconds, metres)
    return legs


class OsrmRouter:
    def __init__(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        *,
        chunk: int = CHUNK,
        timeout_s: float = TIMEOUT_S,
    ) -> None:
        if chunk < 1:
            raise ValueError("chunk must be at least 1")
        self._client = client
        self._base = base_url.rstrip("/")
        self._chunk = chunk
        self._timeout = httpx.Timeout(timeout_s)

    @property
    def base_url(self) -> str:
        return self._base

    async def legs(self, origin: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]:
        return await self._tables(origin, stops, back=False)

    async def legs_to(self, end: Place, stops: Mapping[str, Place]) -> dict[str, Leg | None]:
        """The road from every stop to ``end`` (M3: the way back to the route)."""
        return await self._tables(end, stops, back=True)

    async def _tables(
        self, origin: Place, stops: Mapping[str, Place], *, back: bool
    ) -> dict[str, Leg | None]:
        items = list(stops.items())
        chunks = [items[i : i + self._chunk] for i in range(0, len(items), self._chunk)]
        if not chunks:
            return {}
        try:
            async with asyncio.TaskGroup() as group:
                tables = [group.create_task(self._table(origin, chunk, back)) for chunk in chunks]
        except* RoadsUnavailable as failures:
            # The group has cancelled the tables still waiting: without one, there are no
            # roads. The message keeps the first cause, which carries no coordinates.
            cancelled = sum(table.cancelled() for table in tables)
            raise RoadsUnavailable(
                f"{len(failures.exceptions)} of {len(chunks)} tables failed,"
                f" {cancelled} cancelled: {failures.exceptions[0]}"
            ) from failures
        legs: dict[str, Leg | None] = {}
        for table in tables:
            legs.update(table.result())
        return legs

    async def _get(self, url: str, params: Mapping[str, str]) -> httpx.Response:
        try:
            return await self._client.get(url, params=params, timeout=self._timeout)
        except httpx.HTTPError as error:
            raise RoadsUnavailable(f"no answer ({type(error).__name__})") from error

    @staticmethod
    def _json(response: httpx.Response) -> object:
        if response.status_code != httpx.codes.OK:
            raise RoadsUnavailable(f"status {response.status_code}")
        try:
            return response.json()
        except ValueError as error:
            raise RoadsUnavailable("the answer is not JSON") from error

    async def _table(
        self, origin: Place, chunk: Sequence[tuple[str, Place]], back: bool
    ) -> dict[str, Leg | None]:
        places = [origin, *(place for _, place in chunk)]
        coordinates = ";".join(f"{p.lon:.5f},{p.lat:.5f}" for p in places)
        others = ";".join(str(i) for i in range(1, len(places)))
        params = {
            "sources": others if back else "0",
            "destinations": "0" if back else others,
            "annotations": "duration,distance",
        }
        response = await self._get(f"{self._base}/table/v1/driving/{coordinates}", params)
        return _read(self._json(response), [stop for stop, _ in chunk], back=back)

    async def route(self, start: Place, end: Place) -> list[Step] | None:
        """The fastest road from ``start`` to ``end``, step by step with its geometry
        (M3), or None when OSRM finds no road between them."""
        coordinates = f"{start.lon:.5f},{start.lat:.5f};{end.lon:.5f},{end.lat:.5f}"
        params = {"overview": "false", "steps": "true", "geometries": "geojson"}
        response = await self._get(f"{self._base}/route/v1/driving/{coordinates}", params)
        if response.status_code == httpx.codes.BAD_REQUEST:
            try:
                if response.json().get("code") == "NoRoute":
                    return None
            except (ValueError, AttributeError):
                pass
        return _steps(self._json(response))


def _steps(body: object) -> list[Step]:
    if not isinstance(body, dict) or body.get("code") != "Ok":
        code = body.get("code") if isinstance(body, dict) else None
        raise RoadsUnavailable(f"OSRM answered {code!r}")
    try:
        legs = body["routes"][0]["legs"]
        steps = [
            Step(
                mode=str(step["mode"]),
                metres=float(step["distance"]),
                seconds=float(step["duration"]),
                coordinates=tuple(
                    (float(lon), float(lat)) for lon, lat in step["geometry"]["coordinates"]
                ),
                name=str(step.get("name") or ""),
            )
            for leg in legs
            for step in leg["steps"]
        ]
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise RoadsUnavailable("the route is not one OSRM gives") from error
    return steps
