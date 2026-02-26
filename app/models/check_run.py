"""CheckRun model."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class CheckRun(Base):
    """A single check / fetch run for a monitored link."""

    __tablename__ = "check_runs"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    link_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("links.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status_code: Mapped[int] = mapped_column(Integer, nullable=True)
    content_text: Mapped[str] = mapped_column(Text, nullable=True)
    diff_text: Mapped[str] = mapped_column(Text, nullable=True)
    added_snippets: Mapped[str] = mapped_column(Text, nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=True)
    error: Mapped[str] = mapped_column(String(1024), nullable=True)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    link: Mapped["Link"] = relationship(  # noqa: F821
        "Link",
        back_populates="check_runs",
    )

    def __repr__(self) -> str:
        return f"<CheckRun id={self.id!r} link_id={self.link_id!r}>"
