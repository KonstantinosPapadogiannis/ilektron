from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable

import httpx
import pytest

from ilektron_api.domain.ranking.rank import Leg
from ilektron_api.main import create_app
from ilektron_api.ranking.roads import OsrmRouter, Place, RoadsUnavailable
from ilektron_common.settings import Settings

BASE = "http://osrm.test"
ORIGIN = Place(lat=35.338737, lon=25.144213)

Handler = Callable[[httpx.Request], httpx.Response]


def _table(request: httpx.Request) -> httpx.Response:
    """A table answer for whatever the request asked: destination i is i minutes and
    i km away."""
    count = len(request.url.params["destinations"].split(";"))
    row = range(1, count + 1)
    body = {
        "code": "Ok",
        "durations": [[60.0 * i for i in row]],
        "distances": [[1000.0 * i for i in row]],
    }
    return httpx.Response(200, json=body)


def _router(handler: Handler, chunk: int = 100) -> tuple[OsrmRouter, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(record))
    return OsrmRouter(client, BASE + "/", chunk=chunk), seen


async def test_asks_one_source_to_many_destinations_in_lon_lat_order() -> None:
    router, seen = _router(_table)
    stops = {"S1": Place(lat=35.3, lon=25.1), "S2": Place(lat=35.123456789, lon=25.987654321)}

    legs = await router.legs(ORIGIN, stops)

    assert legs == {"S1": Leg(seconds=60.0, metres=1000.0), "S2": Leg(seconds=120.0, metres=2000.0)}
    (request,) = seen
    assert request.url.path == (
        "/table/v1/driving/25.14421,35.33874;25.10000,35.30000;25.98765,35.12346"
    )
    assert dict(request.url.params) == {
        "sources": "0",
        "destinations": "1;2",
        "annotations": "duration,distance",
    }


async def test_splits_the_destinations_into_chunks_and_merges_the_answers() -> None:
    router, seen = _router(_table, chunk=2)
    stops = {f"S{i}": Place(lat=35.0 + i / 100, lon=25.0) for i in range(5)}

    legs = await router.legs(ORIGIN, stops)

    assert sorted(len(r.url.params["destinations"].split(";")) for r in seen) == [1, 2, 2]
    assert all(r.url.params["destinations"].startswith("1") for r in seen)
    assert list(legs) == [f"S{i}" for i in range(5)]
    # Each chunk numbers its own destinations from 1, so S2 is the first of the second.
    assert legs["S2"] == Leg(seconds=60.0, metres=1000.0)
    assert legs["S4"] == Leg(seconds=60.0, metres=1000.0)


async def test_a_destination_without_a_road_is_none() -> None:
    def no_road(request: httpx.Request) -> httpx.Response:
        body = {"code": "Ok", "durations": [[300.0, None]], "distances": [[4000.0, None]]}
        return httpx.Response(200, json=body)

    router, _ = _router(no_road)
    legs = await router.legs(ORIGIN, {"S1": ORIGIN, "S2": ORIGIN})

    assert legs == {"S1": Leg(seconds=300.0, metres=4000.0), "S2": None}


async def test_no_destinations_ask_nothing() -> None:
    router, seen = _router(_table)

    assert await router.legs(ORIGIN, {}) == {}
    assert seen == []


def _raise(error: Exception) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error

    return handler


def _answer(status: int, content: str) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, content=content.encode())

    return handler


@pytest.mark.parametrize(
    "handler",
    [
        _raise(httpx.ConnectError("refused")),
        _raise(httpx.ReadTimeout("slow")),
        _answer(500, "{}"),
        _answer(400, json.dumps({"code": "InvalidQuery", "message": "Query string malformed"})),
        _answer(200, json.dumps({"code": "NoTable"})),
        _answer(200, "not json"),
        _answer(200, json.dumps({"code": "Ok", "durations": [[60.0]], "distances": [[1.0]]})),
        _answer(200, json.dumps({"code": "Ok", "durations": [["a", 1]], "distances": [[1, 1]]})),
        _answer(200, json.dumps({"code": "Ok", "durations": [[60.0, 60.0]]})),
    ],
    ids=[
        "refused",
        "timeout",
        "server-error",
        "bad-request",
        "not-ok",
        "not-json",
        "short-row",
        "not-a-number",
        "no-distances",
    ],
)
async def test_any_failure_is_roads_unavailable(handler: Handler) -> None:
    router, _ = _router(handler)

    with pytest.raises(RoadsUnavailable):
        await router.legs(ORIGIN, {"S1": ORIGIN, "S2": ORIGIN})


