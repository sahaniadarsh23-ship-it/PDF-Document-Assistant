import json
import re
import threading
import time
from typing import Any, Dict, List, Optional

from openai import (
    APIConnectionError,
    APIError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    OpenAI,
    RateLimitError,
)

from backend.config import settings
from utils.logger import get_logger

logger = get_logger("backend.groq_service")

_cooldown_lock = threading.Lock()
_model_cooldowns: Dict[str, float] = {}


class AIServiceError(Exception):
    """Base exception for Groq AI service errors."""

    status_code: int = 502


class AIServiceConfigError(AIServiceError):
    """Raised when Groq API configuration (such as API key) is missing."""

    status_code: int = 503


class AIServiceAuthError(AIServiceError):
    """Raised when Groq rejects the provided API key."""

    status_code: int = 401


class AIServiceRateLimitError(AIServiceError):
    """Raised when Groq rate limits are exceeded across all configured models."""

    status_code: int = 429


class AIServiceTimeoutError(AIServiceError):
    """Raised when Groq requests time out after retries."""

    status_code: int = 504


def _build_client() -> OpenAI:
    api_key = settings.get_api_key()
    if not api_key or api_key == "YOUR_GROQ_API_KEY":
        raise AIServiceConfigError(
            "GROQ_API_KEY is missing or invalid in your .env file. "
            "Please set a valid Groq API key and restart or retry."
        )
    return OpenAI(
        api_key=api_key,
        base_url=settings.GROQ_BASE_URL,
        timeout=settings.GROQ_TIMEOUT_SECONDS,
        max_retries=0,
    )


def _language_instruction(language: str) -> str:
    if (language or "english").strip().lower() == "hinglish":
        return (
            "Write the explanation in clear, natural Hinglish "
            "(Hindi written in Roman script mixed with standard English technical terms, "
            "easy for Indian students and professionals to understand)."
        )
    return "Write in simple, clear, well-structured English."


def _get_candidate_models(prefer_rotate_offset: int = 0) -> List[str]:
    """Return ordered list of primary + fallback models, prioritizing non-cooled-down ones."""
    base_models = [settings.GROQ_MODEL] + list(
        getattr(settings, "GROQ_FALLBACK_MODELS", [])
    )
    deduped: List[str] = []
    for m in base_models:
        if m and m not in deduped:
            deduped.append(m)

    if prefer_rotate_offset and len(deduped) > 1:
        offset = prefer_rotate_offset % len(deduped)
        deduped = deduped[offset:] + deduped[:offset]

    now = time.monotonic()
    with _cooldown_lock:
        ready = [m for m in deduped if _model_cooldowns.get(m, 0.0) <= now]
        cooling = sorted(
            [m for m in deduped if _model_cooldowns.get(m, 0.0) > now],
            key=lambda m: _model_cooldowns.get(m, 0.0),
        )
    return ready + cooling


def _set_model_cooldown(model_name: str, seconds: float) -> None:
    with _cooldown_lock:
        _model_cooldowns[model_name] = time.monotonic() + max(1.0, seconds)


def _parse_retry_after(error: Exception, default: float = 10.0) -> float:
    text = str(error)
    match = re.search(r"try again in\s+([0-9]+(?:\.[0-9]+)?)\s*(ms|s)", text, re.I)
    if match:
        val = float(match.group(1))
        unit = match.group(2).lower()
        return max(1.5, val / 1000.0 if unit == "ms" else val)
    return default


def _clean_model_output(raw: str) -> str:
    """Strip any stray <think>...</think> blocks if emitted by reasoning models."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    return cleaned or raw.strip()


def generate_chat_completion(
    messages: List[Dict[str, str]],
    temperature: float = 0.2,
    max_completion_tokens: int = 2200,
    rotate_offset: int = 0,
) -> str:
    """Call Groq API with automatic multi-model failover, cooldowns, and retry handling."""
    client = _build_client()
    max_rounds = 2 if settings.GROQ_MAX_RETRIES > 1 else 1
    last_error: Optional[Exception] = None
    saw_rate_limit = False
    saw_timeout = False

    for round_idx in range(1, max_rounds + 1):
        candidates = _get_candidate_models(prefer_rotate_offset=rotate_offset)
        min_retry_wait = 6.0

        for model_name in candidates:
            try:
                response = client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=temperature,
                    max_completion_tokens=max_completion_tokens,
                )
                if not response.choices:
                    raise AIServiceError(
                        f"Model '{model_name}' returned an empty choices list."
                    )

                choice = response.choices[0]
                content = _clean_model_output(choice.message.content or "")
                if not content:
                    finish_reason = getattr(choice, "finish_reason", "unknown")
                    raise AIServiceError(
                        f"Model '{model_name}' returned an empty response (finish_reason={finish_reason})."
                    )

                if model_name != settings.GROQ_MODEL:
                    logger.info("Served request using fallback model '%s'", model_name)
                return content

            except AuthenticationError as exc:
                logger.error("Groq authentication failed: %s", exc)
                raise AIServiceAuthError(
                    "Invalid Groq API key. Please verify GROQ_API_KEY in your .env file."
                ) from exc

            except RateLimitError as exc:
                last_error = exc
                saw_rate_limit = True
                wait_hint = _parse_retry_after(exc, default=12.0)
                min_retry_wait = min(min_retry_wait, wait_hint)
                _set_model_cooldown(model_name, seconds=min(wait_hint + 2.0, 25.0))
                logger.warning(
                    "Groq rate limit hit on '%s' (round %d/%d). Failing over to next model...",
                    model_name,
                    round_idx,
                    max_rounds,
                )
                continue

            except APITimeoutError as exc:
                last_error = exc
                saw_timeout = True
                logger.warning(
                    "Groq request timed out on '%s' (round %d/%d). Trying next model...",
                    model_name,
                    round_idx,
                    max_rounds,
                )
                continue

            except APIConnectionError as exc:
                last_error = exc
                logger.warning(
                    "Groq connection error on '%s' (round %d/%d): %s",
                    model_name,
                    round_idx,
                    max_rounds,
                    exc,
                )
                continue

            except (NotFoundError, BadRequestError) as exc:
                last_error = exc
                logger.warning(
                    "Model '%s' rejected request (%s). Trying next fallback model...",
                    model_name,
                    getattr(exc, "message", str(exc)),
                )
                continue

            except APIStatusError as exc:
                last_error = exc
                status = getattr(exc, "status_code", 502)
                logger.warning("Groq status %s on '%s': %s", status, model_name, exc)
                if status >= 500:
                    continue
                raise AIServiceError(
                    f"Groq AI service returned an error (HTTP {status}). Please try again."
                ) from exc

            except APIError as exc:
                last_error = exc
                logger.warning("Groq APIError on '%s': %s", model_name, exc)
                continue

        if round_idx < max_rounds and (saw_rate_limit or saw_timeout):
            sleep_for = min(max(min_retry_wait, 2.0), 8.0)
            logger.info(
                "All models temporarily busy; waiting %.1fs before final retry round...",
                sleep_for,
            )
            time.sleep(sleep_for)

    if saw_rate_limit and not saw_timeout:
        raise AIServiceRateLimitError(
            "Groq API rate limit reached across all available models. Please wait a few seconds and try again."
        ) from last_error
    if saw_timeout:
        raise AIServiceTimeoutError(
            "The AI service timed out while processing your request. Please try again."
        ) from last_error
    raise AIServiceError(f"AI request failed across all models: {last_error}")


def _split_into_sections(text: str, section_size: int = 7500, max_sections: int = 6) -> List[str]:
    sections = [
        text[i : i + section_size] for i in range(0, len(text), section_size)
    ]
    return sections[:max_sections]


def summarize_document(
    text: str,
    filename: str = "document",
    language: str = "english",
    mode: str = "comprehensive",
) -> str:
    """Generate a short, medium, or comprehensive summary with optional Hinglish explanation."""
    cleaned = (text or "").strip()
    if not cleaned:
        return "No readable text found in this document."

    lang_note = _language_instruction(language)
    normalized_mode = (mode or "comprehensive").strip().lower()
    if normalized_mode not in ("short", "medium", "comprehensive"):
        normalized_mode = "comprehensive"

    mode_config = {
        "short": {
            "label": "short and clear",
            "combined_label": "short and clear",
            "detail_instruction": (
                "Keep it crisp and concise (around 150-250 words) focusing on the core topic, "
                "key takeaways, and conclusions."
            ),
            "single_tokens": 1200,
            "section_tokens": 1200,
        },
        "medium": {
            "label": "balanced, medium-length",
            "combined_label": "balanced, medium-length",
            "detail_instruction": (
                "Write a balanced, medium-length summary (around 350-550 words) covering:\n"
                "1. Main Overview\n"
                "2. Important Points & Main Concepts\n"
                "3. Key Takeaways & Conclusions"
            ),
            "single_tokens": 1800,
            "section_tokens": 1400,
        },
        "comprehensive": {
            "label": "comprehensive, well-structured",
            "combined_label": "cohesive, well-organized comprehensive",
            "detail_instruction": (
                "Include clear headings for:\n"
                "1. Main Topic & Overview\n"
                "2. Important Concepts\n"
                "3. Important Definitions\n"
                "4. Key Information & Facts\n"
                "5. Conclusions & Takeaways"
            ),
            "single_tokens": 2400,
            "section_tokens": 1600,
        },
    }[normalized_mode]

    sections = _split_into_sections(cleaned, section_size=7500, max_sections=6)

    system_msg = (
        "You are an expert AI document assistant. Summarize strictly from the provided "
        "document text without inventing facts. Preserve page references like [Page X] when present."
    )

    detail_instruction = mode_config["detail_instruction"]

    if len(sections) == 1:
        prompt = f"""Create a {mode_config['label']} summary of the document '{filename}'.

