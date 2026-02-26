"""Link API routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.models.link import Link
from app.models.project import Project
from app.schemas.link import LinkCreate, LinkRead

router = APIRouter(prefix="/projects/{project_id}/links", tags=["links"])


@router.post("/", response_model=LinkRead, status_code=status.HTTP_201_CREATED)
async def add_link(
    project_id: str,
    payload: LinkCreate,
    db: AsyncSession = Depends(get_db),
) -> LinkRead:
    """Add a URL to a project (max 8 per project)."""
    settings = get_settings()

    # Verify project exists
    proj_result = await db.execute(select(Project).where(Project.id == project_id))
    if proj_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Project not found.")

    # Check link count
    count_result = await db.execute(
        select(func.count()).select_from(Link).where(Link.project_id == project_id)
    )
    current_count = count_result.scalar() or 0
    if current_count >= settings.MAX_URLS_PER_PROJECT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Project already has {current_count} links"
                f" (max {settings.MAX_URLS_PER_PROJECT})."
            ),
        )

    # Check for duplicate URL in the same project
    dup_result = await db.execute(
        select(Link).where(Link.project_id == project_id, Link.url == payload.url)
    )
    if dup_result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This URL already exists in the project.",
        )

    link = Link(url=payload.url, label=payload.label, project_id=project_id)
    db.add(link)
    await db.flush()
    await db.refresh(link)
    return LinkRead.model_validate(link)


@router.get("/", response_model=list[LinkRead])
async def list_links(
    project_id: str,
    db: AsyncSession = Depends(get_db),
) -> list[LinkRead]:
    """List all links in a project."""
    result = await db.execute(
        select(Link).where(Link.project_id == project_id).order_by(Link.created_at)
    )
    return [LinkRead.model_validate(link) for link in result.scalars().all()]


@router.delete("/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_link(
    project_id: str,
    link_id: str,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Remove a link from a project."""
    result = await db.execute(
        select(Link).where(Link.id == link_id, Link.project_id == project_id)
    )
    link = result.scalar_one_or_none()
    if link is None:
        raise HTTPException(status_code=404, detail="Link not found.")
    await db.delete(link)
