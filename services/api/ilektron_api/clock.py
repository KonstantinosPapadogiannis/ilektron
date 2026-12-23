"""The API's one wall-clock read (Φ3-T3).

Handlers that need "now" take it as a ``Now`` parameter instead of calling
``datetime.now()`` themselves. The N1 stale rule depends on the time of day, so tests
pin the clock with ``app.dependency_overrides[get_now]``; a suite that read the real
clock would pass or fail depending on the hour it runs at.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends


async def get_now() -> datetime:
    # async so FastAPI calls it inline rather than through its threadpool.
    return datetime.now(UTC)


Now = Annotated[datetime, Depends(get_now)]
