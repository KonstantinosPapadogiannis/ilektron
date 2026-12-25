r"""``GET /api/v1/search`` (plan §2.4, Φ3-T7, ADR 0018): stations by name, address and city.

The feed writes the same city ΗΡΑΚΛΕΙΟ, Ηράκλειο, IRAKLEIO and Iraklio, and people type
it every one of those ways and more. Both sides therefore go through ``search_fold``
(migration 0004): ``locations.search_text`` holds the folded name, address and city, and
``q`` is folded the same way here, inside the query, so «Ηράκλειο», «ηρακλειο»,
«irakleio» and «iraklio» all become ``iraklio`` before anything is compared.

A station matches when one of its words is close to ``q`` (``<%``, pg_trgm's
word_similarity at its default threshold of 0.6), or when ``q`` appears in it as it is
(``LIKE``, for short or partial input). Both are served by the trigram index. ``q``'s
own ``%``/``_``/``\`` are escaped before going into the pattern, so a caller's wildcards
cannot widen the match (the old backend's ``re.escape`` precaution, plan §1.3, applied to
LIKE). The order is: how well the best run of whole words matches
(strict_word_similarity), then how well the city alone does, so a station *in* Heraklion
comes before one on Heraklion Avenue, then word_similarity, then the id, so every page
is stable.

English names are a table, not a fold (migration 0005, ADR 0020): «Heraklion» and
«iraklio» share no spelling rule. ``search_canon`` rewrites every listed English word in
``q`` to the Greek name's key, so «Heraklion», «Herakleion» and «Ηράκλειο» are the same
query; the column was keyed the same way and keeps the English names beside the Greek
one, which lets «herak» or «heraclion» still reach it. The city rank uses that key too,
so a city the feed wrote as Athens counts as Αθήνα.

One statement, nothing set per session: the threshold stays the server default.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.doubts import doubt_column
from ilektron_api.search.schemas import SearchResultOut, SearchResults
from ilektron_db.session import session_scope

router = APIRouter(prefix="/v1/search", tags=["search"])

DEFAULT_LIMIT = 25
MAX_LIMIT = 100
MAX_Q_LENGTH = 100

# A fold can come out empty (q made only of combining accents), and '%%' would match
# every station, hence ``k.q <> ''``. LIKE's default escape character is the backslash.
SEARCH_SQL = text(
    r"""
    WITH k AS (
        SELECT q, replace(replace(replace(q, '\', '\\'), '%', '\%'), '_', '\_') AS pattern
        FROM (SELECT search_canon(search_fold(:q)) AS q) AS folded
    )
    SELECT l.id, l.name, l.address, l.city, b.display_name AS brand,
           ST_Y(l.geom::geometry) AS lat, ST_X(l.geom::geometry) AS lon,
           {doubt} AS doubt
    FROM k, locations l
    LEFT JOIN brands b ON b.id = l.brand_id
    WHERE l.publish AND NOT l.is_test AND l.removed_at IS NULL
        AND k.q <> ''
        AND (k.q <% l.search_text OR l.search_text LIKE '%' || k.pattern || '%')
    ORDER BY strict_word_similarity(k.q, l.search_text) DESC,
             strict_word_similarity(k.q, search_key(l.city)) DESC,
             word_similarity(k.q, l.search_text) DESC,
             l.id
    LIMIT :limit
    """.replace("{doubt}", doubt_column("l.id"))
)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


@router.get("", response_model=SearchResults)
async def search(
    session: Annotated[AsyncSession, Depends(get_session)],
    q: Annotated[str, Query(min_length=1, max_length=MAX_Q_LENGTH, pattern=r"\S")],
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
) -> SearchResults:
    # Runs of spaces become one, so «lidl   ηρακλειο» matches like «lidl ηρακλειο».
    rows = (await session.execute(SEARCH_SQL, {"q": " ".join(q.split()), "limit": limit})).all()
    return SearchResults(
        items=[
            SearchResultOut(
                id=r.id,
                name=r.name,
                address=r.address,
                city=r.city,
                brand=r.brand,
                lat=r.lat,
                lon=r.lon,
                doubt=r.doubt,
            )
            for r in rows
        ]
    )
