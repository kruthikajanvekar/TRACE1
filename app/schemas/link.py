"""Link schemas."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.utils.validators import validate_url


class LinkCreate(BaseModel):
    """Schema for adding a link to a project."""

    url: str = Field(..., max_length=2048)
    label: str | None = Field(None, max_length=255)

    @field_validator("url")
    @classmethod
    def check_url(cls, v: str) -> str:
        return validate_url(v)


class LinkRead(BaseModel):
    """Schema for reading a link."""

    id: str
    url: str
    label: str | None
    project_id: str
    created_at: datetime

    model_config = {"from_attributes": True}
