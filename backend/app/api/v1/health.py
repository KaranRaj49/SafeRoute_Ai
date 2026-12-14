"""Health check endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.schemas.common import HealthResponse
from app.services.health_service import get_system_health

router = APIRouter(tags=["health"])
legacy_router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Subsystem health probe")
@legacy_router.get("/api/health", response_model=HealthResponse, summary="Subsystem health probe")
def health_check(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthResponse:
    """Return operational status for database and configured subsystems."""
    return get_system_health(db=db, settings=settings)

