# ruff: noqa: RUF001 -- Greek station names from the feed, not look-alike Latin letters.
"""``GET /v1/search`` (Φ3-T7, ADR 0018; English names Φ3-T9, ADR 0020) on real names from
the MYFAH feed (``make up``, Postgres on :5442, Redis db 15).

The rows below are copied unchanged from the registry as it stood on 23/12/2026 (ΜΥΦΑΗ,
CC BY 4.0), trailing spaces included. The feed writes the same city ΗΡΑΚΛΕΙΟ, Ηράκλειο,
IRAKLEIO, Irakleio, Iraklio, Heraklion and Herakleion, so a search has to meet all of
them whichever way the query is typed. Only the fields search reads are seeded, and the
seeding helper is this file's own, so it stays runnable on its own.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from ilektron_api.main import create_app
from ilektron_api.search.router import SEARCH_SQL
from ilektron_common.problem import PROBLEM_MEDIA_TYPE
from ilektron_common.settings import Settings
from ilektron_db.session import driver_connection, make_engine
from ilektron_db.testing import (
    DATA_TABLES,
    alembic,
    make_test_settings,
    recreate_database,
    seed_doubt,
)

pytestmark = pytest.mark.integration

# (id, name, address, city)
Row = tuple[str, str, str, str]

# Heraklion, the city, in four of the feed's spellings.
HERAKLION: tuple[Row, ...] = (
    ("GR-NRG-S1071", "Shell 353", "ΛΕΩΦ. ΚΝΩΣΟΥ 134", "ΗΡΑΚΛΕΙΟ"),
    ("GR-NRG-S176", "Shell 456", "ΚΛΕΑΝΘΟΥΣ & ΚΩΝ/ΝΟΥ ΑΣΤΡΙΝΑΚΗ", "ΗΡΑΚΛΕΙΟ ΚΡΗΤΗΣ"),
    (
        "GR-BLK-S465ba1dd-d734-8158-93cc-330000770185",
        "AVIS Iraklio",
        "Λεωφόρος Σενετάκη",
        "Ηράκλειο",
    ),
    ("GR-LDL-S38404433", "Lidl Irakleio", "Archiepiskopou Makariou 2", "Iraklio"),
    ("GR-PPC-Scs32672-L", "Kotsovolos Irakleio", "Kotsovolos Irakleio ", "Irakleio"),
    (
        "GR-PPC-Scs42388-L",
        "Chalkiadakis Heraklion",
        "IRODOTOU-MAFSOLOU N.ALIKARNASSOS ",
        "IRAKLEIO",
    ),
)
# Heraklion, written only in English: no word of these folds to iraklio.
HERAKLION_EN: tuple[Row, ...] = (
    ("GR-HEC-SG806", "BP Kornarakis - Heraklion", "El. Venizelou, Miaouli, Minoos", "Heraklion"),
    ("GR-HEC-SE068", "SMASH Tennis and Padel", "Leof. 62 Martyron 365", "Herakleion"),
    ("GR-FRZ-S1811540", "Xanioporta Parking", "Arhepiskopou Makariou 2", "Heraklion"),
    ("GR-WAV-S26141", "Chargespot - SYN.KA Herakleio", "Leoforos 62 Martiron 146", "Heraklion"),
)
# Neo Irakleio in Attica: the whole word is there, so it ranks with the city.
NEO_IRAKLEIO: Row = ("GR-NRG-S60", "Shell 223", "ΛΕΩΦΟΡΟΣ ΗΡΑΚΛΕΙΟΥ 442", "ΝΕΟ ΗΡΑΚΛΕΙΟ")
# Near words: the genitive (Hersonissos, in the prefecture), and Ηρακλείτσα near Kavala.
HERSONISSOS: Row = ("GR-NRG-S892", "Marni Village", "Γ. ΣΕΦΕΡΗ 8", "ΧΕΡΣΟΝΗΣΟΥ ΗΡΑΚΛΕΙΟΥ")
IRAKLEITSA: Row = ("GR-NRG-S505", "Masoutis - Ηρακλείτσα", "ΓΩΝΙΑ ΚΡΗΤΗΣ & ΥΔΡΑΣ", "ΗΡΑΚΛΕΙΤΣΑ")
MYTILINI: tuple[Row, ...] = (
    ("GR-NRG-S68", "Shell 472", "ΕΠΑΡΧΙΑΚΗ ΟΔΟΣ ΜΥΤΙΛΗΝΗΣ ΚΑΛΛΟΝΗΣ", "ΜΥΤΙΛΗΝΗ"),
    ("GR-PPC-Scs39926-L", "346 Sklavenitis Mytilini", "Sklavenitis Mytilini ", "Mytilini"),
    ("GR-WAV-S17463", "Chargespot - Loriet Hotel", "Varia", "Mitilini"),
)
CHANIA: Row = (
    "GR-EMU-S1336412508094942559999956-L",
    "Oniros residences",
    "Plateia Soudas",
    "Chania",
)
# Athens, as the feed writes it in Greek and in English.
ATHENS_EL: tuple[Row, ...] = (
    ("GR-2E4-S3fc4a63aa6-L", "Σκουφά", "Σκουφά 13, Αθήνα 106 73, Ελλάδα", "Αθήνα"),
    ("GR-NRG-S433", "ILISIA HOTEL", "ΑΛΥΟΣ 11", "ΑΘΗΝΑ"),
)
ATHENS_EN: tuple[Row, ...] = (
    ("GR-EMU-S2902538433186594982344188-L", "Parking Navarinou 3", "Navarinou 3", "Athens"),
    ("GR-FRZ-S162889", "Cityzen Emmanouil Benaki", "Emmanouil Benaki 10", "Athens"),
)
# In Patras, on the road to Athens: the word is there, the city is another.
ATHENS_ROAD: Row = (
    "GR-WAV-S26176",
    "Chargespot - Aslanidis Bakery",
    "Old National Road Athens-Patras",
    "Patras",
)

ALL_ROWS = (
    *HERAKLION,
    *HERAKLION_EN,
    NEO_IRAKLEIO,
    HERSONISSOS,
    IRAKLEITSA,
    *MYTILINI,
    CHANIA,
    *ATHENS_EL,
    *ATHENS_EN,
    ATHENS_ROAD,
)


def _id(row: Row) -> str:
    return row[0]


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
    yield eng
    await eng.dispose()


async def _seed(engine: AsyncEngine, rows: tuple[Row, ...], *, publish: bool = True) -> None:
    async with driver_connection(engine) as conn:
        operator_id = await conn.fetchval(
            "INSERT INTO operators (country_code, party_id, name_raw) VALUES ('GR', 'NRG', $1)"
            " ON CONFLICT ON CONSTRAINT uq_operators_party_name"
            " DO UPDATE SET name_raw = EXCLUDED.name_raw RETURNING id",
            "Search test operator",
        )
        await conn.executemany(
            """
            INSERT INTO locations (
                id, country_code, party_id, operator_id, name, address, city, country,
                geom, publish, last_updated
            ) VALUES (
                $1, 'GR', 'NRG', $5, $2, $3, $4, 'GRC',
                ST_SetSRID(ST_MakePoint(25.13, 35.33), 4326)::geography, $6, now()
            )
            """,
            [(*row, operator_id, publish) for row in rows],
        )


@pytest.fixture
async def seeded(engine: AsyncEngine) -> AsyncEngine:
    await _seed(engine, ALL_ROWS)
    return engine


@pytest.fixture
async def client(
    migrated_db: Settings, engine: AsyncEngine, redis_db: str
) -> AsyncIterator[AsyncClient]:
    settings = Settings(  # type: ignore[call-arg]
        env="test", postgres_db=migrated_db.postgres_db, redis_url=redis_db, _env_file=None
    )
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        app.state.engine = engine
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


async def _ids(client: AsyncClient, q: str, limit: int = 100) -> list[str]:
    r = await client.get("/v1/search", params={"q": q, "limit": limit})
    assert r.status_code == 200, r.text
    return [item["id"] for item in r.json()["items"]]


# ---- the same city however it is typed ----


HERAKLION_TYPED = (
    "Ηράκλειο",
    "ηρακλειο",
    "irakleio",
    "iraklio",
    "ΗΡΑΚΛΕΙΟ",
    "Iraklio",
    # The English names (ADR 0020).
    "Heraklion",
    "HERAKLION",
    "heraklion",
    "Herakleion",
    "Heraklio",
    "Herakleio",
    "Iraklion",
)


async def test_heraklion_however_it_is_typed_gives_one_ranked_list(
    seeded: AsyncEngine, client: AsyncClient
) -> None:
    lists = {q: await _ids(client, q) for q in HERAKLION_TYPED}
    first = lists["Ηράκλειο"]
    assert all(ids == first for ids in lists.values()), lists

    # Whole-word matches first: the city in Greek, Greeklish and English, and Neo
    # Irakleio; then the genitive; then the nearest other word. Mytilini, Chania and
    # Athens never show up.
    whole_word = {_id(r) for r in (*HERAKLION, *HERAKLION_EN)} | {_id(NEO_IRAKLEIO)}
    assert set(first[: len(whole_word)]) == whole_word
    assert first[len(whole_word) :] == [_id(HERSONISSOS), _id(IRAKLEITSA)]


async def test_mytilini_is_found_the_same_way_as_the_plan_asks(
    seeded: AsyncEngine, client: AsyncClient
) -> None:
    # Plan §10: «Mytilini» and «μυτιληνη» give the same result.
    lists = {q: await _ids(client, q) for q in ("Mytilini", "μυτιληνη", "Μυτιλήνη", "MITILINI")}
    first = lists["Mytilini"]
    assert all(ids == first for ids in lists.values()), lists
    assert set(first) == {_id(r) for r in MYTILINI}


async def test_a_genitive_ranks_its_own_word_first_and_still_finds_the_city(
    seeded: AsyncEngine, client: AsyncClient
) -> None:
    ids = await _ids(client, "Ηρακλείου")
    assert set(ids[:2]) == {_id(HERSONISSOS), _id(NEO_IRAKLEIO)}  # both have ΗΡΑΚΛΕΙΟΥ
    assert {_id(r) for r in HERAKLION} <= set(ids)


@pytest.mark.parametrize(
    ("q", "expected_first"),
    [
        ("Lidl Ηράκλειο", "GR-LDL-S38404433"),
        ("Σκλαβενίτης Μυτιλήνη", "GR-PPC-Scs39926-L"),
        ("λεωφ κνωσου", "GR-NRG-S1071"),
    ],
)
async def test_the_station_with_every_word_comes_first(
    seeded: AsyncEngine, client: AsyncClient, q: str, expected_first: str
) -> None:
    assert (await _ids(client, q))[0] == expected_first


async def test_limit_keeps_the_best_ranked(seeded: AsyncEngine, client: AsyncClient) -> None:
    every = await _ids(client, "Ηράκλειο")
    assert await _ids(client, "Ηράκλειο", limit=3) == every[:3]


# ---- English names (ADR 0020) ----


ATHENS_TYPED = ("Αθήνα", "ΑΘΗΝΑ", "αθηνα", "Athina", "Athens", "ATHENS", "athens")


async def test_athens_in_greek_or_english_finds_the_stations_written_either_way(
    seeded: AsyncEngine, client: AsyncClient
) -> None:
    lists = {q: await _ids(client, q) for q in ATHENS_TYPED}
    first = lists["Αθήνα"]
    assert all(ids == first for ids in lists.values()), lists
    # The city first, whether the feed wrote it Αθήνα, ΑΘΗΝΑ or Athens; then the
    # station on the road to Athens, which is in Patras.
    city = {_id(r) for r in (*ATHENS_EL, *ATHENS_EN)}
    assert set(first[: len(city)]) == city
    assert first[len(city) :] == [_id(ATHENS_ROAD)]


@pytest.mark.parametrize(
    ("q", "rows"),
    [
        # A prefix of the English name, as someone types it: «athe», «herak».
        ("athe", (*ATHENS_EL, *ATHENS_EN)),
        ("Herak", (*HERAKLION, *HERAKLION_EN)),
        # A misspelt English name is near the English word kept beside the Greek one.
        ("Heraclion", (*HERAKLION, *HERAKLION_EN)),
        ("Athenes", (*ATHENS_EL, *ATHENS_EN)),
    ],
)
async def test_part_of_an_english_name_or_a_typo_in_it_still_finds_the_city(
    seeded: AsyncEngine, client: AsyncClient, q: str, rows: tuple[Row, ...]
) -> None:
    assert {_id(r) for r in rows} <= set(await _ids(client, q))


async def _pairs(engine: AsyncEngine) -> list[tuple[str, str]]:
    async with driver_connection(engine) as conn:
        rows = await conn.fetch("SELECT name, alias FROM search_aliases()")
    return [(r["name"], r["alias"]) for r in rows]


async def test_every_listed_english_name_finds_what_its_greek_name_finds(
    engine: AsyncEngine, client: AsyncClient
) -> None:
    # Not feed rows: one station per name in the table, its city written in Greek, and
    # one per English name. Each English name has to find exactly what its Greek name
    # finds, both stations included.
    pairs = await _pairs(engine)
    assert len(pairs) >= 50
    names = sorted({name for name, _ in pairs})
    rows = tuple((f"T-EL-{i}", "", "", name) for i, name in enumerate(names)) + tuple(
        (f"T-EN-{i}", "", "", alias) for i, (_, alias) in enumerate(pairs)
    )
    await _seed(engine, rows)
    for i, (name, alias) in enumerate(pairs):
        greek, english = await _ids(client, name), await _ids(client, alias)
        assert english == greek, (alias, name)
        assert {f"T-EL-{names.index(name)}", f"T-EN-{i}"} <= set(greek), (alias, name)


@pytest.mark.parametrize(
    ("folded", "canonical"),
    [
        ("athens", "athina"),
        ("parkig navarinu 3 athens", "parkig navarinu 3 athina"),
        # Every whole word, wherever it is, and the text between words as it was.
        ("athens-patras 103 km", "athina-patra 103 km"),
        ("(to athens) / corfu, rhodes", "(to athina) / kerkira, rodos"),
        # Not a part of a word.
        ("athensville patrasso", "athensville patrasso"),
        ("crete2", "crete2"),
        ("", ""),
    ],
)
async def test_search_canon_rewrites_whole_english_words_only(
    engine: AsyncEngine, folded: str, canonical: str
) -> None:
    async with driver_connection(engine) as conn:
        assert await conn.fetchval("SELECT search_canon($1)", folded) == canonical


async def test_the_key_is_the_same_whichever_way_the_feed_writes_the_name(
    engine: AsyncEngine,
) -> None:
    async with driver_connection(engine) as conn:
        rows = await conn.fetch(
            "SELECT name, alias, search_key(name) AS by_name, search_key(alias) AS by_alias,"
            " search_canon(search_fold(alias)) AS q, search_fold(name) AS canon"
            " FROM search_aliases()"
        )
    for r in rows:
        assert r["by_alias"] == r["by_name"], dict(r)
        assert r["q"] == r["canon"], dict(r)  # the query side meets the same word
    # The column keeps the English names after the Greek one, for prefixes and typos.
    by_name = {r["name"]: r["by_name"] for r in rows}
    assert by_name["Αθήνα"] == "athina athens"
    assert by_name["Ηράκλειο"] == "iraklio heraklion heraklio iraklion"


async def test_hidden_stations_are_never_found(engine: AsyncEngine, client: AsyncClient) -> None:
    await _seed(engine, HERAKLION, publish=False)
    assert await _ids(client, "Ηράκλειο") == []


# ---- the fold itself ----


@pytest.mark.parametrize(
    "spellings",
    [
        # As the feed writes its cities (23/12/2026).
        ("ΗΡΑΚΛΕΙΟ", "Ηράκλειο", "IRAKLEIO", "Irakleio", "Iraklio"),
        ("ΜΥΤΙΛΗΝΗ", "Mytilini", "Mitilini"),
        ("ΘΕΣΣΑΛΟΝΙΚΗ", "Θεσσαλονίκη", "Thessaloniki"),
        ("Χανιά", "Chania"),
        ("ΧΑΛΑΝΔΡΙ", "Chalandri"),
        ("ΡΟΔΟΣ", "Ρόδος", "Rodos"),
        ("Κέρκυρα", "Kerkyra"),
        ("ΞΑΝΘΗ", "Xanthi"),
        ("Αθήνα", "Athina"),
        ("ΠΑΤΡΑ", "Patra"),
        ("ΠΕΙΡΑΙΑΣ", "Πειραιάς", "Peiraias", "Pireas"),
        # As people type Greek in Latin letters.
        ("Χανιά", "xania", "hania"),
        ("Ξάνθη", "ksanthi"),
        ("Κνωσού", "knosou", "knwsou"),
        ("Αμπελόκηποι", "ampelokipoi", "abelokipi"),
    ],
)
async def test_search_fold_maps_every_spelling_to_one_key(
    engine: AsyncEngine, spellings: tuple[str, ...]
) -> None:
    async with driver_connection(engine) as conn:
        rows = await conn.fetch(
            "SELECT s, search_fold(s) AS key FROM unnest($1::text[]) s", spellings
        )
    folds = {r["s"]: r["key"] for r in rows}
    assert len(set(folds.values())) == 1, folds


def _index_conds(node: dict[str, Any], index: str) -> list[str]:
    own = [node["Index Cond"]] if node.get("Index Name") == index else []
    return own + [c for child in node.get("Plans", []) for c in _index_conds(child, index)]


@pytest.mark.parametrize("q", ["Ηράκλειο", "Heraklion"])
async def test_both_halves_of_the_match_can_use_the_trigram_index(
    seeded: AsyncEngine, q: str
) -> None:
    # Over a few rows any scan wins on cost, so the planner is left no way out: no
    # sequential scan, and the other partial index on locations dropped for this
    # transaction only. If either half of the WHERE could not be served by the trigram
    # index (as word_similarity(...) >= 0.6 could not), the plan would fall back to a
    # sequential scan and name no index cond on it. «Heraklion» is rewritten to the same
    # key before planning, since search_fold and search_canon are both IMMUTABLE.
    async with seeded.connect() as conn:
        await conn.execute(text("SET LOCAL enable_seqscan = off"))
        await conn.execute(text("DROP INDEX ix_locations_visible"))
        plan = (
            await conn.execute(
                text(f"EXPLAIN (FORMAT JSON) {SEARCH_SQL.text}"), {"q": q, "limit": 25}
            )
        ).scalar_one()
        await conn.rollback()
    conds = _index_conds(plan[0]["Plan"], "ix_locations_search_text")
    assert sorted(conds) == [
        "(search_text %> 'iraklio'::text)",
        "(search_text ~~ '%iraklio%'::text)",
    ]


# ---- what q may be ----


async def test_q_needs_a_non_space_character(client: AsyncClient) -> None:
    r = await client.get("/v1/search", params={"q": "   "})
    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM_MEDIA_TYPE)
    assert r.json()["code"] == "validation_failed"


async def test_a_q_that_folds_to_nothing_finds_nothing(
    seeded: AsyncEngine, client: AsyncClient
) -> None:
    # A lone combining accent is not a space, so it passes validation, and unaccent
    # removes it; without the guard the pattern would be '%%' and match every station.
    assert await _ids(client, "\u0301") == []


async def test_q_takes_up_to_100_characters(client: AsyncClient) -> None:
    assert (await client.get("/v1/search", params={"q": "α" * 100})).status_code == 200
    r = await client.get("/v1/search", params={"q": "α" * 101})
    assert r.status_code == 422
    assert r.json()["code"] == "validation_failed"


async def test_a_hand_checked_doubt_travels_with_the_result(
    seeded: AsyncEngine, client: AsyncClient
) -> None:
    # ADR 0033: a station whose position is in doubt is still found, with its note.
    await seed_doubt(seeded, _id(CHANIA), "position_doubt")
    await seed_doubt(seeded, _id(HERSONISSOS), "address_doubt")

    for row, doubt in ((CHANIA, "position"), (HERSONISSOS, "address"), (IRAKLEITSA, None)):
        r = await client.get("/v1/search", params={"q": row[1]})
        assert r.status_code == 200, r.text
        (item,) = [i for i in r.json()["items"] if i["id"] == _id(row)]
        assert item["doubt"] == doubt
