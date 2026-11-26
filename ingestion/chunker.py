import re
from typing import Any, Dict, List


def _split_text_smart(text: str, chunk_size: int, overlap: int) -> List[str]:
    """Split text into overlapping chunks preferring paragraph and sentence boundaries."""
    normalized = re.sub(r"\r\n?", "\n", text).strip()
    if not normalized:
        return []

    if len(normalized) <= chunk_size:
        return [normalized]

    chunks: List[str] = []
    start = 0
    text_len = len(normalized)
    step_floor = max(chunk_size // 3, 100)

    while start < text_len:
        end = min(start + chunk_size, text_len)

        if end < text_len:
            # Prefer breaking on paragraph, newline, sentence end, or space
            search_start = start + step_floor
            window = normalized[search_start:end]
            split_offset = -1
            for sep in ("\n\n", "\n", ". ", "? ", "! ", " "):
                idx = window.rfind(sep)
                if idx != -1:
                    split_offset = search_start + idx + len(sep)
                    break
            if split_offset > start:
                end = split_offset

        piece = normalized[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= text_len:
            break

        next_start = max(end - overlap, start + step_floor)
        if next_start <= start:
            next_start = end
        start = next_start

    return chunks


def create_chunks(
    pages: List[Dict[str, Any]],
    chunk_size: int = 1000,
    overlap: int = 150,
) -> List[Dict[str, Any]]:
    """Split extracted pages into indexed chunks preserving page metadata."""
    chunks: List[Dict[str, Any]] = []
    chunk_index = 0

    for page_entry in pages:
        text = (page_entry.get("text") or "").strip()
        if not text:
            continue
        page_num = page_entry.get("page")
        for piece in _split_text_smart(text, chunk_size=chunk_size, overlap=overlap):
            chunks.append(
                {
                    "text": piece,
                    "page": page_num,
                    "chunk_index": chunk_index,
                }
            )
            chunk_index += 1

    return chunks
