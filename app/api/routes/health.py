"""Health check route."""

from fastapi import APIRouter

from app.core.database import check_db
from app.schemas.health import HealthResponse
from app.services.summary_service import check_llm

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Return connectivity status for database and LLM."""
    db_ok = await check_db()
    llm_ok = await check_llm()

    overall = "healthy" if db_ok and llm_ok else "degraded"
    if not db_ok:
        overall = "unhealthy"

    return HealthResponse(
        status=overall,
        database=db_ok,
        llm=llm_ok,
    )
