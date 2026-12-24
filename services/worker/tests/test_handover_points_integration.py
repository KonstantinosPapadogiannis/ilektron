"""``write_handover_points`` against the real schema (``make up``, Postgres on :5442)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_db.session import driver_connection
from ilektron_worker.handover_points import (
    HandoverPointRow,
    load_handover_points,
    write_handover_points,
)

pytestmark = pytest.mark.integration

REPO_FILE = Path(__file__).resolve().parents[3] / "config" / "handover_points.yaml"


async def _rows(engine: AsyncEngine) -> list[dict[str, Any]]:
    async with driver_connection(engine) as conn:
        rows = await conn.fetch(
            "SELECT slug, position, name_el, name_en, kind, source,"
            " ST_Y(geom::geometry) AS lat, ST_X(geom::geometry) AS lon"
            " FROM handover_points ORDER BY position"
        )
    return [dict(r) for r in rows]


async def test_the_repo_file_is_written_in_its_order(engine: AsyncEngine) -> None:
    points = load_handover_points(REPO_FILE)
    assert await write_handover_points(engine, points) == 0
    rows = await _rows(engine)
    assert [r["slug"] for r in rows] == [p.slug for p in points]
    assert [r["position"] for r in rows] == list(range(len(points)))
    first = rows[0]
    assert (first["name_el"], first["name_en"], first["kind"]) == (
        "Αεροδρόμιο Αθηνών «Ελ. Βενιζέλος»",
        "Athens International Airport",
        "airport",
    )
    assert first["source"] == "https://www.openstreetmap.org/way/327797564"
    assert (first["lat"], first["lon"]) == pytest.approx((37.93605, 23.94718), abs=1e-9)


async def test_a_second_write_moves_renames_and_deletes(engine: AsyncEngine) -> None:
    points = load_handover_points(REPO_FILE)
    await write_handover_points(engine, points)
    ath, piraeus = points[0], points[1]
    renamed = HandoverPointRow(
        slug=ath.slug,
        name_el=ath.name_el,
        name_en="Athens Airport",
        kind=ath.kind,
        lat=ath.lat,
        lon=ath.lon,
        source=ath.source,
    )
    assert await write_handover_points(engine, [piraeus, renamed]) == len(points) - 2
    rows = await _rows(engine)
    assert [(r["slug"], r["position"]) for r in rows] == [(piraeus.slug, 0), (ath.slug, 1)]
    assert rows[1]["name_en"] == "Athens Airport"


async def test_the_command_writes_the_file_it_is_given(
    engine: AsyncEngine, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from ilektron_worker.handover_points import _main

    path = tmp_path / "points.yaml"
    path.write_text(
        "points:\n"
        "  - slug: syntagma\n"
        "    name_el: Σύνταγμα\n"
        "    name_en: Syntagma\n"
        "    kind: city\n"
        "    lat: 37.9755\n"
        "    lon: 23.73567\n"
        "    source: https://www.openstreetmap.org/node/5374534510\n",
        encoding="utf-8",
    )
    assert await _main(["--path", str(path)], engine=engine) == 0
    assert json.loads(capsys.readouterr().out) == {"outcome": "ok", "written": 1, "deleted": 0}
    assert [r["slug"] for r in await _rows(engine)] == ["syntagma"]


async def test_the_command_reports_a_bad_file_and_writes_nothing(
    engine: AsyncEngine, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from ilektron_worker.handover_points import _main

    await write_handover_points(engine, load_handover_points(REPO_FILE))
    path = tmp_path / "points.yaml"
    path.write_text("points:\n  - slug: syntagma\n", encoding="utf-8")
    assert await _main(["--path", str(path)], engine=engine) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["outcome"] == "failed"
    assert "syntagma" in out["error"]
    assert len(await _rows(engine)) == 10
