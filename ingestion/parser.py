import hashlib
import io
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zipfile import BadZipFile

from docx import Document as DocxDocument
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from backend.config import settings


class DocumentValidationError(Exception):
    """Raised when an uploaded file fails validation (format, size, empty)."""


class DocumentProcessingError(Exception):
    """Raised when a document cannot be parsed or contains no readable text."""


def compute_file_hash(content: bytes) -> str:
    """Return SHA-256 hex digest of raw file bytes."""
    return hashlib.sha256(content).hexdigest()


def validate_upload(
    filename: str,
    content: bytes,
    allowed_formats: Optional[List[str]] = None,
    max_bytes: Optional[int] = None,
) -> str:
    """Validate filename, extension, non-empty payload, and file size.

    Returns the normalized lowercase extension without leading dot.
    """
    if not filename or not filename.strip():
        raise DocumentValidationError("Filename is missing.")

    ext = Path(filename).suffix.lower().lstrip(".")
    supported = allowed_formats or settings.SUPPORTED_FORMATS
    if ext not in supported:
        raise DocumentValidationError(
            f"Unsupported file format '.{ext or 'unknown'}'. "
            f"Supported formats: {', '.join(f.upper() for f in supported)}."
        )

    if not content:
        raise DocumentValidationError(f"File '{filename}' is empty (0 bytes).")

    limit = max_bytes if max_bytes is not None else settings.MAX_FILE_SIZE_BYTES
    if len(content) > limit:
        limit_mb = round(limit / (1024 * 1024), 1)
        size_mb = round(len(content) / (1024 * 1024), 2)
        raise DocumentValidationError(
            f"File '{filename}' ({size_mb} MB) exceeds the {limit_mb} MB limit."
        )

    return ext


def _extract_pdf_pages(content: bytes, filename: str) -> Tuple[List[Dict[str, Any]], int]:
    try:
        reader = PdfReader(io.BytesIO(content))
    except (PdfReadError, Exception) as exc:
        raise DocumentProcessingError(
            f"Corrupted or unreadable PDF file '{filename}': {exc}"
        ) from exc

    if reader.is_encrypted:
        try:
            decrypt_result = reader.decrypt("")
            if decrypt_result == 0:
                raise DocumentProcessingError(
                    f"PDF '{filename}' is password-protected and cannot be read."
                )
        except DocumentProcessingError:
            raise
        except Exception as exc:
            raise DocumentProcessingError(
                f"PDF '{filename}' is encrypted and could not be unlocked."
            ) from exc

    total_pages = len(reader.pages)
    if total_pages == 0:
        raise DocumentProcessingError(f"PDF '{filename}' contains 0 pages.")

    pages: List[Dict[str, Any]] = []
    for page_num, page in enumerate(reader.pages, start=1):
        try:
            text = (page.extract_text() or "").strip()
        except Exception:
            text = ""
        if text:
            pages.append({"page": page_num, "text": text})

    if not pages:
        raise DocumentProcessingError(
            f"No readable text found in PDF '{filename}'. "
            "If it is a scanned image PDF, please upload a text-based PDF."
        )

    return pages, total_pages


def _extract_docx_pages(content: bytes, filename: str) -> Tuple[List[Dict[str, Any]], Optional[int]]:
    try:
        doc = DocxDocument(io.BytesIO(content))
    except (BadZipFile, Exception) as exc:
        raise DocumentProcessingError(
            f"Corrupted or invalid DOCX file '{filename}': {exc}"
        ) from exc

    parts: List[str] = []
    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if text:
            parts.append(text)

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                parts.append(" | ".join(row_cells))

    full_text = "\n\n".join(parts).strip()
    if not full_text:
        raise DocumentProcessingError(
            f"No readable text found in DOCX file '{filename}'."
        )

    return [{"page": None, "text": full_text}], None


def _extract_txt_pages(content: bytes, filename: str) -> Tuple[List[Dict[str, Any]], Optional[int]]:
    if b"\x00" in content[:4096]:
        raise DocumentProcessingError(
            f"File '{filename}' appears to be binary rather than plain text."
        )

    text: Optional[str] = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if text is None:
        raise DocumentProcessingError(
            f"Could not decode text file '{filename}' with supported encodings."
        )

    cleaned = text.strip()
    if not cleaned:
        raise DocumentProcessingError(f"Text file '{filename}' contains no readable text.")

    return [{"page": None, "text": cleaned}], None


def extract_document_pages(
    content: bytes,
    filename: str,
    extension: str,
) -> Tuple[List[Dict[str, Any]], Optional[int]]:
    """Extract text sections/pages from PDF, DOCX, or TXT bytes.

    Returns (pages_list, page_count_or_none).
    Each item in pages_list has {"page": int | None, "text": str}.
    """
    ext = extension.lower().lstrip(".")
    if ext == "pdf":
        return _extract_pdf_pages(content, filename)
    if ext == "docx":
        return _extract_docx_pages(content, filename)
    if ext == "txt":
        return _extract_txt_pages(content, filename)

    raise DocumentValidationError(f"Unsupported file format '.{ext}'.")