{detail_instruction}

{lang_note}
Mention page numbers where available.

Document Content:
{sections[0]}"""
        return generate_chat_completion(
            [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt},
            ],
            max_completion_tokens=mode_config["single_tokens"],
        )

    section_summaries: List[str] = []
    for idx, section in enumerate(sections, start=1):
        section_prompt = f"""Summarize section {idx} of {len(sections)} from '{filename}'.
Capture the main topic, key concepts, definitions, facts, technical terms, and any page numbers shown.
{lang_note}

Section Content:
{section}"""
        section_summaries.append(
            generate_chat_completion(
                [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": section_prompt},
                ],
                max_completion_tokens=mode_config["section_tokens"],
                rotate_offset=idx - 1,
            )
        )

    combined_input = "\n".join(
        f"--- Section {i} ---\n{s[:2200]}" for i, s in enumerate(section_summaries, 1)
    )
    combined_prompt = f"""Combine the section summaries below into ONE {mode_config['combined_label']} summary for '{filename}'.

{detail_instruction}

{lang_note}
Preserve page number references wherever available.

Section Summaries:
{combined_input}"""

    return generate_chat_completion(
        [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": combined_prompt},
        ],
        max_completion_tokens=mode_config["single_tokens"],
        rotate_offset=len(sections),
    )


def generate_key_points(
    text: str,
    filename: str = "document",
    language: str = "english",
) -> str:
    """Extract numbered key points, definitions, technical terms, facts, and exam notes."""
    cleaned = (text or "").strip()
    if not cleaned:
        return "No readable text found in this document."

    lang_note = _language_instruction(language)
    sections = _split_into_sections(cleaned, section_size=7500, max_sections=4)

    system_msg = (
        "You are an expert study and document assistant. "
        "Extract accurate, grounded key points strictly from the provided text."
    )

    if len(sections) == 1:
        prompt = f"""Extract the most important key points from '{filename}' based ONLY on the document text below.

