"""
GPRD - SQLAlchemy database foundation.
"""

from datetime import datetime, timezone

from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """Return the current UTC date and time."""

    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Base class for all GPRD database models."""

    pass


class TimestampMixin:
    """
    Reusable creation and modification timestamps.

    All database entities using this mixin will automatically
    record when they were created and last modified.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )