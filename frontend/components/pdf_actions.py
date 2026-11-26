import html
from typing import Any, Dict, List, Optional
import streamlit as st

from frontend.components.api_client import BackendAPIError, api_post
from frontend.components.styles import render_copy_button


def _select_document_bar(documents: List[Dict[str, Any]], key_prefix: str) -> Optional[Dict[str, Any]]:
    indexed_docs = [d for d in documents if d.get("status") == "Indexed"]
    if not indexed_docs:
        st.info(
            "No indexed documents available yet. Upload a PDF, DOCX, or TXT file on Home or My Documents first."
        )
        return None

    doc_map = {d["id"]: d for d in indexed_docs}
    doc_ids = list(doc_map.keys())
    active_doc = st.session_state.get("active_doc")
    default_id = active_doc["id"] if active_doc and active_doc["id"] in doc_map else doc_ids[0]

    col1, col2 = st.columns([2.5, 1])
    with col1:
        selected_id = st.selectbox(
            "Active Document",
            options=doc_ids,
            index=doc_ids.index(default_id),
            format_func=lambda did: (
                f"{doc_map[did]['filename']} ({doc_map[did]['pages']} pages)"
                if doc_map[did].get("pages") is not None
                else f"{doc_map[did]['filename']} ({doc_map[did].get('file_type', 'DOC')})"
            ),
            key=f"{key_prefix}_doc_select",
        )
    with col2:
        language = st.selectbox(
            "Explanation Language",
            options=["english", "hinglish"],
            format_func=lambda x: "Simple English" if x == "english" else "Hinglish",
            key=f"{key_prefix}_lang_select",
        )

    selected_doc = doc_map[selected_id]
    st.session_state["active_doc"] = selected_doc

    b1, b2, b3, b4 = st.columns(4, gap="small")
    with b1:
        if st.button("Summarize", use_container_width=True, key=f"{key_prefix}_nav_sum", type="secondary"):
            st.session_state["page"] = "Summarize"
            st.rerun()
    with b2:
        if st.button("Extract Key Points", use_container_width=True, key=f"{key_prefix}_nav_kp", type="secondary"):
            st.session_state["page"] = "Key Points"
            st.rerun()
    with b3:
        if st.button("Find & Explain", use_container_width=True, key=f"{key_prefix}_nav_find", type="secondary"):
            st.session_state["page"] = "Find & Explain"
            st.rerun()
    with b4:
        if st.button("Ask Anything (Chat)", use_container_width=True, key=f"{key_prefix}_nav_ask", type="secondary"):
            st.session_state["page"] = "AI Chat"
            st.rerun()

    st.session_state[f"{key_prefix}_chosen_language"] = language
    return selected_doc


