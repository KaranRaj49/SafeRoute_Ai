"""End-to-end PDF ingestion pipeline into disk, ChromaDB, and PostgreSQL."""

import logging
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import DuplicateDocumentError
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.rag.chunking import chunk_extracted_pages
from app.rag.document_loader import extract_pdf_pages, validate_pdf_bytes
from app.rag.vector_store import ChromaVectorStoreManager
from app.schemas.common import KnowledgeCategory

logger = logging.getLogger(__name__)


class RagIngestionPipeline:
    """Orchestrates PDF upload validation, extraction, chunking, embedding, and DB persistence."""

    def __init__(self, settings: Settings, vector_store: ChromaVectorStoreManager) -> None:
        self._settings = settings
        self._vector_store = vector_store

    def ingest_pdf(
        self,
        *,
        db: Session,
        raw_bytes: bytes,
        filename: str,
        title: str,
        category: KnowledgeCategory,
        is_simulated_sample: bool = False,
    ) -> KnowledgeDocument:
        """Validate, extract, chunk, embed, and persist a PDF knowledge document."""
        validated = validate_pdf_bytes(
            raw_bytes=raw_bytes,
            filename=filename,
            max_upload_mb=self._settings.MAX_UPLOAD_MB,
        )

        existing = db.scalar(
            select(KnowledgeDocument).where(KnowledgeDocument.sha256_hash == validated.sha256_hash)
        )
        if existing is not None:
            raise DuplicateDocumentError(validated.sha256_hash)

        doc_id = uuid.uuid4()
        upload_dir = Path(self._settings.UPLOAD_DIR)
        upload_dir.mkdir(parents=True, exist_ok=True)
        # Store under server-generated UUID filename to prevent path traversal.
        stored_path = upload_dir / f"{doc_id}.pdf"
        stored_path.write_bytes(raw_bytes)

        chroma_indexed = False
        try:
            page_count, pages = extract_pdf_pages(stored_path)
            chunks = chunk_extracted_pages(
                pages=pages,
                document_id=doc_id,
                document_title=title.strip() or validated.safe_filename,
                filename=validated.safe_filename,
                category=category,
                chunk_size=self._settings.RAG_CHUNK_SIZE,
                chunk_overlap=self._settings.RAG_CHUNK_OVERLAP,
            )

            self._vector_store.add_chunks(chunks)
            chroma_indexed = True

            doc_row = KnowledgeDocument(
                id=doc_id,
                title=title.strip() or validated.safe_filename,
                filename=validated.safe_filename,
                file_path=str(stored_path),
                sha256_hash=validated.sha256_hash,
                category=category.value,
                page_count=page_count,
                chunk_count=len(chunks),
                ingestion_status="indexed",
                is_simulated_sample=is_simulated_sample,
            )
            db.add(doc_row)

            for chunk in chunks:
                db.add(
                    KnowledgeChunk(
                        document_id=doc_id,
                        chroma_id=chunk.chunk_id,
                        page_number=chunk.page_number,
                        chunk_index=chunk.chunk_index,
                        token_estimate=chunk.token_estimate,
                        content_preview=chunk.content,
                    )
                )

            db.commit()
            db.refresh(doc_row)
            logger.info(
                "Indexed knowledge document %s (%s): %d pages, %d chunks",
                doc_id,
                validated.safe_filename,
                page_count,
                len(chunks),
            )
            return doc_row
        except Exception:
            db.rollback()
            if chroma_indexed:
                try:
                    self._vector_store.delete_by_document_id(str(doc_id))
                except Exception:
                    logger.exception("Failed to roll back Chroma vectors for %s", doc_id)
            if stored_path.exists():
                stored_path.unlink(missing_ok=True)
            raise
