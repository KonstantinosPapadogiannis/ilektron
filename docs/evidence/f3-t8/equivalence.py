"""Φ3-T8: the merged queries answer exactly what the old ones did, on the dev database.

The old stations router is loaded from HEAD (``git show``), the new one is the working
tree; both run inside one REPEATABLE READ, READ ONLY transaction, so they see the same
snapshot while the worker keeps syncing. Then each is timed on the same snapshot.

    uv run python docs/evidence/f3-t8/equivalence.py [REV]
"""

from __future__ import annotations

import asyncio
import statistics
import subprocess
import sys
import time
import types
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession

import ilektron_api.stations.router as new
from ilektron_common.problem import ProblemError
from ilektron_common.settings import Settings
from ilektron_db.session import make_engine

REV = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
src = subprocess.run(  # noqa: S603 (fixed argv; REV is the caller's own argument)
    ["git", "show", f"{REV}:services/api/ilektron_api/stations/router.py"],  # noqa: S607
    capture_output=True,
    text=True,
    check=True,
).stdout
old = types.ModuleType("old_router")
sys.modules["old_router"] = old
exec(compile(src, f"{REV}:stations/router.py", "exec"), old.__dict__)  # noqa: S102


async def outcome(call: Awaitable[Any]) -> Any:
    try:
        return (await call).model_dump(mode="json")
    except ProblemError as exc:
        return ("problem", exc.problem.model_dump(mode="json"))


def summary_key(s: dict[str, Any]) -> dict[str, Any]:
    # The old order of sockets came from a hash aggregate: compare them as a set.
    return s | {"sockets": sorted((x["socket"], x["count"]) for x in s["sockets"])}


async def main() -> None:
    engine = make_engine(Settings(env="test", postgres_db="ilektron"))
    statements = 0

    def count(*_: Any) -> None:
        nonlocal statements
        statements += 1

    event.listen(engine.sync_engine, "before_cursor_execute", count)
    async with engine.connect() as conn:
        conn = await conn.execution_options(
            isolation_level="REPEATABLE READ", postgresql_readonly=True
        )
        await conn.begin()
        session = AsyncSession(bind=conn)
        now = datetime.now(UTC)
        visible = [
            r.id
            for r in await session.execute(
                text(
                    "SELECT id FROM locations"
                    " WHERE publish AND NOT is_test AND removed_at IS NULL ORDER BY id"
                )
            )
        ]
        hidden = [
            r.id
            for r in await session.execute(
                text(
                    "SELECT id FROM locations"
                    " WHERE NOT (publish AND NOT is_test AND removed_at IS NULL) ORDER BY id"
                )
            )
        ]
        busiest = [
            r.location_id
            for r in await session.execute(
                text(
                    "SELECT e.location_id FROM status_events se JOIN evses e ON e.id = se.evse_id"
                    " GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 150"
                )
            )
        ]
        events = (await session.execute(text("SELECT count(*) FROM status_events"))).scalar()
        print(f"snapshot at {now:%Y-%m-%d %H:%M:%S} UTC")
        print(
            f"  {len(visible)} visible locations, {len(hidden)} hidden,"
            f" {events} status events; old router from {REV}"
        )

        # ---- equivalence ----
        print("\n## equivalence (old router vs new, same snapshot)")
        a = summary_key(await outcome(old._compute_summary(session, now)))
        b = summary_key(await outcome(new._compute_summary(session, now)))
        assert a == b, (a, b)
        print(
            f"summary: equal ({b['total_stations']} stations, {b['total_evses']} EVSEs,"
            f" {len(b['stations_by_brand'])} brands, {len(b['sockets'])} socket labels,"
            f" most powerful {[s['id'] for s in b['most_powerful']]})"
        )

        for limit in (100, 7):
            for status in (None, "available"):
                pages, items, cursor = 0, 0, None
                while True:
                    kw: dict[str, Any] = {
                        "now": now,
                        "status": status,
                        "limit": limit,
                        "cursor": cursor,
                    }
                    a = await outcome(old.list_stations(session, **kw))
                    b = await outcome(new.list_stations(session, **kw))
                    assert a == b, (limit, status, cursor)
                    pages, items, cursor = pages + 1, items + len(b["items"]), b["next_cursor"]
                    if cursor is None:
                        break
                print(
                    f"list limit={limit} status={status}: {pages} pages equal,"
                    f" {items} stations walked"
                )

        unknown = ["GR-NO-SUCH-STATION", "", "GR-HEC-SR010 t"]
        found = empty = missing = 0
        for sid in [*visible, *hidden, *unknown]:
            a = await outcome(old.get_station_tariffs(sid, session))
            b = await outcome(new.get_station_tariffs(sid, session))
            assert a == b, sid
            if isinstance(b, tuple):
                missing += 1
            elif b["tariffs"]:
                found += 1
            else:
                empty += 1
        print(
            f"tariffs: {len(visible) + len(hidden) + len(unknown)} ids equal"
            f" ({found} with tariffs, {empty} without, {missing} 404)"
        )

        sample = list(dict.fromkeys([*busiest, *visible[::40], *hidden[:20], *unknown]))
        walked = 0
        for sid in sample:
            for limit in (25, 1):
                cursor = None
                for _ in range(3):
                    kw = {"limit": limit, "cursor": cursor}
                    a = await outcome(old.get_station_history(sid, session, **kw))
                    b = await outcome(new.get_station_history(sid, session, **kw))
                    assert a == b, (sid, limit, cursor)
                    walked += 1
                    if isinstance(b, tuple) or b["next_cursor"] is None:
                        break
                    cursor = b["next_cursor"]
        print(f"history: {len(sample)} ids, {walked} pages equal (limit 25 and 1, up to 3 pages)")

        # ---- statements and time ----
        print("\n## statements and time per call (median of 15 runs, same snapshot)")
        busy = busiest[0]
        cases: list[tuple[str, Callable[[Any], Awaitable[Any]]]] = [
            ("summary (uncached)", lambda m: m._compute_summary(session, now)),
            (
                "list limit=25",
                lambda m: m.list_stations(session, now=now, status=None, limit=25, cursor=None),
            ),
            (
                "list limit=100",
                lambda m: m.list_stations(session, now=now, status=None, limit=100, cursor=None),
            ),
            (f"tariffs {busy}", lambda m: m.get_station_tariffs(busy, session)),
            (
                f"history {busy}",
                lambda m: m.get_station_history(busy, session, limit=25, cursor=None),
            ),
        ]
        for name, call in cases:
            line = f"{name:<36}"
            for label, module in (("old", old), ("new", new)):
                await call(module)  # warm
                runs = []
                for _ in range(15):
                    statements = 0
                    t0 = time.perf_counter()
                    await call(module)
                    runs.append((time.perf_counter() - t0) * 1000)
                line += f"  {label}: {statements} stmt {statistics.median(runs):7.2f} ms"
            print(line)
        await conn.rollback()
    await engine.dispose()


asyncio.run(main())