def render_summarize_page(documents: List[Dict[str, Any]]) -> None:
    st.markdown("## 📄 Summarize Document")
    st.caption(
        "Choose between a short overview, a balanced medium summary, or a comprehensive structured summary in Simple English or Hinglish."
    )

    doc = _select_document_bar(documents, key_prefix="sum")
    if not doc:
        return

    language = st.session_state.get("sum_chosen_language", "english")
    default_mode = st.session_state.get("summary_mode", "comprehensive")
    mode_options = ["short", "medium", "comprehensive"]
    mode_labels = {
        "short": "Short & Clear Summary",
        "medium": "Medium Summary",
        "comprehensive": "Comprehensive Structured Summary",
    }
    mode = st.radio(
        "Summary Style",
        options=mode_options,
        index=mode_options.index(default_mode) if default_mode in mode_options else 2,
        format_func=lambda m: mode_labels.get(m, m),
        horizontal=True,
    )
    st.session_state["summary_mode"] = mode

    if st.button("Generate Summary", type="primary", use_container_width=True):
        with st.spinner(f"Generating {mode} summary for '{doc['filename']}'..."):
            try:
                res = api_post(
                    f"/documents/{doc['id']}/summarize",
                    payload={"language": language, "mode": mode},
                    timeout=240,
                )
                st.session_state["summary_result"] = res
            except BackendAPIError as exc:
                st.error(str(exc))

    result = st.session_state.get("summary_result")
    if result and result.get("document_id") == doc["id"]:
        st.markdown("<div class='white-card'>", unsafe_allow_html=True)
        st.markdown("### 📝 Summary Result")
        st.markdown(result["summary"])
        st.markdown("</div>", unsafe_allow_html=True)
        c1, c2 = st.columns([1, 1])
        with c1:
            st.download_button(
                "⬇️ Download Summary (.md)",
                data=result["summary"],
                file_name=f"{doc['filename']}_summary.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with c2:
            render_copy_button(result["summary"], label="Copy Summary", key=f"copy_sum_{doc['id']}")


def render_key_points_page(documents: List[Dict[str, Any]]) -> None:
    st.markdown("## 🔑 Key Points Extractor")
    st.caption(
        "Extract numbered key points, definitions, technical terms, important facts, and exam-relevant information."
    )

    doc = _select_document_bar(documents, key_prefix="kp")
    if not doc:
        return

    language = st.session_state.get("kp_chosen_language", "english")

    if st.button("Extract Key Points", type="primary", use_container_width=True):
        with st.spinner(f"Extracting key points from '{doc['filename']}'..."):
            try:
                res = api_post(
                    f"/documents/{doc['id']}/key-points",
                    payload={"language": language},
                    timeout=240,
                )
                st.session_state["key_points_result"] = res
            except BackendAPIError as exc:
                st.error(str(exc))

    result = st.session_state.get("key_points_result")
    if result and result.get("document_id") == doc["id"]:
        st.markdown("<div class='white-card'>", unsafe_allow_html=True)
        st.markdown("### 📌 Key Points")
        st.markdown(result["key_points"])
        st.markdown("</div>", unsafe_allow_html=True)
        c1, c2 = st.columns([1, 1])
        with c1:
            st.download_button(
                "⬇️ Download Key Points (.md)",
                data=result["key_points"],
                file_name=f"{doc['filename']}_key_points.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with c2:
            render_copy_button(
                result["key_points"], label="Copy Key Points", key=f"copy_kp_{doc['id']}"
            )


def render_find_explain_page(documents: List[Dict[str, Any]]) -> None:
    st.markdown("## 🔍 Find & Explain")
    st.caption(
        "Search any topic inside your selected document and get a detailed explanation with page references."
    )

    doc = _select_document_bar(documents, key_prefix="find")
    if not doc:
        return

    language = st.session_state.get("find_chosen_language", "english")

    topic = st.text_input(
        "Topic or Concept",
        placeholder="Example: Explain Neural Networks or Motivation theories",
        key="find_topic_input",
    )

    if st.button("Search & Explain Topic", type="primary", use_container_width=True):
        if not topic.strip():
            st.warning("Please enter a topic to search.")
        else:
            with st.spinner(f"Searching '{doc['filename']}' for '{topic.strip()}'..."):
                try:
                    res = api_post(
                        f"/documents/{doc['id']}/find",
                        payload={"topic": topic.strip(), "language": language},
                        timeout=180,
                    )
                    st.session_state["find_result"] = res
                except BackendAPIError as exc:
                    st.error(str(exc))

    result = st.session_state.get("find_result")
    if result and result.get("document_id") == doc["id"]:
        st.markdown("<div class='white-card'>", unsafe_allow_html=True)
        st.markdown(f"### 📖 Explanation: {html.escape(result.get('topic', ''))}")
        st.markdown(result["answer"])

        sources = result.get("sources", [])
        if sources:
            pills = []
            for src in sources:
                fname = html.escape(src.get("filename", doc["filename"]))
                page = src.get("page")
                page_txt = f" • Page {page}" if page is not None else ""
                pills.append(f"<span class='source-pill'>📄 {fname}{page_txt}</span>")
            st.markdown("".join(pills), unsafe_allow_html=True)

            with st.expander("View matching document passages"):
                for idx, src in enumerate(sources, start=1):
                    page = src.get("page")
                    heading = f"{idx}. {src.get('filename', doc['filename'])}" + (
                        f" (Page {page})" if page is not None else ""
                    )
                    st.markdown(f"**{heading}** — Relevance `{src.get('score', 0):.2f}`")
                    st.caption(src.get("snippet", ""))
        st.markdown("</div>", unsafe_allow_html=True)

        render_copy_button(
            result["answer"],
            label="Copy Explanation",
            key=f"copy_find_{doc['id']}",
        )


def render_compare_page(documents: List[Dict[str, Any]]) -> None:
    st.markdown("## ⚖️ Compare Documents")
    st.caption(
        "Select two indexed documents (e.g., two PDFs) to identify similarities, major differences, unique points, and a comparison summary."
    )

    indexed_docs = [d for d in documents if d.get("status") == "Indexed"]
    pdf_docs = [d for d in indexed_docs if d.get("file_type", "").upper() == "PDF"]
    other_docs = [d for d in indexed_docs if d.get("file_type", "").upper() != "PDF"]
    ordered_docs = pdf_docs + other_docs

    if len(ordered_docs) < 2:
        st.info(
            "At least two indexed documents are required for comparison. "
            "Upload another PDF, DOCX, or TXT document on Home or My Documents first."
        )
        return

    doc_map = {d["id"]: d for d in ordered_docs}
    doc_ids = list(doc_map.keys())

    def _format_doc_label(did: str) -> str:
        d = doc_map[did]
        if d.get("pages") is not None:
            return f"{d['filename']} ({d['pages']} pages)"
        return f"{d['filename']} ({d.get('file_type', 'DOC')})"

    c1, c2, c3 = st.columns([2, 2, 1.2])
    with c1:
        doc1_id = st.selectbox(
            "Document 1",
            options=doc_ids,
            index=0,
            format_func=_format_doc_label,
            key="compare_doc1_select",
        )
    with c2:
        doc2_id = st.selectbox(
            "Document 2",
            options=doc_ids,
            index=1,
            format_func=_format_doc_label,
            key="compare_doc2_select",
        )
    with c3:
        language = st.selectbox(
            "Explanation Language",
            options=["english", "hinglish"],
            format_func=lambda x: "Simple English" if x == "english" else "Hinglish",
            key="compare_lang_select",
        )

    doc1 = doc_map[doc1_id]
    doc2 = doc_map[doc2_id]

    same_doc = doc1_id == doc2_id
    if same_doc:
        st.warning("Please select two different documents to compare.")

    if st.button(
        "Compare Documents",
        type="primary",
        use_container_width=True,
        disabled=same_doc,
        key="run_compare_btn",
    ):
        with st.spinner(
            f"Comparing '{doc1['filename']}' and '{doc2['filename']}'..."
        ):
            try:
                res = api_post(
                    "/documents/compare",
                    payload={
                        "document_id_1": doc1_id,
                        "document_id_2": doc2_id,
                        "language": language,
                    },
                    timeout=240,
                )
                st.session_state["compare_result"] = res
            except BackendAPIError as exc:
                st.error(str(exc))

    result = st.session_state.get("compare_result")
    if (
        result
        and result.get("document_id_1") == doc1_id
        and result.get("document_id_2") == doc2_id
    ):
        st.markdown("<div class='white-card'>", unsafe_allow_html=True)
        st.markdown(
            f"### ⚖️ Comparison: `{html.escape(result['filename_1'])}` vs `{html.escape(result['filename_2'])}`"
        )
        st.markdown(result["comparison"])
        st.markdown("</div>", unsafe_allow_html=True)

        b1, b2 = st.columns([1, 1])
        with b1:
            st.download_button(
                "⬇️ Download Comparison (.md)",
                data=result["comparison"],
                file_name=f"compare_{result['filename_1']}_vs_{result['filename_2']}.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with b2:
            render_copy_button(
                result["comparison"],
                label="Copy Comparison",
                key=f"copy_cmp_{doc1_id}_{doc2_id}",
            )


def render_qa_generator_page(documents: List[Dict[str, Any]]) -> None:
    st.markdown("## ❓ Question & Answer Generator")
    st.caption(
        "Generate Easy, Medium, or Hard study questions with grounded answers and important revision topics from any uploaded document."
    )

    indexed_docs = [d for d in documents if d.get("status") == "Indexed"]
    pdf_docs = [d for d in indexed_docs if d.get("file_type", "").upper() == "PDF"]
    other_docs = [d for d in indexed_docs if d.get("file_type", "").upper() != "PDF"]
    ordered_docs = pdf_docs + other_docs

    doc = _select_document_bar(ordered_docs, key_prefix="qa")
    if not doc:
        return

    language = st.session_state.get("qa_chosen_language", "english")

    col1, col2 = st.columns([1.2, 1.8])
    with col1:
        num_questions = st.slider(
            "Number of Questions",
            min_value=1,
            max_value=15,
            value=5,
            key="qa_num_questions",
        )
    with col2:
        difficulty = st.radio(
            "Difficulty Level",
            options=["easy", "medium", "hard"],
            index=1,
            format_func=lambda d: d.capitalize(),
            horizontal=True,
            key="qa_difficulty_level",
        )

    if st.button(
        "Generate Questions & Answers",
        type="primary",
        use_container_width=True,
        key="run_qa_gen_btn",
    ):
        with st.spinner(
            f"Generating {num_questions} {difficulty.capitalize()} Q&A pairs for '{doc['filename']}'..."
        ):
            try:
                res = api_post(
                    f"/documents/{doc['id']}/qa-generate",
                    payload={
                        "num_questions": num_questions,
                        "difficulty": difficulty,
                        "language": language,
                    },
                    timeout=240,
                )
                st.session_state["qa_result"] = res
            except BackendAPIError as exc:
                st.error(str(exc))

    result = st.session_state.get("qa_result")
    if result and result.get("document_id") == doc["id"]:
        st.markdown("<div class='white-card'>", unsafe_allow_html=True)
        st.markdown(
            f"### 📚 Generated Q&A ({html.escape(str(result.get('difficulty', difficulty)).capitalize())} • {len(result.get('qa_pairs', []))} Questions)"
        )

        revision_topics = result.get("revision_topics") or []
        if revision_topics:
            st.markdown("#### 🎯 Important Topics for Revision")
            pills = [
                f"<span class='source-pill'>📌 {html.escape(str(topic))}</span>"
                for topic in revision_topics
            ]
            st.markdown("".join(pills), unsafe_allow_html=True)
            st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

        qa_pairs = result.get("qa_pairs") or []
        if qa_pairs:
            st.markdown("#### 📝 Questions & Answers")
            for idx, item in enumerate(qa_pairs, start=1):
                q_text = str(item.get("question") or "").strip()
                a_text = str(item.get("answer") or "").strip()
                st.markdown(f"**Q{idx}. {q_text}**")
                with st.expander(f"Answer {idx}", expanded=True):
                    st.markdown(a_text)
        else:
            st.info("No questions were generated for this document.")

        st.markdown("</div>", unsafe_allow_html=True)

        formatted_text = result.get("formatted_text") or ""
        if formatted_text:
            c1, c2 = st.columns([1, 1])
            with c1:
                st.download_button(
                    "⬇️ Download Q&A (.md)",
                    data=formatted_text,
                    file_name=f"{doc['filename']}_qa_{result.get('difficulty', difficulty)}.md",
                    mime="text/markdown",
                    use_container_width=True,
                )
            with c2:
                render_copy_button(
                    formatted_text,
                    label="Copy Questions & Answers",
                    key=f"copy_qa_{doc['id']}",
                )
