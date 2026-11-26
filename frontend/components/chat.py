import html
from typing import Any, Dict, List, Optional
import streamlit as st

from frontend.components.api_client import BackendAPIError, api_post
from frontend.components.styles import render_copy_button

SUGGESTED_QUESTIONS = [
    "Summarize this document.",
    "Explain the important concepts.",
    "What are the main definitions?",
    "Explain this topic in Hinglish.",
    "Generate important exam questions.",
    "Find information about key methods.",
]


def _render_sources(sources: List[Dict[str, Any]]) -> None:
    if not sources:
        return
    pills_html = []
    for src in sources:
        fname = html.escape(src.get("filename", "Document"))
        page = src.get("page")
        score = src.get("score")
        page_part = f" • Page {page}" if page is not None else ""
        score_part = f" ({score:.2f})" if isinstance(score, (int, float)) else ""
        pills_html.append(
            f"<span class='source-pill'>📄 {fname}{page_part}{score_part}</span>"
        )
    st.markdown("".join(pills_html), unsafe_allow_html=True)

    with st.expander("View retrieved source excerpts"):
        for idx, src in enumerate(sources, start=1):
            fname = src.get("filename", "Document")
            page = src.get("page")
            header = f"{idx}. {fname}" + (f" — Page {page}" if page is not None else "")
            st.markdown(f"**{header}**")
            st.caption(src.get("snippet", ""))


def _submit_chat_question(
    question: str,
    selected_doc_id: Optional[str],
    language: str,
) -> None:
    st.session_state["messages"].append({"role": "user", "content": question})

    history_payload = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state["messages"][-7:-1]
    ]

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching documents and generating grounded answer..."):
            try:
                result = api_post(
                    "/chat",
                    payload={
                        "question": question,
                        "document_id": selected_doc_id,
                        "language": language,
                        "chat_history": history_payload,
                    },
                    timeout=180,
                )
                answer = result.get("answer", "")
                sources = result.get("sources", [])
                st.markdown(answer)
                _render_sources(sources)
                st.session_state["messages"].append(
                    {
                        "role": "assistant",
                        "content": answer,
                        "sources": sources,
                    }
                )
            except BackendAPIError as exc:
                err_msg = f"Error: {exc}"
                st.error(err_msg)
                st.session_state["messages"].append(
                    {
                        "role": "assistant",
                        "content": err_msg,
                        "sources": [],
                    }
                )


def render_chat_page(documents: List[Dict[str, Any]]) -> None:
    st.markdown("## 💬 AI Document Chat")
    st.caption(
        "Ask natural-language questions grounded strictly in your uploaded documents with page citations."
    )

    indexed_docs = [d for d in documents if d.get("status") == "Indexed"]
    if not indexed_docs:
        st.info(
            "No indexed documents available yet. Upload a PDF, DOCX, or TXT file on Home or My Documents first."
        )
        return

    options: List[Optional[str]] = [None] + [d["id"] for d in indexed_docs]
    labels: Dict[Optional[str], str] = {None: "🌐 All Indexed Documents"}
    for doc in indexed_docs:
        pages_info = f" ({doc['pages']}p)" if doc.get("pages") else ""
        labels[doc["id"]] = f"📄 {doc['filename']}{pages_info}"

    active_doc = st.session_state.get("active_doc")
    default_id = (
        active_doc["id"]
        if active_doc and active_doc.get("id") in labels
        else indexed_docs[0]["id"]
    )

    c1, c2, c3 = st.columns([2.2, 1, 0.85])
    with c1:
        chosen_id = st.selectbox(
            "Document Scope",
            options=options,
            index=options.index(default_id),
            format_func=lambda doc_id: labels[doc_id],
        )
        if chosen_id:
            chosen_doc = next((d for d in indexed_docs if d["id"] == chosen_id), None)
            if chosen_doc:
                st.session_state["active_doc"] = chosen_doc
    with c2:
        language = st.selectbox(
            "Response Language",
            options=["english", "hinglish"],
            format_func=lambda x: "Simple English" if x == "english" else "Hinglish",
            key="chat_language",
        )
    with c3:
        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        if st.button("Clear Chat", use_container_width=True, type="secondary"):
            st.session_state["messages"] = []
            st.rerun()

    st.markdown("##### 💡 Suggested Questions")
    q_cols = st.columns(3)
    queued_question: Optional[str] = None
    for idx, suggestion in enumerate(SUGGESTED_QUESTIONS):
        with q_cols[idx % 3]:
            if st.button(
                suggestion,
                key=f"sugg_{idx}",
                use_container_width=True,
                type="secondary",
            ):
                queued_question = suggestion

    st.divider()

    for idx, msg in enumerate(st.session_state["messages"]):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                _render_sources(msg.get("sources", []))
                render_copy_button(
                    msg["content"],
                    label="Copy Response",
                    key=f"chat_copy_{idx}_{len(msg['content'])}",
                )

    typed_question = st.chat_input("Ask anything about your selected document(s)...")
    final_question = typed_question or queued_question
    if final_question and final_question.strip():
        _submit_chat_question(
            final_question.strip(),
            selected_doc_id=chosen_id,
            language=language,
        )
        st.rerun()
