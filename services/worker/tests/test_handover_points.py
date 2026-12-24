"""``config/handover_points.yaml`` read into rows (Φ4-T2, ADR 0025)."""

from __future__ import annotations

from pathlib import Path

import pytest

from ilektron_worker.handover_points import (
    HandoverPointRow,
    HandoverPointsError,
    load_handover_points,
)

REPO_FILE = Path(__file__).resolve().parents[3] / "config" / "handover_points.yaml"

ROW = """\
  - slug: {slug}
    name_el: Σύνταγμα
    name_en: Syntagma
    kind: {kind}
    lat: {lat}
    lon: {lon}
    source: {source}
"""


def _row(**over: object) -> str:
    fields: dict[str, object] = {
        "slug": "syntagma",
        "kind": "city",
        "lat": 37.9755,
        "lon": 23.73567,
        "source": "https://www.openstreetmap.org/node/5374534510",
    }
    fields.update(over)
    return ROW.format(**fields)


def _load(tmp_path: Path, body: str) -> list[HandoverPointRow]:
    path = tmp_path / "handover_points.yaml"
    path.write_text(body, encoding="utf-8")
    return load_handover_points(path)


def test_the_repo_file_has_the_ten_points_in_the_boards_order() -> None:
    points = load_handover_points(REPO_FILE)
    assert [p.slug for p in points] == [
        "ath-airport", "piraeus-port", "rafina-port", "larissis", "syntagma",
        "glyfada", "skg-airport", "her-airport", "cha-airport", "rho-airport",
    ]  # fmt: skip


def test_every_repo_point_cites_an_openstreetmap_element() -> None:
    for point in load_handover_points(REPO_FILE):
        assert point.source.startswith(
            ("https://www.openstreetmap.org/node/", "https://www.openstreetmap.org/way/")
        ), point.slug


def test_a_row_is_read_as_written(tmp_path: Path) -> None:
    (point,) = _load(tmp_path, "points:\n" + _row())
    assert point == HandoverPointRow(
        slug="syntagma",
        name_el="Σύνταγμα",
        name_en="Syntagma",
        kind="city",
        lat=37.9755,
        lon=23.73567,
        source="https://www.openstreetmap.org/node/5374534510",
    )


@pytest.mark.parametrize(
    "body",
    ["", "points:\n", "points: []\n", "point:\n" + _row(), "points:\n" + _row() + "extra: 1\n"],
    ids=["empty file", "no rows", "empty list", "misspelt key", "unknown top-level key"],
)
def test_a_file_without_points_is_refused(tmp_path: Path, body: str) -> None:
    # The writer deletes every point the file does not name: an empty or misspelt file
    # would empty the board.
    with pytest.raises(HandoverPointsError):
        _load(tmp_path, body)


@pytest.mark.parametrize(
    "body",
    [
        _row(source="''"),
        _row(source="http://www.openstreetmap.org/node/1"),
        _row(source="see the map"),
        _row(lat=33.9),
        _row(lat=42.1),
        _row(lon=18.9),
        _row(lon=30.1),
        _row(lat="north"),
        _row(lat="true"),
        _row(kind="beach"),
        _row(slug="Syntagma"),
        _row(slug="syntagma square"),
        _row(slug="-syntagma"),
        _row() + _row(),
        _row().replace("    name_en: Syntagma\n", ""),
        _row().replace("    name_el: Σύνταγμα\n", "    name_el: '  '\n"),
        _row() + "    altitude_m: 80\n",
        "  - syntagma\n",
    ],
    ids=[
        "no source", "plain http", "source not a URL", "south of Greece", "north of Greece",
        "west of Greece", "east of Greece", "lat not a number", "lat a boolean",
        "unknown kind", "slug with capitals", "slug with a space", "slug starts with a dash",
        "repeated slug", "no English name", "blank Greek name", "unknown key", "bare string",
    ],
)  # fmt: skip
def test_bad_rows_are_refused(tmp_path: Path, body: str) -> None:
    with pytest.raises(HandoverPointsError):
        _load(tmp_path, "points:\n" + body)
