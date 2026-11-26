import html
from typing import Any, Dict
import streamlit as st

from frontend.components.styles import format_date


def render_topbar(stats: Dict[str, Any]) -> str:
    """Render top search bar, notification bell popover, and user avatar."""
    with st.container(key="topbar_wrap"):
        c_search, c_spacer, c_bell, c_avatar = st.columns(
            [4.2, 3.0, 0.45, 0.45], vertical_alignment="center"
        )

        with c_search:
            query = st.text_input(
                "Search documents",
                placeholder="Search documents...",
                label_visibility="collapsed",
                key="topbar_search",
            )

        with c_bell:
            events = stats.get("recent_activity") or []
            with st.popover("", icon=":material/notifications:", key="topbar_bell"):
                st.markdown("**Recent Activity**")
                if not events:
                    st.caption("No recent activity yet.")
                else:
                    for ev in events[:6]:
                        st.markdown(
                            f"<div style='font-size:0.82rem;margin-bottom:6px;'>"
                            f"<strong>{html.escape(ev.get('action', 'Event'))}</strong><br/>"
                            f"<span style='color:#64748B;'>{html.escape(ev.get('detail', ''))}</span><br/>"
                            f"<span style='color:#94A3B8;font-size:0.74rem;'>{html.escape(format_date(ev.get('timestamp', '')))}</span>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )

        with c_avatar:
            st.markdown("<div class='avatar-circle'>A</div>", unsafe_allow_html=True)

    return query.strip()
