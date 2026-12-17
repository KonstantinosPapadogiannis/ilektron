from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ilektron_api.stations.cursor import InvalidCursor, decode_cursor, encode_cursor


def test_roundtrip() -> None:
    last_updated = datetime(2026, 12, 17, 9, 30, 1, tzinfo=UTC)
    token = encode_cursor(last_updated, "GR-PPC-Scs43238-L")
    assert decode_cursor(token) == (last_updated, "GR-PPC-Scs43238-L")


def test_garbage_is_rejected() -> None:
    with pytest.raises(InvalidCursor):
        decode_cursor("not-a-cursor")


def test_wrong_field_count_is_rejected() -> None:
    import base64

    token = base64.urlsafe_b64encode(b"only-one-field").decode()
    with pytest.raises(InvalidCursor):
        decode_cursor(token)
