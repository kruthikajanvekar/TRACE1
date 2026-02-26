"""CheckRun schemas."""

from datetime import datetime

from pydantic import BaseModel


class CheckRunRead(BaseModel):
    """Schema for reading a check run."""

    id: str
    link_id: str
    status_code: int | None
    diff_text: str | None
    added_snippets: str | None
    summary: str | None
    error: str | None
    checked_at: datetime

    model_config = {"from_attributes": True}


class CheckRunDetail(CheckRunRead):
    """Check run with full content."""

    content_text: str | None


class MonitorResult(BaseModel):
    """Result of a monitoring check for one link."""

    link_id: str
    url: str
    success: bool
    status_code: int | None = None
    diff_text: str | None = None
    added_snippets: str | None = None
    summary: str | None = None
    error: str | None = None


class MonitorResponse(BaseModel):
    """Response for a monitoring run across a project."""

    project_id: str
    results: list[MonitorResult]


class WaybackSnapshot(BaseModel):
    """One archived snapshot entry for a URL."""

    timestamp: str
    captured_at: str
    original_url: str
    snapshot_url: str


class WaybackSnapshotListResponse(BaseModel):
    """List of archived snapshots for a URL."""

    url: str
    snapshots: list[WaybackSnapshot]


class WaybackCompareRequest(BaseModel):
    """Request payload for comparing two archived snapshots."""

    url: str
    older_timestamp: str
    newer_timestamp: str


class WaybackCompareResponse(BaseModel):
    """Diff and summary for a pair of archived snapshots."""

    url: str
    older_timestamp: str
    newer_timestamp: str
    diff_text: str | None
    added_snippets: str | None
    summary: str
