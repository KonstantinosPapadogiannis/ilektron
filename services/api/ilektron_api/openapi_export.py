"""Write the API's OpenAPI document, the source the web client's types are generated from.

``make api-types`` runs this, then ``openapi-typescript`` turns the file into
``apps/web/src/lib/api/schema.d.ts`` (plan Φ3). The file is committed, and
``test_openapi_snapshot`` fails when it no longer matches the app, so a change to a
response model cannot reach the frontend without its types changing with it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi import FastAPI

from ilektron_api.main import create_app


def openapi_json(app: FastAPI) -> str:
    """The document as committed: stable key order, Greek left readable, trailing newline."""
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> None:
    if len(argv) != 1:
        sys.exit("usage: python -m ilektron_api.openapi_export <out.json>")
    Path(argv[0]).write_text(openapi_json(create_app()), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
