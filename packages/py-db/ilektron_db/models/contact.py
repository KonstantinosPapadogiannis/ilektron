"""Enquiries from the public contact form (plan §2.3, ``contact_messages``).

Each row keeps the version of the privacy note its sender agreed to and the date it is
to be deleted by. No address, user agent or other request metadata is stored: the
rate limit counts clients in Redis, under an HMAC, and forgets them within the hour.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, Identity, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from ilektron_db.base import Base
from ilektron_db.models.network import Timestamp

FLEET_SIZES = ("1-10", "11-50", "51-200", "200+")
LOCALES = ("el", "en")


class ContactMessage(Base):
    __tablename__ = "contact_messages"
    __table_args__ = (
        CheckConstraint(f"fleet_size IN {FLEET_SIZES}", name="fleet_size_known"),
        CheckConstraint(f"locale IN {LOCALES}", name="locale_known"),
        CheckConstraint("retention_until > received_at", name="retention_after_receipt"),
        # The retention job deletes by this column.
        Index("ix_contact_messages_retention_until", "retention_until"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    received_at: Mapped[datetime] = mapped_column(Timestamp, server_default=func.now())
    name: Mapped[str] = mapped_column(Text)
    company: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    fleet_size: Mapped[str | None] = mapped_column(Text)
    message: Mapped[str | None] = mapped_column(Text)
    locale: Mapped[str] = mapped_column(Text)
    consent_version: Mapped[str] = mapped_column(Text)
    retention_until: Mapped[datetime] = mapped_column(Timestamp)
