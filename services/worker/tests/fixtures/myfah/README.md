# MYFAH contract fixtures

`static.json` and `dynamic.json` are cut from the real registry files: the same 17 locations out
of each, with every value unchanged (only the indentation differs), UTF-8 **with** the BOM the
source sends. Each location is there for a case the parser must handle; the list and the
reasons are in `cut.py`.

**Source:** Μητρώο Υποδομών και Φορέων Αγοράς Ηλεκτροκίνησης (ΜΥΦΑΗ), Υπουργείο Υποδομών και
Μεταφορών, open data, licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The accuracy of each record is the responsibility of the charge point operator that reports it.

| File | URL | Fetched (UTC) | ETag | Last-Modified |
|---|---|---|---|---|
| static | `https://electrokinisi.yme.gov.gr/public/static_files/GR.IDRO.static.data.latest.json.zip` | 2026-12-17 11:24:02 | `"c03d75a3cf8ddd1:0"` | Thu, 17 Dec 2026 02:38:03 GMT |
| dynamic | `https://electrokinisi.yme.gov.gr/public/static_files/GR.IDRO.dynamic.data.latest.json.zip` | 2026-12-17 11:24:03 | `"e81cc01b188edd1:0"` | Thu, 17 Dec 2026 11:16:48 GMT |

Changes from the source: none to values; only the other locations are left out. Owners in these
17 locations are companies or municipalities; no natural person is named.

To cut them again from a new download (both zips unpacked into `data/myfah/`):

```sh
uv run python services/worker/tests/fixtures/myfah/cut.py data/myfah
```

A new cut changes statuses and maybe tariffs; the contract tests check cases, not snapshot
values, but read the diff before committing it.
