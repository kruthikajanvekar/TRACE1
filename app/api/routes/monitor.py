"""Monitor API routes – trigger checks, history, and Wayback comparisons."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.models.check_run import CheckRun
from app.models.link import Link
from app.schemas.check_run import (
    CheckRunRead,
    MonitorResponse,
    WaybackCompareRequest,
    WaybackCompareResponse,
    WaybackSnapshot,
    WaybackSnapshotListResponse,
)
from app.services.diff_service import compute_diff
from app.services.fetcher import fetch_wayback_snapshot_text, list_wayback_snapshots
from app.services.monitor import run_check_for_project
from app.services.summary_service import generate_summary

router = APIRouter(prefix="/monitor", tags=["monitor"])


@router.post("/{project_id}/check", response_model=MonitorResponse)
async def trigger_check(
    project_id: str,
    db: AsyncSession = Depends(get_db),
) -> MonitorResponse:
    """Trigger a monitoring check for all links in a project."""
    settings = get_settings()
    link_count_result = await db.execute(
        select(Link.id).where(Link.project_id == project_id)
    )
    link_count = len(link_count_result.all())
    if link_count < settings.MIN_URLS_PER_PROJECT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Add at least {settings.MIN_URLS_PER_PROJECT} links before running checks. "
                f"Current: {link_count}."
            ),
        )
    if link_count > settings.MAX_URLS_PER_PROJECT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Project has more than {settings.MAX_URLS_PER_PROJECT} links. "
                "Remove extra links and try again."
            ),
        )

    try:
        results = await run_check_for_project(project_id, db)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return MonitorResponse(project_id=project_id, results=results)


@router.get("/{project_id}/history", response_model=list[CheckRunRead])
async def get_project_history(
    project_id: str,
    db: AsyncSession = Depends(get_db),
) -> list[CheckRunRead]:
    """Get check run history for all links in a project."""
    # Get all link IDs belonging to the project
    link_result = await db.execute(
        select(Link.id).where(Link.project_id == project_id)
    )
    link_ids = [row[0] for row in link_result.all()]
    if not link_ids:
        return []

    result = await db.execute(
        select(CheckRun)
        .where(CheckRun.link_id.in_(link_ids))
        .order_by(CheckRun.checked_at.desc())
    )
    return [CheckRunRead.model_validate(cr) for cr in result.scalars().all()]


@router.get("/link/{link_id}/history", response_model=list[CheckRunRead])
async def get_link_history(
    link_id: str,
    db: AsyncSession = Depends(get_db),
) -> list[CheckRunRead]:
    """Get check run history for a specific link."""
    result = await db.execute(
        select(CheckRun)
        .where(CheckRun.link_id == link_id)
        .order_by(CheckRun.checked_at.desc())
    )
    runs = result.scalars().all()
    return [CheckRunRead.model_validate(cr) for cr in runs]


@router.get("/wayback/snapshots", response_model=WaybackSnapshotListResponse)
async def get_wayback_snapshots(
    url: str,
    limit: int = 30,
) -> WaybackSnapshotListResponse:
    """List recent Wayback snapshots for a URL."""
    if not url.strip():
        raise HTTPException(status_code=400, detail="URL is required.")

    rows = await list_wayback_snapshots(url.strip(), limit=limit)
    snapshots = [
        WaybackSnapshot(
            timestamp=ts,
            captured_at=_format_wayback_timestamp(ts),
            original_url=original,
            snapshot_url=snapshot_url,
        )
        for ts, original, snapshot_url in rows
    ]
    return WaybackSnapshotListResponse(url=url.strip(), snapshots=snapshots)


@router.post("/wayback/compare", response_model=WaybackCompareResponse)
async def compare_wayback_snapshots(
    payload: WaybackCompareRequest,
) -> WaybackCompareResponse:
    """Compare two Wayback snapshots and return diff + summary."""
    url = payload.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL is required.")

    older_ts = payload.older_timestamp.strip()
    newer_ts = payload.newer_timestamp.strip()
    if not older_ts or not newer_ts:
        raise HTTPException(status_code=400, detail="Both timestamps are required.")
    if older_ts >= newer_ts:
        raise HTTPException(
            status_code=400,
            detail="older_timestamp must be earlier than newer_timestamp.",
        )

    try:
        older_text = await fetch_wayback_snapshot_text(url, older_ts)
        newer_text = await fetch_wayback_snapshot_text(url, newer_ts)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Wayback fetch failed: {exc}")

    diff_text, added_snippets = compute_diff(older_text, newer_text)
    summary = await generate_summary(diff_text, added_snippets, url)
    return WaybackCompareResponse(
        url=url,
        older_timestamp=older_ts,
        newer_timestamp=newer_ts,
        diff_text=diff_text if diff_text else None,
        added_snippets=added_snippets if added_snippets else None,
        summary=summary,
    )


def _format_wayback_timestamp(raw: str) -> str:
    """Render Wayback timestamp as a readable UTC datetime string."""
    if len(raw) != 14 or not raw.isdigit():
        return raw
    dt = datetime.strptime(raw, "%Y%m%d%H%M%S")
    return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
