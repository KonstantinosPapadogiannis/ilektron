"""Each part of the fix undone on its own: the tests must catch every one.

Usage, from the repo root (``make up`` running): ``uv run python
docs/evidence/f5-tou-500/mutate.py > docs/evidence/f5-tou-500/mutations.txt``.
Every mutation edits one source file, runs the cost API tests and the engine's golden
tests, and puts the file back (also on an error). Bytecode is neither written nor read
from a cache, so a mutated module is never stale.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ROUTER = ROOT / "services/api/ilektron_api/cost/router.py"
ENGINE = ROOT / "services/api/ilektron_api/domain/tariffs/engine.py"
TESTS = [
    "services/api/tests/test_cost_integration.py",
    "services/api/tests/domain/test_tariffs_golden.py",
]

MUTATIONS = [
    (
        "the router passes start_at on unconverted",
        ROUTER,
        "start_at=_on_station_clock(body.start_at, rows[0].time_zone),",
        "start_at=body.start_at,",
    ),
    (
        "the router ignores the station zone (always Athens)",
        ROUTER,
        "zone = zone_of(time_zone)",
        "zone = zone_of(None)",
    ),
    (
        "a naive start_at goes through astimezone (the process's zone)",
        ROUTER,
        "return start_at.replace(tzinfo=zone)",
        "return start_at.astimezone(zone)",
    ),
    (
        "the periods still compare timetz()",
        ENGINE,
        "instant.time()",
        "instant.timetz()",
    ),
    (
        "FLAT still compares timetz()",
        ENGINE,
        "session.start_at.time()",
        "session.start_at.timetz()",
    ),
]


def _run() -> tuple[str, list[str]]:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_ADDOPTS": "--tb=no"}
    for cache in (ROUTER.parent / "__pycache__", ENGINE.parent / "__pycache__"):
        shutil.rmtree(cache, ignore_errors=True)
    command = ["uv", "run", "pytest", "-q", "-p", "no:cacheprovider"]
    command += ["-m", "integration or not integration", *TESTS]
    result = subprocess.run(  # noqa: S603
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    lines = result.stdout.splitlines()
    summary = next((ln for ln in reversed(lines) if re.search(r"\d+ (passed|failed)", ln)), "?")
    failed = sorted(ln.split("::", 1)[1].split(" ")[0] for ln in lines if ln.startswith("FAILED"))
    return summary.strip("= "), failed


def main() -> None:
    print("baseline (the fix as committed):", _run()[0])
    survivors = 0
    for name, path, old, new in MUTATIONS:
        original = path.read_text(encoding="utf-8")
        if original.count(old) < 1:
            raise SystemExit(f"{name}: {old!r} not found in {path.name}")
        try:
            path.write_text(original.replace(old, new), encoding="utf-8")
            summary, failed = _run()
        finally:
            path.write_text(original, encoding="utf-8")
        survivors += not failed
        print(f"\nmutation: {name} ({path.name}: {old} -> {new})")
        print(f"  {summary}; {'caught' if failed else 'SURVIVED'}")
        for test in failed:
            print(f"  failed: {test}")
    print("\nafter restoring every file:", _run()[0])
    sys.exit(1 if survivors else 0)


if __name__ == "__main__":
    main()
