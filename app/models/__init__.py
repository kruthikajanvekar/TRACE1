"""Models package – import all models so Alembic can discover them."""

from app.models.base import Base
from app.models.check_run import CheckRun
from app.models.link import Link
from app.models.project import Project

__all__ = ["Base", "CheckRun", "Link", "Project"]
