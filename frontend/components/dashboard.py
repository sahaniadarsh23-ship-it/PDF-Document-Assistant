import html
from typing import Any, Dict, List
import streamlit as st

from frontend.components.api_client import BackendAPIError, api_delete
from frontend.components.styles import file_type_badge_html, format_date
from frontend.components.uploader import render_upload_widget


PDF_HERO_SVG = """
<svg width="146" height="122" viewBox="0 0 146 122" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <filter id="pdfShadow" x="18" y="2" width="114" height="118" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB">
      <feDropShadow dx="0" dy="8" stdDeviation="8" flood-color="#4F46E5" flood-opacity="0.16"/>
    </filter>
  </defs>
  <g filter="url(#pdfShadow)">
    <rect x="34" y="10" width="82" height="96" rx="12" fill="#FFFFFF"/>
    <path d="M90 10L116 36H96C92.6863 36 90 33.3137 90 30V10Z" fill="#DCE4FF"/>
    <rect x="46" y="46" width="56" height="6" rx="3" fill="#B6C4EE"/>
    <rect x="46" y="60" width="52" height="6" rx="3" fill="#CED8F7"/>
    <rect x="46" y="74" width="42" height="6" rx="3" fill="#CED8F7"/>
    <rect x="46" y="88" width="28" height="6" rx="3" fill="#DCE4FB"/>
    <rect x="14" y="38" width="52" height="25" rx="6" fill="#E11D48"/>
    <text x="40" y="55" text-anchor="middle" fill="#FFFFFF" font-family="Inter, sans-serif" font-size="13" font-weight="800" letter-spacing="0.04em">PDF</text>
  </g>
</svg>
"""

GRID_ICON_SVG = """
<svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="3" y="3" width="8" height="8" rx="2" stroke="#1E293B" stroke-width="1.8"/>
  <rect x="13" y="3" width="8" height="8" rx="2" stroke="#1E293B" stroke-width="1.8"/>
  <rect x="3" y="13" width="8" height="8" rx="2" stroke="#1E293B" stroke-width="1.8"/>
  <rect x="13" y="13" width="8" height="8" rx="2" stroke="#1E293B" stroke-width="1.8"/>
</svg>
"""

