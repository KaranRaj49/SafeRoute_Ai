"""Page-preserving document chunking and metadata attachment."""

from dataclasses import dataclass
from uuid import UUID

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.rag.document_loader import ExtractedPage
from app.schemas.common import KnowledgeCategory


@dataclass(frozen=True)
class DocumentChunkRecord:
    """A single text chunk with verified source and page metadata."""

    chunk_id: str
    document_id: str
    document_title: str
    filename: str
    category: str
    page_number: int
    chunk_index: int
    content: str
    token_estimate: int

    def to_chroma_metadata(self) -> dict[str, str | int]:
        """Return flat metadata dict compatible with ChromaDB filtering."""
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "document_title": self.document_title,
            "filename": self.filename,
            "category": self.category,
            "page_number": self.page_number,
            "chunk_index": self.chunk_index,
        }


def chunk_extracted_pages(
    *,
    pages: list[ExtractedPage],
    document_id: UUID,
    document_title: str,
    filename: str,
    category: KnowledgeCategory,
    chunk_size: int = 900,
    chunk_overlap: int = 150,
) -> list[DocumentChunkRecord]:
    """Split each PDF page independently so every chunk retains an exact 1-indexed page_number."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    doc_id_str = str(document_id)
    records: list[DocumentChunkRecord] = []
    global_chunk_index = 0

    for page in pages:
        splits = splitter.split_text(page.text)
        for text in splits:
            stripped = text.strip()
            if not stripped:
                continue
            chunk_id = f"{doc_id_str}_p{page.page_number}_c{global_chunk_index}"
            token_estimate = max(1, len(stripped) // 4)
            records.append(
                DocumentChunkRecord(
                    chunk_id=chunk_id,
                    document_id=doc_id_str,
                    document_title=document_title,
                    filename=filename,
                    category=category.value,
                    page_number=page.page_number,
                    chunk_index=global_chunk_index,
                    content=stripped,
                    token_estimate=token_estimate,
                )
            )
            global_chunk_index += 1

    return records

