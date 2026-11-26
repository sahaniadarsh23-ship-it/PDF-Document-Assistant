from typing import Any, Dict, List, Optional

from backend.document_service import (
    DocumentNotFoundError,
    get_document,
    get_document_full_text,
    list_documents,
    record_activity,
)
from backend.groq_service import (
    answer_question,
    compare_documents,
    explain_topic,
    generate_key_points,
    generate_qa_pairs,
    summarize_document,
)
from ingestion.parser import DocumentProcessingError, DocumentValidationError
from rag.retriever import format_chunks_for_prompt, retrieve_relevant_chunks


def summarize_doc_by_id(
    document_id: str,
    language: str = "english",
    mode: str = "comprehensive",
) -> Dict[str, Any]:
    doc = get_document(document_id)
    if not doc:
        raise DocumentNotFoundError(f"Document '{document_id}' was not found.")

    text = get_document_full_text(document_id)
    summary = summarize_document(
        text=text,
        filename=doc["filename"],
        language=language,
        mode=mode,
    )
    record_activity(
        action="Summary Generated",
        detail=f"Generated {mode} ({language}) summary for '{doc['filename']}'",
        document_id=document_id,
    )
    return {
        "document_id": document_id,
        "filename": doc["filename"],
        "language": language,
        "mode": mode,
        "summary": summary,
    }


def extract_key_points_by_id(
    document_id: str, language: str = "english"
) -> Dict[str, Any]:
    doc = get_document(document_id)
    if not doc:
        raise DocumentNotFoundError(f"Document '{document_id}' was not found.")

    text = get_document_full_text(document_id)
    key_points = generate_key_points(
        text=text,
        filename=doc["filename"],
        language=language,
    )
    record_activity(
        action="Key Points Extracted",
        detail=f"Extracted key points for '{doc['filename']}'",
        document_id=document_id,
    )
    return {
        "document_id": document_id,
        "filename": doc["filename"],
        "language": language,
        "key_points": key_points,
    }


def find_and_explain_in_doc(
    document_id: str, topic: str, language: str = "english", top_k: int = 6
) -> Dict[str, Any]:
    doc = get_document(document_id)
    if not doc:
        raise DocumentNotFoundError(f"Document '{document_id}' was not found.")
    if doc.get("status") != "Indexed":
        raise DocumentProcessingError(
            f"Document '{doc['filename']}' is not indexed yet (status: {doc.get('status')})."
        )

    chunks = retrieve_relevant_chunks(query=topic, doc_id=document_id, limit=top_k)
    context, source_details, pages = format_chunks_for_prompt(chunks)
    answer = explain_topic(
        topic=topic,
        context=context,
        filename=doc["filename"],
        language=language,
    )
    record_activity(
        action="Topic Search",
        detail=f"Searched '{topic}' in '{doc['filename']}'",
        document_id=document_id,
    )
    return {
        "document_id": document_id,
        "filename": doc["filename"],
        "topic": topic,
        "language": language,
        "answer": answer,
        "pages": pages,
        "sources": source_details,
    }


def ask_rag_question(
    question: str,
    document_id: Optional[str] = None,
    document_ids: Optional[List[str]] = None,
    language: str = "english",
    chat_history: Optional[List[Dict[str, Any]]] = None,
    top_k: int = 6,
) -> Dict[str, Any]:
    target_filename: Optional[str] = None
    if document_id:
        doc = get_document(document_id)
        if not doc:
            raise DocumentNotFoundError(f"Document '{document_id}' was not found.")
        if doc.get("status") != "Indexed":
            raise DocumentProcessingError(
                f"Document '{doc['filename']}' is not indexed (status: {doc.get('status')})."
            )
        target_filename = doc["filename"]
    else:
        indexed_docs = [d for d in list_documents() if d.get("status") == "Indexed"]
        if not indexed_docs:
            raise DocumentProcessingError(
                "No indexed documents are available. Please upload a PDF, DOCX, or TXT document first."
            )
        if not document_ids:
            document_ids = [d["id"] for d in indexed_docs]

    chunks = retrieve_relevant_chunks(
        query=question,
        doc_id=document_id,
        doc_ids=document_ids,
        limit=top_k,
    )
    context, source_details, pages = format_chunks_for_prompt(chunks)
    answer = answer_question(
        question=question,
        context=context,
        language=language,
        chat_history=chat_history,
    )
    record_activity(
        action="AI Question Asked",
        detail=f"Asked: '{question[:70]}'" + (f" ({target_filename})" if target_filename else " (All Documents)"),
        document_id=document_id,
        increment_questions=True,
    )
    return {
        "question": question,
        "answer": answer,
        "document_id": document_id,
        "filename": target_filename or "All Indexed Documents",
        "language": language,
        "pages": pages,
        "sources": source_details,
    }


def compare_docs_by_ids(
    document_id_1: str,
    document_id_2: str,
    language: str = "english",
) -> Dict[str, Any]:
    id_1 = (document_id_1 or "").strip()
    id_2 = (document_id_2 or "").strip()
    if not id_1 or not id_2:
        raise DocumentValidationError("Two valid document IDs are required for comparison.")
    if id_1 == id_2:
        raise DocumentValidationError("Please select two different documents to compare.")

    doc_1 = get_document(id_1)
    if not doc_1:
        raise DocumentNotFoundError(f"Document '{id_1}' was not found.")
    doc_2 = get_document(id_2)
    if not doc_2:
        raise DocumentNotFoundError(f"Document '{id_2}' was not found.")

    text_1 = get_document_full_text(id_1)
    text_2 = get_document_full_text(id_2)

    comparison = compare_documents(
        text_1=text_1,
        filename_1=doc_1["filename"],
        text_2=text_2,
        filename_2=doc_2["filename"],
        language=language,
    )
    record_activity(
        action="Documents Compared",
        detail=f"Compared '{doc_1['filename']}' vs '{doc_2['filename']}' ({language})",
        document_id=id_1,
    )
    return {
        "document_id_1": id_1,
        "filename_1": doc_1["filename"],
        "document_id_2": id_2,
        "filename_2": doc_2["filename"],
        "language": language,
        "comparison": comparison,
    }


def generate_qa_by_id(
    document_id: str,
    num_questions: int = 5,
    difficulty: str = "medium",
    language: str = "english",
) -> Dict[str, Any]:
    doc = get_document(document_id)
    if not doc:
        raise DocumentNotFoundError(f"Document '{document_id}' was not found.")

    text = get_document_full_text(document_id)
    qa_result = generate_qa_pairs(
        text=text,
        filename=doc["filename"],
        num_questions=num_questions,
        difficulty=difficulty,
        language=language,
    )
    record_activity(
        action="Q&A Generated",
        detail=f"Generated {len(qa_result['qa_pairs'])} {difficulty} ({language}) Q&A pairs for '{doc['filename']}'",
        document_id=document_id,
    )
    return {
        "document_id": document_id,
        "filename": doc["filename"],
        "num_questions": len(qa_result["qa_pairs"]),
        "difficulty": difficulty,
        "language": language,
        "qa_pairs": qa_result["qa_pairs"],
        "revision_topics": qa_result["revision_topics"],
        "formatted_text": qa_result["formatted_text"],
    }
