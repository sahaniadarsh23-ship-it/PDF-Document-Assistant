from pathlib import Path
from typing import Any, Dict, List
import streamlit as st

from frontend.components.api_client import BackendAPIError, api_post
from frontend.components.styles import format_file_size

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

UPLOAD_HEADER_SVG = (
    '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M12 15V3M12 3L8 7M12 3L16 7" stroke="#3B5BDB" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    '<path d="M4 14V18C4 19.1046 4.89543 20 6 20H18C19.1046 20 20 19.1046 20 18V14" stroke="#3B5BDB" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    '</svg>'
)


def render_upload_widget(
    max_file_size_mb: int = 50,
    key_prefix: str = "main",
    card_key: str = "upload_card",
) -> None:
    """Render white Upload Document card with centered dashed dropzone and multi-file indexing."""
    with st.container(key=card_key):
        st.markdown(
            (
                '<div style="display:flex;align-items:flex-start;gap:12px;margin-bottom:14px;">'
                f'<div style="display:flex;align-items:center;justify-content:center;padding-top:2px;">{UPLOAD_HEADER_SVG}</div>'
                '<div>'
                '<div style="font-size:1.12rem;font-weight:700;color:#0F172A;line-height:1.25;">Upload Document</div>'
                '<div style="font-size:0.86rem;color:#64748B;margin-top:2px;">Select a PDF, DOCX, or TXT file to get started</div>'
                '</div>'
                '</div>'
            ),
            unsafe_allow_html=True,
        )

        uploaded_files = st.file_uploader(
            "Drag & drop your PDF, DOCX, or TXT here or click to browse",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True,
            label_visibility="collapsed",
            key=f"{key_prefix}_file_uploader",
        )

        if uploaded_files:
            max_bytes = max_file_size_mb * 1024 * 1024
            valid_files = []

            for f in uploaded_files:
                ext = Path(f.name).suffix.lower().lstrip(".")
                size = f.size
                if ext not in ALLOWED_EXTENSIONS:
                    st.error(
                        f"Unsupported format for '{f.name}'. Only PDF, DOCX, and TXT are allowed."
                    )
                elif size == 0:
                    st.error(f"File '{f.name}' is empty (0 bytes).")
                elif size > max_bytes:
                    st.error(
                        f"File '{f.name}' ({format_file_size(size)}) exceeds the {max_file_size_mb} MB limit."
                    )
                else:
                    valid_files.append(f)

            if valid_files:
                st.caption(
                    "Selected: "
                    + ", ".join(f"{f.name} ({format_file_size(f.size)})" for f in valid_files)
                )

            if valid_files and st.button(
                f"Upload & Index ({len(valid_files)} file{'s' if len(valid_files) > 1 else ''})",
                type="primary",
                use_container_width=True,
                key=f"{key_prefix}_upload_btn",
            ):
                progress_bar = st.progress(0, text="Starting upload...")
                results_summary: List[Dict[str, Any]] = []
                last_indexed_doc = None
                total = len(valid_files)

                for idx, file_obj in enumerate(valid_files, start=1):
                    progress_bar.progress(
                        int(((idx - 1) / total) * 100),
                        text=f"Uploaded '{file_obj.name}' → Processing & indexing ({idx}/{total})...",
                    )
                    try:
                        resp = api_post(
                            "/documents/upload",
                            files={
                                "file": (
                                    file_obj.name,
                                    file_obj.getvalue(),
                                    file_obj.type or "application/octet-stream",
                                )
                            },
                            timeout=300,
                        )
                        doc = resp["document"]
                        last_indexed_doc = doc
                        results_summary.append(
                            {
                                "filename": file_obj.name,
                                "status": doc.get("status", "Indexed"),
                                "detail": f"Indexed ({doc.get('chunks', 0)} chunks)",
                            }
                        )
                    except BackendAPIError as exc:
                        if exc.status_code == 409:
                            existing = exc.payload.get("document")
                            if existing:
                                last_indexed_doc = existing
                            results_summary.append(
                                {
                                    "filename": file_obj.name,
                                    "status": "Duplicate",
                                    "detail": str(exc),
                                }
                            )
                        else:
                            results_summary.append(
                                {
                                    "filename": file_obj.name,
                                    "status": "Failed",
                                    "detail": str(exc),
                                }
                            )
                    progress_bar.progress(int((idx / total) * 100), text=f"Completed {idx}/{total}")

                if last_indexed_doc:
                    st.session_state["active_doc"] = last_indexed_doc
                    st.session_state["summary_result"] = None
                    st.session_state["key_points_result"] = None
                    st.session_state["find_result"] = None

                st.session_state[f"{key_prefix}_last_upload_results"] = results_summary
                st.rerun()

        last_results = st.session_state.get(f"{key_prefix}_last_upload_results")
        if last_results:
            for item in last_results:
                if item["status"] == "Indexed":
                    st.success(f"**{item['filename']}** — {item['detail']}")
                elif item["status"] == "Duplicate":
                    st.warning(f"**{item['filename']}** — {item['detail']}")
                else:
                    st.error(f"**{item['filename']}** — Failed: {item['detail']}")