Organize into numbered bullet points covering:
- Important points & core ideas
- Important definitions
- Key technical terms
- Important facts & figures
- Exam-relevant information & likely questions

{lang_note}
Include page references (e.g., Page 2) wherever available.

Document Content:
{sections[0]}"""
        return generate_chat_completion(
            [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt},
            ],
            max_completion_tokens=2400,
        )

    partial_points: List[str] = []
    for idx, section in enumerate(sections, start=1):
        sec_prompt = f"""Extract the key points, definitions, technical terms, facts, and exam-relevant details from section {idx}/{len(sections)} of '{filename}'.
Use concise numbered bullet points and preserve page references like [Page X].
{lang_note}

Section Content:
{section}"""
        partial_points.append(
            generate_chat_completion(
                [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": sec_prompt},
                ],
                max_completion_tokens=1600,
                rotate_offset=idx - 1,
            )
        )

    merged_input = "\n\n".join(
        f"--- Section {i} ---\n{p[:2400]}" for i, p in enumerate(partial_points, 1)
    )
    merge_prompt = f"""Merge and deduplicate these extracted notes from '{filename}' into one clean, numbered list covering:
- Important points & core ideas
- Important definitions
- Key technical terms
- Important facts & figures
- Exam-relevant information

{lang_note}
Preserve page references wherever available.

Extracted Notes:
{merged_input}"""

    return generate_chat_completion(
        [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": merge_prompt},
        ],
        max_completion_tokens=2400,
        rotate_offset=len(sections),
    )


def explain_topic(
    topic: str,
    context: str,
    filename: str = "document",
    language: str = "english",
) -> str:
    """Explain a searched topic grounded strictly in retrieved document chunks."""
    if not context.strip():
        return (
            f"I could not find relevant information about '{topic}' in '{filename}'."
        )

    lang_note = _language_instruction(language)
    prompt = f"""The user wants to find and understand the topic: "{topic}" in '{filename}'.

Using ONLY the retrieved document excerpts below:
1. Explain the topic clearly and thoroughly.
2. Highlight any definitions, formulas, or examples mentioned in the context.
3. Cite the document name and page numbers wherever available.
4. If the retrieved excerpts do NOT actually cover "{topic}", clearly state that this topic was not found in the document rather than guessing.

{lang_note}

