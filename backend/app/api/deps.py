"""Reusable FastAPI dependencies shared by API routers."""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.core.exceptions import ExternalServiceUnavailableError
from app.rag.service import RagService


def get_rag_service(settings: Annotated[Settings, Depends(get_settings)]) -> RagService:
    """Return a configured RAG service using persistent Chroma storage."""
    return RagService.from_settings(settings)


def get_optional_rag_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> RagService | None:
    """Allow non-knowledge workflows to proceed when embeddings are not configured."""
    try:
        return RagService.from_settings(settings)
    except ExternalServiceUnavailableError as exc:
        if exc.details.get("service") == "openai":
            return None
        raise
