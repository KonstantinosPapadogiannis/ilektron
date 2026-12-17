"""Load local MYFAH files: ``python -m ilektron_worker.collector static.zip dynamic.zip``.

Files are applied in the order given; the kind comes from the name (``dynamic`` in it or
not), as in ``python -m ilektron_worker.ocpi``. Prints one JSON line per file with the
outcome and counts that went into ``sync_runs``.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from ilektron_common.settings import get_settings
from ilektron_db.session import make_engine
from ilektron_worker.brands import load_brand_rules
from ilektron_worker.collector.swap import (
    FetchInfo,
    SwapResult,
    record_failed_run,
    swap_dynamic,
    swap_static,
)
from ilektron_worker.exclusions import load_test_location_ids
from ilektron_worker.ocpi.parse import FeedError, FeedKind, parse_dynamic, parse_static


async def main(paths: list[str]) -> int:
    settings = get_settings()
    engine = make_engine(settings)
    test_ids = load_test_location_ids(settings.config_dir / "exclusions.yaml")
    brand_rules = load_brand_rules(settings.config_dir / "brands.yaml")
    failed = False
    try:
        for name in paths:
            data = await asyncio.to_thread(Path(name).read_bytes)
            started_at, started = datetime.now(UTC), time.perf_counter()
            fetch = FetchInfo(bytes=len(data))
            dynamic = "dynamic" in Path(name).name
            result: SwapResult
            try:
                if dynamic:
                    result = await swap_dynamic(
                        engine, parse_dynamic(data), started_at=started_at, fetch=fetch
                    )
                else:
                    result = await swap_static(
                        engine,
                        parse_static(data),
                        test_location_ids=test_ids,
                        brand_rules=brand_rules,
                        started_at=started_at,
                        fetch=fetch,
                    )
            except FeedError as exc:
                kind: FeedKind = "dynamic" if dynamic else "static"
                run_id = await record_failed_run(
                    engine, kind, exc, started_at=started_at, fetch=fetch, started=started
                )
                result = SwapResult(run_id, "failed", {}, str(exc))
            failed |= result.outcome != "ok"
            line = {
                "file": name,
                "run_id": result.run_id,
                "outcome": result.outcome,
                "seconds": round(time.perf_counter() - started, 2),
                "counts": result.counts,
                "error": result.error,
            }
            print(json.dumps(line, ensure_ascii=False))
    finally:
        await engine.dispose()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
