from __future__ import annotations

import hashlib

from ilektron_api.etag import etag_of, none_match

ETAG = etag_of("body")


def test_etag_is_the_quoted_sha256_of_the_body() -> None:
    assert etag_of("body") == f'"{hashlib.sha256(b"body").hexdigest()}"'


def test_etag_changes_with_the_body() -> None:
    assert etag_of("body ") != ETAG


def test_none_match_is_false_without_the_header() -> None:
    assert none_match(None, ETAG) is False


def test_none_match_on_the_same_etag() -> None:
    assert none_match(ETAG, ETAG) is True


def test_none_match_on_another_etag_is_false() -> None:
    assert none_match(etag_of("other"), ETAG) is False


def test_none_match_compares_weakly() -> None:
    # RFC 9110 §13.1.2: If-None-Match uses the weak comparison, so W/ is ignored.
    assert none_match(f"W/{ETAG}", ETAG) is True


def test_none_match_takes_a_list() -> None:
    assert none_match(f'"stale", {ETAG}', ETAG) is True


def test_none_match_star_matches_any_current_body() -> None:
    assert none_match("*", ETAG) is True


def test_none_match_ignores_an_unquoted_value() -> None:
    assert none_match(ETAG.strip('"'), ETAG) is False
