from __future__ import annotations

from pathlib import Path

import pytest

from ilektron_worker.collector.swap import _rowcount
from ilektron_worker.exclusions import ExclusionsError, load_test_location_ids

REPO_FILE = Path(__file__).resolve().parents[3] / "config" / "exclusions.yaml"


def test_the_repo_file_lists_the_known_test_location() -> None:
    assert "GR-JLT-S485" in load_test_location_ids(REPO_FILE)


def test_an_empty_file_excludes_nothing(tmp_path: Path) -> None:
    path = tmp_path / "exclusions.yaml"
    path.write_text("", encoding="utf-8")
    assert load_test_location_ids(path) == frozenset()


@pytest.mark.parametrize(
    "body",
    [
        "test_locations:\n  - id: GR-X-1\n",
        "test_locations:\n  - reason: no id\n",
        "test_locations:\n  - GR-X-1\n",
        "test_locations:\n  - {id: GR-X-1, reason: a}\n  - {id: GR-X-1, reason: b}\n",
    ],
    ids=["no reason", "no id", "bare string", "repeated id"],
)
def test_bad_entries_are_refused(tmp_path: Path, body: str) -> None:
    path = tmp_path / "exclusions.yaml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ExclusionsError):
        load_test_location_ids(path)


@pytest.mark.parametrize(
    ("status", "rows"), [("UPDATE 12", 12), ("DELETE 0", 0), ("INSERT 0 7", 7)]
)
def test_rowcount_reads_the_command_tag(status: str, rows: int) -> None:
    assert _rowcount(status) == rows
