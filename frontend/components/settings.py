from typing import Any, Dict, Optional
import streamlit as st

from frontend.components.api_client import get_backend_url


def render_settings_page(health: Optional[Dict[str, Any]]) -> None:
    backend_url = get_backend_url()
    st.markdown("## ⚙️ Settings & Diagnostics")
    st.caption("Inspect AI model configuration, Qdrant vector database health, and session controls.")

    col1, col2 = st.columns(2, gap="large")

    with col1:
        st.markdown("### 🤖 AI & Backend Configuration")
        if health:
            st.markdown(
                f"""
                <div class="doc-card">
                    <div class="doc-meta" style="line-height:1.7;">
                        <strong>Application:</strong> {health.get('app_name', 'Advanced RAG Chatbot')}<br/>
                        <strong>Backend URL:</strong> <code>{backend_url}</code><br/>
                        <strong>LLM Provider:</strong> {health.get('llm_provider', 'Groq API')}<br/>
                        <strong>Primary Model:</strong> <code>{health.get('model', 'openai/gpt-oss-120b')}</code><br/>
                        <strong>Fallback Models:</strong> <code>{', '.join(health.get('fallback_models', [])) or 'None'}</code><br/>
                        <strong>API Base URL:</strong> <code>{health.get('api_base_url', 'https://api.groq.com/openai/v1')}</code><br/>
                        <strong>Groq API Key:</strong> <code>{health.get('api_key_masked', 'Unknown')}</code><br/>
                        <strong>Supported Formats:</strong> {', '.join(f.upper() for f in health.get('supported_formats', ['pdf', 'docx', 'txt']))}<br/>
                        <strong>Max File Size:</strong> {health.get('max_file_size_mb', 50)} MB
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            issues = health.get("config_issues") or []
            if issues:
                for issue in issues:
                    st.warning(issue)
            else:
                st.success("All configuration checks passed.")
        else:
            st.error(f"Backend is offline or unreachable at {backend_url}.")

    with col2:
        st.markdown("### 🗄️ Vector Database & Embeddings")
        if health:
            qdrant = health.get("qdrant") or {}
            qdrant_status = "Connected" if qdrant.get("connected") else "Disconnected"
            st.markdown(
                f"""
                <div class="doc-card">
                    <div class="doc-meta" style="line-height:1.7;">
                        <strong>Vector Database:</strong> Qdrant (Local Persistent)<br/>
                        <strong>Status:</strong> {qdrant_status}<br/>
                        <strong>Collection:</strong> <code>{health.get('collection_name', 'documents')}</code><br/>
                        <strong>Total Vectors:</strong> {qdrant.get('points_count', 0)}<br/>
                        <strong>Embedding Model:</strong> <code>{health.get('embedding_model', 'sentence-transformers/all-MiniLM-L6-v2')}</code><br/>
                        <strong>Documents Registered:</strong> {health.get('documents_count', 0)} ({health.get('indexed_count', 0)} indexed)
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.info("Connect to the backend to view live Qdrant metrics.")

        st.markdown("### 🧹 Session Controls")
        b1, b2 = st.columns(2)
        with b1:
            if st.button("Clear Chat History", use_container_width=True, type="secondary"):
                st.session_state["messages"] = []
                st.success("Chat history cleared.")
                st.rerun()
        with b2:
            if st.button("Refresh Health Check", use_container_width=True, type="primary"):
                st.rerun()
