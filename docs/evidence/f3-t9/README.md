# Φ3-T9: English names of Greek places in search (ADR 0020)

- `red.txt`: the new and changed tests in `test_search_integration.py` at 2a2a306
  (migration 0004, no table). 15 of 42 fail: every English spelling of Heraklion and
  Athens, the part and typo cases Herak, Heraclion and Athenes, the 51 pairs of the
  table, the `search_canon`/`search_key` checks and the index plan for «Heraklion»;
  «athe» already passed, on the stations the feed writes Athens.
- `test-int.txt`: all integration tests after the change, incl. the query-count test
  (search is still one statement). The search tests use real feed rows of 23/12 written
  Heraklion, Herakleion, Herakleio and Athens, plus one synthetic station per Greek name
  and one per English name of the table: each English name has to give the same list as
  its Greek name, through the API.
- `test.txt`: unit tests (Python and web), unchanged by this task.
- `lint.txt`: ruff, mypy, web typecheck, API types up to date (no route or schema
  changed), and `mypy --strict` on the migration, the router, the model, the test file
  and `counts.py`.
- `before.txt` and `after.txt` (from `counts.py`): for each of the 51 pairs, how many
  visible stations `q=<Greek>` and `q=<English>` find and how many both do, with no
  practical limit. Before: the router at 2a2a306 on the database at 0004 (the dev API
  reloads from the working tree, so this was run in SQL with the router from git, before
  `make migrate`): 4 of 51 equal, e.g. «Athens» 137 against 261 for «Αθήνα», 19 shared;
  «Mytilene», «Euboea» and «Chalcidice» nothing. After, at 0005: 51 of 51 equal.
- `live.txt` (from `live.sh`): the dev API through Caddy (:8740). «Ηράκλειο»,
  «Heraklion» and «Herakleion» give the same first five, as do «Αθήνα» and «Athens»;
  «athe», «Heraclion» and «Corf» reach the city; «Κέρκυρα» finds 54, four of them with
  the city written Corfu; median 8 to 32 ms a request.
- `cost.txt` (from `cost.sql`): the key over all 4,411 locations, `search_fold` about
  130 ms and `search_key` about 235 ms (1,135 keys change, the rest leave after one
  regex test), and EXPLAIN ANALYZE of «Αθήνα» (377 matches) with the city ranked by
  `search_fold(city)` and by `search_key(city)`: about 13 and 22 ms. Both use
  `ix_locations_search_text`.
