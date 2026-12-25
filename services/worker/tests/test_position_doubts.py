"""``config/position_doubts.yaml`` and the rule that keeps a doubt open (ADR 0033)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from ilektron_worker.position_doubts import (
    PositionDoubt,
    PositionDoubtsError,
    load_position_doubts,
    why_not_held,
)

REPO_FILE = Path(__file__).resolve().parents[3] / "config" / "position_doubts.yaml"

KOKKONIS = "GR-BLK-Sa6bc8a43-cf2a-49cc-8b79-445bd25068cd"

ENTRY = """\
position_doubts:
  - id: GR-X-1
    kind: address
    name_in_feed: "Test station"
    checked: 2026-12-25
    lat: 37.9
    lon: 23.7
    address: "Street 1 "
    city: "Athina"
    reason: "The town is another one."
    evidence: docs/evidence/f5-d3-position-doubts/review.md
"""


def _doubt(**changes: object) -> PositionDoubt:
    fields: dict[str, object] = {
        "location_id": "GR-X-1",
        "kind": "address",
        "name_in_feed": "Test station",
        "checked": date(2026, 12, 25),
        "lat": 37.9,
        "lon": 23.7,
        "address": "AB  Melissia ",
        "city": "Chalkida",
        "reason": "r",
        "evidence": "e",
    }
    fields.update(changes)
    return PositionDoubt(**fields)  # type: ignore[arg-type]


def test_the_repo_file_holds_the_four_checked_stations() -> None:
    doubts = {d.location_id: d for d in load_position_doubts(REPO_FILE)}
    assert {k: d.kind for k, d in doubts.items()} == {
        KOKKONIS: "position",
        "GR-PPC-Scs40832-L": "address",
        "GR-PPC-Scs42080-L": "address",
        "GR-PPC-Scs32731-L": "address",
    }
    kokkonis = doubts[KOKKONIS]
    assert (kokkonis.lat, kokkonis.lon) == (35.3326, 25.336047)
    assert kokkonis.city == "Λευκώνας"
    assert kokkonis.checked == date(2026, 12, 25)
    # Copied as the feed writes them, trailing space and all.
    assert doubts["GR-PPC-Scs32731-L"].address == "AB  Melissia "


def test_an_entry_is_read_as_written(tmp_path: Path) -> None:
    path = tmp_path / "doubts.yaml"
    path.write_text(ENTRY, encoding="utf-8")
    (doubt,) = load_position_doubts(path)
    assert doubt == PositionDoubt(
        location_id="GR-X-1",
        kind="address",
        name_in_feed="Test station",
        checked=date(2026, 12, 25),
        lat=37.9,
        lon=23.7,
        address="Street 1 ",
        city="Athina",
        reason="The town is another one.",
        evidence="docs/evidence/f5-d3-position-doubts/review.md",
    )


@pytest.mark.parametrize("body", ["", "position_doubts: []\n"], ids=["empty file", "empty list"])
def test_no_entries_doubt_nothing(tmp_path: Path, body: str) -> None:
    path = tmp_path / "doubts.yaml"
    path.write_text(body, encoding="utf-8")
    assert load_position_doubts(path) == ()


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("kind: address", "kind: elsewhere"),
        ("  - id: GR-X-1\n", "  - id: ''\n"),
        ("checked: 2026-12-25", "checked: yesterday"),
        ("lat: 37.9", "lat: 50.1"),
        ("lon: 23.7", "lon: east"),
        ('city: "Athina"', "city: 12"),
        ('reason: "The town is another one."', "reason: ''"),
        ("evidence: docs/", "evidenc: docs/"),
        ('    name_in_feed: "Test station"\n', ""),
    ],
    ids=[
        "unknown kind",
        "empty id",
        "checked not a date",
        "lat outside Greece",
        "lon not a number",
        "city not text",
        "empty reason",
        "unknown key",
        "missing name",
    ],
)
def test_bad_entries_are_refused(tmp_path: Path, old: str, new: str) -> None:
    assert old in ENTRY
    path = tmp_path / "doubts.yaml"
    path.write_text(ENTRY.replace(old, new), encoding="utf-8")
    with pytest.raises(PositionDoubtsError):
        load_position_doubts(path)


def test_a_repeated_id_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "doubts.yaml"
    entry = ENTRY.removeprefix("position_doubts:\n")
    path.write_text(ENTRY + entry, encoding="utf-8")
    with pytest.raises(PositionDoubtsError, match="GR-X-1"):
        load_position_doubts(path)


def test_the_doubt_holds_while_the_feed_gives_the_checked_values() -> None:
    assert why_not_held(_doubt(), address="AB  Melissia ", city="Chalkida", metres=0.0) is None


def test_spaces_and_case_are_not_a_change() -> None:
    assert why_not_held(_doubt(), address="ab melissia", city=" CHALKIDA", metres=0.9) is None


def test_a_point_moved_by_more_than_a_metre_ends_it() -> None:
    assert why_not_held(_doubt(), address="AB  Melissia ", city="Chalkida", metres=1.1) == (
        "point_changed"
    )


@pytest.mark.parametrize(
    ("address", "city"),
    [("Lykourgou 2", "Chalkida"), ("AB  Melissia ", "Melissia")],
    ids=["address", "city"],
)
def test_a_new_address_or_town_ends_it(address: str, city: str) -> None:
    assert why_not_held(_doubt(), address=address, city=city, metres=0.0) == "address_changed"


def test_a_station_the_database_does_not_hold_ends_it() -> None:
    assert why_not_held(_doubt(), address=None, city=None, metres=None) == "location_missing"
