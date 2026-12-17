"""``make sync-once``: one conditional-GET pass of both feeds, then exit.

Static first, then dynamic — the same order the worker uses on startup. Prints one JSON
line per feed with the outcome and counts, same shape as ``python -m ilektron_worker.collector``.
Exit code is non-zero if either feed ends up ``rejected`` or ``failed`` (``not_modified``
and ``ok`` are both success).
"""

from __future__ import annotations

import asyncio
import json
import sys

import httpx

from ilektron_common.settings import get_settings
from ilektron_db.session import make_engine
from ilektron_worker.brands import load_brand_rules
from ilektron_worker.collector.sync import sync_feed
from ilektron_worker.exclusions import load_test_location_ids


async def main() -> int:
    settings = get_settings()
    engine = make_engine(settings)
    test_location_ids = load_test_location_ids(settings.config_dir / "exclusions.yaml")
    brand_rules = load_brand_rules(settings.config_dir / "brands.yaml")
    failed = False
    try:
        async with httpx.AsyncClient() as client:
            for feed in ("static", "dynamic"):
                result = await sync_feed(
                    engine,
                    client,
                    feed,
                    test_location_ids=test_location_ids,
                    brand_rules=brand_rules,
                )
                failed |= result.outcome not in ("ok", "not_modified")
                print(
                    json.dumps(
                        {
                            "feed": feed,
                            "run_id": result.run_id,
                            "outcome": result.outcome,
                            "counts": result.counts,
                            "error": result.error,
                        },
                        ensure_ascii=False,
                    )
                )
    finally:
        await engine.dispose()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
