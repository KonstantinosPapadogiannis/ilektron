"""Request/response shapes for the contact form (plan §2.4, Φ3-T5)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

FleetSize = Literal["1-10", "11-50", "51-200", "200+"]


class EnquiryTokenOut(BaseModel):
    """The time token the form sends back with the enquiry."""

    token: str
    # The token is refused before this (too fast) and after expires_at (too old).
    not_before: datetime
    expires_at: datetime


class EnquiryRequest(BaseModel):
    # The lengths match the form's maxLength attributes.
    name: str = Field(min_length=2, max_length=120)
    company: str | None = Field(default=None, max_length=160)
    email: str = Field(max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    fleet_size: FleetSize | None = None
    message: str | None = Field(default=None, max_length=2000)
    locale: Literal["el", "en"]
    # The ticked checkbox, and the version of the privacy note it agreed to.
    consent: bool
    consent_version: str = Field(max_length=40)
    form_token: str = Field(max_length=64)
    # Honeypot: people leave it empty; when it is not, the enquiry is dropped silently.
    website: str = Field(default="", max_length=500)
