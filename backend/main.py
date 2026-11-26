from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import Body, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from agents.assistant import (
    ask_rag_question,
    compare_docs_by_ids,
    extract_key_points_by_id,
    find_and_explain_in_doc,
    generate_qa_by_id,
    summarize_doc_by_id,
)
from backend.config import settings
from backend.document_service import (
    DocumentNotFoundError,
    DuplicateDocumentError,
    delete_document,
    get_document,
    get_stats,
    ingest_document,
    init_services,
    list_documents,
)
from backend.groq_service import AIServiceError
from backend.schemas import (
    ChatRequest,
    ChatResponse,
    CompareRequest,
    CompareResponse,
    DocumentInfo,
    FindRequest,
    FindResponse,
    KeyPointsRequest,
    KeyPointsResponse,
    QAGenerateRequest,
    QAGenerateResponse,
    StatsResponse,
    SummarizeRequest,
    SummarizeResponse,
    UploadResponse,
)
from ingestion.parser import DocumentProcessingError, DocumentValidationError
from rag.vector_store import get_vector_store
from utils.logger import get_logger

logger = get_logger("backend.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s backend...", settings.APP_NAME)
    is_valid, issues = settings.validate()
    if not is_valid:
        for issue in issues:
            logger.warning("Configuration warning: %s", issue)
    else:
        logger.info(
            "Configuration validated | Model=%s | Collection=%s",
            settings.GROQ_MODEL,
            settings.COLLECTION_NAME,
        )

    init_services()
    yield
    logger.info("Shutting down %s backend...", settings.APP_NAME)
    get_vector_store().close()


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description="Advanced AI-Powered RAG Document Assistant API powered by Groq & Qdrant",
    lifespan=lifespan,
)

_allow_all_cors = "*" in settings.CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _allow_all_cors else settings.CORS_ORIGINS,
    allow_origin_regex=(
        None if _allow_all_cors else r"^https://([a-zA-Z0-9-]+\.)?streamlit\.app$"
    ),
    allow_credentials=not _allow_all_cors,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DocumentValidationError)
async def validation_error_handler(_: Request, exc: DocumentValidationError):
    status_code = 413 if "exceeds" in str(exc).lower() else 400
    return JSONResponse(status_code=status_code, content={"detail": str(exc)})


