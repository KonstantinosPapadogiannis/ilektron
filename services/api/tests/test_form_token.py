from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ilektron_api.enquiries import form_token
from ilektron_common.problem import ProblemError

KEY = form_token.token_key(b"a rate-limit key for the test")
ISSUED = datetime(2026, 12, 23, 10, 0, tzinfo=UTC)


def _code(token: str, now: datetime, key: bytes = KEY) -> str:
    with pytest.raises(ProblemError) as caught:
        form_token.issued_at(key, token, now)
    return caught.value.problem.code


def test_a_token_of_the_right_age_gives_back_when_it_was_issued() -> None:
    token = form_token.issue(KEY, ISSUED)
    assert form_token.issued_at(KEY, token, ISSUED + timedelta(seconds=3)) == ISSUED
    assert form_token.issued_at(KEY, token, ISSUED + timedelta(hours=2)) == ISSUED


def test_a_token_sent_back_too_soon_says_when_to_try_again() -> None:
    token = form_token.issue(KEY, ISSUED)
    with pytest.raises(ProblemError) as caught:
        form_token.issued_at(KEY, token, ISSUED + timedelta(seconds=1))
    assert caught.value.problem.code == "form_too_fast"
    assert caught.value.headers == {"Retry-After": "3"}


def test_an_expired_token_is_refused() -> None:
    token = form_token.issue(KEY, ISSUED)
    assert _code(token, ISSUED + timedelta(hours=2, seconds=1)) == "form_token_invalid"


@pytest.mark.parametrize(
    "token",
    ["", "abc", "1766484000", "1766484000.", "x.y", "-1.00", "1766484000." + "0" * 32],
)
def test_malformed_or_unsigned_tokens_are_refused(token: str) -> None:
    assert _code(token, ISSUED) == "form_token_invalid"


def test_a_token_with_a_moved_timestamp_is_refused() -> None:
    _, signature = form_token.issue(KEY, ISSUED).split(".")
    earlier = int((ISSUED - timedelta(minutes=1)).timestamp())
    assert _code(f"{earlier}.{signature}", ISSUED + timedelta(seconds=10)) == "form_token_invalid"


def test_a_token_from_another_key_is_refused() -> None:
    token = form_token.issue(form_token.token_key(b"another key"), ISSUED)
    assert _code(token, ISSUED + timedelta(seconds=10)) == "form_token_invalid"


def test_the_token_key_differs_from_the_rate_limit_key() -> None:
    assert form_token.token_key(b"k") != b"k"
