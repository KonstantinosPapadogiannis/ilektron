"""``GET /api/v1/vehicles`` and ``/vehicles/{id}`` (plan §2.4, Φ4-T1, ADR 0022).

The list answers one of two questions: the vehicles of these ids (the fleet's cards
and the planner, ``?ids=A&ids=B`` as in ``/v1/status``), or the vehicles matching a
query (a picker). The query is folded with ``search_fold`` (ADR 0018) and split into
words of letters and digits, the way ``vehicles.search_key`` is, and every word must
start where a word of the key starts, its letters free to run on across the key's
spaces: «id3», «ID.3» and «Volkswagen id 3» all find the ID.3, «τέσλα» finds Tesla, and
«id3» does not find «BYD 3», whose key is " bid 3". Each request is one statement
(ADR 0019).
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.vehicles.schemas import CurvePointOut, VehicleList, VehicleOut
from ilektron_common.problem import ProblemError
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1/vehicles", tags=["vehicles"])

MAX_IDS = 100
MAX_LIMIT = 100

COLUMNS = """
    v.id, v.brand, v.model, v.variant, v.release_year, v.usable_kwh,
    v.consumption_kwh_100km, v.obc_kw, v.ac_phases, v.ac_ports, v.dc_max_kw, v.dc_ports,
    v.dc_curve, v.dc_curve_is_default, v.source, v.source_url
"""

# COLUMNS is the fixed list above, never a value.
BY_IDS = f"SELECT {COLUMNS} FROM vehicles v WHERE v.id = ANY(:ids)"  # noqa: S608

# Words split on white space, each stripped to [a-z0-9] after the fold, so «ID.3» is one
# word, "id3". Each becomes a regular expression that starts at a space of the key and
# allows one between any two of its characters: "id3" is ' i ?d ?3'. The characters are
# only [a-z0-9], so none needs escaping. A query with no word left (only punctuation)
# matches nothing rather than everything.
BY_QUERY = f"""
    WITH q AS (
        SELECT array_agg(' ' || array_to_string(regexp_split_to_array(w.word, ''), ' ?'))
            AS patterns
        FROM regexp_split_to_table(search_fold(:query), '\\s+') AS t(token),
            LATERAL (SELECT regexp_replace(t.token, '[^a-z0-9]', '', 'g') AS word) AS w
        WHERE w.word <> ''
    )
    SELECT {COLUMNS}
    FROM vehicles v, q
    WHERE q.patterns IS NOT NULL AND v.search_key ~ ALL (q.patterns)
    ORDER BY v.brand, v.model, v.variant NULLS FIRST, v.release_year DESC NULLS LAST, v.id
    LIMIT :limit
"""  # noqa: S608


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


def _vehicle(r: RowMapping) -> VehicleOut:
    curve = r["dc_curve"]
    return VehicleOut(
        id=r["id"],
        brand=r["brand"],
        model=r["model"],
        variant=r["variant"],
        release_year=r["release_year"],
        usable_kwh=r["usable_kwh"],
        consumption_kwh_100km=r["consumption_kwh_100km"],
        obc_kw=r["obc_kw"],
        ac_phases=r["ac_phases"],
        ac_ports=list(r["ac_ports"]),
        dc_max_kw=r["dc_max_kw"],
        dc_ports=list(r["dc_ports"]),
        dc_curve=None if curve is None else [CurvePointOut(**p) for p in curve],
        dc_curve_is_default=r["dc_curve_is_default"],
        source=r["source"],
        source_url=r["source_url"],
    )


@router.get("", response_model=VehicleList)
async def list_vehicles(
    session: Annotated[AsyncSession, Depends(get_session)],
    ids: Annotated[
        list[uuid.UUID] | None,
        Query(
            max_length=MAX_IDS,
            description="Vehicle ids, the parameter repeated once per vehicle (`?ids=A&ids=B`).",
        ),
    ] = None,
    query: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=100,
            description="Words of the brand, model or variant, in any order, accents and"
            " Greek letters folded. Give either this or `ids`.",
        ),
    ] = None,
    limit: Annotated[
        int, Query(ge=1, le=MAX_LIMIT, description="At most this many matches of `query`.")
    ] = 20,
) -> VehicleList:
    if (ids is None) == (query is None):
        raise RequestValidationError(
            [
                {
                    "loc": ("query", "ids" if ids is None else "query"),
                    "type": "value_error",
                    "msg": "Give either query or ids, not both and not neither",
                }
            ]
        )
    if ids is not None:
        asked = list(dict.fromkeys(ids))
        result = await session.execute(text(BY_IDS), {"ids": asked})
        found = {r["id"]: _vehicle(r) for r in result.mappings()}
        return VehicleList(
            items=[found[i] for i in asked if i in found],
            missing=[i for i in asked if i not in found],
        )
    result = await session.execute(text(BY_QUERY), {"query": query, "limit": limit})
    return VehicleList(items=[_vehicle(r) for r in result.mappings()], missing=[])


@router.get("/{vehicle_id}", response_model=VehicleOut)
async def get_vehicle(
    vehicle_id: uuid.UUID, session: Annotated[AsyncSession, Depends(get_session)]
) -> VehicleOut:
    result = await session.execute(text(BY_IDS), {"ids": [vehicle_id]})
    row = result.mappings().first()
    if row is None:
        raise ProblemError(
            404, "not_found", "Vehicle not found", instance=f"/v1/vehicles/{vehicle_id}"
        )
    return _vehicle(row)
