"""When the forecast is asked of MET again, and what is served meanwhile (ADR 0029)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ilektron_api.domain.weather.advice import Forecast, Step
from ilektron_api.weather.cache import WeatherCache
from ilektron_api.weather.client import Fetched, WeatherUnavailable

T0 = datetime(2026, 12, 24, 17, 0, tzinfo=UTC)
LM = "Thu, 24 Dec 2026 17:26:56 GMT"


def forecast(temp: float) -> Forecast:
    return Forecast(updated_at=T0, steps=(Step(T0, temp),))


class MemoryStore:
    """Redis's GET / SET EX / SET NX EX on a dict, with time on the test's clock."""

    def __init__(self) -> None:
        self.data: dict[str, tuple[str, datetime]] = {}
        self.now = T0
        self.down = False

    def _live(self, key: str) -> str | None:
        item = self.data.get(key)
        if item is None or item[1] <= self.now:
            return None
        return item[0]

    async def get(self, key: str) -> str | None:
        if self.down:
            raise ConnectionError
        return self._live(key)

    async def set(self, key: str, value: str, ex: int) -> None:
        if self.down:
            raise ConnectionError
        self.data[key] = (value, self.now + timedelta(seconds=ex))

    async def set_nx(self, key: str, value: str, ex: int) -> bool:
        if self.down:
            raise ConnectionError
        if self._live(key) is not None:
            return False
        self.data[key] = (value, self.now + timedelta(seconds=ex))
        return True


class FakeMet:
    def __init__(self) -> None:
        self.calls: list[str | None] = []
        self.answers: list[Fetched | Exception] = []

    async def fetch(
        self,
        lat: float,
        lon: float,
        *,
        altitude_m: int | None = None,
        if_modified_since: str | None = None,
    ) -> Fetched:
        self.calls.append(if_modified_since)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture
def store() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def met() -> FakeMet:
    return FakeMet()


def cache(store: MemoryStore, met: FakeMet) -> WeatherCache:
    return WeatherCache(store, met, min_interval=timedelta(hours=3))


async def get(c: WeatherCache, store: MemoryStore, at: datetime) -> Forecast | None:
    store.now = at
    return await c.forecast(37.97534, 23.73494, at)


async def test_first_request_fetches_and_stores(store: MemoryStore, met: FakeMet) -> None:
    met.answers = [Fetched(forecast(10), T0 + timedelta(hours=4), LM)]
    c = cache(store, met)
    assert await get(c, store, T0) == forecast(10)
    assert met.calls == [None]
    assert any(key.endswith(":37.98:23.73") for key in store.data)


async def test_no_request_before_expires(store: MemoryStore, met: FakeMet) -> None:
    met.answers = [Fetched(forecast(10), T0 + timedelta(hours=4), LM)]
    c = cache(store, met)
    await get(c, store, T0)
    assert await get(c, store, T0 + timedelta(hours=3, minutes=59)) == forecast(10)
    assert len(met.calls) == 1


async def test_after_expires_but_within_3_hours_no_request(
    store: MemoryStore, met: FakeMet
) -> None:
    # MET's Expires was 13 minutes ahead live: the 3-hour rule decides.
    met.answers = [Fetched(forecast(10), T0 + timedelta(minutes=13), LM)]
    c = cache(store, met)
    await get(c, store, T0)
    assert await get(c, store, T0 + timedelta(hours=2, minutes=59)) == forecast(10)
    assert len(met.calls) == 1


async def test_after_3_hours_revalidates_with_if_modified_since_and_304(
    store: MemoryStore, met: FakeMet
) -> None:
    met.answers = [
        Fetched(forecast(10), T0 + timedelta(minutes=13), LM),
        Fetched(None, T0 + timedelta(hours=3, minutes=30), None),
    ]
    c = cache(store, met)
    await get(c, store, T0)
    assert await get(c, store, T0 + timedelta(hours=3)) == forecast(10)
    assert met.calls == [None, LM]
    # Revalidated: served again without a request until 3 hours after the 304.
    assert await get(c, store, T0 + timedelta(hours=5, minutes=59)) == forecast(10)
    assert len(met.calls) == 2


async def test_a_new_body_replaces_the_old(store: MemoryStore, met: FakeMet) -> None:
    met.answers = [
        Fetched(forecast(10), T0, LM),
        Fetched(forecast(12), T0 + timedelta(hours=4), "Thu, 24 Dec 2026 20:26:56 GMT"),
    ]
    c = cache(store, met)
    await get(c, store, T0)
    assert await get(c, store, T0 + timedelta(hours=3)) == forecast(12)


@pytest.mark.parametrize("error", [WeatherUnavailable("429"), WeatherUnavailable("timeout")])
async def test_failed_refresh_never_serves_the_old_forecast(
    store: MemoryStore, met: FakeMet, error: Exception
) -> None:
    met.answers = [Fetched(forecast(10), T0, LM), error]
    c = cache(store, met)
    await get(c, store, T0)
    assert await get(c, store, T0 + timedelta(hours=3)) is None
    # The failed attempt counts as a request: none again for 3 hours, and the old
    # forecast is still not served in that time.
    assert await get(c, store, T0 + timedelta(hours=4)) is None
    assert len(met.calls) == 2


async def test_first_request_failing_is_none(store: MemoryStore, met: FakeMet) -> None:
    met.answers = [WeatherUnavailable("403")]
    assert await get(cache(store, met), store, T0) is None


async def test_redis_down_asks_nothing(store: MemoryStore, met: FakeMet) -> None:
    store.down = True
    assert await get(cache(store, met), store, T0) is None
    assert met.calls == []


async def test_nearby_points_share_one_request(store: MemoryStore, met: FakeMet) -> None:
    met.answers = [Fetched(forecast(10), T0 + timedelta(hours=4), LM)]
    c = cache(store, met)
    store.now = T0
    await c.forecast(37.9751, 23.7349, T0)
    await c.forecast(37.9849, 23.7251, T0)
    assert len(met.calls) == 1
