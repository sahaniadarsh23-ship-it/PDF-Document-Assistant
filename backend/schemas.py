from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


LanguageOption = Literal["english", "hinglish"]
DifficultyOption = Literal["easy", "medium", "hard"]


class DocumentInfo(BaseModel):
    id: str
    filename: str
    file_type: str = "PDF"
    pages: Optional[int] = None
    chunks: int = 0
    status: str = "Indexed"
    size: int = 0
    uploaded_at: str = ""
    file_hash: Optional[str] = None
    error: Optional[str] = None


class UploadResponse(BaseModel):
    status: str = "success"
    message: str
    document: DocumentInfo


class SummarizeRequest(BaseModel):
    language: LanguageOption = "english"
    mode: Literal["short", "medium", "comprehensive"] = "comprehensive"


class KeyPointsRequest(BaseModel):
    language: LanguageOption = "english"


class FindRequest(BaseModel):
    topic: str = Field(..., min_length=1, description="Topic or query to search and explain")
    language: LanguageOption = "english"


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, description="User question")
    document_id: Optional[str] = None
    document_ids: Optional[List[str]] = None
    language: LanguageOption = "english"
    chat_history: Optional[List[ChatMessage]] = None


class SourceReference(BaseModel):
    filename: str
    page: Optional[int] = None
    score: float = 0.0
    snippet: str = ""


class SummarizeResponse(BaseModel):
    status: str = "success"
    document_id: str
    filename: str
    language: str
    summary: str


class KeyPointsResponse(BaseModel):
    status: str = "success"
    document_id: str
    filename: str
    language: str
    key_points: str


class FindResponse(BaseModel):
    status: str = "success"
    document_id: str
    filename: str
    topic: str
    language: str
    answer: str
    pages: List[int] = Field(default_factory=list)
    sources: List[SourceReference] = Field(default_factory=list)


class ChatResponse(BaseModel):
    status: str = "success"
    question: str
    answer: str
    document_id: Optional[str] = None
    filename: Optional[str] = None
    language: str = "english"
    pages: List[int] = Field(default_factory=list)
    sources: List[SourceReference] = Field(default_factory=list)


class CompareRequest(BaseModel):
    document_id_1: str = Field(..., min_length=1, description="First document ID")
    document_id_2: str = Field(..., min_length=1, description="Second document ID")
    language: LanguageOption = "english"


class CompareResponse(BaseModel):
    status: str = "success"
    document_id_1: str
    filename_1: str
    document_id_2: str
    filename_2: str
    language: str
    comparison: str


class QAGenerateRequest(BaseModel):
    num_questions: int = Field(
        default=5, ge=1, le=20, description="Number of questions to generate"
    )
    difficulty: DifficultyOption = "medium"
    language: LanguageOption = "english"


class QAPair(BaseModel):
    question: str
    answer: str


class QAGenerateResponse(BaseModel):
    status: str = "success"
    document_id: str
    filename: str
    num_questions: int
    difficulty: str
    language: str
    qa_pairs: List[QAPair] = Field(default_factory=list)
    revision_topics: List[str] = Field(default_factory=list)
    formatted_text: str = ""


class ActivityItem(BaseModel):
    timestamp: str
    action: str
    detail: str
    document_id: Optional[str] = None


class StatsResponse(BaseModel):
    total_documents: int
    indexed_documents: int
    failed_documents: int
    total_chunks: int
    total_questions_asked: int
    recent_activity: List[ActivityItem] = Field(default_factory=list)
