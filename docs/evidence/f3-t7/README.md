# Φ3-T7: GET /api/v1/search with unaccent, pg_trgm and Greeklish (ADR 0018)

- `red.txt`: the new tests before the code. Collection stops at the missing
  `ilektron_api.search.router.SEARCH_SQL`, which the index test imports; the rest of the
  file also needs `search_fold`, which migration 0004 adds. What the old handler gave
  is in `live.txt` §0: 11, 31, 34 or 22 stations depending on how Heraklion is typed.
- `test.txt`: unit tests (Python and web), unchanged by this task.
- `test-int.txt`: integration tests, incl. `test_search_integration.py` (27 tests on rows
  copied from the feed of 23/12/2026): Heraklion typed six ways gives one ranked list,
  the city's stations first, then the genitive, then Ηρακλείτσα; Mytilini the way plan
  §10 asks; the station with every word first; `limit` keeps the best; hidden stations
  never found; `search_fold` gives one key for 15 groups of spellings; both halves of
  the WHERE served by `ix_locations_search_text`; a q that folds to nothing finds
  nothing (checked to fail without the guard); 422 for a blank q and at 101 characters.
  Also the T1 search tests in `test_f3_integration.py` (a match, `100%` escaped, no
  match), `test_migrations.py` (upgrade, `alembic check`, downgrade to 0001, upgrade)
  and the rate-limit coverage test.
- `lint.txt`: ruff, mypy, web typecheck, API types up to date, and `mypy --strict` on
  the changed modules (the configured mypy files do not include `services/api`).
- `live.txt` (from `live.sh`): the dev stack through Caddy (:8740) after `make migrate`.
  The T1 ILIKE against the new match on the same data (106 for every spelling of
  Heraklion); six spellings of Heraklion, four of Mytilini, four of Chania and three of
  Thessaloniki, each group with the same count and list digest; multi-word queries; the
  English exonyms measured (ADR 0018, Consequences); `%` and `_` matched as characters;
  422s; about 13 ms per request; and the plan the planner picks on its own over the
  4,343 visible rows, a BitmapOr on the trigram index, 3 ms.
