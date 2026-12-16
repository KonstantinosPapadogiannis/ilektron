from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from ilektron_worker.main import HEARTBEAT, _heartbeat, register_jobs


def test_register_jobs_adds_heartbeat() -> None:
    scheduler = AsyncIOScheduler(timezone="UTC")
    register_jobs(scheduler)
    assert [j.id for j in scheduler.get_jobs()] == ["heartbeat"]


def test_heartbeat_sets_gauge() -> None:
    _heartbeat()
    assert HEARTBEAT._value.get() > 0  # type: ignore[attr-defined]
