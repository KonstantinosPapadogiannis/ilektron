"""Φ3-T9: what each Greek name and each English name finds on the dev database.

Runs ``SEARCH_SQL`` with no practical limit, for every pair in the migration's table,
and prints how many stations ``q=<Greek>`` and ``q=<English>`` find and how many of
them both do. ``REV`` picks the query: ``HEAD`` reads the router from git (run it before
``make migrate``, when the database is at 0004), ``.`` is the working tree (after).

    uv run python docs/evidence/f3-t9/counts.py REV
"""

from __future__ import annotations

import asyncio
import importlib.util
import subprocess
import sys
from pathlib import Path

from sqlalchemy import text

from ilektron_common.settings import Settings
from ilektron_db.session import make_engine

ROOT = Path(__file__).resolve().parents[3]
REV = sys.argv[1] if len(sys.argv) > 1 else "."
ROUTER = "services/api/ilektron_api/search/router.py"
MIGRATION = ROOT / "packages/py-db/migrations/versions/0005_search_aliases.py"


def _search_sql() -> str:
    if REV == ".":
        from ilektron_api.search.router import SEARCH_SQL

        return str(SEARCH_SQL.text)
    src = subprocess.run(  # noqa: S603 (fixed argv; REV is the caller's own argument)
        ["git", "show", f"{REV}:{ROUTER}"],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        cwd=ROOT,
    ).stdout
    scope: dict[str, object] = {}
    exec(compile(src, f"{REV}:{ROUTER}", "exec"), scope)  # noqa: S102
    return str(scope["SEARCH_SQL"].text)  # type: ignore[attr-defined]


def _aliases() -> dict[str, tuple[str, ...]]:
    # The table as the migration holds it; the module needs no database to import.
    spec = importlib.util.spec_from_file_location("m0005", MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    aliases: dict[str, tuple[str, ...]] = module.ALIASES
    return aliases


async def main() -> None:
    sql = text(_search_sql())
    engine = make_engine(Settings(env="test", postgres_db="ilektron"))
    async with engine.connect() as conn:
        version = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalar()
        visible = (
            await conn.execute(
                text(
                    "SELECT count(*) FROM locations"
                    " WHERE publish AND NOT is_test AND removed_at IS NULL"
                )
            )
        ).scalar()
        print(f"query from {REV}, database at {version}, {visible} visible locations")
        print(f"{'Greek':<14}{'English':<13}{'q=Greek':>8}{'q=English':>10}{'both':>6}")
        pairs = same = 0
        for name, aliases in _aliases().items():
            greek = {r.id for r in await conn.execute(sql, {"q": name, "limit": 100_000})}
            for alias in aliases:
                english = {r.id for r in await conn.execute(sql, {"q": alias, "limit": 100_000})}
                pairs, same = pairs + 1, same + (english == greek)
                print(
                    f"{name:<14}{alias:<13}{len(greek):>8}{len(english):>10}"
                    f"{len(english & greek):>6}"
                )
        print(f"{same} of {pairs} English names find exactly what the Greek name finds")
        await conn.rollback()
    await engine.dispose()


asyncio.run(main())