RETRIEVED DOCUMENT EXCERPTS:
{context}"""

    return generate_chat_completion(
        [
            {
                "role": "system",
                "content": (
                    "You are an Advanced RAG Document Assistant. "
                    "Never hallucinate or invent information outside the provided excerpts."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        max_completion_tokens=2048,
    )


def answer_question(
    question: str,
    context: str,
    language: str = "english",
    chat_history: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Answer a user question grounded strictly in retrieved RAG context."""
    if not context.strip():
        return (
            "I could not find relevant content in the selected document(s) to answer "
            "this question. Please try rephrasing or selecting another document."
        )

    lang_note = _language_instruction(language)
    history_block = ""
    if chat_history:
        recent_turns = chat_history[-6:]
        formatted_turns = []
        for msg in recent_turns:
            role = msg.get("role", "user").capitalize()
            content = (msg.get("content") or "").strip()
            if content:
                formatted_turns.append(f"{role}: {content[:500]}")
        if formatted_turns:
            history_block = "RECENT CONVERSATION:\n" + "\n".join(formatted_turns) + "\n\n"

    prompt = f"""You are an Advanced RAG Document Assistant.

Answer the user's question using ONLY the provided document context.

Strict Rules:
1. Give an accurate, helpful, well-structured answer grounded strictly in the context.
2. Do NOT invent facts, statistics, or unsupported claims.
3. {lang_note}
4. Cite source document names and page numbers (when available) inline or at the end.
5. If the answer is not present in the provided context, explicitly state: "The provided document context does not contain enough information to answer this fully." and share only what IS supported if partially relevant.

{history_block}DOCUMENT CONTEXT:
{context}

USER QUESTION:
{question}"""

    return generate_chat_completion(
        [
            {
                "role": "system",
                "content": (
                    "You are a factual, grounded RAG AI Document Assistant powered by Groq. "
                    "Only state facts supported by the provided context."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        max_completion_tokens=2048,
    )


def compare_documents(
    text_1: str,
    filename_1: str,
    text_2: str,
    filename_2: str,
    language: str = "english",
) -> str:
    """Compare two documents, highlighting similarities, differences, unique details, and summary."""
    cleaned_1 = (text_1 or "").strip()
    cleaned_2 = (text_2 or "").strip()
    if not cleaned_1 or not cleaned_2:
        return "Cannot compare documents: one or both documents contain no readable text."

    lang_note = _language_instruction(language)

    # Condense very large documents cleanly via existing summarizer to stay within token limits
    content_1 = (
        cleaned_1
        if len(cleaned_1) <= 12000
        else summarize_document(
            cleaned_1, filename=filename_1, language="english", mode="comprehensive"
        )
    )
    content_2 = (
        cleaned_2
        if len(cleaned_2) <= 12000
        else summarize_document(
            cleaned_2, filename=filename_2, language="english", mode="comprehensive"
        )
    )

    prompt = f"""Compare the two documents below strictly based on their provided contents:
- Document 1: '{filename_1}'
- Document 2: '{filename_2}'

Organize your response with these exact sections:
1. Comparison Summary (high-level overview of how the two documents relate)
2. Common Topics & Similarities (shared concepts, themes, facts, or conclusions)
3. Major Differences (contrasting ideas, methodologies, scope, or figures)
4. Unique Information in '{filename_1}' (points present only in Document 1)
5. Unique Information in '{filename_2}' (points present only in Document 2)

Strict Rules:
- Only use information present in the provided texts; do not invent facts.
- Clearly reference document filenames and page numbers like [Page X] whenever available.
- {lang_note}

=== DOCUMENT 1: {filename_1} ===
{content_1}

=== DOCUMENT 2: {filename_2} ===
{content_2}"""

    return generate_chat_completion(
        [
            {
                "role": "system",
                "content": (
                    "You are an expert AI document analyst powered by Groq. "
                    "Compare documents accurately and objectively using only the provided text."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        max_completion_tokens=2400,
    )


def _parse_qa_output(raw: str, max_items: int) -> Dict[str, Any]:
    """Parse JSON Q&A output with resilient extraction and Q/A text fallback."""
    cleaned = (raw or "").strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    json_candidate = fence_match.group(1) if fence_match else cleaned
    if not json_candidate.startswith("{"):
        brace_match = re.search(r"\{.*\}", json_candidate, flags=re.DOTALL)
        if brace_match:
            json_candidate = brace_match.group(0)

    qa_pairs: List[Dict[str, str]] = []
    revision_topics: List[str] = []

    try:
        parsed = json.loads(json_candidate)
        if isinstance(parsed, dict):
            raw_topics = parsed.get("revision_topics") or []
            if isinstance(raw_topics, list):
                revision_topics = [
                    str(t).strip() for t in raw_topics if str(t).strip()
                ]
            raw_pairs = parsed.get("qa_pairs") or []
            if isinstance(raw_pairs, list):
                for item in raw_pairs:
                    if isinstance(item, dict):
                        q = str(item.get("question") or "").strip()
                        a = str(item.get("answer") or "").strip()
                        if q and a:
                            qa_pairs.append({"question": q, "answer": a})
    except (json.JSONDecodeError, TypeError, ValueError):
        pass

    if not qa_pairs:
        # Fallback parser for Q1: ... A1: ... style text
        pattern = re.findall(
            r"(?:^|\n)\s*(?:Q\d*[:.)]|Question\s*\d*[:.)])\s*(.+?)\n+\s*(?:A\d*[:.)]|Answer\s*\d*[:.)])\s*(.+?)(?=(?:\n\s*(?:Q\d*[:.)]|Question\s*\d*[:.)]|Important\s*Topics))|\Z)",
            cleaned,
            flags=re.DOTALL | re.IGNORECASE,
        )
        for q, a in pattern:
            q_clean = q.strip()
            a_clean = a.strip()
            if q_clean and a_clean:
                qa_pairs.append({"question": q_clean, "answer": a_clean})

    return {
        "qa_pairs": qa_pairs[:max_items],
        "revision_topics": revision_topics,
    }


def _format_qa_markdown(
    filename: str,
    difficulty: str,
    qa_pairs: List[Dict[str, str]],
    revision_topics: List[str],
) -> str:
    lines = [
        f"# Question & Answer Set: {filename}",
        f"**Difficulty:** {difficulty.capitalize()} | **Questions:** {len(qa_pairs)}",
        "",
    ]
    if revision_topics:
        lines.append("## Important Topics for Revision")
        for topic in revision_topics:
            lines.append(f"- {topic}")
        lines.append("")

    lines.append("## Questions & Answers")
    for idx, item in enumerate(qa_pairs, start=1):
        lines.append(f"**Q{idx}. {item['question']}**")
        lines.append(f"Answer: {item['answer']}")
        lines.append("")

    return "\n".join(lines).strip()


def generate_qa_pairs(
    text: str,
    filename: str = "document",
    num_questions: int = 5,
    difficulty: str = "medium",
    language: str = "english",
) -> Dict[str, Any]:
    """Generate grounded Q&A pairs and revision topics from document text."""
    cleaned = (text or "").strip()
    if not cleaned:
        return {
            "qa_pairs": [],
            "revision_topics": [],
            "formatted_text": "No readable text found in this document.",
        }

    count = max(1, min(int(num_questions or 5), 20))
    diff = (difficulty or "medium").strip().lower()
    if diff not in ("easy", "medium", "hard"):
        diff = "medium"

    difficulty_guide = {
        "easy": "Easy level: focus on direct recall, foundational definitions, and clearly stated facts.",
        "medium": "Medium level: focus on conceptual understanding, how/why explanations, and key mechanisms.",
        "hard": "Hard level: focus on analytical reasoning, multi-concept synthesis, implications, and challenging exam-style questions.",
    }[diff]

    lang_note = _language_instruction(language)
    content = (
        cleaned
        if len(cleaned) <= 12000
        else summarize_document(
            cleaned, filename=filename, language="english", mode="comprehensive"
        )
    )

    prompt = f"""Based ONLY on the document '{filename}' below, generate exactly {count} study questions with clear, accurate answers AND a list of 4 to 6 important topics for revision.

Difficulty Requirement:
{difficulty_guide}

Language Requirement:
{lang_note}

Grounding Rules:
1. Every question and answer MUST be strictly grounded in the provided document text. Do not invent facts.
2. Include page references like [Page X] in answers wherever available.
3. Return ONLY valid JSON with this exact schema (no markdown commentary outside JSON):
{{
  "revision_topics": ["Topic 1", "Topic 2", "..."],
  "qa_pairs": [
    {{"question": "...", "answer": "..."}}
  ]
}}

Document Content:
{content}"""

    raw_response = generate_chat_completion(
        [
            {
                "role": "system",
                "content": (
                    "You are an expert study assistant powered by Groq. "
                    "Generate grounded, accurate questions, answers, and revision topics strictly from the text and respond in valid JSON."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        max_completion_tokens=2600,
    )

    parsed = _parse_qa_output(raw_response, max_items=count)
    qa_pairs = parsed["qa_pairs"]
    revision_topics = parsed["revision_topics"]
    if not qa_pairs:
        raise AIServiceError(
            "Unable to parse generated questions and answers from AI response. Please try again."
        )

    formatted_text = _format_qa_markdown(
        filename=filename,
        difficulty=diff,
        qa_pairs=qa_pairs,
        revision_topics=revision_topics,
    )
    return {
        "qa_pairs": qa_pairs,
        "revision_topics": revision_topics,
        "formatted_text": formatted_text,
    }