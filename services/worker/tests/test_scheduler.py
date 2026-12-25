from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from ilektron_worker import main
from ilektron_worker.collector.swap import SwapResult
from ilektron_worker.main import HEARTBEAT, _heartbeat, _run_sync, register_jobs
from ilektron_worker.position_doubts import PositionDoubt

DOUBT = PositionDoubt(
    location_id="GR-X-1",
    kind="position",
    name_in_feed="Test station",
    checked=date(2026, 12, 25),
    lat=37.9,
    lon=23.7,
    address="Street 1",
    city="Athina",
    reason="r",
    evidence="e",
)


def test_register_jobs_adds_heartbeat() -> None:
    scheduler = AsyncIOScheduler(timezone="UTC")
    register_jobs(scheduler)
    assert [j.id for j in scheduler.get_jobs()] == ["heartbeat"]


def test_heartbeat_sets_gauge() -> None:
    _heartbeat()
    assert HEARTBEAT._value.get() > 0  # type: ignore[attr-defined]


def test_the_static_job_carries_the_position_doubts() -> None:
    scheduler = AsyncIOScheduler(timezone="UTC")
    register_jobs(scheduler, engine=object(), client=object(), position_doubts=(DOUBT,))  # type: ignore[arg-type]
    jobs = {j.id: j for j in scheduler.get_jobs()}
    assert jobs["sync-static"].args[-1] == (DOUBT,)
    assert jobs["sync-dynamic"].args[-1] == ()


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, Any]]:
    seen: list[tuple[str, Any]] = []

    async def sync_feed(*args: Any, **kwargs: Any) -> SwapResult:
        seen.append(("sync", args[2]))
        return SwapResult(1, "failed", {}, "fetch failed")

    async def reconcile(engine: Any, doubts: Any, **kwargs: Any) -> dict[str, int]:
        seen.append(("reconcile", doubts))
        return {"held": 1, "opened": 0, "closed": 0, "not_held": 0}

    monkeypatch.setattr(main, "sync_feed", sync_feed)
    monkeypatch.setattr(main, "reconcile_position_doubts", reconcile)
    return seen


async def test_every_static_sync_is_followed_by_the_doubts(calls: list[tuple[str, Any]]) -> None:
    # Whatever the sync's outcome: a failed run leaves the last good rows, which the
    # doubts were checked against.
    await _run_sync(object(), object(), "static", frozenset(), (), (DOUBT,))  # type: ignore[arg-type]
    assert calls == [("sync", "static"), ("reconcile", (DOUBT,))]


async def test_a_dynamic_sync_leaves_the_doubts_alone(calls: list[tuple[str, Any]]) -> None:
    await _run_sync(object(), object(), "dynamic", frozenset(), (), (DOUBT,))  # type: ignore[arg-type]
    assert calls == [("sync", "dynamic")]


async def test_a_failed_reconcile_is_not_fatal(
    calls: list[tuple[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*args: Any, **kwargs: Any) -> dict[str, int]:
        raise RuntimeError("database gone")

    monkeypatch.setattr(main, "reconcile_position_doubts", broken)
    await _run_sync(object(), object(), "static", frozenset(), (), (DOUBT,))  # type: ignore[arg-type]
    assert calls == [("sync", "static")]
