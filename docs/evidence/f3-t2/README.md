# Φ3-T2 evidence: web client types generated from the OpenAPI document

The home page's API types were written by hand and drifted from the real Φ3 contract
(`total` vs `total_stations`, a `meta.data.myfah` block that never existed), which
blanked the page at runtime (fixed in a1d795b). They now come from the API itself.

## How it works

- `services/api/ilektron_api/openapi_export.py` writes `create_app().openapi()` to
  `apps/web/src/lib/api/openapi.json` (committed, stable key order).
- `openapi-typescript` 7.13.0 (MIT, exact pin) turns it into
  `apps/web/src/lib/api/schema.d.ts` (committed). `make api-types` runs both steps.
- `apps/web/src/lib/api/types.ts` aliases the generated schemas for every endpoint the
  API serves (`StationsSummary`, `PowerfulStation`, `Network`, `Meta`). Only the shapes
  of endpoints not built yet stay hand-written: handover and vehicles (Φ4) and
  `POST /enquiries` (a later Φ3 task).

Two checks keep the chain closed:

| Check | Runs in | Fails when |
|---|---|---|
| `test_openapi_snapshot` | `make test` | a response model changed and `openapi.json` was not regenerated |
| `api-types-check` | `make lint` | `schema.d.ts` does not match what `openapi.json` generates |

After both, `tsc` (also in `make lint`) fails on any component that reads a field the
API no longer sends.

## Files

- `drift-demo.txt`: the original bug replayed. `SummaryOut.total_stations` renamed back
  to `total` in the backend: the snapshot test fails; after `make api-types`, `tsc`
  reports the four places that read `total_stations`, including `Sticker.tsx` and
  `Networks.tsx`, where the blank page came from. The backend change was reverted.
- `check-demo.txt`: `schema.d.ts` edited by hand: `make api-types-check` prints the
  diff and fails. Restored afterwards.
- `live-vs-committed.txt`: the running API's `/api/v1/openapi.json` equals the committed
  file, apart from `servers`, which uvicorn's `--root-path /api` adds at request time.
- `lint.txt`: `make lint`: types check, ruff, ruff format, mypy, `tsc`, all clean.
- `test.txt`: `make test`: 142 Python unit tests (with the new snapshot test) and 196 web
  tests passed.
- `test-int.txt`: `make test-int` against the running stack: 74 passed. Run at 11:54 EET,
  inside the N1 window, so the two time-dependent tests noted in `../f3-t1/` passed too;
  making them independent of the clock is a separate Φ3 task.
- `web-build.txt`: `make web-build` (typecheck and Vite build) succeeded.

No runtime code changed: the generated types are erased at compile time, so the page
renders exactly as in a1d795b.
