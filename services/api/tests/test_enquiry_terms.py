"""The terms a sender agrees to in the contact form, checked against what the API does."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from ilektron_api.enquiries.router import CONSENT_VERSIONS, RETENTION

PRIVACY_TS = Path(__file__).resolve().parents[3] / "apps/web/src/lib/privacy.ts"


def _twelve_months_after(day: date) -> date:
    # The same day a year later; 29 February falls back to the 28th.
    try:
        return day.replace(year=day.year + 1)
    except ValueError:
        return day.replace(year=day.year + 1, day=28)


def test_the_api_accepts_the_version_the_web_app_sends() -> None:
    found = re.search(r'PRIVACY_NOTE_VERSION = "([^"]+)"', PRIVACY_TS.read_text(encoding="utf-8"))
    assert found, f"PRIVACY_NOTE_VERSION not found in {PRIVACY_TS}"
    assert found.group(1) in CONSENT_VERSIONS


def test_retention_never_outlasts_the_twelve_months_in_the_consent() -> None:
    # The consent says "for up to 12 months"; check every start day across a leap year.
    start = datetime(2027, 1, 1, tzinfo=UTC)
    for offset in range(2 * 366):
        received = start + timedelta(days=offset)
        assert (received + RETENTION).date() <= _twelve_months_after(received.date())
