import sys
from pathlib import Path

# Ensure project root is importable when running `streamlit run frontend/app.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from frontend.components.api_client import (
    fetch_documents,
    fetch_health,
    fetch_stats,
    get_backend_url,
)
from frontend.components.chat import render_chat_page
from frontend.components.dashboard import render_dashboard
from frontend.components.documents import render_documents_page
from frontend.components.pdf_actions import (
    render_compare_page,
    render_find_explain_page,
    render_key_points_page,
    render_qa_generator_page,
    render_summarize_page,
)
from frontend.components.settings import render_settings_page
from frontend.components.sidebar import render_sidebar
from frontend.components.styles import inject_custom_css
from frontend.components.topbar import render_topbar

st.set_page_config(
    page_title="Document Suite — PDF Document Assistant",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()

SESSION_DEFAULTS = {
    "page": "Home",
    "active_doc": None,
    "messages": [],
    "summary_result": None,
    "summary_mode": "comprehensive",
    "key_points_result": None,
    "find_result": None,
    "compare_result": None,
    "qa_result": None,
}
for key, default_val in SESSION_DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = default_val

health = fetch_health()
documents = fetch_documents() if health else []
stats = fetch_stats() if health else {}

active_doc = st.session_state.get("active_doc")
if active_doc and documents:
    refreshed = next((d for d in documents if d["id"] == active_doc["id"]), None)
    st.session_state["active_doc"] = refreshed
elif not active_doc and documents:
    first_indexed = next((d for d in documents if d.get("status") == "Indexed"), None)
    if first_indexed:
        st.session_state["active_doc"] = first_indexed

page = render_sidebar(health=health, active_doc=st.session_state.get("active_doc"))
search_query = render_topbar(stats=stats)

if not health and page != "Settings":
    backend_url = get_backend_url()
    st.error(
        f"Cannot reach FastAPI backend at `{backend_url}`. "
        "For local development, start it with: "
        "`python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`. "
        "For Streamlit Cloud, verify `BACKEND_URL` in your app Secrets."
    )
    st.stop()

if health and not health.get("api_key_configured") and page != "Settings":
    st.warning(
        "Groq API key is missing or using a placeholder in `.env`. "
        "Document upload/search works, but AI generation requires a valid `GROQ_API_KEY`."
    )

max_file_size_mb = int((health or {}).get("max_file_size_mb", 50))

if page == "Home":
    render_dashboard(
        documents=documents,
        stats=stats,
        max_file_size_mb=max_file_size_mb,
        search_query=search_query,
    )
elif page == "My Documents":
    render_documents_page(
        documents=documents,
        max_file_size_mb=max_file_size_mb,
        global_search=search_query,
    )
elif page == "AI Chat":
    render_chat_page(documents=documents)
elif page == "Summarize":
    render_summarize_page(documents=documents)
elif page == "Find & Explain":
    render_find_explain_page(documents=documents)
elif page == "Key Points":
    render_key_points_page(documents=documents)
elif page == "Compare Docs":
    render_compare_page(documents=documents)
elif page == "Q&A Generator":
    render_qa_generator_page(documents=documents)
elif page == "Settings":
    render_settings_page(health=health)