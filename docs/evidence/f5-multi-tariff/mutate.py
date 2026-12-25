"""Each part of the change undone on its own: the tests must catch every one.

Usage, from the repo root (``make up`` running): ``uv run python
docs/evidence/f5-multi-tariff/mutate.py > docs/evidence/f5-multi-tariff/mutations.txt``.
Every mutation edits one source file, runs the cost API tests and the collector's swap
tests, and puts the file back (also on an error). Bytecode is neither written nor read
from a cache, so a mutated module is never stale. The dev API reloads on each edit of
the router; the dev worker does not reload and keeps the committed code.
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
SWAP = ROOT / "services/worker/ilektron_worker/collector/swap.py"
TESTS = [
    "services/api/tests/test_cost_integration.py",
    "services/worker/tests/test_swap_integration.py",
]

MUTATIONS: list[tuple[str, Path, list[tuple[str, str]]]] = [
    (
        "the router keeps the feed's order (the code before the change)",
        ROUTER,
        [
            ("ORDER BY t.id", "ORDER BY ct.position"),
            ("estimates = _dearest_first([", "estimates = (["),
        ],
    ),
    (
        "the router puts the cheapest on top",
        ROUTER,
        [("dearest = max(", "dearest = min(")],
    ),
    (
        "a tie puts the higher tariff id on top",
        ROUTER,
        [("(pair[1].total, -pair[0].id)", "(pair[1].total, pair[0].id)")],
    ),
    (
        "the alternatives keep the tariff id order",
        ROUTER,
        [("key=lambda pair: (pair[1].total, pair[0].id),", "key=lambda pair: pair[0].id,")],
    ),
    (
        "the worker links every position the feed lists (the code before the change)",
        SWAP,
        [
            ("for tariff in c.tariffs:", "for position, tariff in enumerate(c.tariffs):"),
            (
                "if digest in linked:\n"
                '                        counts["tariff_links_duplicates"] += 1\n'
                "                        continue\n"
                "                    links.append((loc.id, evse.uid, c.id, len(linked), digest))",
                "links.append((loc.id, evse.uid, c.id, position, digest))",
            ),
        ],
    ),
    (
        "the worker keeps the feed's position of each tariff (gaps after a repeat)",
        SWAP,
        [
            ("for tariff in c.tariffs:", "for position, tariff in enumerate(c.tariffs):"),
            ("c.id, len(linked), digest", "c.id, position, digest"),
        ],
    ),
    (
        "the worker does not count the repeats",
        SWAP,
        [('counts["tariff_links_duplicates"] += 1', 'counts["tariff_links_duplicates"] += 0')],
    ),
]


def _run() -> tuple[str, list[str]]:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_ADDOPTS": "--tb=no"}
    for cache in (ROUTER.parent / "__pycache__", SWAP.parent / "__pycache__"):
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
    print("baseline (the change as committed):", _run()[0])
    survivors = 0
    for name, path, edits in MUTATIONS:
        original = path.read_text(encoding="utf-8")
        mutated = original
        for old, new in edits:
            if mutated.count(old) != 1:
                raise SystemExit(f"{name}: {old!r} is not in {path.name} exactly once")
            mutated = mutated.replace(old, new)
        try:
            path.write_text(mutated, encoding="utf-8")
            summary, failed = _run()
        finally:
            path.write_text(original, encoding="utf-8")
        survivors += not failed
        print(f"\nmutation: {name} ({path.name})")
        for old, new in edits:
            print(f"  {old!r}\n    -> {new!r}")
        print(f"  {summary}; {'caught' if failed else 'SURVIVED'}")
        for test in failed:
            print(f"  failed: {test}")
    print("\nafter restoring every file:", _run()[0])
    sys.exit(1 if survivors else 0)


if __name__ == "__main__":
    main()
