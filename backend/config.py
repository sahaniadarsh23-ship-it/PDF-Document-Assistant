import os
from pathlib import Path
from typing import List, Tuple
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"

load_dotenv(ENV_PATH, override=False)


class Settings:
    """Centralized application configuration loaded from environment variables."""

    def __init__(self) -> None:
        self.reload()

    def reload(self) -> None:
        load_dotenv(ENV_PATH, override=False)
        self.ROOT_DIR: Path = ROOT_DIR

        raw_data_dir = os.getenv("DATA_DIR", "").strip()
        if raw_data_dir:
            data_path = Path(raw_data_dir)
            if not data_path.is_absolute():
                data_path = (ROOT_DIR / data_path).resolve()
            self.DATA_DIR: Path = data_path
        else:
            self.DATA_DIR = ROOT_DIR / "data"

        # Groq AI Configuration
        self.GROQ_API_KEY: str = (os.getenv("GROQ_API_KEY") or "").strip()
        self.GROQ_MODEL: str = (
            os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
            or "openai/gpt-oss-120b"
        )
        raw_fallbacks = os.getenv(
            "GROQ_FALLBACK_MODELS",
            "qwen/qwen3.8-27b,openai/gpt-oss-20b",
        )
        self.GROQ_FALLBACK_MODELS: List[str] = [
            m.strip()
            for m in raw_fallbacks.split(",")
            if m.strip() and m.strip() != self.GROQ_MODEL
        ]
        self.GROQ_BASE_URL: str = (
            os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").strip()
            or "https://api.groq.com/openai/v1"
        )
        self.GROQ_TIMEOUT_SECONDS: float = float(
            os.getenv("GROQ_TIMEOUT_SECONDS", "60")
        )
        self.GROQ_MAX_RETRIES: int = int(os.getenv("GROQ_MAX_RETRIES", "3"))

        # Application & Server Configuration
        self.APP_NAME: str = os.getenv("APP_NAME", "Advanced RAG Chatbot")
        self.DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
        self.HOST: str = os.getenv("HOST", "0.0.0.0").strip() or "0.0.0.0"
        self.PORT: int = int(os.getenv("PORT", "8000"))

        # Qdrant Configuration
        raw_qdrant_path = os.getenv("QDRANT_PATH", "").strip()
        if raw_qdrant_path:
            qdrant_path = Path(raw_qdrant_path)
            if not qdrant_path.is_absolute():
                qdrant_path = (ROOT_DIR / qdrant_path).resolve()
            self.QDRANT_PATH: str = str(qdrant_path)
        else:
            self.QDRANT_PATH = str(self.DATA_DIR / "qdrant_db")
        self.COLLECTION_NAME: str = os.getenv("COLLECTION_NAME", "documents")

        # Embedding Configuration
        self.EMBEDDING_MODEL: str = os.getenv(
            "EMBEDDING_MODEL",
            "sentence-transformers/all-MiniLM-L6-v2",
        )
        self.VECTOR_SIZE: int = int(os.getenv("VECTOR_SIZE", "384"))

        # Document Upload Configuration
        self.MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
        self.MAX_FILE_SIZE_BYTES: int = self.MAX_FILE_SIZE_MB * 1024 * 1024
        raw_formats = os.getenv("SUPPORTED_FORMATS", "pdf,docx,txt")
        self.SUPPORTED_FORMATS: List[str] = [
            fmt.strip().lower().lstrip(".")
            for fmt in raw_formats.split(",")
            if fmt.strip()
        ] or ["pdf", "docx", "txt"]

        # API & CORS Configuration
        self.API_URL: str = (
            os.getenv("BACKEND_URL") or os.getenv("API_URL") or "http://127.0.0.1:8000"
        ).strip().rstrip("/")
        cors_origins: List[str] = [
            "http://localhost:8501",
            "http://127.0.0.1:8501",
            "http://localhost:3000",
        ]
        frontend_url = (os.getenv("FRONTEND_URL") or "").strip().rstrip("/")
        if frontend_url and frontend_url not in cors_origins:
            cors_origins.append(frontend_url)
        for origin in os.getenv("CORS_ORIGINS", "").split(","):
            cleaned = origin.strip().rstrip("/")
            if cleaned and cleaned not in cors_origins:
                cors_origins.append(cleaned)
        self.CORS_ORIGINS: List[str] = cors_origins

        # Persistence files
        self.REGISTRY_PATH: Path = self.DATA_DIR / "documents.json"
        self.ACTIVITY_PATH: Path = self.DATA_DIR / "activity.json"

        self.DATA_DIR.mkdir(parents=True, exist_ok=True)
        Path(self.QDRANT_PATH).mkdir(parents=True, exist_ok=True)

    def is_api_key_configured(self) -> bool:
        key = (os.getenv("GROQ_API_KEY") or self.GROQ_API_KEY or "").strip()
        return bool(key) and key != "YOUR_GROQ_API_KEY"

    def get_api_key(self) -> str:
        return (os.getenv("GROQ_API_KEY") or self.GROQ_API_KEY or "").strip()

    def get_masked_api_key(self) -> str:
        key = self.get_api_key()
        if not key or key == "YOUR_GROQ_API_KEY":
            return "Not configured"
        if len(key) <= 10:
            return "*" * len(key)
        return f"{key[:6]}...{key[-4:]}"

    def validate(self) -> Tuple[bool, List[str]]:
        issues: List[str] = []
        if not self.is_api_key_configured():
            issues.append(
                "GROQ_API_KEY is missing or using the placeholder value in .env."
            )
        if not self.GROQ_MODEL:
            issues.append("GROQ_MODEL is not configured.")
        if not self.COLLECTION_NAME:
            issues.append("COLLECTION_NAME is not configured.")
        return len(issues) == 0, issues


settings = Settings()

# Backwards-compatible module constants
GROQ_API_KEY = settings.GROQ_API_KEY
GROQ_MODEL = settings.GROQ_MODEL
GROQ_BASE_URL = settings.GROQ_BASE_URL
APP_NAME = settings.APP_NAME
DEBUG = settings.DEBUG
QDRANT_PATH = settings.QDRANT_PATH
COLLECTION_NAME = settings.COLLECTION_NAME
EMBEDDING_MODEL = settings.EMBEDDING_MODEL
MAX_FILE_SIZE_MB = settings.MAX_FILE_SIZE_MB
SUPPORTED_FORMATS = settings.SUPPORTED_FORMATS
API_URL = settings.API_URL