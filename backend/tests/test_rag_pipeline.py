"""Unit and API integration tests for the complete SafeRoute AI RAG pipeline."""

import math
from pathlib import Path
from typing import ClassVar
from uuid import uuid4

import pymupdf
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings

from app.api.v1.knowledge import get_rag_service
from app.core.config import Settings
from app.rag.chunking import chunk_extracted_pages
from app.rag.document_loader import clean_page_text, extract_pdf_pages, validate_pdf_bytes
from app.rag.retriever import CitationValidator, RetrievedChunk
from app.rag.service import (
    UNVERIFIED_GUIDANCE_MESSAGE,
    RagService,
    RagSynthesisOutput,
)
from app.rag.vector_store import ChromaVectorStoreManager
from app.schemas.common import KnowledgeCategory


class DeterministicKeywordEmbeddings(Embeddings):
    """Deterministic unit-vector embeddings for offline ChromaDB similarity tests."""

    KEYWORDS: ClassVar[list[str]] = [
        "flood",
        "water",
        "stalled",
        "ambulance",
        "emergency",
        "siren",
        "bridge",
        "axle",
        "weight",
        "pothole",
        "traffic",
        "braking",
    ]

    def _embed(self, text: str) -> list[float]:
        lower = text.lower()
        vec = [float(lower.count(kw)) for kw in self.KEYWORDS]
        # Add small baseline dimension so zero-keyword strings still have non-zero norm
        vec.append(0.1)
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


def _build_pdf_bytes(page_texts: list[str]) -> bytes:
    """Create a real multi-page PDF in memory using PyMuPDF."""
    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture
def rag_settings(tmp_path: Path, test_settings: Settings) -> Settings:
    """Extend test_settings with isolated temp dirs for ChromaDB and PDF uploads."""
    return test_settings.model_copy(
        update={
            "CHROMA_PERSIST_DIR": str(tmp_path / "chroma"),
            "UPLOAD_DIR": str(tmp_path / "uploads"),
            "RAG_CHUNK_SIZE": 220,
            "RAG_CHUNK_OVERLAP": 40,
            "RAG_MIN_RELEVANCE_SCORE": 0.35,
        }
    )


@pytest.fixture
def rag_client(app: FastAPI, rag_settings: Settings) -> TestClient:
    """TestClient wired to real ChromaDB + DeterministicKeywordEmbeddings."""
    vector_store = ChromaVectorStoreManager(
        settings=rag_settings,
        embedding_function=DeterministicKeywordEmbeddings(),
    )
    service = RagService(settings=rag_settings, vector_store=vector_store)
    app.dependency_overrides[get_rag_service] = lambda: service
    return TestClient(app)


def test_pdf_cleaning_and_page_preserving_chunking(tmp_path: Path) -> None:
    """PyMuPDF extracts 1-indexed pages and chunking preserves exact page_number."""
    raw_pdf = _build_pdf_bytes(
        [
            (
                "Page one covers monsoon flood safety. Never drive through standing flood water "
                "exceeding wheel hub height on urban roads."
            ),
            (
                "Page two covers emergency ambulance right of way. Drivers must yield left lane "
                "immediately when emergency sirens approach."
            ),
        ]
    )
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(raw_pdf)

    page_count, pages = extract_pdf_pages(pdf_path)
    assert page_count == 2
    assert pages[0].page_number == 1
    assert pages[1].page_number == 2

    chunks = chunk_extracted_pages(
        pages=pages,
        document_id=uuid4(),
        document_title="Karachi Safety Manual",
        filename="sample.pdf",
        category=KnowledgeCategory.FLOOD_SAFETY_GUIDELINES,
        chunk_size=120,
        chunk_overlap=20,
    )
    assert len(chunks) >= 2
    assert {c.page_number for c in chunks} == {1, 2}
    assert clean_page_text("hello\x00   world\n\n\n\nnext") == "hello world\n\nnext"


def test_citation_validator_blocks_fabricated_ids() -> None:
    """CitationValidator drops fabricated chunk IDs and preserves verified metadata."""
    doc_id = uuid4()
    valid_chunk = RetrievedChunk(
        chunk_id=f"{doc_id}_p4_c0",
        document_id=doc_id,
        document_title="Sindh Traffic Code",
        filename="traffic_code.pdf",
        category="traffic_regulations",
        page_number=4,
        content="Yield to emergency ambulance vehicles at signalized intersections.",
        relevance_score=0.88,
    )
    citations = CitationValidator.validate_and_build(
        cited_chunk_ids=["fabricated_chunk_999", valid_chunk.chunk_id],
        retrieved_map={valid_chunk.chunk_id: valid_chunk},
    )
    assert len(citations) == 1
    assert citations[0].chunk_id == valid_chunk.chunk_id
    assert citations[0].filename == "traffic_code.pdf"
    assert citations[0].page_number == 4


def test_invalid_pdf_rejected_with_422(rag_client: TestClient) -> None:
    """Uploading non-PDF bytes or an empty/scanned PDF returns 422."""
    bad_ext = rag_client.post(
        "/api/documents/upload",
        data={"title": "Bad File", "category": "flood_safety_guidelines"},
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )
    assert bad_ext.status_code == 422

    bad_magic = rag_client.post(
        "/api/documents/upload",
        data={"title": "Fake PDF", "category": "flood_safety_guidelines"},
        files={"file": ("fake.pdf", b"NOT_A_PDF_HEADER", "application/pdf")},
    )
    assert bad_magic.status_code == 422

    empty_pdf = _build_pdf_bytes(["   "])
    scanned_resp = rag_client.post(
        "/api/documents/upload",
        data={"title": "Empty Scanned PDF", "category": "flood_safety_guidelines"},
        files={"file": ("scanned.pdf", empty_pdf, "application/pdf")},
    )
    assert scanned_resp.status_code == 422


