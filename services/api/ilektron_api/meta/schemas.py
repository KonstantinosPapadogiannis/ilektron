"""Response shapes for ``/api/v1/meta``, ``/sync/status`` and ``/sources`` (plan §2.4).

``SourceOut`` only lists data actually ingested so far (ΜΥΦΑΗ, CC BY 4.0; OSM, ODbL;
Open EV Data, MIT with attribution, since Φ4-T1): OCPI appears here once its ingest
lands (plan §1.3, brief/legal.md), not before -- a license line for data we do not yet
serve would be a claim we cannot back.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class SyncRunOut(BaseModel):
    feed: str
    started_at: datetime
    finished_at: datetime | None
    outcome: str


class SyncStatusOut(BaseModel):
    latest: list[SyncRunOut]


class SourceOut(BaseModel):
    name: str
    license: str
    url: str
    attribution: str


class SourcesOut(BaseModel):
    items: list[SourceOut]


class MetaOut(BaseModel):
    api_version: str
    sync_status: SyncStatusOut
    sources: SourcesOut
