"""Pytest plugin for the Φ3-T3 evidence: run the session at a pinned wall-clock instant.

Loaded with ``-p night_clock``. ``ILEKTRON_FAKE_NOW`` (ISO 8601, default 02:00 Athens)
moves the process clock with time-machine, ticking from there, so module-level
``datetime.now()`` calls in the tests and the API's own clock both see it.
"""

from __future__ import annotations

import os
from datetime import datetime
from zoneinfo import ZoneInfo

import time_machine

_traveller: time_machine.travel | None = None


def pytest_configure(config: object) -> None:
    global _traveller
    when = datetime.fromisoformat(os.environ.get("ILEKTRON_FAKE_NOW", "2026-12-24T02:00:00+02:00"))
    _traveller = time_machine.travel(when, tick=True)
    _traveller.start()


def pytest_report_header(config: object) -> str:
    return (
        f"wall clock pinned by time-machine: {datetime.now(ZoneInfo('Europe/Athens')).isoformat()}"
    )


def pytest_unconfigure(config: object) -> None:
    if _traveller is not None:
        _traveller.stop()
