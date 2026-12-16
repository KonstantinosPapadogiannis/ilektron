from __future__ import annotations

import pytest
from httpx import AsyncClient

from ilektron_common.problem import PROBLEM_MEDIA_TYPE


async def test_healthz(client: AsyncClient) -> None:
    r = await client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_unknown_route_is_problem_json(client: AsyncClient) -> None:
    r = await client.get("/v1/does-not-exist")
    assert r.status_code == 404
    assert r.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    body = r.json()
    assert body["code"] == "not_found"
    assert body["instance"] == "/v1/does-not-exist"


async def test_readyz_degraded_when_dependencies_down(client: AsyncClient) -> None:
    # Point both dependencies at closed ports: readiness must say so, not hang or 500.
    from redis.asyncio import Redis

    from ilektron_api.db.session import make_engine
    from ilektron_common.settings import Settings

    app = client._transport.app  # type: ignore[attr-defined]
    await app.state.engine.dispose()
    await app.state.redis.aclose()
    dead = Settings(env="test", postgres_port=1, redis_url="redis://127.0.0.1:1/0", _env_file=None)  # type: ignore[call-arg]
    app.state.engine = make_engine(dead)
    app.state.redis = Redis.from_url(dead.redis_url)

    r = await client.get("/readyz")
    assert r.status_code == 503
    assert r.json() == {"status": "degraded", "checks": {"db": "fail", "redis": "fail"}}


@pytest.mark.integration
async def test_readyz_ok_against_compose(client: AsyncClient) -> None:
    r = await client.get("/readyz")
    assert r.status_code == 200
    assert r.json()["checks"] == {"db": "ok", "redis": "ok"}
