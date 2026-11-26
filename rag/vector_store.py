import threading
import uuid
from typing import Any, Dict, List, Optional

from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchAny,
    MatchValue,
    PointStruct,
    VectorParams,
)

from backend.config import settings
from utils.logger import get_logger

logger = get_logger("rag.vector_store")


class VectorStoreManager:
    """Thread-safe singleton wrapper around a single Qdrant client and embedding model."""

    def __init__(
        self,
        qdrant_path: Optional[str] = None,
        collection_name: Optional[str] = None,
        embedding_model_name: Optional[str] = None,
        vector_size: Optional[int] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._qdrant_path = qdrant_path or settings.QDRANT_PATH
        self._collection_name = collection_name or settings.COLLECTION_NAME
        self._embedding_model_name = embedding_model_name or settings.EMBEDDING_MODEL
        self._vector_size = vector_size or settings.VECTOR_SIZE
        self._client: Optional[QdrantClient] = None
        self._embedding_model: Optional[TextEmbedding] = None

    def get_client(self) -> QdrantClient:
        with self._lock:
            if self._client is None:
                logger.info("Initializing shared Qdrant client at %s", self._qdrant_path)
                if self._qdrant_path == ":memory:":
                    self._client = QdrantClient(":memory:")
                else:
                    self._client = QdrantClient(path=self._qdrant_path)
                self._ensure_collection()
            return self._client

    def _ensure_collection(self) -> None:
        assert self._client is not None
        if not self._client.collection_exists(self._collection_name):
            logger.info(
                "Creating Qdrant collection '%s' (size=%d)",
                self._collection_name,
                self._vector_size,
            )
            self._client.create_collection(
                collection_name=self._collection_name,
                vectors_config=VectorParams(
                    size=self._vector_size,
                    distance=Distance.COSINE,
                ),
            )

    def get_embedding_model(self) -> TextEmbedding:
        with self._lock:
            if self._embedding_model is None:
                logger.info("Loading FastEmbed model '%s'", self._embedding_model_name)
                self._embedding_model = TextEmbedding(
                    model_name=self._embedding_model_name
                )
            return self._embedding_model

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        model = self.get_embedding_model()
        with self._lock:
            vectors = list(model.embed(texts))
        return [vec.tolist() for vec in vectors]

    def upsert_chunks(
        self,
        doc_id: str,
        filename: str,
        chunks: List[Dict[str, Any]],
    ) -> int:
        if not chunks:
            return 0
        texts = [c["text"] for c in chunks]
        vectors = self.embed_texts(texts)
        points: List[PointStruct] = []
        for chunk, vector in zip(chunks, vectors):
            points.append(
                PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector,
                    payload={
                        "doc_id": doc_id,
                        "filename": filename,
                        "page": chunk.get("page"),
                        "chunk_index": chunk.get("chunk_index", 0),
                        "text": chunk["text"],
                    },
                )
            )
        client = self.get_client()
        with self._lock:
            client.upsert(
                collection_name=self._collection_name,
                points=points,
                wait=True,
            )
        logger.info("Indexed %d chunks for doc_id=%s (%s)", len(points), doc_id, filename)
        return len(points)

    def get_document_chunks(self, doc_id: str) -> List[Dict[str, Any]]:
        client = self.get_client()
        with self._lock:
            records, _ = client.scroll(
                collection_name=self._collection_name,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(
                            key="doc_id",
                            match=MatchValue(value=doc_id),
                        )
                    ]
                ),
                limit=10000,
                with_payload=True,
                with_vectors=False,
            )
        payloads = [point.payload for point in records if point.payload]
        return sorted(
            payloads,
            key=lambda item: (
                item.get("page") if isinstance(item.get("page"), int) else 0,
                item.get("chunk_index", 0),
            ),
        )

    def query_similar(
        self,
        query: str,
        doc_id: Optional[str] = None,
        doc_ids: Optional[List[str]] = None,
        limit: int = 6,
    ) -> List[Dict[str, Any]]:
        vector = self.embed_texts([query])[0]
        query_filter: Optional[Filter] = None
        if doc_id:
            query_filter = Filter(
                must=[
                    FieldCondition(
                        key="doc_id",
                        match=MatchValue(value=doc_id),
                    )
                ]
            )
        elif doc_ids:
            query_filter = Filter(
                must=[
                    FieldCondition(
                        key="doc_id",
                        match=MatchAny(any=doc_ids),
                    )
                ]
            )

        client = self.get_client()
        with self._lock:
            results = client.query_points(
                collection_name=self._collection_name,
                query=vector,
                query_filter=query_filter,
                limit=limit,
                with_payload=True,
            )

        hits: List[Dict[str, Any]] = []
        for point in results.points:
            payload = dict(point.payload or {})
            payload["score"] = round(float(getattr(point, "score", 0.0) or 0.0), 4)
            hits.append(payload)
        return hits

    def delete_document_vectors(self, doc_id: str) -> None:
        client = self.get_client()
        with self._lock:
            client.delete(
                collection_name=self._collection_name,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="doc_id",
                            match=MatchValue(value=doc_id),
                        )
                    ]
                ),
                wait=True,
            )
        logger.info("Deleted Qdrant vectors for doc_id=%s", doc_id)

    def health_status(self) -> Dict[str, Any]:
        try:
            client = self.get_client()
            with self._lock:
                exists = client.collection_exists(self._collection_name)
                points_count = 0
                if exists:
                    info = client.get_collection(self._collection_name)
                    points_count = int(getattr(info, "points_count", 0) or 0)
            return {
                "connected": True,
                "collection_exists": exists,
                "points_count": points_count,
            }
        except Exception as exc:
            logger.error("Qdrant health check failed: %s", exc)
            return {
                "connected": False,
                "collection_exists": False,
                "points_count": 0,
                "error": str(exc),
            }

    def close(self) -> None:
        with self._lock:
            if self._client is not None:
                try:
                    self._client.close()
                    logger.info("Closed shared Qdrant client.")
                except Exception as exc:
                    logger.warning("Error closing Qdrant client: %s", exc)
                finally:
                    self._client = None


_store_lock = threading.Lock()
_vector_store: Optional[VectorStoreManager] = None


def get_vector_store() -> VectorStoreManager:
    global _vector_store
    with _store_lock:
        if _vector_store is None:
            _vector_store = VectorStoreManager()
        return _vector_store


def set_vector_store(store: Optional[VectorStoreManager]) -> None:
    """Replace or clear the global VectorStoreManager (primarily for testing)."""
    global _vector_store
    with _store_lock:
        if _vector_store is not None and _vector_store is not store:
            _vector_store.close()
        _vector_store = store