CLOCK_ICON_SVG = """
<svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
  <circle cx="12" cy="12" r="9" stroke="#1E293B" stroke-width="1.8"/>
  <path d="M12 7V12L15.5 14" stroke="#1E293B" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def render_dashboard(
    documents: List[Dict[str, Any]],
    stats: Dict[str, Any],
    max_file_size_mb: int = 50,
    search_query: str = "",
) -> None:
    # 1. Hero Banner
    st.markdown(
        f"""
        <div class="suite-hero">
            <div style="position:relative;z-index:2;">
                <div class="suite-hero-title">PDF Document Assistant</div>
                <p class="suite-hero-sub">
                    Work with your PDF, DOCX &amp; TXT documents — summarize, extract key points,
                    find information and get clear explanations.
                </p>
            </div>
            <div style="flex-shrink:0;position:relative;z-index:2;">{PDF_HERO_SVG}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2. Upload Document Card
    render_upload_widget(
        max_file_size_mb=max_file_size_mb,
        key_prefix="dash",
        card_key="upload_card",
    )

    # 3. Document Actions (4 Pastel Cards)
    h_left, h_right = st.columns([3.5, 1], vertical_alignment="center")
    with h_left:
        st.markdown(
            f"<div style='display:flex;align-items:center;gap:9px;font-size:1.1rem;font-weight:700;color:#0F172A;margin:4px 0 10px 0;'>"
            f"{GRID_ICON_SVG}<span>Document Actions</span></div>",
            unsafe_allow_html=True,
        )
    with h_right:
        if st.button(
            "Open AI Chat →",
            key="home_open_chat",
            icon=":material/chat_bubble_outline:",
            type="tertiary",
            use_container_width=True,
        ):
            st.session_state["page"] = "AI Chat"
            st.rerun()

    a1, a2, a3, a4 = st.columns(4, gap="medium")
    with a1:
        if st.button(
            "**Summarize**  \nGet a short and clear summary",
            key="act_summarize",
            icon=":material/description:",
            use_container_width=True,
            type="secondary",
        ):
            st.session_state["summary_mode"] = "short"
            st.session_state["page"] = "Summarize"
            st.rerun()
    with a2:
        if st.button(
            "**Find & Explain**  \nSearch any topic and get detailed explanation",
            key="act_find",
            icon=":material/search:",
            use_container_width=True,
            type="secondary",
        ):
            st.session_state["page"] = "Find & Explain"
            st.rerun()
    with a3:
        if st.button(
            "**Key Points**  \nExtract the important points",
            key="act_keypoints",
            icon=":material/format_list_bulleted:",
            use_container_width=True,
            type="secondary",
        ):
            st.session_state["page"] = "Key Points"
            st.rerun()
    with a4:
        if st.button(
            "**Comprehensive Summary**  \nGet a detailed, structured summary",
            key="act_comprehensive",
            icon=":material/manage_search:",
            use_container_width=True,
            type="secondary",
        ):
            st.session_state["summary_mode"] = "comprehensive"
            st.session_state["page"] = "Summarize"
            st.rerun()

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # 4. Recent Documents Table
    r_left, r_right = st.columns([4.2, 0.8], vertical_alignment="center")
    with r_left:
        st.markdown(
            f"<div style='display:flex;align-items:center;gap:9px;font-size:1.1rem;font-weight:700;color:#0F172A;margin-bottom:8px;'>"
            f"{CLOCK_ICON_SVG}<span>Recent Documents</span></div>",
            unsafe_allow_html=True,
        )
    with r_right:
        if st.button(
            "View All →",
            key="recent_view_all",
            type="tertiary",
            use_container_width=True,
        ):
            st.session_state["page"] = "My Documents"
            st.rerun()

    filtered_docs = [
        d
        for d in documents
        if not search_query or search_query.lower() in d["filename"].lower()
    ]

    with st.container(key="recent_table_card"):
        if not filtered_docs:
            st.info(
                "No documents match your search."
                if search_query
                else "No documents uploaded yet. Upload a PDF, DOCX, or TXT above."
            )
            return

        # Table Header Row
        with st.container(key="recent_table_header"):
            hc1, hc2, hc3, hc4 = st.columns([4.6, 1.0, 1.6, 0.85], vertical_alignment="center")
            hc1.markdown("<div style='font-size:0.83rem;font-weight:700;color:#334155;'>File Name</div>", unsafe_allow_html=True)
            hc2.markdown("<div style='font-size:0.83rem;font-weight:700;color:#334155;'>Pages</div>", unsafe_allow_html=True)
            hc3.markdown("<div style='font-size:0.83rem;font-weight:700;color:#334155;'>Uploaded</div>", unsafe_allow_html=True)
            hc4.markdown("<div style='text-align:center;font-size:0.83rem;font-weight:700;color:#334155;'>Actions</div>", unsafe_allow_html=True)

        for idx, doc in enumerate(filtered_docs[:6]):
            rc1, rc2, rc3, rc4 = st.columns([4.6, 1.0, 1.6, 0.85], vertical_alignment="center")
            with rc1:
                badge = file_type_badge_html(doc.get("file_type", "PDF"))
                is_active = (
                    st.session_state.get("active_doc")
                    and st.session_state["active_doc"]["id"] == doc["id"]
                )
                active_dot = (
                    "<span style='color:#4F46E5;font-size:0.74rem;font-weight:700;flex-shrink:0;'>(Active)</span>"
                    if is_active
                    else ""
                )
                st.markdown(
                    f"<div style='display:flex;align-items:center;gap:8px;padding:4px 0;'>"
                    f"{badge}"
                    f"<span style='font-weight:600;color:#0F172A;font-size:0.89rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;' title='{html.escape(doc['filename'])}'>"
                    f"{html.escape(doc['filename'])}</span>"
                    f"{active_dot}"
                    f"</div>",
                    unsafe_allow_html=True,
                )
            with rc2:
                pages_txt = str(doc["pages"]) if doc.get("pages") is not None else "—"
                st.markdown(
                    f"<span style='color:#334155;font-size:0.88rem;'>{pages_txt}</span>",
                    unsafe_allow_html=True,
                )
            with rc3:
                st.markdown(
                    f"<span style='color:#475569;font-size:0.86rem;'>{html.escape(format_date(doc.get('uploaded_at', '')))}</span>",
                    unsafe_allow_html=True,
                )
            with rc4:
                with st.popover("•••", key=f"row_menu_{doc['id']}"):
                    is_indexed = doc.get("status") == "Indexed"
                    if st.button(
                        "Select Document",
                        key=f"rm_sel_{doc['id']}",
                        use_container_width=True,
                        type="secondary",
                        disabled=not is_indexed,
                    ):
                        st.session_state["active_doc"] = doc
                        st.rerun()
                    if st.button(
                        "✨ Summarize",
                        key=f"rm_sum_{doc['id']}",
                        use_container_width=True,
                        type="secondary",
                        disabled=not is_indexed,
                    ):
                        st.session_state["active_doc"] = doc
                        st.session_state["summary_mode"] = "comprehensive"
                        st.session_state["page"] = "Summarize"
                        st.rerun()
                    if st.button(
                        "🔍 Find & Explain",
                        key=f"rm_find_{doc['id']}",
                        use_container_width=True,
                        type="secondary",
                        disabled=not is_indexed,
                    ):
                        st.session_state["active_doc"] = doc
                        st.session_state["page"] = "Find & Explain"
                        st.rerun()
                    if st.button(
                        "🔑 Key Points",
                        key=f"rm_kp_{doc['id']}",
                        use_container_width=True,
                        type="secondary",
                        disabled=not is_indexed,
                    ):
                        st.session_state["active_doc"] = doc
                        st.session_state["page"] = "Key Points"
                        st.rerun()
                    if st.button(
                        "💬 Ask in AI Chat",
                        key=f"rm_chat_{doc['id']}",
                        use_container_width=True,
                        type="secondary",
                        disabled=not is_indexed,
                    ):
                        st.session_state["active_doc"] = doc
                        st.session_state["page"] = "AI Chat"
                        st.rerun()
                    if st.button(
                        "🗑️ Delete",
                        key=f"rm_del_{doc['id']}",
                        use_container_width=True,
                        type="secondary",
                    ):
                        try:
                            api_delete(f"/documents/{doc['id']}")
                            if (
                                st.session_state.get("active_doc")
                                and st.session_state["active_doc"]["id"] == doc["id"]
                            ):
                                st.session_state["active_doc"] = None
                            st.rerun()
                        except BackendAPIError as exc:
                            st.error(str(exc))

            if idx < min(len(filtered_docs), 6) - 1:
                st.markdown(
                    "<hr style='margin:4px 0;border-color:#F1F5F9;'/>",
                    unsafe_allow_html=True,
                )