@app.exception_handler(DocumentProcessingError)
async def processing_error_handler(_: Request, exc: DocumentProcessingError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(DuplicateDocumentError)
async def duplicate_error_handler(_: Request, exc: DuplicateDocumentError):
    return JSONResponse(
        status_code=409,
        content={
            "detail": str(exc),
            "document": exc.existing_document,
        },
    )


@app.exception_handler(DocumentNotFoundError)
async def not_found_error_handler(_: Request, exc: DocumentNotFoundError):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(AIServiceError)
async def ai_error_handler(_: Request, exc: AIServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


@app.get("/")
def root() -> Dict[str, Any]:
    return {
        "status": "success",
        "app_name": settings.APP_NAME,
        "message": "Advanced RAG Chatbot Backend Running",
        "docs_url": "/docs",
    }


@app.get("/health")
def health() -> Dict[str, Any]:
    config_ok, config_issues = settings.validate()
    qdrant_health = get_vector_store().health_status()
    stats = get_stats()

    overall = "healthy" if (config_ok and qdrant_health.get("connected")) else "degraded"
    return {
        "status": overall,
        "app_name": settings.APP_NAME,
        "llm_provider": "Groq API",
        "model": settings.GROQ_MODEL,
        "fallback_models": settings.GROQ_FALLBACK_MODELS,
        "api_base_url": settings.GROQ_BASE_URL,
        "api_key_configured": settings.is_api_key_configured(),
        "api_key_masked": settings.get_masked_api_key(),
        "config_issues": config_issues,
        "embedding_model": settings.EMBEDDING_MODEL,
        "qdrant": qdrant_health,
        "collection_name": settings.COLLECTION_NAME,
        "max_file_size_mb": settings.MAX_FILE_SIZE_MB,
        "supported_formats": settings.SUPPORTED_FORMATS,
        "documents_count": stats["total_documents"],
        "indexed_count": stats["indexed_documents"],
    }


@app.get("/stats", response_model=StatsResponse)
def stats() -> Dict[str, Any]:
    return get_stats()


@app.post("/documents/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)) -> Dict[str, Any]:
    filename = file.filename or ""
    file_bytes = await file.read()
    document = ingest_document(filename=filename, file_bytes=file_bytes)
    return {
        "status": "success",
        "message": f"'{document['filename']}' uploaded and indexed successfully.",
        "document": document,
    }


@app.get("/documents", response_model=List[DocumentInfo])
def get_documents() -> List[Dict[str, Any]]:
    return list_documents()


@app.get("/documents/{document_id}", response_model=DocumentInfo)
def get_single_document(document_id: str) -> Dict[str, Any]:
    doc = get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    return doc


@app.delete("/documents/{document_id}")
def remove_document(document_id: str) -> Dict[str, Any]:
    removed = delete_document(document_id)
    return {
        "status": "success",
        "message": f"Document '{removed.get('filename', document_id)}' deleted successfully.",
        "deleted_id": document_id,
    }


@app.post("/documents/{document_id}/summarize", response_model=SummarizeResponse)
def summarize(
    document_id: str,
    request: Optional[SummarizeRequest] = Body(default=None),
) -> Dict[str, Any]:
    language = request.language if request else "english"
    mode = request.mode if request else "comprehensive"
    result = summarize_doc_by_id(document_id=document_id, language=language, mode=mode)
    return {"status": "success", **result}


@app.post("/documents/compare", response_model=CompareResponse)
def compare_docs(request: CompareRequest) -> Dict[str, Any]:
    result = compare_docs_by_ids(
        document_id_1=request.document_id_1,
        document_id_2=request.document_id_2,
        language=request.language,
    )
    return {"status": "success", **result}


@app.post("/documents/{document_id}/key-points", response_model=KeyPointsResponse)
def key_points(
    document_id: str,
    request: Optional[KeyPointsRequest] = Body(default=None),
) -> Dict[str, Any]:
    language = request.language if request else "english"
    result = extract_key_points_by_id(document_id=document_id, language=language)
    return {"status": "success", **result}


@app.post("/documents/{document_id}/qa-generate", response_model=QAGenerateResponse)
def generate_qa(
    document_id: str,
    request: Optional[QAGenerateRequest] = Body(default=None),
) -> Dict[str, Any]:
    num_questions = request.num_questions if request else 5
    difficulty = request.difficulty if request else "medium"
    language = request.language if request else "english"
    result = generate_qa_by_id(
        document_id=document_id,
        num_questions=num_questions,
        difficulty=difficulty,
        language=language,
    )
    return {"status": "success", **result}


@app.post("/documents/{document_id}/find", response_model=FindResponse)
def find_and_explain(document_id: str, request: FindRequest) -> Dict[str, Any]:
    topic = request.topic.strip()
    if not topic:
        raise HTTPException(status_code=400, detail="Search topic cannot be empty.")
    result = find_and_explain_in_doc(
        document_id=document_id,
        topic=topic,
        language=request.language,
    )
    return {"status": "success", **result}


@app.post("/documents/{document_id}/ask", response_model=ChatResponse)
def ask_document_question(document_id: str, request: ChatRequest) -> Dict[str, Any]:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    history = [m.model_dump() for m in request.chat_history] if request.chat_history else None
    result = ask_rag_question(
        question=question,
        document_id=document_id,
        language=request.language,
        chat_history=history,
    )
    return {"status": "success", **result}


@app.post("/chat", response_model=ChatResponse)
@app.post("/chat/ask", response_model=ChatResponse)
def chat_ask(request: ChatRequest) -> Dict[str, Any]:
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    history = [m.model_dump() for m in request.chat_history] if request.chat_history else None
    result = ask_rag_question(
        question=question,
        document_id=request.document_id,
        document_ids=request.document_ids,
        language=request.language,
        chat_history=history,
    )
    return {"status": "success", **result}


if __name__ == "__main__":
    import os
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
    )