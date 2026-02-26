"""Monitor orchestration service – ties together fetching, diffing, and summarisation."""
from datetime import datetime

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.check_run import CheckRun
from app.models.link import Link
from app.models.project import Project
from app.schemas.check_run import MonitorResult
from app.services.diff_service import compute_diff
from app.services.fetcher import fetch_page, fetch_wayback_change_window
from app.services.summary_service import generate_summary

logger = logging.getLogger(__name__)


async def run_check_for_project(
    project_id: str,
    db: AsyncSession,
) -> list[MonitorResult]:
    """Run monitoring checks for all links in a project."""
    result = await db.execute(
        select(Project).where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise ValueError(f"Project {project_id} not found.")

    link_result = await db.execute(
        select(Link).where(Link.project_id == project_id)
    )
    links = list(link_result.scalars().all())

    if not links:
        return []

    monitor_results: list[MonitorResult] = []
    for link in links:
        try:
            res = await _check_single_link(link, db)
            monitor_results.append(res)
        except Exception as exc:
            logger.error("Check failed for %s: %s", link.url, exc)
            monitor_results.append(
                MonitorResult(
                    link_id=link.id,
                    url=link.url,
                    success=False,
                    error=str(exc),
                )
            )

    return monitor_results


async def _check_single_link(
    link: Link,
    db: AsyncSession,
) -> MonitorResult:
    """Fetch, diff, summarise, and persist a check run for one link."""
    settings = get_settings()

    # 1. Fetch page
    try:
        status_code, content_text = await fetch_page(link.url)
    except Exception as exc:
        error_msg = f"Fetch error: {exc}"
        check_run = CheckRun(link_id=link.id, error=error_msg)
        db.add(check_run)
        await db.flush()
        await _prune_old_runs(link.id, settings.MAX_CHECK_RUNS_PER_LINK, db)
        return MonitorResult(
            link_id=link.id, url=link.url, success=False, error=error_msg
        )

    # 2. Get previous content for diffing
    prev_run = await _get_latest_run(link.id, db)
    old_content = prev_run.content_text if prev_run else None

    # First run establishes a baseline. There is no previous version to diff.
    if old_content is None:
        history_window = await fetch_wayback_change_window(link.url)
        if history_window is not None:
            older_text, newer_text, older_ts, newer_ts = history_window
            diff_text, added_snippets = compute_diff(older_text, newer_text)
            summary = await generate_summary(diff_text, added_snippets, link.url)
            window_label = (
                f"Wayback historical window: "
                f"{_format_wayback_timestamp(older_ts)} -> {_format_wayback_timestamp(newer_ts)}."
            )
            if summary == "No meaningful change detected.":
                summary = f"{window_label} No meaningful change detected between snapshots."
            else:
                summary = f"{window_label} {summary}"

            check_run = CheckRun(
                link_id=link.id,
                status_code=status_code,
                content_text=content_text,
                diff_text=diff_text if diff_text else None,
                added_snippets=added_snippets if added_snippets else None,
                summary=summary,
            )
            db.add(check_run)
            await db.flush()
            await _prune_old_runs(link.id, settings.MAX_CHECK_RUNS_PER_LINK, db)
            return MonitorResult(
                link_id=link.id,
                url=link.url,
                success=True,
                status_code=status_code,
                diff_text=diff_text if diff_text else None,
                added_snippets=added_snippets if added_snippets else None,
                summary=summary,
            )

        baseline_summary = (
            "Initial baseline captured. Run another check to detect changes."
        )
        check_run = CheckRun(
            link_id=link.id,
            status_code=status_code,
            content_text=content_text,
            summary=baseline_summary,
        )
        db.add(check_run)
        await db.flush()
        await _prune_old_runs(link.id, settings.MAX_CHECK_RUNS_PER_LINK, db)
        return MonitorResult(
            link_id=link.id,
            url=link.url,
            success=True,
            status_code=status_code,
            summary=baseline_summary,
        )

    # 3. Compute diff
    diff_text, added_snippets = compute_diff(old_content, content_text)

    # 4. Generate summary via LLM
    summary = await generate_summary(diff_text, added_snippets, link.url)

    # 5. Persist check run
    check_run = CheckRun(
        link_id=link.id,
        status_code=status_code,
        content_text=content_text,
        diff_text=diff_text if diff_text else None,
        added_snippets=added_snippets if added_snippets else None,
        summary=summary,
    )

    db.add(check_run)
    await db.flush()

    # 6. Prune old runs (keep only latest N)
    await _prune_old_runs(link.id, settings.MAX_CHECK_RUNS_PER_LINK, db)

    return MonitorResult(
        link_id=link.id,
        url=link.url,
        success=True,
        status_code=status_code,
        diff_text=diff_text if diff_text else None,
        added_snippets=added_snippets if added_snippets else None,
        summary=summary,
    )


def _format_wayback_timestamp(raw: str) -> str:
    """Convert Wayback timestamp string into readable UTC date/time."""
    if len(raw) != 14 or not raw.isdigit():
        return raw
    dt = datetime.strptime(raw, "%Y%m%d%H%M%S")
    return dt.strftime("%Y-%m-%d %H:%M:%S UTC")


async def _get_latest_run(
    link_id: str,
    db: AsyncSession,
) -> CheckRun | None:
    """Return the most recent check run for a link, or None."""
    result = await db.execute(
        select(CheckRun)
        .where(CheckRun.link_id == link_id)
        .order_by(CheckRun.checked_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def _prune_old_runs(
    link_id: str,
    keep: int,
    db: AsyncSession,
) -> None:
    """Delete check runs beyond the *keep* most recent for a link."""
    result = await db.execute(
        select(CheckRun.id)
        .where(CheckRun.link_id == link_id)
        .order_by(CheckRun.checked_at.desc())
    )
    all_ids = [row[0] for row in result.all()]

    ids_to_delete = all_ids[keep:]
    if ids_to_delete:
        from sqlalchemy import delete

        await db.execute(
            delete(CheckRun).where(CheckRun.id.in_(ids_to_delete))
        )
        logger.info(
            "Pruned %d old check runs for link %s", len(ids_to_delete), link_id
        )
