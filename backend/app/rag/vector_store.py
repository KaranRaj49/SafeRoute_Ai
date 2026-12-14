"""Persistent ChromaDB vector store wrapper using langchain-chroma."""

from pathlib import Path
from typing import Any

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.core.config import Settings
from app.rag.chunking import DocumentChunkRecord


class ChromaVectorStoreManager:
    """Manages persistent ChromaDB storage and similarity retrieval."""

    def __init__(self, settings: Settings, embedding_function: Embeddings) -> None:
        self._settings = settings
        persist_dir = Path(settings.CHROMA_PERSIST_DIR)
        persist_dir.mkdir(parents=True, exist_ok=True)
        self._store = Chroma(
            collection_name=settings.CHROMA_COLLECTION_NAME,
            embedding_function=embedding_function,
            persist_directory=str(persist_dir),
        )

    def add_chunks(self, chunks: list[DocumentChunkRecord]) -> list[str]:
        """Embed and store chunk records into ChromaDB with deterministic IDs."""
        if not chunks:
            return []
        documents = [
            Document(page_content=chunk.content, metadata=chunk.to_chroma_metadata())
            for chunk in chunks
        ]
        ids = [chunk.chunk_id for chunk in chunks]
        return self._store.add_documents(documents=documents, ids=ids)

    def similarity_search_with_scores(
        self,
        query: str,
        *,
        k: int,
        category: str | None = None,
    ) -> list[tuple[Document, float]]:
        """Run semantic similarity search returning (Document, relevance_score) pairs."""
        filter_dict: dict[str, Any] | None = {"category": category} if category else None
        return self._store.similarity_search_with_relevance_scores(
            query=query,
            k=k,
            filter=filter_dict,
        )

    def delete_by_document_id(self, document_id: str) -> None:
        """Delete all vector entries belonging to a specific document_id."""
        self._store.delete(where={"document_id": document_id})

