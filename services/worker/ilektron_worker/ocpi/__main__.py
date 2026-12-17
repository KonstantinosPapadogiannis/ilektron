"""Summarise MYFAH files: ``python -m ilektron_worker.ocpi static.zip dynamic.zip``.

The kind is taken from the file name (``static`` or ``dynamic`` in it). Prints one JSON
object per file with counts, the record errors and the parse time.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from ilektron_worker.ocpi.models import DynamicLocation, StaticLocation
from ilektron_worker.ocpi.parse import ParsedFeed, parse_dynamic, parse_static


def summarize_static(feed: ParsedFeed[StaticLocation]) -> dict[str, Any]:
    evses = [e for loc in feed.locations for e in loc.evses]
    return {
        "locations": len(feed.locations),
        "published": sum(loc.publish for loc in feed.locations),
        "evses": len(evses),
        "connectors": sum(len(e.connectors) for e in evses),
        "statuses": dict(Counter(e.status.value for e in evses).most_common()),
        "party_ids": len({loc.party_id for loc in feed.locations}),
        "record_errors": len(feed.errors),
    }


def summarize_dynamic(feed: ParsedFeed[DynamicLocation]) -> dict[str, Any]:
    evses = [e for loc in feed.locations for e in loc.evses]
    connectors = [c for e in evses for c in e.connectors]
    tariffs = [t for c in connectors for t in c.tariffs]
    components = [p for t in tariffs for el in t.elements for p in el.price_components]
    return {
        "locations": len(feed.locations),
        "evses": len(evses),
        "connectors": len(connectors),
        "connectors_with_tariff": sum(bool(c.tariffs) for c in connectors),
        "statuses": dict(Counter(e.status.value for e in evses).most_common()),
        "tariffs": len(tariffs),
        "distinct_tariffs": len({t.content_hash for t in tariffs}),
        "tariff_types": dict(Counter(t.type for t in tariffs).most_common()),
        "vat": dict(Counter(str(p.vat) for p in components).most_common()),
        "step_size_missing": sum(p.step_size is None for p in components),
        "record_errors": len(feed.errors),
    }


def main(paths: list[str]) -> None:
    for name in paths:
        data = Path(name).read_bytes()
        started = time.perf_counter()
        summary: dict[str, Any]
        if "dynamic" in Path(name).name:
            summary = summarize_dynamic(parse_dynamic(data))
        else:
            summary = summarize_static(parse_static(data))
        summary = {"file": name, "parse_seconds": round(time.perf_counter() - started, 2)} | summary
        print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
