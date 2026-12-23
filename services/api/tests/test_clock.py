from __future__ import annotations

from datetime import UTC

from ilektron_api.clock import get_now


async def test_the_real_clock_is_timezone_aware_utc() -> None:
    # is_stale() rejects naive datetimes; a bare datetime.now() here would 500 every
    # request that computes an effective status.
    assert (await get_now()).tzinfo is UTC
