from __future__ import annotations

from datetime import time

from ilektron_api.domain.tariffs.restrictions import Restrictions


def test_no_window_always_applies() -> None:
    assert Restrictions().applies_at(time(3, 0))


def test_simple_window_is_start_inclusive_end_exclusive() -> None:
    r = Restrictions(start_time="07:00", end_time="23:00")
    assert r.applies_at(time(7, 0))
    assert r.applies_at(time(22, 59))
    assert not r.applies_at(time(23, 0))
    assert not r.applies_at(time(6, 59))


def test_wrapping_window_crosses_midnight() -> None:
    r = Restrictions(start_time="23:00", end_time="07:00")
    assert r.applies_at(time(23, 30))
    assert r.applies_at(time(1, 0))
    assert r.applies_at(time(6, 59))
    assert not r.applies_at(time(12, 0))


def test_end_time_midnight_means_end_of_day() -> None:
    r = Restrictions(start_time="20:00", end_time="00:00")
    assert r.applies_at(time(23, 59))
    assert r.applies_at(time(20, 0))
    assert not r.applies_at(time(19, 59))


def test_only_start_time_runs_to_midnight() -> None:
    r = Restrictions(start_time="22:00")
    assert r.applies_at(time(23, 59))
    assert not r.applies_at(time(21, 59))