def test_upload_size_limit_is_enforced_while_reading(
    rag_client: TestClient, app: FastAPI, test_settings: Settings
) -> None:
    """Oversize uploads are rejected before passing their contents to ingestion."""
    limited_settings = test_settings.model_copy(update={"MAX_UPLOAD_MB": 1})
    from app.core.config import get_settings

    app.dependency_overrides[get_settings] = lambda: limited_settings
    response = rag_client.post(
        "/api/documents/upload",
        data={"title": "Oversized", "category": "flood_safety_guidelines"},
        files={"file": ("large.pdf", b"%PDF-" + b"x" * (1024 * 1024), "application/pdf")},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "UPLOAD_TOO_LARGE"


def test_full_rag_upload_duplicate_search_and_delete_lifecycle(rag_client: TestClient) -> None:
    """End-to-end test: upload -> duplicate 409 -> chunks -> cited search -> delete -> unverified."""
    pdf_bytes = _build_pdf_bytes(
        [
            (
                "Flood Safety Protocol: During heavy monsoon flooding, avoid underpasses and "
                "standing flood water deeper than 30 centimeters to prevent stalled engines."
            ),
            (
                "Emergency Vehicle Protocol: Ambulance crews should reduce speed before flooded "
                "junctions and activate warning lights and siren."
            ),
        ]
    )

    # 1. Upload PDF via /api/documents/upload
    upload_resp = rag_client.post(
        "/api/documents/upload",
        data={"title": "Karachi Flood & Ambulance SOP", "category": "flood_safety_guidelines"},
        files={"file": ("karachi_flood_sop.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 201
    doc = upload_resp.json()
    doc_id = doc["id"]
    assert doc["page_count"] == 2
    assert doc["chunk_count"] >= 2
    assert doc["ingestion_status"] == "indexed"

    # 2. Duplicate PDF upload returns 409 Conflict
    dup_resp = rag_client.post(
        "/api/documents/upload",
        data={"title": "Duplicate SOP", "category": "flood_safety_guidelines"},
        files={"file": ("dup.pdf", pdf_bytes, "application/pdf")},
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "DUPLICATE_DOCUMENT"

    # 3. List documents & inspect chunks
    list_resp = rag_client.get("/api/documents?category=flood_safety_guidelines")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    chunks_resp = rag_client.get(f"/api/v1/knowledge/documents/{doc_id}/chunks")
    assert chunks_resp.status_code == 200
    assert chunks_resp.json()["total"] == doc["chunk_count"]

    # 4. Semantic search returns verified page-level citation
    search_resp = rag_client.post(
        "/api/knowledge/search",
        json={"query": "flood water stalled engine safety", "top_k": 3},
    )
    assert search_resp.status_code == 200
    search_body = search_resp.json()
    assert search_body["rag_sufficient"] is True
    assert len(search_body["citations"]) >= 1
    top_cit = search_body["citations"][0]
    assert top_cit["filename"] == "karachi_flood_sop.pdf"
    assert top_cit["page_number"] == 1
    assert top_cit["document_id"] == doc_id

    # 5. Delete document and confirm subsequent search reports missing evidence
    del_resp = rag_client.delete(f"/api/documents/{doc_id}")
    assert del_resp.status_code == 204

    after_del_search = rag_client.post(
        "/api/knowledge/search",
        json={"query": "flood water stalled engine safety", "top_k": 3},
    )
    assert after_del_search.status_code == 200
    empty_body = after_del_search.json()
    assert empty_body["rag_sufficient"] is False
    assert empty_body["answer"] == UNVERIFIED_GUIDANCE_MESSAGE
    assert empty_body["citations"] == []


def test_synthesizer_hallucinated_citation_is_dropped(
    tmp_path: Path, rag_settings: Settings, db_session
) -> None:
    """Even if an LLM synthesizer invents a fake chunk_id, CitationValidator filters it out."""

    class HallucinatingSynthesizer:
        def synthesize(self, query: str, context_block: str, chunks: list[RetrievedChunk]) -> RagSynthesisOutput:
            return RagSynthesisOutput(
                answer="Follow bridge weight regulations.",
                cited_chunk_ids=["nonexistent_fake_id", chunks[0].chunk_id],
            )

    vector_store = ChromaVectorStoreManager(
        settings=rag_settings,
        embedding_function=DeterministicKeywordEmbeddings(),
    )
    service = RagService(
        settings=rag_settings,
        vector_store=vector_store,
        synthesizer=HallucinatingSynthesizer(),
    )
    pdf_bytes = _build_pdf_bytes(
        ["Bridge axle weight limit is 18 tons on urban flyovers in Karachi infrastructure docs."]
    )
    service.upload_document(
        db=db_session,
        raw_bytes=pdf_bytes,
        filename="bridge_limits.pdf",
        title="Karachi Infrastructure Limits",
        category=KnowledgeCategory.ROAD_INFRASTRUCTURE_DOCS,
    )

    result = service.search_knowledge(query="bridge axle weight limit")
    assert result.rag_sufficient is True
    assert len(result.citations) == 1
    assert result.citations[0].filename == "bridge_limits.pdf"
    assert result.citations[0].page_number == 1


def test_validate_pdf_bytes_rejects_oversized() -> None:
    """validate_pdf_bytes enforces MAX_UPLOAD_MB."""
    with pytest.raises(Exception) as exc_info:
        validate_pdf_bytes(b"%PDF-" + b"x" * (2 * 1024 * 1024), "big.pdf", max_upload_mb=1)
    assert "exceeds maximum allowed size" in str(exc_info.value)
