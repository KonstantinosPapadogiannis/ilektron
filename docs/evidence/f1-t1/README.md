# Φ1-T1 evidence: OCPI 2.2 parser for the MYFAH feeds

Captured 2026-12-17 against the registry files fetched at 11:24 UTC (`fetch-headers.txt`).

## What was built

- `services/worker/ilektron_worker/ocpi/models.py`: Pydantic v2 models for the static file
  (full Locations) and the dynamic file (status plus `_openapiTariffs` per connector).
- `services/worker/ilektron_worker/ocpi/parse.py`: zip or bare JSON, UTF-8 with or without the
  BOM, envelope check (`status == "ok"`, a `Locations` list, size limit), validation per
  location. A file that cannot be trusted raises `FeedError`; a bad location becomes a
  `RecordError` (path and message only, no input values) and the rest is kept.
- `python -m ilektron_worker.ocpi <files>`: one JSON summary per file (`full-feed-summary.jsonl`).
- Contract fixtures: 17 real locations cut from each file, with the CC BY 4.0 attribution
  (`services/worker/tests/fixtures/myfah/README.md`, reasons per location in `cut.py`).

## Proof

- `pytest.txt`: the 43 contract tests of `test_ocpi_parse.py`, all passing. The whole unit
  suite: 53 passed. `ruff check`, `ruff format --check` and `mypy --strict` (now covering
  `ilektron_worker/ocpi`) are clean.
- `full-feed-summary.jsonl`: the parser on the **full** files, not the fixtures:

| | static | dynamic |
|---|---|---|
| Locations | 4,398 (4,359 `publish=true`) | 4,399 |
| EVSEs / connectors | 10,279 / 10,558 | 10,310 / 10,589 |
| Record errors | 0 | 0 |
| Parse time (unzip + JSON + validation) | 0.86 s | 0.76 s |

The plan estimated 1–2 s per file (§3 Φ1, risks); measured is under 1 s.

## Findings that shape the next tasks

| Finding | Where it lands |
|---|---|
| The two files are cut at different times (static 02:38, dynamic 11:16 GMT). Today 2 locations and 41 EVSEs are in the dynamic file only, 1 location and 10 EVSEs in the static only. | Φ1-T2 swap: dynamic status applies to known EVSEs only; unknown ones are counted in `sync_runs`, never invented. |
| Tariffs have no `id` and no `last_updated`. 9,238 tariff rows reduce to **115** distinct contents. | Φ1-T2: `tariffs` keyed by `content_hash` (SHA-256 of the normalised tariff), `connector_tariffs` links. |
| VAT `"6.0"` (1,607 components) reads as 6; `None` on 265; `4` on 102; `24` on 6,212. | Parser normalises; quality rules in Φ1-T6. |
| `step_size` missing on 2,832 components, 0 on 30 FLAT ones. | Kept as `None`/0; the tariff engine (Φ2) and the quality rules decide. |
| Timestamps have 0 to 3 decimals and no zone. Every operator's latest `last_updated`, the `Europe/Sofia` ones (ERMIS/nrg, ZJ0) included, is before the file's `Last-Modified`. | Read as UTC, still consistent with plan §1.1; a test locks it. |
| `publish=true` is 4,359 today (4,358 on 16/12). | No number in copy; `/api/v1/meta` serves it (Φ3). |
| The test location `GR-JLT-S485` of 16/12 is not in today's files. | `config/exclusions.yaml` still needed (Φ1-T2), as a list kept by hand. |
