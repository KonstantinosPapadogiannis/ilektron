"""``import_vehicles`` against the real schema (``make up``, Postgres on :5442), with the
download mocked (``httpx.MockTransport``) to serve the fixture under its own digest. The
fixture is a sample, so the repo's corrections do not fit it: an empty file stands in, and
one test runs the whole pinned file with the repo's own two files.
"""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_db.session import driver_connection
from ilektron_worker.vehicle_rows import VehiclesError
from ilektron_worker.vehicles_import import OPEN_EV_DATA_SHA256, import_vehicles

pytestmark = pytest.mark.integration

REPO = Path(__file__).resolve().parents[3]
FIXTURE = Path(__file__).parent / "fixtures" / "open_ev_data" / "sample.json"
EXTRA = REPO / "config" / "vehicles_extra.yaml"
CORRECTIONS = REPO / "config" / "vehicles_corrections.yaml"
NO_CORRECTIONS = FIXTURE.parent / "no_corrections.yaml"
PINNED = FIXTURE.parent / "ev-data.json.gz"
URL = "https://example.invalid/ev-data.json"
TESLA = "f971d26b-2207-45d1-869b-6721d0b38a9b"


def _client(body: bytes) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=body))
    )


async def _import(
    engine: AsyncEngine, body: bytes, extra: Path = EXTRA, corrections: Path = NO_CORRECTIONS
) -> Any:
    async with _client(body) as client:
        return await import_vehicles(
            engine,
            client,
            extra_path=extra,
            corrections_path=corrections,
            url=URL,
            sha256=hashlib.sha256(body).hexdigest(),
        )


async def _rows(engine: AsyncEngine) -> dict[str, dict[str, Any]]:
    async with driver_connection(engine) as conn:
        rows = await conn.fetch("SELECT * FROM vehicles")
    return {str(r["id"]): dict(r) for r in rows}


async def test_the_fixture_and_the_extra_file_are_written(engine: AsyncEngine) -> None:
    report = await _import(engine, FIXTURE.read_bytes())

    assert report.imported == {"open-ev-data": 24, "extra": 12}
    assert report.deleted == 0
    rows = await _rows(engine)
    assert len(rows) == 36
    assert {r["source"] for r in rows.values()} == {"open-ev-data", "extra"}

    tesla = rows[TESLA]
    assert tesla["source_url"] == URL
    curve = tesla["dc_curve"]  # the driver's jsonb codec decodes it
    assert isinstance(curve, list) and len(curve) > 2 and set(curve[0]) == {"soc", "kw"}
    assert [p["soc"] for p in curve] == sorted(p["soc"] for p in curve)
    # search_fold (0004) merges spellings (y -> i, ng -> g, w -> o, ch -> h); the query
    # is folded the same way, so "Long Range AWD" still finds it. Each word after a space.
    assert tesla["search_key"] == " tesla model i log rage aod launh series"
    async with driver_connection(engine) as conn:
        kinds = await conn.fetch(
            "SELECT jsonb_typeof(dc_curve) AS kind, count(*) AS n FROM vehicles GROUP BY 1"
        )
    # Stored as a JSON array, not as a string holding one; NULL where no curve.
    assert {r["kind"] for r in kinds} <= {"array", None}


async def test_a_second_run_changes_nothing(engine: AsyncEngine) -> None:
    body = FIXTURE.read_bytes()
    await _import(engine, body)
    before = await _rows(engine)
    report = await _import(engine, body)
    assert report.deleted == 0
    assert await _rows(engine) == before


async def test_a_vehicle_gone_from_the_source_is_deleted_and_a_change_is_applied(
    engine: AsyncEngine,
) -> None:
    await _import(engine, FIXTURE.read_bytes())
    doc = json.loads(FIXTURE.read_text("utf-8"))
    gone = doc["data"].pop(1)
    doc["data"][0]["usable_battery_size"] = 70.5

    report = await _import(engine, json.dumps(doc).encode())

    assert report.deleted == 1
    rows = await _rows(engine)
    assert gone["id"] not in rows
    assert rows[TESLA]["usable_kwh"] == 70.5


