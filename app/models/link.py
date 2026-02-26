"""Link model."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Link(Base):
    """A URL being monitored within a project."""

    __tablename__ = "links"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=True)
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    project: Mapped["Project"] = relationship(  # noqa: F821
        "Project",
        back_populates="links",
    )
    check_runs: Mapped[list["CheckRun"]] = relationship(  # noqa: F821
        "CheckRun",
        back_populates="link",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="desc(CheckRun.checked_at)",
    )

    def __repr__(self) -> str:
        return f"<Link id={self.id!r} url={self.url!r}>"
