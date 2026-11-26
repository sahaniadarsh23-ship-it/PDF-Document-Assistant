import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import settings
from ingestion.chunker import create_chunks
from ingestion.parser import (
    DocumentProcessingError,
    DocumentValidationError,
    compute_file_hash,
    extract_document_pages,
    validate_upload,
)
from rag.retriever import build_full_document_text
from rag.vector_store import get_vector_store
from utils.logger import get_logger

logger = get_logger("backend.document_service")

_registry_lock = threading.RLock()


class DuplicateDocumentError(Exception):
    """Raised when an identical document is already indexed."""

    def __init__(self, message: str, existing_document: Dict[str, Any]) -> None:
        super().__init__(message)
        self.existing_document = existing_document


class DocumentNotFoundError(Exception):
    """Raised when a requested document ID does not exist."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _infer_file_type(filename: str) -> str:
    ext = Path(filename).suffix.lower().lstrip(".")
    return ext.upper() if ext else "UNKNOWN"


def _normalize_record(doc_id: str, record: Dict[str, Any]) -> Dict[str, Any]:
    filename = record.get("filename") or "Untitled"
    return {
        "id": record.get("id") or doc_id,
        "filename": filename,
        "file_type": record.get("file_type") or _infer_file_type(filename),
        "pages": record.get("pages"),
        "chunks": int(record.get("chunks") or 0),
        "status": record.get("status") or "Indexed",
        "size": int(record.get("size") or 0),
        "uploaded_at": record.get("uploaded_at") or "Previously Indexed",
        "file_hash": record.get("file_hash"),
        "error": record.get("error"),
    }


def _ensure_registry_file() -> None:
    settings.REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not settings.REGISTRY_PATH.exists():
        settings.REGISTRY_PATH.write_text("{}", encoding="utf-8")


def _ensure_activity_file() -> None:
    settings.ACTIVITY_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not settings.ACTIVITY_PATH.exists():
        initial = {"total_questions_asked": 0, "recent_activity": []}
        settings.ACTIVITY_PATH.write_text(json.dumps(initial, indent=2), encoding="utf-8")


def read_registry() -> Dict[str, Dict[str, Any]]:
    with _registry_lock:
        _ensure_registry_file()
        try:
            raw = json.loads(settings.REGISTRY_PATH.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return {}
            return {k: _normalize_record(k, v) for k, v in raw.items() if isinstance(v, dict)}
        except json.JSONDecodeError as exc:
            logger.error("Corrupted documents.json registry: %s", exc)
            return {}


def save_registry(data: Dict[str, Dict[str, Any]]) -> None:
    with _registry_lock:
        _ensure_registry_file()
        tmp_path = settings.REGISTRY_PATH.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(data, indent=4), encoding="utf-8")
        tmp_path.replace(settings.REGISTRY_PATH)


def read_activity() -> Dict[str, Any]:
    with _registry_lock:
        _ensure_activity_file()
        try:
            data = json.loads(settings.ACTIVITY_PATH.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return {"total_questions_asked": 0, "recent_activity": []}
            return {
                "total_questions_asked": int(data.get("total_questions_asked", 0)),
                "recent_activity": list(data.get("recent_activity", [])),
            }
        except json.JSONDecodeError:
            return {"total_questions_asked": 0, "recent_activity": []}


def record_activity(
    action: str,
    detail: str,
    document_id: Optional[str] = None,
    increment_questions: bool = False,
) -> None:
    with _registry_lock:
        data = read_activity()
        if increment_questions:
            data["total_questions_asked"] = int(data.get("total_questions_asked", 0)) + 1
        events = list(data.get("recent_activity", []))
        events.insert(
            0,
            {
                "timestamp": _now_iso(),
                "action": action,
                "detail": detail,
                "document_id": document_id,
            },
        )
        data["recent_activity"] = events[:40]
        tmp_path = settings.ACTIVITY_PATH.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp_path.replace(settings.ACTIVITY_PATH)


def init_services() -> None:
    """Initialize registry, activity store, and shared Qdrant/FastEmbed vector store."""
    _ensure_registry_file()
    _ensure_activity_file()
    store = get_vector_store()
    store.get_client()


def list_documents() -> List[Dict[str, Any]]:
    registry = read_registry()
    docs = list(registry.values())
    docs.sort(key=lambda d: d.get("uploaded_at") or "", reverse=True)
    return docs


def get_document(doc_id: str) -> Optional[Dict[str, Any]]:
    registry = read_registry()
    return registry.get(doc_id)


def find_duplicate(filename: str, file_hash: str, file_size: int) -> Optional[Dict[str, Any]]:
    registry = read_registry()
    for doc in registry.values():
        if doc.get("status") != "Indexed":
            continue
        if doc.get("file_hash") and doc["file_hash"] == file_hash:
            return doc
        if (
            doc.get("filename", "").lower() == filename.lower()
            and int(doc.get("size") or 0) == file_size
        ):
            return doc
    return None


def ingest_document(filename: str, file_bytes: bytes) -> Dict[str, Any]:
    """Validate, extract, chunk, embed, and index a document into Qdrant."""
    ext = validate_upload(filename, file_bytes)
    file_hash = compute_file_hash(file_bytes)
    file_size = len(file_bytes)

    duplicate = find_duplicate(filename, file_hash, file_size)
    if duplicate:
        raise DuplicateDocumentError(
            f"Duplicate document detected: '{filename}' is already indexed as '{duplicate['filename']}'.",
            existing_document=duplicate,
        )

    doc_id = str(uuid.uuid4())
    uploaded_at = _now_iso()

    record: Dict[str, Any] = {
        "id": doc_id,
        "filename": filename,
        "file_type": ext.upper(),
        "pages": None,
        "chunks": 0,
        "status": "Uploaded",
        "size": file_size,
        "uploaded_at": uploaded_at,
        "file_hash": file_hash,
        "error": None,
    }

    with _registry_lock:
        registry = read_registry()
        registry[doc_id] = record
        save_registry(registry)

    try:
        # Processing stage
        with _registry_lock:
            registry = read_registry()
            registry[doc_id]["status"] = "Processing"
            save_registry(registry)

        pages, page_count = extract_document_pages(file_bytes, filename, ext)
        chunks = create_chunks(pages)
        if not chunks:
            raise DocumentProcessingError(
                f"No readable text chunks could be created from '{filename}'."
            )

        store = get_vector_store()
        chunk_count = store.upsert_chunks(doc_id=doc_id, filename=filename, chunks=chunks)

        with _registry_lock:
            registry = read_registry()
            registry[doc_id].update(
                {
                    "pages": page_count,
                    "chunks": chunk_count,
                    "status": "Indexed",
                    "error": None,
                }
            )
            save_registry(registry)
            final_doc = dict(registry[doc_id])

        record_activity(
            action="Document Indexed",
            detail=f"Uploaded and indexed '{filename}' ({chunk_count} chunks)",
            document_id=doc_id,
        )
        return final_doc

    except (DocumentValidationError, DocumentProcessingError) as exc:
        with _registry_lock:
            registry = read_registry()
            if doc_id in registry:
                registry[doc_id]["status"] = "Failed"
                registry[doc_id]["error"] = str(exc)
                save_registry(registry)
        record_activity(
            action="Upload Failed",
            detail=f"Failed to process '{filename}': {exc}",
            document_id=doc_id,
        )
        raise

    except Exception as exc:
        logger.exception("Unexpected error indexing '%s'", filename)
        with _registry_lock:
            registry = read_registry()
            if doc_id in registry:
                registry[doc_id]["status"] = "Failed"
                registry[doc_id]["error"] = str(exc)
                save_registry(registry)
        record_activity(
            action="Upload Failed",
            detail=f"Unexpected error indexing '{filename}': {exc}",
            document_id=doc_id,
        )
        raise DocumentProcessingError(f"Failed to index '{filename}': {exc}") from exc


def get_document_full_text(doc_id: str) -> str:
    doc = get_document(doc_id)
    if not doc:
        raise DocumentNotFoundError(f"Document '{doc_id}' was not found.")
    if doc.get("status") != "Indexed":
        raise DocumentProcessingError(
            f"Document '{doc['filename']}' is not indexed (status: {doc.get('status')})."
        )
    store = get_vector_store()
    chunks = store.get_document_chunks(doc_id)
    text = build_full_document_text(chunks)
    if not text:
        raise DocumentProcessingError(
            f"No indexed content found in Qdrant for '{doc['filename']}'."
        )
    return text


def delete_document(doc_id: str) -> Dict[str, Any]:
    doc = get_document(doc_id)
    if not doc:
        raise DocumentNotFoundError(f"Document '{doc_id}' was not found.")

    store = get_vector_store()
    store.delete_document_vectors(doc_id)

    with _registry_lock:
        registry = read_registry()
        removed = registry.pop(doc_id, doc)
        save_registry(registry)

    record_activity(
        action="Document Deleted",
        detail=f"Deleted '{removed.get('filename', doc_id)}' and its vector embeddings",
        document_id=doc_id,
    )
    return removed


def get_stats() -> Dict[str, Any]:
    docs = list_documents()
    activity = read_activity()
    indexed_docs = [d for d in docs if d.get("status") == "Indexed"]
    failed_docs = [d for d in docs if d.get("status") == "Failed"]
    total_chunks = sum(int(d.get("chunks") or 0) for d in indexed_docs)
    return {
        "total_documents": len(docs),
        "indexed_documents": len(indexed_docs),
        "failed_documents": len(failed_docs),
        "total_chunks": total_chunks,
        "total_questions_asked": int(activity.get("total_questions_asked", 0)),
        "recent_activity": activity.get("recent_activity", [])[:15],
    }