async def test_one_failed_chunk_fails_the_whole_answer() -> None:
    def second_fails(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("25.00000,35.02000"):
            return httpx.Response(503, content=b"busy")
        return _table(request)

    router, _ = _router(second_fails, chunk=2)
    stops = {f"S{i}": Place(lat=35.0 + i / 100, lon=25.0) for i in range(3)}

    with pytest.raises(RoadsUnavailable) as failed:
        await router.legs(ORIGIN, stops)
    # The log reads this: the cause, and how many tables the failure stopped.
    assert str(failed.value) == "1 of 2 tables failed, 0 cancelled: status 503"


async def test_a_failure_cancels_the_tables_still_waiting() -> None:
    async def first_fails_the_rest_wait(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("25.00000,35.00000"):
            return httpx.Response(500, content=b"down")
        await asyncio.sleep(10)
        return _table(request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(first_fails_the_rest_wait))
    router = OsrmRouter(client, BASE, chunk=1)
    stops = {f"S{i}": Place(lat=35.0 + i / 100, lon=25.0) for i in range(3)}

    with pytest.raises(RoadsUnavailable) as failed:
        await asyncio.wait_for(router.legs(ORIGIN, stops), timeout=5)
    assert str(failed.value) == "1 of 3 tables failed, 2 cancelled: status 500"


class _Keep(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


async def test_the_api_keeps_the_origin_out_of_its_log(settings: Settings) -> None:
    """httpx logs each request's URL at INFO, and a table's URL carries the driver's
    origin, a personal datum (brief/legal.md)."""
    create_app(settings)  # logging as the service sets it up
    keep = _Keep()
    logging.getLogger("httpx").addHandler(keep)
    try:
        router, _ = _router(_table)
        await router.legs(ORIGIN, {"S1": Place(lat=35.3, lon=25.1)})
    finally:
        logging.getLogger("httpx").removeHandler(keep)

    assert [r.getMessage() for r in keep.records if "25.14421" in r.getMessage()] == []


# --- M3: the route with its steps, and the tables back to the route's end (ADR 0028) ---

END = Place(lat=37.9488, lon=23.6372)


def _route_answer(request: httpx.Request) -> httpx.Response:
    step = {
        "mode": "driving",
        "distance": 1200.0,
        "duration": 90.0,
        "name": "Ακτή Μιαούλη",
        "geometry": {"type": "LineString", "coordinates": [[23.64, 37.94], [23.637, 37.948]]},
    }
    ferry = {
        "mode": "ferry",
        "distance": 328193.7,
        "duration": 30000.0,
        "name": "Πειραιάς - Ηράκλειο",
        "geometry": {"type": "LineString", "coordinates": [[23.637, 37.948], [25.14, 35.34]]},
    }
    body = {"code": "Ok", "routes": [{"legs": [{"steps": [step, ferry]}]}]}
    return httpx.Response(200, json=body)


async def test_route_asks_for_the_steps_and_reads_the_ferry() -> None:
    router, seen = _router(_route_answer)

    steps = await router.route(ORIGIN, END)

    assert steps is not None
    assert [s.mode for s in steps] == ["driving", "ferry"]
    assert steps[1].name == "Πειραιάς - Ηράκλειο"
    assert steps[0].coordinates == ((23.64, 37.94), (23.637, 37.948))
    (request,) = seen
    assert request.url.path == "/route/v1/driving/25.14421,35.33874;23.63720,37.94880"
    assert dict(request.url.params) == {
        "overview": "false",
        "steps": "true",
        "geometries": "geojson",
    }


async def test_no_route_between_the_two_is_none() -> None:
    router, _ = _router(_answer(400, json.dumps({"code": "NoRoute", "message": "Impossible"})))

    assert await router.route(ORIGIN, END) is None


@pytest.mark.parametrize(
    "handler",
    [
        _raise(httpx.ConnectError("refused")),
        _answer(500, "{}"),
        _answer(200, "not json"),
        _answer(200, json.dumps({"code": "Ok", "routes": []})),
        _answer(200, json.dumps({"code": "Ok", "routes": [{"legs": [{"steps": [{}]}]}]})),
    ],
    ids=["refused", "server-error", "not-json", "no-routes", "bad-step"],
)
async def test_any_route_failure_is_roads_unavailable(handler: Handler) -> None:
    router, _ = _router(handler)

    with pytest.raises(RoadsUnavailable):
        await router.route(ORIGIN, END)


async def test_legs_to_asks_many_sources_to_one_destination() -> None:
    def column(request: httpx.Request) -> httpx.Response:
        count = len(request.url.params["sources"].split(";"))
        body = {
            "code": "Ok",
            "durations": [[60.0 * i] for i in range(1, count + 1)],
            "distances": [[1000.0 * i] if i < count else [None] for i in range(1, count + 1)],
        }
        return httpx.Response(200, json=body)

    router, seen = _router(column)
    stops = {"S1": Place(lat=35.3, lon=25.1), "S2": Place(lat=35.2, lon=25.2)}

    legs = await router.legs_to(END, stops)

    assert legs == {"S1": Leg(seconds=60.0, metres=1000.0), "S2": None}
    (request,) = seen
    assert dict(request.url.params) == {
        "sources": "1;2",
        "destinations": "0",
        "annotations": "duration,distance",
    }
