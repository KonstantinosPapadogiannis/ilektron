# Φ3-T5: POST /api/v1/enquiries (ADR 0016)

- `test.txt`: unit tests (Python), incl. `test_form_token.py`.
- `test-int.txt`: integration tests, incl. `test_enquiries_integration.py` (stored row with
  consent and retention, honeypot, each 422 code, too fast, expired, single use, 429 at the
  sixth enquiry, fail-open without Redis, no address in Redis) and the coverage test with
  the new `enquiry` policy.
- `lint.txt`: ruff, mypy, web typecheck, API types up to date.
- `web-test.txt`: web unit tests, incl. the form's token fetch and its one retry.
- `live.txt`: the dev stack through Caddy (:8740): token, too fast, 204, reuse, honeypot,
  the stored row, 429. The test row was deleted from the dev database afterwards.
