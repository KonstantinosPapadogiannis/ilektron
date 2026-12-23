"""ETags and ``If-None-Match`` for the endpoints the frontend polls (plan §2.1, Φ3).

Caddy's ``encode`` appends ``-gzip``/``-zstd`` to a strong ETag it compresses and strips
the suffix again from ``If-None-Match`` (checked on the dev stack, Φ3-T6), so the API
only ever sees the tags it issued.
"""

from __future__ import annotations

import hashlib
import re

_ENTITY_TAG = re.compile(r'(?:W/)?("[^"]*")')


def etag_of(body: str) -> str:
    """A strong ETag: the body's SHA-256, quoted."""
    return f'"{hashlib.sha256(body.encode()).hexdigest()}"'


def none_match(if_none_match: str | None, etag: str) -> bool:
    """Whether ``If-None-Match`` already names ``etag``, i.e. the answer is 304.

    The weak comparison of RFC 9110 §13.1.2: a ``W/`` prefix is ignored, the header may
    list several tags, and ``*`` matches any current body.
    """
    if if_none_match is None:
        return False
    if if_none_match.strip() == "*":
        return True
    return etag in _ENTITY_TAG.findall(if_none_match)
