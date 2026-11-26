import html
from typing import Any, Dict, List
import streamlit as st

from frontend.components.api_client import BackendAPIError, api_delete
from frontend.components.styles import (
    file_type_badge_html,
    format_date,
    format_file_size,
    status_badge_html,
)
from frontend.components.uploader import render_upload_widget


def render_documents_page(
    documents: List[Dict[str, Any]],
    max_file_size_mb: int = 50,
    global_search: str = "",
) -> None:
    st.markdown("## 📁 My Documents")
    st.caption("Manage your uploaded PDF, DOCX, and TXT files, check indexing status, and launch AI tools.")

    with st.expander("➕ Upload New Documents", expanded=not documents):
        render_upload_widget(
            max_file_size_mb=max_file_size_mb,
            key_prefix="docs_page",
            card_key="docs_upload_card",
        )

    if not documents:
        st.info("Your document library is empty. Upload a file above to get started.")
        return

    f1, f2 = st.columns([2.2, 1])
    with f1:
        local_search = st.text_input(
            "Filter by filename",
            value=global_search,
            placeholder="Filter documents by name...",
            label_visibility="collapsed",
        )
    with f2:
        type_filter = st.selectbox(
            "File Type",
            options=["All Types", "PDF", "DOCX", "TXT"],
            label_visibility="collapsed",
        )

    filtered = [
        d
        for d in documents
        if (not local_search.strip() or local_search.lower() in d["filename"].lower())
        and (type_filter == "All Types" or d.get("file_type", "").upper() == type_filter)
    ]

    if not filtered:
        st.warning("No documents match your filter criteria.")
        return

    active_doc = st.session_state.get("active_doc")
    active_id = active_doc.get("id") if active_doc else None

    cols = st.columns(2, gap="medium")
    for idx, doc in enumerate(filtered):
        with cols[idx % 2]:
            is_active = doc["id"] == active_id
            pages_display = (
                f"{doc['pages']} pages" if doc.get("pages") is not None else "N/A"
            )
            border_style = (
                "border-color:#4F46E5;box-shadow:0 0 0 2px rgba(79,70,229,0.12);"
                if is_active
                else ""
            )
            active_pill = (
                "<span class='badge badge-indigo'>★ Active</span>" if is_active else ""
            )
            error_note = ""
            if doc.get("error"):
                error_note = (
                    f"<div style='color:#DC2626;font-size:0.8rem;margin-top:6px;'>"
                    f"Error: {html.escape(doc['error'])}</div>"
                )

            st.markdown(
                f"""
                <div class="doc-card" style="{border_style}">
                    <div class="doc-title">{file_type_badge_html(doc.get('file_type', 'DOC'))} {html.escape(doc['filename'])}</div>
                    <div style="margin-bottom:8px;">
                        {status_badge_html(doc.get('status', 'Indexed'))}
                        {active_pill}
                    </div>
                    <div class="doc-meta">
                        <strong>Pages:</strong> {pages_display} &nbsp;|&nbsp;
                        <strong>Chunks:</strong> {doc.get('chunks', 0)} &nbsp;|&nbsp;
                        <strong>Size:</strong> {format_file_size(doc.get('size', 0))}<br/>
                        <strong>Uploaded:</strong> {html.escape(format_date(doc.get('uploaded_at', '')))}
                    </div>
                    {error_note}
                </div>
                """,
                unsafe_allow_html=True,
            )

            c1, c2, c3 = st.columns([1.2, 1.2, 0.9])
            with c1:
                if st.button(
                    "Select Document",
                    key=f"lib_sel_{doc['id']}",
                    use_container_width=True,
                    type="primary",
                    disabled=doc.get("status") != "Indexed",
                ):
                    st.session_state["active_doc"] = doc
                    st.session_state["summary_result"] = None
                    st.session_state["key_points_result"] = None
                    st.session_state["find_result"] = None
                    st.rerun()
            with c2:
                if st.button(
                    "Summarize",
                    key=f"lib_sum_{doc['id']}",
                    use_container_width=True,
                    type="secondary",
                    disabled=doc.get("status") != "Indexed",
                ):
                    st.session_state["active_doc"] = doc
                    st.session_state["page"] = "Summarize"
                    st.rerun()
            with c3:
                if st.button(
                    "Delete",
                    key=f"lib_del_{doc['id']}",
                    use_container_width=True,
                    type="secondary",
                ):
                    try:
                        api_delete(f"/documents/{doc['id']}")
                        if active_id == doc["id"]:
                            st.session_state["active_doc"] = None
                            st.session_state["summary_result"] = None
                            st.session_state["key_points_result"] = None
                            st.session_state["find_result"] = None
                        st.rerun()
                    except BackendAPIError as exc:
                        st.error(str(exc))
