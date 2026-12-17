"""``config/exclusions.yaml``: MYFAH locations that are tests, not charging points."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

DEFAULT_PATH = Path("config/exclusions.yaml")


class ExclusionsError(ValueError):
    """The file is missing a field or repeats an id."""


def load_test_location_ids(path: Path = DEFAULT_PATH) -> frozenset[str]:
    doc: Any = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries = doc.get("test_locations") or []
    ids: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict) or not entry.get("id") or not entry.get("reason"):
            raise ExclusionsError(f"{path}: every test location needs an id and a reason")
        ids.append(str(entry["id"]))
    if len(ids) != len(set(ids)):
        raise ExclusionsError(f"{path}: a test location id repeats")
    return frozenset(ids)
