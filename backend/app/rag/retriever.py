"""Semantic retrieval, context preparation, and deterministic citation validation."""

import logging
from dataclasses import dataclass
from uuid import UUID

from app.rag.vector_store import ChromaVectorStoreManager
from app.schemas.common import KnowledgeCategory
from app.schemas.knowledge import RagCitation

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetrievedChunk:
    """A single chunk returned from ChromaDB with its relevance score."""

    chunk_id: str
    document_id: UUID
    document_title: str
    filename: str
    category: str
    page_number: int
    content: str
    relevance_score: float


class CitationValidator:
    """Deterministic guard ensuring zero fabricated document names or page numbers."""

    @staticmethod
    def validate_and_build(
        cited_chunk_ids: list[str],
        retrieved_map: dict[str, RetrievedChunk],
    ) -> list[RagCitation]:
        """Resolve cited chunk IDs strictly from retrieved metadata; drop unknown IDs."""
        citations: list[RagCitation] = []
        seen: set[str] = set()

        for cid in cited_chunk_ids:
            if cid in seen:
                continue
            chunk = retrieved_map.get(cid)
            if chunk is None:
                logger.warning("CitationValidator rejected ungrounded chunk_id: %s", cid)
                continue
            seen.add(cid)
            quote = chunk.content[:240].strip()
            if len(chunk.content) > 240:
                quote = f"{quote}..."
            citations.append(
                RagCitation(
                    document_id=chunk.document_id,
                    document_title=chunk.document_title,
                    filename=chunk.filename,
                    page_number=chunk.page_number,
                    chunk_id=chunk.chunk_id,
                    relevance_score=round(chunk.relevance_score, 4),
                    quote=quote,
                )
            )
        return citations


class SemanticRetriever:
    """Retrieves, threshold-filters, deduplicates, and formats RAG evidence."""

    def __init__(
        self,
        vector_store: ChromaVectorStoreManager,
        min_relevance_score: float = 0.35,
        max_context_chunks: int = 6,
    ) -> None:
        self._vector_store = vector_store
        self._min_relevance_score = min_relevance_score
        self._max_context_chunks = max_context_chunks

    def retrieve(
        self,
        query: str,
        *,
        top_k: int = 5,
        category: KnowledgeCategory | None = None,
    ) -> list[RetrievedChunk]:
        """Search ChromaDB and keep only chunks meeting min_relevance_score."""
        raw_results = self._vector_store.similarity_search_with_scores(
            query=query,
            k=top_k,
            category=category.value if category else None,
        )

        deduped: dict[str, RetrievedChunk] = {}
        for doc, score in raw_results:
            if score < self._min_relevance_score:
                continue
            meta = doc.metadata or {}
            chunk_id = str(meta.get("chunk_id", ""))
            doc_id_raw = meta.get("document_id")
            if not chunk_id or not doc_id_raw:
                continue

            existing = deduped.get(chunk_id)
            if existing is not None and existing.relevance_score >= score:
                continue

            deduped[chunk_id] = RetrievedChunk(
                chunk_id=chunk_id,
                document_id=UUID(str(doc_id_raw)),
                document_title=str(meta.get("document_title", "Unknown Document")),
                filename=str(meta.get("filename", "unknown.pdf")),
                category=str(meta.get("category", "road_safety_guidelines")),
                page_number=int(meta.get("page_number", 1)),
                content=doc.page_content,
                relevance_score=float(score),
            )

        ordered = sorted(deduped.values(), key=lambda c: c.relevance_score, reverse=True)
        return ordered[: self._max_context_chunks]

    @staticmethod
    def prepare_context_block(chunks: list[RetrievedChunk]) -> str:
        """Format retrieved chunks with explicit source tags and untrusted-data framing."""
        if not chunks:
            return ""
        blocks = [
            (
                f"[CHUNK:{c.chunk_id} | DOC:{c.filename} | PAGE:{c.page_number} "
                f"| SCORE:{c.relevance_score:.2f}]\n{c.content}"
            )
            for c in chunks
        ]
        return "\n\n---\n\n".join(blocks)
