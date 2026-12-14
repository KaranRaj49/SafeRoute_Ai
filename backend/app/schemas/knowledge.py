"""Pydantic v2 schemas for RAG Knowledge Base documents and search."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import KnowledgeCategory


class KnowledgeDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    filename: str
    category: KnowledgeCategory
    page_count: int
    chunk_count: int
    ingestion_status: Literal["processing", "indexed", "failed"]
    error_message: str | None
    is_simulated_sample: bool
    uploaded_at: datetime
    updated_at: datetime


class KnowledgeChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    chroma_id: str
    page_number: int
    chunk_index: int
    token_estimate: int
    content_preview: str
    created_at: datetime


class PaginatedChunkResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[KnowledgeChunkResponse]


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=500)
    category: KnowledgeCategory | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class RagCitation(BaseModel):
    document_id: UUID
    document_title: str
    filename: str
    page_number: int
    chunk_id: str
    relevance_score: float
    quote: str


class KnowledgeSearchResponse(BaseModel):
    query: str
    rag_sufficient: bool
    answer: str
    citations: list[RagCitation] = Field(default_factory=list)

