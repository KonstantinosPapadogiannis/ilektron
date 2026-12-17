"""Read a MYFAH feed (zip or bare JSON) into validated OCPI models.

Two levels of failure:

- ``FeedError``: the file as a whole cannot be trusted (not a zip or JSON, cut short,
  the envelope's ``status`` is not ``ok``, no ``Locations`` list, too large). The
  collector keeps the last good snapshot and records the error in ``sync_runs``.
- ``RecordError``: one location fails validation or repeats an id. It is left out
  and reported; the rest of the file is used. The count check before the swap (drop
  of more than 10 %) protects against a file where many records fail.
"""

from __future__ import annotations

import io
import json
import zipfile
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, TypeAdapter, ValidationError

from ilektron_worker.ocpi.models import DynamicLocation, StaticLocation

FeedKind = Literal["static", "dynamic"]

ZIP_MAGIC = b"PK\x03\x04"
# The files are ~40 MB unzipped today; anything far above that is not the registry.
MAX_UNZIPPED_BYTES = 256 * 1024 * 1024
MAX_ERROR_DETAILS = 5


class FeedError(Exception):
    """The feed cannot be used at all."""


@dataclass(frozen=True)
class RecordError:
    index: int
    location_id: str | None
    messages: tuple[str, ...]


@dataclass(frozen=True)
class ParsedFeed[T: BaseModel]:
    kind: FeedKind
    locations: list[T]
    errors: list[RecordError] = field(default_factory=list)
    source_status: str = "ok"

    @property
    def received(self) -> int:
        """Locations in the file, valid or not."""
        return len(self.locations) + len(self.errors)


def read_payload(data: bytes) -> str:
    """Unzip if needed and decode UTF-8, with or without the BOM the registry sends."""
    if data.startswith(ZIP_MAGIC):
        data = _unzip_single_json(data)
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise FeedError(f"not UTF-8 at byte {exc.start}") from exc


def _unzip_single_json(data: bytes) -> bytes:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            members = [m for m in zf.infolist() if not m.is_dir()]
            if len(members) != 1 or not members[0].filename.endswith(".json"):
                names = [m.filename for m in members]
                raise FeedError(f"expected one .json in the zip, found {names}")
            member = members[0]
            if member.file_size > MAX_UNZIPPED_BYTES:
                raise FeedError(f"unzipped size {member.file_size} is over the limit")
            with zf.open(member) as fh:
                out = fh.read(MAX_UNZIPPED_BYTES + 1)
    except zipfile.BadZipFile as exc:
        raise FeedError(f"bad zip: {exc}") from exc
    if len(out) > MAX_UNZIPPED_BYTES:
        raise FeedError("unzipped size is over the limit")
    return out


def _envelope(text: str) -> tuple[list[Any], str]:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise FeedError(f"invalid JSON at line {exc.lineno} column {exc.colno}") from exc
    if not isinstance(doc, dict):
        raise FeedError("top level is not an object")
    status = doc.get("status")
    if status != "ok":
        raise FeedError(f"source status is {status!r}: {doc.get('statusDesc')!r}")
    locations = doc.get("Locations")
    if not isinstance(locations, list):
        raise FeedError("no Locations list")
    return locations, status


def _messages(exc: ValidationError) -> tuple[str, ...]:
    # Locations and messages only: input values are left out of logs and sync_runs.
    out = [
        f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
        for err in exc.errors(include_input=False, include_url=False)
    ]
    if len(out) > MAX_ERROR_DETAILS:
        out = [*out[:MAX_ERROR_DETAILS], f"... {len(out) - MAX_ERROR_DETAILS} more"]
    return tuple(out)


def _parse[T: BaseModel](data: bytes, kind: FeedKind, model: type[T]) -> ParsedFeed[T]:
    raw_locations, status = _envelope(read_payload(data))
    adapter = TypeAdapter(model)
    locations: list[T] = []
    errors: list[RecordError] = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_locations):
        location_id = raw.get("id") if isinstance(raw, dict) else None
        location_id = location_id if isinstance(location_id, str) else None
        if location_id is not None and location_id in seen:
            errors.append(RecordError(index, location_id, ("id repeats in the file",)))
            continue
        try:
            location = adapter.validate_python(raw)
        except ValidationError as exc:
            errors.append(RecordError(index, location_id, _messages(exc)))
            continue
        seen.add(location_id or "")
        locations.append(location)
    return ParsedFeed(kind=kind, locations=locations, errors=errors, source_status=status)


def parse_static(data: bytes) -> ParsedFeed[StaticLocation]:
    return _parse(data, "static", StaticLocation)


def parse_dynamic(data: bytes) -> ParsedFeed[DynamicLocation]:
    return _parse(data, "dynamic", DynamicLocation)
