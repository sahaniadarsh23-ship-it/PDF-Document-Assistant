import io
from unittest.mock import MagicMock, patch

import httpx
import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from openai import APITimeoutError, AuthenticationError, RateLimitError

from backend.config import settings
from backend.main import app
from rag.vector_store import VectorStoreManager, set_vector_store
from tests.test_ingestion import make_test_docx, make_test_pdf


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    """Isolate registry, activity log, and Qdrant persistence in a temp directory."""
    qdrant_dir = tmp_path / "qdrant_db"
    qdrant_dir.mkdir(parents=True, exist_ok=True)
    registry_path = tmp_path / "documents.json"
    activity_path = tmp_path / "activity.json"

    monkeypatch.setattr(settings, "QDRANT_PATH", str(qdrant_dir))
    monkeypatch.setattr(settings, "REGISTRY_PATH", registry_path)
    monkeypatch.setattr(settings, "ACTIVITY_PATH", activity_path)

    store = VectorStoreManager(qdrant_path=str(qdrant_dir))
    set_vector_store(store)
    yield tmp_path, qdrant_dir
    set_vector_store(None)


def test_full_end_to_end_pipeline_and_persistence(isolated_env):
    _, qdrant_dir = isolated_env

    pdf_bytes = make_test_pdf(
        [
            "Neural Networks are computational models inspired by the human brain. Weights and biases are learned via backpropagation.",
            "Activation functions like ReLU and Sigmoid introduce non-linearity into deep neural networks.",
        ]
    )
    docx_bytes = make_test_docx(
        [
            "Qdrant is a high-performance vector database used for semantic similarity search.",
            "Sentence Transformers generate dense 384-dimensional embeddings.",
        ]
    )
    txt_bytes = (
        b"Retrieval-Augmented Generation (RAG) retrieves relevant document chunks before asking the LLM to answer."
    )

    with TestClient(app) as client:
        # 0. Health check
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["qdrant"]["connected"] is True

        # 1. Upload PDF
        up_pdf = client.post(
            "/documents/upload",
            files={"file": ("neural_notes.pdf", pdf_bytes, "application/pdf")},
        )
        assert up_pdf.status_code == 200, up_pdf.text
        pdf_doc = up_pdf.json()["document"]
        assert pdf_doc["status"] == "Indexed"
        assert pdf_doc["pages"] == 2
        assert pdf_doc["file_type"] == "PDF"

        # Duplicate detection
        dup_pdf = client.post(
            "/documents/upload",
            files={"file": ("neural_notes.pdf", pdf_bytes, "application/pdf")},
        )
        assert dup_pdf.status_code == 409

        # 2. Upload DOCX
        up_docx = client.post(
            "/documents/upload",
            files={
                "file": (
                    "qdrant_guide.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert up_docx.status_code == 200, up_docx.text
        docx_doc = up_docx.json()["document"]
        assert docx_doc["status"] == "Indexed"
        assert docx_doc["pages"] is None

        # 3. Upload TXT
        up_txt = client.post(
            "/documents/upload",
            files={"file": ("rag_overview.txt", txt_bytes, "text/plain")},
        )
        assert up_txt.status_code == 200, up_txt.text
        txt_doc = up_txt.json()["document"]
        assert txt_doc["status"] == "Indexed"

        # Verify list & get single doc
        docs_list = client.get("/documents")
        assert docs_list.status_code == 200
        assert len(docs_list.json()) == 3

        single_doc = client.get(f"/documents/{pdf_doc['id']}")
        assert single_doc.status_code == 200
        assert single_doc.json()["filename"] == "neural_notes.pdf"

        # 4. Summarize PDF (real Groq API call)
        sum_resp = client.post(
            f"/documents/{pdf_doc['id']}/summarize",
            json={"language": "english"},
        )
        assert sum_resp.status_code == 200, sum_resp.text
        assert len(sum_resp.json()["summary"]) > 30

        # 5. Extract Key Points (real Groq API call)
        kp_resp = client.post(
            f"/documents/{pdf_doc['id']}/key-points",
            json={"language": "english"},
        )
        assert kp_resp.status_code == 200, kp_resp.text
        assert len(kp_resp.json()["key_points"]) > 30

        # 6. Search / Find & Explain topic + verify sources
        find_resp = client.post(
            f"/documents/{pdf_doc['id']}/find",
            json={"topic": "Explain ReLU and Sigmoid activation functions", "language": "english"},
        )
        assert find_resp.status_code == 200, find_resp.text
        find_data = find_resp.json()
        assert len(find_data["answer"]) > 20
        assert len(find_data["sources"]) >= 1
        assert find_data["sources"][0]["filename"] == "neural_notes.pdf"
        assert 2 in find_data["pages"]

        # 7 & 8. Ask question via /chat & verify source references
        chat_resp = client.post(
            "/chat",
            json={
                "question": "How are weights and biases learned in neural networks?",
                "document_id": pdf_doc["id"],
                "language": "english",
            },
        )
        assert chat_resp.status_code == 200, chat_resp.text
        chat_data = chat_resp.json()
        assert "backpropagation" in chat_data["answer"].lower()
        assert len(chat_data["sources"]) >= 1
        assert chat_data["sources"][0]["filename"] == "neural_notes.pdf"
        assert 1 in chat_data["pages"]

        # Also check /chat/ask alias
        ask_resp = client.post(
            "/chat/ask",
            json={
                "question": "What does RAG combine?",
                "document_id": txt_doc["id"],
            },
        )
        assert ask_resp.status_code == 200, ask_resp.text
        assert len(ask_resp.json()["sources"]) >= 1

        # 9. Delete one document and verify unrelated docs remain intact
        del_resp = client.delete(f"/documents/{docx_doc['id']}")
        assert del_resp.status_code == 200
        remaining = client.get("/documents").json()
        remaining_ids = {d["id"] for d in remaining}
        assert docx_doc["id"] not in remaining_ids
        assert pdf_doc["id"] in remaining_ids
        assert txt_doc["id"] in remaining_ids

    # 10. Simulate full restart with new VectorStoreManager & new TestClient
    set_vector_store(VectorStoreManager(qdrant_path=str(qdrant_dir)))
    with TestClient(app) as restarted_client:
        persisted_docs = restarted_client.get("/documents").json()
        persisted_ids = {d["id"] for d in persisted_docs}
        assert pdf_doc["id"] in persisted_ids
        assert txt_doc["id"] in persisted_ids
        assert docx_doc["id"] not in persisted_ids

        # Verify vectors still persisted in Qdrant after restart
        post_restart_find = restarted_client.post(
            f"/documents/{pdf_doc['id']}/find",
            json={"topic": "backpropagation"},
        )
        assert post_restart_find.status_code == 200
        assert len(post_restart_find.json()["sources"]) >= 1


def test_invalid_and_corrupted_uploads(isolated_env):
    with TestClient(app) as client:
        # Unsupported format
        r1 = client.post(
            "/documents/upload",
            files={"file": ("malware.exe", b"MZ123", "application/octet-stream")},
        )
        assert r1.status_code == 400

        # Empty file
        r2 = client.post(
            "/documents/upload",
            files={"file": ("empty.txt", b"", "text/plain")},
        )
        assert r2.status_code == 400

        # Corrupted PDF
        r3 = client.post(
            "/documents/upload",
            files={"file": ("corrupt.pdf", b"not-a-valid-pdf", "application/pdf")},
        )
        assert r3.status_code == 422


def test_missing_invalid_api_key_and_api_failures(isolated_env, monkeypatch):
    txt_bytes = b"FastAPI and Qdrant work together seamlessly."

    with TestClient(app) as client:
        up = client.post(
            "/documents/upload",
            files={"file": ("sample.txt", txt_bytes, "text/plain")},
        )
        assert up.status_code == 200
        doc_id = up.json()["document"]["id"]

        # 11a. Missing API key
        monkeypatch.setenv("GROQ_API_KEY", "")
        monkeypatch.setattr(settings, "GROQ_API_KEY", "")
        r_missing = client.post(f"/documents/{doc_id}/summarize")
        assert r_missing.status_code == 503
        assert "GROQ_API_KEY" in r_missing.json()["detail"]

        # 11b. Invalid API key (mock AuthenticationError from OpenAI SDK)
        monkeypatch.setenv("GROQ_API_KEY", "gsk_invalid_test_key")
        monkeypatch.setattr(settings, "GROQ_API_KEY", "gsk_invalid_test_key")

        req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        resp_401 = httpx.Response(401, request=req)
        auth_err = AuthenticationError("Invalid API Key", response=resp_401, body=None)

        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = auth_err

        with patch("backend.groq_service._build_client", return_value=mock_client):
            r_auth = client.post(
                "/chat",
                json={"question": "What works together?", "document_id": doc_id},
            )
        assert r_auth.status_code == 401
        assert "Invalid Groq API key" in r_auth.json()["detail"]

        # 12a. Rate limit failure after retries
        monkeypatch.setattr(settings, "GROQ_MAX_RETRIES", 1)
        resp_429 = httpx.Response(429, request=req)
        rate_err = RateLimitError("Rate limit exceeded", response=resp_429, body=None)
        mock_client.chat.completions.create.side_effect = rate_err

        with patch("backend.groq_service._build_client", return_value=mock_client):
            r_rate = client.post(f"/documents/{doc_id}/key-points")
        assert r_rate.status_code == 429
        assert "rate limit" in r_rate.json()["detail"].lower()

        # 12b. Timeout failure
        timeout_err = APITimeoutError(request=req)
        mock_client.chat.completions.create.side_effect = timeout_err

        with patch("backend.groq_service._build_client", return_value=mock_client):
            r_timeout = client.post(
                f"/documents/{doc_id}/find",
                json={"topic": "Qdrant"},
            )
        assert r_timeout.status_code == 504
        assert "timed out" in r_timeout.json()["detail"].lower()


def test_multi_model_failover_on_rate_limit(isolated_env):
    txt_bytes = b"Principles of management include planning, organizing, leading, and controlling."

    with TestClient(app) as client:
        up = client.post(
            "/documents/upload",
            files={"file": ("management.txt", txt_bytes, "text/plain")},
        )
        assert up.status_code == 200
        doc_id = up.json()["document"]["id"]

        req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
        resp_429 = httpx.Response(429, request=req)
        rate_err = RateLimitError("TPM limit reached", response=resp_429, body=None)

        fallback_choice = MagicMock()
        fallback_choice.message.content = "Summary served cleanly via fallback model."
        fallback_choice.finish_reason = "stop"
        fallback_resp = MagicMock()
        fallback_resp.choices = [fallback_choice]

        def fake_create(**kwargs):
            if kwargs["model"] == settings.GROQ_MODEL:
                raise rate_err
            return fallback_resp

        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = fake_create

        with patch("backend.groq_service._build_client", return_value=mock_client):
            res = client.post(f"/documents/{doc_id}/summarize")

        assert res.status_code == 200, res.text
        assert "fallback model" in res.json()["summary"]


def test_summarize_modes_and_invalid_document(isolated_env):
    pdf_bytes = make_test_pdf(
        [
            "Supervised learning maps labeled inputs to outputs using regression and classification algorithms.",
            "Unsupervised learning discovers hidden patterns such as clustering and dimensionality reduction.",
        ]
    )

    with TestClient(app) as client:
        # Invalid document ID should return 404
        missing_doc_resp = client.post(
            "/documents/nonexistent-doc-id/summarize",
            json={"language": "english", "mode": "medium"},
        )
        assert missing_doc_resp.status_code == 404

        up = client.post(
            "/documents/upload",
            files={"file": ("ml_notes.pdf", pdf_bytes, "application/pdf")},
        )
        assert up.status_code == 200, up.text
        doc_id = up.json()["document"]["id"]

        # Invalid summary mode should return 422
        invalid_mode_resp = client.post(
            f"/documents/{doc_id}/summarize",
            json={"language": "english", "mode": "ultra_long"},
        )
        assert invalid_mode_resp.status_code == 422

        # Verify short, medium, comprehensive, and hinglish prompt construction & token budgets
        captured_calls = []

        def fake_create(**kwargs):
            captured_calls.append(kwargs)
            choice = MagicMock()
            choice.message.content = f"Mocked summary for tokens={kwargs.get('max_completion_tokens')}"
            choice.finish_reason = "stop"
            resp = MagicMock()
            resp.choices = [choice]
            return resp

        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = fake_create

        with patch("backend.groq_service._build_client", return_value=mock_client):
            r_short = client.post(
                f"/documents/{doc_id}/summarize",
                json={"language": "english", "mode": "short"},
            )
            r_medium = client.post(
                f"/documents/{doc_id}/summarize",
                json={"language": "english", "mode": "medium"},
            )
            r_comp = client.post(
                f"/documents/{doc_id}/summarize",
                json={"language": "english", "mode": "comprehensive"},
            )
            r_med_hinglish = client.post(
                f"/documents/{doc_id}/summarize",
                json={"language": "hinglish", "mode": "medium"},
            )

        assert r_short.status_code == 200
        assert r_medium.status_code == 200
        assert r_comp.status_code == 200
        assert r_med_hinglish.status_code == 200

        assert captured_calls[0]["max_completion_tokens"] == 1200
        assert "short and clear" in captured_calls[0]["messages"][1]["content"]

        assert captured_calls[1]["max_completion_tokens"] == 1800
        assert "balanced, medium-length" in captured_calls[1]["messages"][1]["content"]
        assert "Important Points & Main Concepts" in captured_calls[1]["messages"][1]["content"]

        assert captured_calls[2]["max_completion_tokens"] == 2400
        assert "comprehensive, well-structured" in captured_calls[2]["messages"][1]["content"]

        assert captured_calls[3]["max_completion_tokens"] == 1800
        assert "Hinglish" in captured_calls[3]["messages"][1]["content"]


def test_summarize_all_modes_live_groq(isolated_env):
    pdf_bytes = make_test_pdf(
        [
            "Transformers rely on self-attention mechanisms rather than recurrence, enabling parallel sequence processing.",
            "Multi-head attention projects queries, keys, and values into multiple subspaces to capture diverse relationships.",
        ]
    )

    with TestClient(app) as client:
        up = client.post(
            "/documents/upload",
            files={"file": ("transformers.pdf", pdf_bytes, "application/pdf")},
        )
        assert up.status_code == 200, up.text
        doc_id = up.json()["document"]["id"]

        for mode in ("short", "medium", "comprehensive"):
            resp = client.post(
                f"/documents/{doc_id}/summarize",
                json={"language": "english", "mode": mode},
            )
            assert resp.status_code == 200, f"Mode {mode} failed: {resp.text}"
            data = resp.json()
            assert data["document_id"] == doc_id
            assert len(data["summary"].strip()) > 30


def test_compare_documents_validation_and_edge_cases(isolated_env):
    from backend.document_service import read_registry, save_registry
    from backend.groq_service import compare_documents

    # Empty text handling in groq_service.compare_documents
    empty_msg = compare_documents("", "empty.pdf", "Valid content here.", "valid.pdf")
    assert "no readable text" in empty_msg.lower()

    pdf_1 = make_test_pdf(["Supervised learning uses labeled datasets for classification and regression."])
    pdf_2 = make_test_pdf(["Supervised learning also applies to fraud detection, while reinforcement learning uses rewards."])

    with TestClient(app) as client:
        # Missing document IDs in JSON payload -> 422 validation error
        r_missing_fields = client.post("/documents/compare", json={"document_id_1": "abc"})
        assert r_missing_fields.status_code == 422

        # Empty string document ID -> 422 validation error
        r_empty_id = client.post(
            "/documents/compare",
            json={"document_id_1": "", "document_id_2": "xyz"},
        )
        assert r_empty_id.status_code == 422

        # Upload two PDFs
        u1 = client.post("/documents/upload", files={"file": ("doc1.pdf", pdf_1, "application/pdf")})
        u2 = client.post("/documents/upload", files={"file": ("doc2.pdf", pdf_2, "application/pdf")})
        assert u1.status_code == 200
        assert u2.status_code == 200
        id1 = u1.json()["document"]["id"]
        id2 = u2.json()["document"]["id"]

        # Nonexistent document ID -> 404
        r_not_found = client.post(
            "/documents/compare",
            json={"document_id_1": id1, "document_id_2": "nonexistent-doc-999"},
        )
        assert r_not_found.status_code == 404

        # Identical documents -> 400
        r_same = client.post(
            "/documents/compare",
            json={"document_id_1": id1, "document_id_2": id1},
        )
        assert r_same.status_code == 400
        assert "two different" in r_same.json()["detail"].lower()

        # Empty / unindexed document in registry -> 422
        reg = read_registry()
        empty_doc_id = "empty-doc-test-id"
        reg[empty_doc_id] = {
            "id": empty_doc_id,
            "filename": "empty_doc.pdf",
            "file_type": "PDF",
            "pages": 1,
            "chunks": 0,
            "status": "Indexed",
            "size": 0,
            "uploaded_at": "2026-01-01T00:00:00Z",
        }
        save_registry(reg)
        r_empty_doc = client.post(
            "/documents/compare",
            json={"document_id_1": id1, "document_id_2": empty_doc_id},
        )
        assert r_empty_doc.status_code == 422

        # Language & prompt verification with mocked Groq client
        captured_calls = []

        def fake_create(**kwargs):
            captured_calls.append(kwargs)
            choice = MagicMock()
            choice.message.content = "Comparison result with similarities and differences."
            choice.finish_reason = "stop"
            resp = MagicMock()
            resp.choices = [choice]
            return resp

        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = fake_create

        with patch("backend.groq_service._build_client", return_value=mock_client):
            r_hinglish = client.post(
                "/documents/compare",
                json={
                    "document_id_1": id1,
                    "document_id_2": id2,
                    "language": "hinglish",
                },
            )
        assert r_hinglish.status_code == 200
        data = r_hinglish.json()
        assert data["filename_1"] == "doc1.pdf"
        assert data["filename_2"] == "doc2.pdf"
        assert "Hinglish" in captured_calls[0]["messages"][1]["content"]
        assert "doc1.pdf" in captured_calls[0]["messages"][1]["content"]
        assert "doc2.pdf" in captured_calls[0]["messages"][1]["content"]


def test_compare_documents_similar_and_different_live_groq(isolated_env):
    similar_pdf_1 = make_test_pdf(
        [
            "Photosynthesis is the process by which green plants convert sunlight, water, and carbon dioxide into glucose and oxygen.",
            "Chlorophyll inside chloroplasts absorbs light energy primarily in the blue and red wavelengths.",
        ]
    )
    similar_pdf_2 = make_test_pdf(
        [
            "In plant biology, photosynthesis transforms light energy into chemical energy stored as glucose while releasing oxygen.",
            "The Calvin cycle occurs in the stroma of chloroplasts and fixes carbon dioxide into sugars.",
        ]
    )
    different_pdf = make_test_pdf(
        [
            "Compound interest calculates interest on both the initial principal and the accumulated interest from previous periods.",
            "Diversified equity portfolios balance market volatility against long-term capital appreciation.",
        ]
    )

    with TestClient(app) as client:
        u_sim1 = client.post(
            "/documents/upload",
            files={"file": ("plant_bio_1.pdf", similar_pdf_1, "application/pdf")},
        )
        u_sim2 = client.post(
            "/documents/upload",
            files={"file": ("plant_bio_2.pdf", similar_pdf_2, "application/pdf")},
        )
        u_diff = client.post(
            "/documents/upload",
            files={"file": ("finance_guide.pdf", different_pdf, "application/pdf")},
        )
        assert u_sim1.status_code == 200
        assert u_sim2.status_code == 200
        assert u_diff.status_code == 200

        id_sim1 = u_sim1.json()["document"]["id"]
        id_sim2 = u_sim2.json()["document"]["id"]
        id_diff = u_diff.json()["document"]["id"]

        # Compare two PDFs with similar content
        res_similar = client.post(
            "/documents/compare",
            json={
                "document_id_1": id_sim1,
                "document_id_2": id_sim2,
                "language": "english",
            },
        )
        assert res_similar.status_code == 200, res_similar.text
        sim_data = res_similar.json()
        assert sim_data["filename_1"] == "plant_bio_1.pdf"
        assert sim_data["filename_2"] == "plant_bio_2.pdf"
        assert len(sim_data["comparison"].strip()) > 80
        assert "photosynthesis" in sim_data["comparison"].lower()

        # Compare two PDFs with different content
        res_different = client.post(
            "/documents/compare",
            json={
                "document_id_1": id_sim1,
                "document_id_2": id_diff,
                "language": "english",
            },
        )
        assert res_different.status_code == 200, res_different.text
        diff_data = res_different.json()
        assert diff_data["filename_1"] == "plant_bio_1.pdf"
        assert diff_data["filename_2"] == "finance_guide.pdf"
        assert len(diff_data["comparison"].strip()) > 80
        assert "compound interest" in diff_data["comparison"].lower() or "finance" in diff_data["comparison"].lower()


def test_qa_generator_validation_and_edge_cases(isolated_env):
    from backend.document_service import read_registry, save_registry
    from backend.groq_service import generate_qa_pairs

    # Empty text handling in groq_service.generate_qa_pairs
    empty_res = generate_qa_pairs("", "empty.pdf", num_questions=3, difficulty="easy")
    assert empty_res["qa_pairs"] == []
    assert "no readable text" in empty_res["formatted_text"].lower()

    pdf_bytes = make_test_pdf(
        [
            "HTTP is a stateless application-layer protocol built on top of TCP for client-server communication.",
            "HTTPS adds TLS encryption to protect data integrity, confidentiality, and server authenticity.",
        ]
    )

    with TestClient(app) as client:
        # Invalid document ID -> 404
        r_missing = client.post(
            "/documents/nonexistent-qa-doc/qa-generate",
            json={"num_questions": 3, "difficulty": "easy", "language": "english"},
        )
        assert r_missing.status_code == 404

        up = client.post(
            "/documents/upload",
            files={"file": ("http_guide.pdf", pdf_bytes, "application/pdf")},
        )
        assert up.status_code == 200
        doc_id = up.json()["document"]["id"]

        # Invalid question counts & invalid difficulty -> 422
        assert client.post(
            f"/documents/{doc_id}/qa-generate",
            json={"num_questions": 0, "difficulty": "easy"},
        ).status_code == 422
        assert client.post(
            f"/documents/{doc_id}/qa-generate",
            json={"num_questions": 25, "difficulty": "medium"},
        ).status_code == 422
        assert client.post(
            f"/documents/{doc_id}/qa-generate",
            json={"num_questions": 3, "difficulty": "extreme"},
        ).status_code == 422

        # Empty / unindexed document in registry -> 422
        reg = read_registry()
        empty_id = "empty-qa-doc-id"
        reg[empty_id] = {
            "id": empty_id,
            "filename": "blank.pdf",
            "file_type": "PDF",
            "pages": 1,
            "chunks": 0,
            "status": "Indexed",
            "size": 0,
            "uploaded_at": "2026-01-01T00:00:00Z",
        }
        save_registry(reg)
        assert client.post(
            f"/documents/{empty_id}/qa-generate",
            json={"num_questions": 3, "difficulty": "easy"},
        ).status_code == 422

        # Mocked Groq calls: verify JSON parsing, Hinglish prompt, Q/A fallback, and malformed response error
        captured_calls = []

        def fake_create(**kwargs):
            captured_calls.append(kwargs)
            choice = MagicMock()
            if len(captured_calls) == 1:
                choice.message.content = (
                    '```json\n{"revision_topics": ["HTTP", "TLS Encryption"], '
                    '"qa_pairs": ['
                    '{"question": "What does HTTP run on top of?", "answer": "TCP [Page 1]."}, '
                    '{"question": "What does HTTPS add?", "answer": "TLS encryption [Page 2]."}'
                    ']}\n```'
                )
            elif len(captured_calls) == 2:
                choice.message.content = (
                    "Q1: Why is HTTPS secure?\nA1: It uses TLS encryption.\n"
                    "Q2: Is HTTP stateful?\nA2: No, HTTP is stateless."
                )
            else:
                choice.message.content = "Unparseable plain text without Q&A format."
            choice.finish_reason = "stop"
            resp = MagicMock()
            resp.choices = [choice]
            return resp

        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = fake_create

        with patch("backend.groq_service._build_client", return_value=mock_client):
            # 1. JSON response + Hinglish
            r_json = client.post(
                f"/documents/{doc_id}/qa-generate",
                json={"num_questions": 2, "difficulty": "hard", "language": "hinglish"},
            )
            assert r_json.status_code == 200, r_json.text
            d_json = r_json.json()
            assert d_json["num_questions"] == 2
            assert d_json["difficulty"] == "hard"
            assert d_json["revision_topics"] == ["HTTP", "TLS Encryption"]
            assert len(d_json["qa_pairs"]) == 2
            assert "Q1." in d_json["formatted_text"]
            assert "Hinglish" in captured_calls[0]["messages"][1]["content"]
            assert "Hard level" in captured_calls[0]["messages"][1]["content"]

            # 2. Fallback Q/A text parser
            r_fallback = client.post(
                f"/documents/{doc_id}/qa-generate",
                json={"num_questions": 2, "difficulty": "easy", "language": "english"},
            )
            assert r_fallback.status_code == 200, r_fallback.text
            assert len(r_fallback.json()["qa_pairs"]) == 2

            # 3. Unparseable response -> 502 AIServiceError
            r_bad = client.post(
                f"/documents/{doc_id}/qa-generate",
                json={"num_questions": 2, "difficulty": "medium"},
            )
            assert r_bad.status_code == 502


def test_qa_generator_difficulties_and_counts_live_groq(isolated_env):
    pdf_bytes = make_test_pdf(
        [
            "Solar photovoltaic cells convert sunlight directly into direct current (DC) electricity using semiconductor materials like silicon.",
            "An inverter then converts DC electricity into alternating current (AC) suitable for household appliances and the electrical grid.",
            "Net metering allows solar system owners to export surplus electricity to the utility grid in exchange for billing credits.",
        ]
    )

    with TestClient(app) as client:
        up = client.post(
            "/documents/upload",
            files={"file": ("solar_energy.pdf", pdf_bytes, "application/pdf")},
        )
        assert up.status_code == 200, up.text
        doc_id = up.json()["document"]["id"]

        for difficulty, count in (("easy", 2), ("medium", 3), ("hard", 4)):
            resp = client.post(
                f"/documents/{doc_id}/qa-generate",
                json={
                    "num_questions": count,
                    "difficulty": difficulty,
                    "language": "english",
                },
            )
            assert resp.status_code == 200, f"Failed {difficulty}: {resp.text}"
            data = resp.json()
            assert data["document_id"] == doc_id
            assert data["filename"] == "solar_energy.pdf"
            assert data["difficulty"] == difficulty
            assert len(data["qa_pairs"]) == count
            assert len(data["revision_topics"]) >= 1
            assert "Important Topics for Revision" in data["formatted_text"]

            combined_answers = " ".join(p["answer"].lower() for p in data["qa_pairs"])
            assert any(
                term in combined_answers
                for term in ("solar", "silicon", "inverter", "net metering", "electricity", "dc", "ac")
            )
