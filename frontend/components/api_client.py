import os
from typing import Any, Dict, List, Optional, Tuple

import requests
from dotenv import load_dotenv

load_dotenv()


def get_backend_url() -> str:
    """Resolve backend URL from BACKEND_URL/API_URL env vars or Streamlit secrets, falling back to localhost."""
    env_url = (os.getenv("BACKEND_URL") or os.getenv("API_URL") or "").strip()
    if env_url:
        return env_url.rstrip("/")

    try:
        import streamlit as st

        secret_url = st.secrets.get("BACKEND_URL") or st.secrets.get("API_URL") or ""
        if isinstance(secret_url, str) and secret_url.strip():
            return secret_url.strip().rstrip("/")
    except Exception:
        pass

    return "http://127.0.0.1:8000"


BACKEND_URL = get_backend_url()
API_URL = BACKEND_URL


class BackendAPIError(Exception):
    """User-friendly error raised when backend API returns an error or is unreachable."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}


def _extract_error(response: requests.Response) -> BackendAPIError:
    payload: Dict[str, Any] = {}
    detail = f"Request failed with HTTP {response.status_code}."
    try:
        data = response.json()
        if isinstance(data, dict):
            payload = data
            detail = str(data.get("detail") or data.get("message") or detail)
    except ValueError:
        if response.text:
            detail = response.text[:300]
    return BackendAPIError(detail, status_code=response.status_code, payload=payload)


def api_get(endpoint: str, timeout: int = 20) -> Any:
    base_url = get_backend_url()
    try:
        resp = requests.get(f"{base_url}{endpoint}", timeout=timeout)
    except requests.exceptions.ConnectionError as exc:
        raise BackendAPIError(
            f"Cannot connect to FastAPI backend at {base_url}. Make sure the backend server is running."
        ) from exc
    except requests.exceptions.Timeout as exc:
        raise BackendAPIError("Backend request timed out. Please try again.") from exc
    except requests.exceptions.RequestException as exc:
        raise BackendAPIError(f"Network error: {exc}") from exc

    if not resp.ok:
        raise _extract_error(resp)
    return resp.json()


def api_post(
    endpoint: str,
    payload: Optional[Dict[str, Any]] = None,
    files: Optional[Dict[str, Tuple[str, bytes, str]]] = None,
    timeout: int = 180,
) -> Any:
    base_url = get_backend_url()
    try:
        resp = requests.post(
            f"{base_url}{endpoint}",
            json=payload if files is None else None,
            files=files,
            timeout=timeout,
        )
    except requests.exceptions.ConnectionError as exc:
        raise BackendAPIError(
            f"Cannot connect to FastAPI backend at {base_url}. Make sure the backend server is running."
        ) from exc
    except requests.exceptions.Timeout as exc:
        raise BackendAPIError(
            "The AI request took too long and timed out. Please try again."
        ) from exc
    except requests.exceptions.RequestException as exc:
        raise BackendAPIError(f"Network error: {exc}") from exc

    if not resp.ok:
        raise _extract_error(resp)
    return resp.json()


def api_delete(endpoint: str, timeout: int = 30) -> Any:
    base_url = get_backend_url()
    try:
        resp = requests.delete(f"{base_url}{endpoint}", timeout=timeout)
    except requests.exceptions.ConnectionError as exc:
        raise BackendAPIError(
            f"Cannot connect to FastAPI backend at {base_url}."
        ) from exc
    except requests.exceptions.RequestException as exc:
        raise BackendAPIError(f"Network error: {exc}") from exc

    if not resp.ok:
        raise _extract_error(resp)
    return resp.json()


def fetch_health() -> Optional[Dict[str, Any]]:
    try:
        return api_get("/health", timeout=20)
    except BackendAPIError:
        return None


def fetch_documents() -> List[Dict[str, Any]]:
    try:
        data = api_get("/documents", timeout=20)
        return data if isinstance(data, list) else []
    except BackendAPIError:
        return []


def fetch_stats() -> Dict[str, Any]:
    try:
        return api_get("/stats", timeout=20)
    except BackendAPIError:
        return {
            "total_documents": 0,
            "indexed_documents": 0,
            "failed_documents": 0,
            "total_chunks": 0,
            "total_questions_asked": 0,
            "recent_activity": [],
        }
