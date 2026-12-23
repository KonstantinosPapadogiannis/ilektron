"""``GET /api/v1/enquiries/token`` and ``POST /api/v1/enquiries`` (plan §2.4, Φ3-T5).

An enquiry is stored only with the sender's consent to a privacy note version the API
knows, a genuine time token of the right age, and an empty honeypot. A filled honeypot
gets the same 204 as a stored enquiry, so a bot learns nothing from the answer. Nothing
leaves the server: no captcha, no email provider (ADR 0016).
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from ilektron_api.clock import Now
from ilektron_api.enquiries import form_token
from ilektron_api.enquiries.schemas import EnquiryRequest, EnquiryTokenOut
from ilektron_common.problem import ProblemError
from ilektron_db.models import ContactMessage
from ilektron_db.session import session_scope

# Two routers because they count against different policies (main.py).
token_router = APIRouter(prefix="/v1/enquiries", tags=["enquiries"])
router = APIRouter(prefix="/v1/enquiries", tags=["enquiries"])

# The privacy note versions a sender may agree to (apps/web/src/lib/privacy.ts). A new
# version of the note is added here before the web app starts sending it. 2026-12-23 is
# the consent wording approved that day (ADR 0016); the earlier draft never was.
CONSENT_VERSIONS = frozenset({"2026-12-23"})
# How long an enquiry is kept, approved with the consent wording: "for up to 12 months",
# and 365 days never outlast 12 months. The retention job (Φ7) deletes past it.
RETENTION = timedelta(days=365)
# The form's check, plus a dot in the domain; deliverability is not checked.
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]{2,}")


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async for session in session_scope(request.app.state.sessionmaker):
        yield session


def _optional(value: str | None) -> str | None:
    return (value or "").strip() or None


@token_router.get("/token", response_model=EnquiryTokenOut)
async def token(request: Request, response: Response, now: Now) -> EnquiryTokenOut:
    response.headers["Cache-Control"] = "no-store"
    return EnquiryTokenOut(
        token=form_token.issue(request.app.state.form_token_key, now),
        not_before=now + form_token.MIN_AGE,
        expires_at=now + form_token.MAX_AGE,
    )


@router.post("", status_code=204, response_class=Response)
async def create(
    body: EnquiryRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    now: Now,
) -> Response:
    if not body.consent:
        raise ProblemError(422, "consent_required", "Consent required")
    if body.consent_version not in CONSENT_VERSIONS:
        raise ProblemError(
            422,
            "unknown_consent_version",
            "Unknown privacy note version",
            detail="Load the form again to see the current privacy note.",
        )
    email = body.email.strip()
    if not EMAIL.fullmatch(email):
        raise ProblemError(422, "invalid_email", "Invalid email address")
    issued = form_token.issued_at(request.app.state.form_token_key, body.form_token, now)
    await form_token.spend(request.app.state.redis, body.form_token, issued, now)
    if body.website:
        return Response(status_code=204)
    session.add(
        ContactMessage(
            received_at=now,
            name=body.name.strip(),
            company=_optional(body.company),
            email=email,
            phone=_optional(body.phone),
            fleet_size=body.fleet_size,
            message=_optional(body.message),
            locale=body.locale,
            consent_version=body.consent_version,
            retention_until=now + RETENTION,
        )
    )
    await session.commit()
    return Response(status_code=204)
