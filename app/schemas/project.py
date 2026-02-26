"""Project schemas."""

from datetime import datetime

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    """Schema for creating a project."""

    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(None, max_length=1024)


class ProjectRead(BaseModel):
    """Schema for reading a project."""

    id: str
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime
    link_count: int = 0

    model_config = {"from_attributes": True}


class ProjectDetail(ProjectRead):
    """Project with nested links."""

    links: list["LinkRead"] = []


# Avoid circular import
from app.schemas.link import LinkRead  # noqa: E402

ProjectDetail.model_rebuild()
