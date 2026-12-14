"""RAG Knowledge Base API endpoints (documents upload/list/chunks/delete + semantic search)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_rag_service
from app.core.config import Settings, get_settings
from app.core.exceptions import SafeRouteError
from app.database.session import get_db
from app.rag.service import RagService
from app.schemas.common import KnowledgeCategory
from app.schemas.knowledge import (
    KnowledgeDocumentResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    PaginatedChunkResponse,
)

v1_knowledge_router = APIRouter(prefix="/knowledge", tags=["knowledge"])
legacy_rag_router = APIRouter(prefix="/api", tags=["knowledge"])


@v1_knowledge_router.post(
    "/documents",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index a PDF document",
)
@legacy_rag_router.post(
    "/documents/upload",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index a PDF document",
)
async def upload_knowledge_document(
    db: Annotated[Session, Depends(get_db)],
    rag_service: Annotated[RagService, Depends(get_rag_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    file: Annotated[UploadFile, File()],
    category: Annotated[KnowledgeCategory, Form()],
    title: Annotated[str, Form()] = "",
) -> KnowledgeDocumentResponse:
    """Upload a PDF, extract text with PyMuPDF, chunk with page numbers, and index in ChromaDB."""
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    chunks: list[bytes] = []
    total_bytes = 0
    while chunk := await file.read(64 * 1024):
        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            raise SafeRouteError(
                "Uploaded file exceeds the configured size limit.",
                code="UPLOAD_TOO_LARGE",
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                details={"max_upload_mb": settings.MAX_UPLOAD_MB},
            )
        chunks.append(chunk)
    raw_bytes = b"".join(chunks)
    return rag_service.upload_document(
        db=db,
        raw_bytes=raw_bytes,
        filename=file.filename or "document.pdf",
        title=title or (file.filename or "Untitled Document"),
        category=category,
    )


@v1_knowledge_router.get(
    "/documents",
    response_model=list[KnowledgeDocumentResponse],
    summary="List indexed knowledge documents",
)
@legacy_rag_router.get(
    "/documents",
    response_model=list[KnowledgeDocumentResponse],
    summary="List indexed knowledge documents",
)
def list_knowledge_documents(
    db: Annotated[Session, Depends(get_db)],
    rag_service: Annotated[RagService, Depends(get_rag_service)],
    category: KnowledgeCategory | None = None,
    ingestion_status: str | None = Query(default=None, alias="status"),
) -> list[KnowledgeDocumentResponse]:
    """List uploaded knowledge documents filtered by category or status."""
    return rag_service.list_documents(db=db, category=category, status=ingestion_status)


@v1_knowledge_router.get(
    "/documents/{doc_id}/chunks",
    response_model=PaginatedChunkResponse,
    summary="Inspect document chunks and page numbers",
)
def get_knowledge_document_chunks(
    doc_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    rag_service: Annotated[RagService, Depends(get_rag_service)],
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> PaginatedChunkResponse:
    """Return paginated extracted chunks with 1-indexed PDF page numbers."""
    return rag_service.get_document_chunks(db=db, document_id=doc_id, limit=limit, offset=offset)


@v1_knowledge_router.delete(
    "/documents/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a knowledge document",
)
@legacy_rag_router.delete(
    "/documents/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a knowledge document",
)
def delete_knowledge_document(
    doc_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    rag_service: Annotated[RagService, Depends(get_rag_service)],
) -> Response:
    """Remove document from ChromaDB, PostgreSQL, and disk storage."""
    rag_service.delete_document(db=db, document_id=doc_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@v1_knowledge_router.post(
    "/search",
    response_model=KnowledgeSearchResponse,
    summary="Semantic search with verified page citations",
)
@legacy_rag_router.post(
    "/knowledge/search",
    response_model=KnowledgeSearchResponse,
    summary="Semantic search with verified page citations",
)
def search_knowledge_base(
    payload: KnowledgeSearchRequest,
    rag_service: Annotated[RagService, Depends(get_rag_service)],
) -> KnowledgeSearchResponse:
    """Query the Road Safety Knowledge Base and return verified source/page citations."""
    return rag_service.search_knowledge(
        query=payload.query,
        category=payload.category,
        top_k=payload.top_k,
    )