async def test_an_extra_row_with_a_catalogue_id_stops_the_import(
    engine: AsyncEngine, tmp_path: Path
) -> None:
    extra = tmp_path / "vehicles_extra.yaml"
    extra.write_text(
        f"vehicles:\n  - id: {TESLA}\n    brand: X\n    model: Y\n    usable_kwh: 50\n"
        "    consumption_kwh_100km: 16\n    source_url: https://example.org/b.pdf\n",
        encoding="utf-8",
    )
    with pytest.raises(VehiclesError, match="already in Open EV Data"):
        await _import(engine, FIXTURE.read_bytes(), extra)
    assert await _rows(engine) == {}


async def test_a_wrong_digest_writes_nothing(engine: AsyncEngine) -> None:
    async with _client(FIXTURE.read_bytes()) as client:
        with pytest.raises(VehiclesError, match="sha256"):
            await import_vehicles(
                engine,
                client,
                extra_path=EXTRA,
                corrections_path=NO_CORRECTIONS,
                url=URL,
                sha256="0" * 64,
            )
    assert await _rows(engine) == {}


async def test_a_corrected_row_is_written_and_its_copy_is_deleted(
    engine: AsyncEngine, tmp_path: Path
) -> None:
    body = FIXTURE.read_bytes()
    await _import(engine, body)
    copy = next(vid for vid, r in (await _rows(engine)).items() if r["brand"] != "Tesla")
    corrections = tmp_path / "vehicles_corrections.yaml"
    corrections.write_text(
        f"corrections:\n  {TESLA}:\n    model: Model Y Launch\n    variant: null\n"
        "    dc_max_kw: 200\n    dc_curve_basis: fitted\n"
        "    charge_time: {from: 10, to: 80, minutes: 30}\n"
        "    source_url: https://maker.example/data.pdf\n    retrieved: 2026-12-24\n"
        f"  {copy}:\n    duplicate_of: {TESLA}\n",
        encoding="utf-8",
    )

    report = await _import(engine, body, corrections=corrections)

    assert report.deleted == 1
    counts = report.counts()
    assert counts["imported"] == {"open-ev-data": 23, "extra": 12}
    assert counts["corrections"]["corrected"] == counts["corrections"]["hidden"] == 1
    rows = await _rows(engine)
    assert copy not in rows
    tesla = rows[TESLA]
    assert (tesla["model"], tesla["variant"], tesla["dc_max_kw"]) == ("Model Y Launch", None, 200)
    assert tesla["dc_curve_is_default"] and tesla["dc_curve"][0]["kw"] == 200


async def test_a_bad_corrections_file_stops_the_import_before_the_download(
    engine: AsyncEngine, tmp_path: Path
) -> None:
    corrections = tmp_path / "vehicles_corrections.yaml"
    corrections.write_text("corrections:\n  not-an-id: {}\n", encoding="utf-8")

    def fail(_: httpx.Request) -> httpx.Response:
        raise AssertionError("downloaded")

    async with httpx.AsyncClient(transport=httpx.MockTransport(fail)) as client:
        with pytest.raises(VehiclesError, match="not a UUID"):
            await import_vehicles(engine, client, extra_path=EXTRA, corrections_path=corrections)


async def test_the_pinned_catalogue_is_written_with_the_repos_own_files(
    engine: AsyncEngine,
) -> None:
    body = gzip.decompress(PINNED.read_bytes())
    assert hashlib.sha256(body).hexdigest() == OPEN_EV_DATA_SHA256

    report = await _import(engine, body, corrections=CORRECTIONS)

    counts = report.counts()
    assert counts["imported"]["open-ev-data"] == 1258 - counts["corrections"]["hidden"]
    rows = await _rows(engine)
    assert len(rows) == sum(counts["imported"].values())
    # The fleet's Audi: 77 kWh and 175 kW (Audi UK, release 867), and its other copy gone.
    audi = [r for r in rows.values() if r["model"] == "Q4 Sportback 55 e-tron quattro"]
    assert [(r["usable_kwh"], r["dc_max_kw"], r["dc_curve_is_default"]) for r in audi] == [
        (77, 175, True)
    ]
