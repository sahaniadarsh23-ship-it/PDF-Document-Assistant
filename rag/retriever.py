from typing import Any, Dict, List, Optional, Tuple

from rag.vector_store import get_vector_store


def retrieve_relevant_chunks(
    query: str,
    doc_id: Optional[str] = None,
    doc_ids: Optional[List[str]] = None,
    limit: int = 6,
) -> List[Dict[str, Any]]:
    """Retrieve top matching document chunks using semantic similarity."""
    store = get_vector_store()
    return store.query_similar(
        query=query,
        doc_id=doc_id,
        doc_ids=doc_ids,
        limit=limit,
    )


def format_chunks_for_prompt(
    chunks: List[Dict[str, Any]],
    max_context_chars: int = 9000,
) -> Tuple[str, List[Dict[str, Any]], List[int]]:
    """Format retrieved chunks into a grounded context string and deduplicated source metadata.

    Returns (context_text, source_details, sorted_page_numbers).
    """
    if not chunks:
        return "", [], []

    context_blocks: List[str] = []
    source_details: List[Dict[str, Any]] = []
    seen_sources = set()
    page_numbers = set()
    total_chars = 0

    for idx, chunk in enumerate(chunks, start=1):
        filename = chunk.get("filename") or "Unknown document"
        page = chunk.get("page")
        score = chunk.get("score", 0.0)
        text = (chunk.get("text") or "").strip()
        if not text:
            continue

        if isinstance(page, int):
            header = f"[Chunk {idx} | Source: {filename} | Page: {page}]"
            page_numbers.add(page)
        else:
            header = f"[Chunk {idx} | Source: {filename}]"

        block = f"{header}\n{text}"
        if context_blocks and (total_chars + len(block) > max_context_chars):
            break
        context_blocks.append(block)
        total_chars += len(block)

        source_key = (filename, page)
        if source_key not in seen_sources:
            seen_sources.add(source_key)
            snippet = text[:260] + ("..." if len(text) > 260 else "")
            source_details.append(
                {
                    "filename": filename,
                    "page": page if isinstance(page, int) else None,
                    "score": score,
                    "snippet": snippet,
                }
            )

    return "\n\n---\n\n".join(context_blocks), source_details, sorted(page_numbers)


def build_full_document_text(chunks: List[Dict[str, Any]]) -> str:
    """Reconstruct ordered document text with optional page markers for summarization."""
    if not chunks:
        return ""

    parts: List[str] = []
    last_page: Optional[int] = None
    for chunk in chunks:
        text = (chunk.get("text") or "").strip()
        if not text:
            continue
        page = chunk.get("page")
        if isinstance(page, int) and page != last_page:
            parts.append(f"\n[Page {page}]\n{text}")
            last_page = page
        else:
            parts.append(text)
    return "\n\n".join(parts).strip()
