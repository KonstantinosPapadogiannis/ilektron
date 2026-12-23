from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError

from ilektron_api.main import create_app
from ilektron_common.settings import Settings

# The tests' own database on the compose Redis (:6389). Never db 0: the running dev API
# keeps its rate-limit counters and summary cache there.
TEST_REDIS_URL = "redis://127.0.0.1:6389/15"


@pytest.fixture
def settings() -> Settings:
    return Settings(env="test", redis_url=TEST_REDIS_URL, _env_file=None)  # type: ignore[call-arg]


@pytest.fixture
async def redis_db() -> str:
    """Empties the tests' Redis database and returns its URL; skips without ``make up``."""
    redis = Redis.from_url(TEST_REDIS_URL)
    try:
        await redis.flushdb()
    except RedisConnectionError as exc:
        pytest.skip(f"Redis on :6389 is not reachable ({exc}); make up")
    finally:
        await redis.aclose()
    return TEST_REDIS_URL


@pytest.fixture
async def client(settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c
