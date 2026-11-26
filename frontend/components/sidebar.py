import html
from typing import Any, Dict, Optional
import streamlit as st

NAV_ITEMS = [
    ("Home", ":material/home:"),
    ("My Documents", ":material/folder_open:"),
    ("Summarize", ":material/description:"),
    ("Find & Explain", ":material/search:"),
    ("Key Points", ":material/format_list_bulleted:"),
    ("Compare Docs", ":material/compare_arrows:"),
    ("Q&A Generator", ":material/quiz:"),
    ("Settings", ":material/settings:"),
]

LOGO_SVG = """
<svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
  <path d="M14 2H6C5.46957 2 4.96086 2.21071 4.58579 2.58579C4.21071 2.96086 4 3.46957 4 4V20C4 20.5304 4.21071 21.0391 4.58579 21.4142C4.96086 21.7893 5.46957 22 6 22H18C18.5304 22 19.0391 21.7893 19.4142 21.4142C19.7893 21.0391 20 20.5304 20 20V8L14 2Z" stroke="#E2E8F0" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M14 2V8H20" stroke="#E2E8F0" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M8 13H16" stroke="#E2E8F0" stroke-width="1.8" stroke-linecap="round"/>
  <path d="M8 17H13" stroke="#E2E8F0" stroke-width="1.8" stroke-linecap="round"/>
</svg>
"""


def render_sidebar(
    health: Optional[Dict[str, Any]],
    active_doc: Optional[Dict[str, Any]],
) -> str:
    with st.sidebar:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:11px;padding:4px 6px 22px 6px;">
                <div style="display:flex;align-items:center;justify-content:center;">{LOGO_SVG}</div>
                <div style="font-size:1.18rem;font-weight:700;color:#FFFFFF;letter-spacing:-0.01em;">
                    Document Suite
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        valid_pages = [item[0] for item in NAV_ITEMS] + ["AI Chat"]
        current_page = st.session_state.get("page", "Home")
        if current_page not in valid_pages:
            current_page = "Home"
            st.session_state["page"] = current_page

        for label, icon in NAV_ITEMS:
            is_active = current_page == label
            slug = label.lower().replace(" & ", "_").replace(" ", "_")
            key = f"nav_active_{slug}" if is_active else f"nav_{slug}"
            if st.button(
                label,
                key=key,
                icon=icon,
                use_container_width=True,
                type="secondary",
            ):
                st.session_state["page"] = label
                st.rerun()

        st.markdown("<div style='height:40px;'></div>", unsafe_allow_html=True)

        if active_doc:
            pages_str = (
                f"{active_doc['pages']} pages"
                if active_doc.get("pages") is not None
                else active_doc.get("file_type", "DOC")
            )
            st.markdown(
                f"""
                <div style="
                    background:rgba(255,255,255,0.06);
                    border:1px solid rgba(255,255,255,0.10);
                    border-radius:10px;padding:10px 12px;margin-bottom:10px;">
                    <div style="font-size:0.68rem;text-transform:uppercase;letter-spacing:0.06em;color:#94A3B8;margin-bottom:4px;">
                        Active Document
                    </div>
                    <div style="font-size:0.82rem;font-weight:600;color:#F8FAFC;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="{html.escape(active_doc['filename'])}">
                        {html.escape(active_doc['filename'])}
                    </div>
                    <div style="font-size:0.74rem;color:#94A3B8;margin-top:2px;">
                        {pages_str} • {active_doc.get('chunks', 0)} chunks
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        if health and health.get("status") == "healthy":
            st.markdown(
                "<div style='font-size:0.76rem;color:#86EFAC;padding:2px 6px;'>● AI Backend Connected</div>",
                unsafe_allow_html=True,
            )
        elif health:
            st.markdown(
                "<div style='font-size:0.76rem;color:#FDE68A;padding:2px 6px;'>● Backend Config Warning</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                "<div style='font-size:0.76rem;color:#FCA5A5;padding:2px 6px;'>● Backend Offline</div>",
                unsafe_allow_html=True,
            )

    return st.session_state["page"]
