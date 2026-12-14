"""Subsystem health probe service."""

import logging
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.session import check_db_connection
from app.schemas.common import HealthResponse, SubsystemStatus

logger = logging.getLogger(__name__)


def get_system_health(db: Session, settings: Settings) -> HealthResponse:
    """Inspect database and subsystem configuration status without exposing secrets."""
    subsystems: dict[str, SubsystemStatus] = {}
    overall_ok = True

    try:
        check_db_connection(db)
        subsystems["database"] = SubsystemStatus(status="ok", detail="Database connection verified")
    except SQLAlchemyError as exc:
        logger.error("Database health probe failed: %s", type(exc).__name__)
        subsystems["database"] = SubsystemStatus(
            status="unavailable", detail="Database connection failed"
        )
        overall_ok = False

    has_openai_key = bool(
        settings.OPENAI_API_KEY and settings.OPENAI_API_KEY != "sk-replace-with-your-key"
    )
    subsystems["openai"] = SubsystemStatus(
        status="ok" if has_openai_key else "unconfigured",
        detail="API key configured" if has_openai_key else "OPENAI_API_KEY not set",
    )

    subsystems["osrm"] = SubsystemStatus(
        status="ok" if settings.OSRM_BASE_URL else "unconfigured",
        detail=f"Configured endpoint: {settings.OSRM_BASE_URL}",
    )

    chroma_path = Path(settings.CHROMA_PERSIST_DIR)
    subsystems["chromadb"] = SubsystemStatus(
        status="ok" if settings.CHROMA_PERSIST_DIR else "unconfigured",
        detail=f"Persist dir: {chroma_path.as_posix()}",
    )

    return HealthResponse(
        status="ok" if overall_ok else "degraded",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        subsystems=subsystems,
    )

