"""PDF validation, PyMuPDF page-by-page extraction, and text cleaning."""

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.core.exceptions import ValidationDomainError

MIN_EXTRACTABLE_CHARS = 50


@dataclass(frozen=True)
class ExtractedPage:
    """Cleaned text extracted from a single 1-indexed PDF page."""

    page_number: int
    text: str


@dataclass(frozen=True)
class ValidatedPdfPayload:
    """Validated PDF binary metadata prior to disk storage."""

    safe_filename: str
    sha256_hash: str
    size_bytes: int


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from an uploaded filename."""
    base = Path(filename or "document.pdf").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned or 'document'}.pdf"
    return cleaned[:255]


def validate_pdf_bytes(raw_bytes: bytes, filename: str, max_upload_mb: int) -> ValidatedPdfPayload:
    """Validate PDF extension, magic bytes, and size limits."""
    if not filename or not filename.lower().endswith(".pdf"):
        raise ValidationDomainError(
            "Only PDF files (.pdf) are supported.",
            details={"filename": filename},
        )
    if not raw_bytes:
        raise ValidationDomainError("Uploaded PDF file is empty.")

    max_bytes = max_upload_mb * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise ValidationDomainError(
            f"PDF exceeds maximum allowed size of {max_upload_mb} MB.",
            details={"max_upload_mb": max_upload_mb, "size_bytes": len(raw_bytes)},
        )

    if not raw_bytes.lstrip()[:5].startswith(b"%PDF-"):
        raise ValidationDomainError(
            "Invalid PDF header: file does not start with %PDF- signature.",
            details={"filename": filename},
        )

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    return ValidatedPdfPayload(
        safe_filename=sanitize_filename(filename),
        sha256_hash=sha256_hash,
        size_bytes=len(raw_bytes),
    )


def clean_page_text(raw_text: str) -> str:
    """Normalize Unicode, remove control artifacts, and preserve paragraph breaks."""
    text = unicodedata.normalize("NFKC", raw_text).replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse horizontal whitespace per line while keeping paragraph structure
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    joined = "\n".join(lines)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()


def extract_pdf_pages(file_path: Path) -> tuple[int, list[ExtractedPage]]:
    """Extract and clean text page-by-page using modern PyMuPDF (`import pymupdf`)."""
    try:
        with pymupdf.open(file_path) as doc:
            total_pages = len(doc)
            if total_pages == 0:
                raise ValidationDomainError("PDF contains zero pages.")

            pages: list[ExtractedPage] = []
            total_chars = 0
            for page_idx, page in enumerate(doc, start=1):
                cleaned = clean_page_text(page.get_text("text"))
                if cleaned:
                    total_chars += len(cleaned)
                    pages.append(ExtractedPage(page_number=page_idx, text=cleaned))
    except ValidationDomainError:
        raise
    except Exception as exc:
        raise ValidationDomainError(
            f"Failed to parse PDF file: {type(exc).__name__}",
            details={"error": str(exc)},
        ) from exc

    if total_chars < MIN_EXTRACTABLE_CHARS:
        raise ValidationDomainError(
            "Scanned or image-only PDF contains insufficient extractable text.",
            details={"extracted_chars": total_chars, "min_required": MIN_EXTRACTABLE_CHARS},
        )

    return total_pages, pages
