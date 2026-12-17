from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ilektron_api.stations.staleness import EffectiveStatus, effective_status


def test_fresh_operator_keeps_real_status() -> None:
    now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
    last_change = now - timedelta(minutes=5)
    result = effective_status("AVAILABLE", last_change, now)
    assert result == EffectiveStatus(status="AVAILABLE", stale=False)


def test_stale_operator_masks_available_as_unknown() -> None:
    now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
    last_change = now - timedelta(hours=3)
    result = effective_status("AVAILABLE", last_change, now)
    assert result == EffectiveStatus(status="UNKNOWN", stale=True)


def test_operator_never_seen_is_stale_during_the_day_window() -> None:
    now = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
    result = effective_status("CHARGING", None, now)
    assert result == EffectiveStatus(status="UNKNOWN", stale=True)


def test_quiet_operator_outside_the_night_window_is_not_masked() -> None:
    # 02:00 Athens (00:00 UTC in December) is outside the 07:00-23:00 check window.
    now = datetime(2026, 12, 17, 0, 0, tzinfo=UTC)
    last_change = now - timedelta(hours=5)
    result = effective_status("AVAILABLE", last_change, now)
    assert result == EffectiveStatus(status="AVAILABLE", stale=False)
