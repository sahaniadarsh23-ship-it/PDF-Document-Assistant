import io
import pytest
from docx import Document as DocxDocument

from ingestion.chunker import create_chunks
from ingestion.parser import (
    DocumentProcessingError,
    DocumentValidationError,
    extract_document_pages,
    validate_upload,
)


def make_test_pdf(pages_text):
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
    ]
    page_ids = []
    content_ids = []
    next_id = 4
    for _ in pages_text:
        page_ids.append(next_id)
        content_ids.append(next_id + 1)
        next_id += 2
    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects.append(
        f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {len(pages_text)} >>\nendobj\n".encode()
    )
    objects.append(
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    )
    for idx, text in enumerate(pages_text):
        pid = page_ids[idx]
        cid = content_ids[idx]
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1")
        objects.append(
            f"{pid} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {cid} 0 R >>\nendobj\n".encode()
        )
        objects.append(
            f"{cid} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode()
            + stream
            + b"\nendstream\nendobj\n"
        )
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode())
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    )
    return buf.getvalue()


def make_test_docx(paragraphs):
    doc = DocxDocument()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_validate_upload_valid_and_invalid():
    assert validate_upload("notes.PDF", b"hello") == "pdf"
    assert validate_upload("notes.docx", b"hello") == "docx"
    assert validate_upload("notes.txt", b"hello") == "txt"

    with pytest.raises(DocumentValidationError):
        validate_upload("script.exe", b"hello")

    with pytest.raises(DocumentValidationError):
        validate_upload("empty.txt", b"")

    with pytest.raises(DocumentValidationError):
        validate_upload("big.txt", b"x" * 2048, max_bytes=1024)


def test_extract_pdf_preserves_pages():
    pdf_bytes = make_test_pdf(
        [
            "Page one introduces Transformers and self-attention.",
            "Page two explains positional encoding and multi-head attention.",
        ]
    )
    pages, page_count = extract_document_pages(pdf_bytes, "transformers.pdf", "pdf")
    assert page_count == 2
    assert len(pages) == 2
    assert pages[0]["page"] == 1
    assert "Transformers" in pages[0]["text"]
    assert pages[1]["page"] == 2
    assert "positional encoding" in pages[1]["text"]


def test_extract_docx_and_txt():
    docx_bytes = make_test_docx(["Vector databases store embeddings.", "Qdrant supports cosine search."])
    docx_pages, docx_count = extract_document_pages(docx_bytes, "rag.docx", "docx")
    assert docx_count is None
    assert "Qdrant supports cosine search" in docx_pages[0]["text"]

    txt_pages, txt_count = extract_document_pages(b"RAG combines retrieval and generation.", "notes.txt", "txt")
    assert txt_count is None
    assert "RAG combines retrieval" in txt_pages[0]["text"]


def test_corrupted_and_empty_documents():
    with pytest.raises(DocumentProcessingError):
        extract_document_pages(b"%PDF-corrupt-garbage", "bad.pdf", "pdf")

    with pytest.raises(DocumentProcessingError):
        extract_document_pages(b"not-a-zip-docx", "bad.docx", "docx")

    with pytest.raises(DocumentProcessingError):
        extract_document_pages(b"   \n\t  ", "blank.txt", "txt")


def test_chunking_with_overlap():
    long_text = " ".join(f"Sentence {i} explains neural networks clearly." for i in range(80))
    chunks = create_chunks([{"page": 3, "text": long_text}], chunk_size=300, overlap=60)
    assert len(chunks) > 2
    assert all(c["page"] == 3 for c in chunks)
    assert [c["chunk_index"] for c in chunks] == list(range(len(chunks)))
