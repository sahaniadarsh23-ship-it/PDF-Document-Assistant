import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from fastembed import TextEmbedding
from qdrant_client import QdrantClient

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_python_environment():
    assert sys.version_info >= (3, 10)


def test_qdrant_local():
    client = QdrantClient(":memory:")
    assert client.collection_exists("documents") is False
    client.close()


def test_fastembed():
    model = TextEmbedding(model_name="sentence-transformers/all-MiniLM-L6-v2")
    vectors = list(model.embed(["Hello RAG chatbot"]))
    assert len(vectors) == 1
    assert len(vectors[0]) == 384


def test_groq_config_exists():
    load_dotenv(ROOT_DIR / ".env")
    key = os.getenv("GROQ_API_KEY")
    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    assert key is not None and len(key) > 10
    assert model == "openai/gpt-oss-120b"


def test_no_gemini_left_in_app():
    assert not (ROOT_DIR / "backend" / "gemini_service.py").exists()
    for folder in ("backend", "frontend", "agents", "ingestion", "rag", "utils"):
        for py_file in (ROOT_DIR / folder).rglob("*.py"):
            content = py_file.read_text(encoding="utf-8").lower()
            assert "gemini" not in content, f"Found 'gemini' reference in {py_file}"