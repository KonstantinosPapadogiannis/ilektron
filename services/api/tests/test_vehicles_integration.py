"""``GET /v1/vehicles`` and ``GET /v1/vehicles/{id}`` (Φ4-T1, ADR 0022) against the real
schema (``make up``, Postgres on :5442, Redis db 15). The rows are seeded by hand here;
the worker's import is covered by its own tests.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_api.main import create_app
from ilektron_common.problem import PROBLEM_MEDIA_TYPE
from ilektron_common.settings import Settings
from ilektron_db.session import driver_connection, make_engine
from ilektron_db.testing import DATA_TABLES, alembic, make_test_settings, recreate_database

pytestmark = pytest.mark.integration

TESLA = "f971d26b-2207-45d1-869b-6721d0b38a9b"
ID3 = "438d036a-66dd-4dd0-8d0c-eeaa4e1e82cb"
SPRING = "005874fa-8049-4ee7-925c-d46134d024d4"
BYD3 = "86af5836-55f8-473a-a1dd-aabe159856c0"
EQA = "00000000-0000-4000-8000-00000000e9a0"
UNKNOWN = "00000000-0000-4000-8000-0000000000ff"
FLEET_TS = Path(__file__).resolve().parents[3] / "apps/web/src/lib/fleet.ts"
CURVE = [{"soc": 0, "kw": 150.0}, {"soc": 50, "kw": 120.0}, {"soc": 100, "kw": 20.0}]


@pytest.fixture(scope="session")
async def migrated_db() -> Settings:
    settings = make_test_settings()
    try:
        await recreate_database(settings)
    except OSError as exc:
        pytest.skip(f"Postgres on :{settings.postgres_port} is not reachable ({exc}); make up")
    alembic(settings, "upgrade", "head")
    return settings


@pytest.fixture
async def engine(migrated_db: Settings) -> AsyncIterator[AsyncEngine]:
    eng = make_engine(migrated_db)
    async with driver_connection(eng) as conn:
        await conn.execute(f"TRUNCATE {', '.join(DATA_TABLES)} RESTART IDENTITY CASCADE")
        await conn.executemany(
            "INSERT INTO vehicles (id, brand, model, variant, release_year, usable_kwh,"
            " consumption_kwh_100km, obc_kw, ac_phases, ac_ports, dc_max_kw, dc_ports,"
            " dc_curve, dc_curve_is_default, source, source_url)"
            " VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13::jsonb, $14,"
            " $15, $16)",
            [
                (uuid.UUID(TESLA), "Tesla", "Model Y", "Long Range AWD", 2025, 75.0, 16.9,
                 11.0, 3, ["type2"], 250.0, ["ccs"], json.dumps(CURVE), True,
                 "open-ev-data", "https://example.org/ev-data.json"),
                (uuid.UUID(ID3), "Volkswagen", "ID.3", "Pro S", 2023, 77.0, 15.5,
                 11.0, 3, ["type2"], 175.0, ["ccs"], None, False,
                 "open-ev-data", "https://example.org/ev-data.json"),
                (uuid.UUID(SPRING), "Dacia", "Spring Electric 45", None, None, 25.0, 13.9,
                 None, None, [], None, [], None, False,
                 "extra", "https://example.org/brochure.pdf"),
                # Its key, " bid 3", holds "id3" across a word start (y folds to i).
                (uuid.UUID(BYD3), "BYD", "3", None, 2022, 49.9, 16.7,
                 7.0, 1, ["type2"], 80.0, ["ccs"], None, False,
                 "open-ev-data", "https://example.org/ev-data.json"),
                # The catalogue writes the make «Mercedes»; the web writes «Mercedes-Benz».
                (uuid.UUID(EQA), "Mercedes", "EQA", "250", 2021, 66.5, 17.7,
                 11.0, 3, ["type2"], 100.0, ["ccs"], None, False,
                 "open-ev-data", "https://example.org/ev-data.json"),
            ],
        )  # fmt: skip
    yield eng
    await eng.dispose()


@pytest.fixture
async def client(engine: AsyncEngine, redis_db: str) -> AsyncIterator[AsyncClient]:
    settings = Settings(  # type: ignore[call-arg]
        env="test", postgres_db=engine.url.database, redis_url=redis_db, _env_file=None
    )
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        app.state.engine = engine
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


def _ids(*ids: str) -> list[tuple[str, str]]:
    return [("ids", i) for i in ids]


async def _list(client: AsyncClient, params: Any) -> dict[str, Any]:
    r = await client.get("/v1/vehicles", params=params)
    assert r.status_code == 200, r.text
    body: dict[str, Any] = r.json()
    return body


async def _problem(client: AsyncClient, url: str, params: Any, status: int) -> dict[str, Any]:
    r = await client.get(url, params=params)
    assert r.status_code == status, r.text
    assert r.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    body: dict[str, Any] = r.json()
    return body


# --- by ids ---------------------------------------------------------------------------


async def test_ids_come_back_in_the_order_asked_with_the_missing_listed(
    client: AsyncClient,
) -> None:
    body = await _list(client, _ids(SPRING, UNKNOWN, TESLA, SPRING))
    assert [v["id"] for v in body["items"]] == [SPRING, TESLA]
    assert body["missing"] == [UNKNOWN]


async def test_a_vehicle_carries_its_specs_curve_and_source(client: AsyncClient) -> None:
    (tesla,) = (await _list(client, _ids(TESLA)))["items"]
    assert tesla == {
        "id": TESLA,
        "brand": "Tesla",
        "model": "Model Y",
        "variant": "Long Range AWD",
        "release_year": 2025,
        "usable_kwh": 75.0,
        "consumption_kwh_100km": 16.9,
        "obc_kw": 11.0,
        "ac_phases": 3,
        "ac_ports": ["type2"],
        "dc_max_kw": 250.0,
        "dc_ports": ["ccs"],
        "dc_curve": CURVE,
        "dc_curve_is_default": True,
        "source": "open-ev-data",
        "source_url": "https://example.org/ev-data.json",
    }


async def test_nulls_come_back_as_null(client: AsyncClient) -> None:
    (spring,) = (await _list(client, _ids(SPRING)))["items"]
    assert spring["variant"] is None and spring["release_year"] is None
    assert spring["obc_kw"] is None and spring["ac_phases"] is None
    assert spring["dc_max_kw"] is None and spring["dc_curve"] is None
    assert spring["ac_ports"] == [] and spring["dc_ports"] == []
    assert spring["source"] == "extra"


async def test_ids_joined_by_commas_are_rejected(client: AsyncClient) -> None:
    body = await _problem(client, "/v1/vehicles", {"ids": f"{TESLA},{ID3}"}, 422)
    assert body["code"] == "validation_failed"


async def test_more_than_100_ids_are_rejected(client: AsyncClient) -> None:
    many = [str(uuid.UUID(int=i)) for i in range(101)]
    body = await _problem(client, "/v1/vehicles", _ids(*many), 422)
    assert body["code"] == "validation_failed"


async def test_100_ids_are_accepted(client: AsyncClient) -> None:
    many = [TESLA, *(str(uuid.UUID(int=i)) for i in range(99))]
    body = await _list(client, _ids(*many))
    assert [v["id"] for v in body["items"]] == [TESLA]
    assert len(body["missing"]) == 99


# --- by query -------------------------------------------------------------------------


@pytest.mark.parametrize("query", ["id3", "ID.3", "id 3", "Volkswagen ID.3", "pro s"])
async def test_the_query_finds_a_model_however_it_is_spelt(client: AsyncClient, query: str) -> None:
    body = await _list(client, {"query": query})
    assert [v["id"] for v in body["items"]] == [ID3]
    assert body["missing"] == []


@pytest.mark.parametrize("query", ["τέσλα", "ΤΕΣΛΑ", "tesla model y", "long range awd"])
async def test_the_query_finds_greek_and_folded_spellings(client: AsyncClient, query: str) -> None:
    body = await _list(client, {"query": query})
    assert [v["id"] for v in body["items"]] == [TESLA]


@pytest.mark.parametrize("query", ["Mercedes-Benz EQA", "mercedes eqa", "benz eqa", "mercedesbenz"])
async def test_the_query_finds_the_make_as_its_maker_writes_it(
    client: AsyncClient, query: str
) -> None:
    body = await _list(client, {"query": query})
    assert [v["id"] for v in body["items"]] == [EQA]


def _web_brand_names() -> dict[str, str]:
    text = FLEET_TS.read_text(encoding="utf-8")
    block = re.search(r"const BRAND_NAMES\b[^=]*= new Map\(\[(.*?)\]\);", text, re.DOTALL)
    assert block, f"BRAND_NAMES not found in {FLEET_TS}"
    return dict(re.findall(r'\["([^"]+)", "([^"]+)"\]', block.group(1)))


async def test_the_database_spells_each_make_as_the_web_does(engine: AsyncEngine) -> None:
    web = _web_brand_names()
    assert len(web) >= 8
    async with driver_connection(engine) as conn:
        rows = await conn.fetch("SELECT brand, name FROM vehicle_brand_names()")
        assert {r["brand"]: r["name"] for r in rows} == web
        for brand, name in web.items():
            assert await conn.fetchval("SELECT vehicle_brand_name($1)", brand) == name
        assert await conn.fetchval("SELECT vehicle_brand_name('Tesla')") == "Tesla"
        keys = dict(await conn.fetch("SELECT id::text, search_key FROM vehicles"))
    # The maker's spelling follows the catalogue's only where the two differ.
    assert keys[EQA] == " mercedes mercedes benz eqa 250"
    assert keys[TESLA] == " tesla model i log rage aod"


async def test_every_word_has_to_match(client: AsyncClient) -> None:
    assert (await _list(client, {"query": "tesla id3"}))["items"] == []


async def test_a_word_matches_from_the_start_of_a_word_only(client: AsyncClient) -> None:
    # "3" starts a word in both keys; "id3" runs on from " id" in the ID.3's only, not
    # from inside " bid".
    assert [v["id"] for v in (await _list(client, {"query": "3"}))["items"]] == [BYD3, ID3]
    assert [v["id"] for v in (await _list(client, {"query": "id3"}))["items"]] == [ID3]
    for query in ("esla", "pring", "odel", "olkswagen"):
        assert (await _list(client, {"query": query}))["items"] == [], query


@pytest.mark.parametrize("query", ["...", " - ", "zzzz"])
async def test_a_query_with_no_match_or_no_letters_finds_nothing(
    client: AsyncClient, query: str
) -> None:
    assert (await _list(client, {"query": query}))["items"] == []


async def test_results_are_sorted_by_name_and_limited(client: AsyncClient) -> None:
    # "s" starts a word in two keys: " spring" and the ID.3's " s".
    body = await _list(client, {"query": "s"})
    assert [v["brand"] for v in body["items"]] == ["Dacia", "Volkswagen"]
    body = await _list(client, {"query": "s", "limit": 1})
    assert [v["brand"] for v in body["items"]] == ["Dacia"]


@pytest.mark.parametrize(
    "params",
    [
        {},
        [("query", "tesla"), ("ids", TESLA)],
        {"query": ""},
        {"query": "x" * 101},
        {"query": "tesla", "limit": 0},
        {"query": "tesla", "limit": 101},
        {"ids": "not-a-uuid"},
    ],
)
async def test_bad_parameters_are_validation_failed(client: AsyncClient, params: Any) -> None:
    body = await _problem(client, "/v1/vehicles", params, 422)
    assert body["code"] == "validation_failed"


# --- one vehicle ------------------------------------------------------------------------


async def test_one_vehicle_by_id(client: AsyncClient) -> None:
    r = await client.get(f"/v1/vehicles/{TESLA}")
    assert r.status_code == 200
    assert r.json()["dc_curve"] == CURVE


async def test_an_unknown_vehicle_is_404_problem_json(client: AsyncClient) -> None:
    body = await _problem(client, f"/v1/vehicles/{UNKNOWN}", None, 404)
    assert body["code"] == "not_found"
    assert body["instance"] == f"/v1/vehicles/{UNKNOWN}"


async def test_a_bad_vehicle_id_is_validation_failed(client: AsyncClient) -> None:
    body = await _problem(client, "/v1/vehicles/not-a-uuid", None, 422)
    assert body["code"] == "validation_failed"
