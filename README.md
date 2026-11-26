# Document Suite — Advanced AI-Powered RAG Chatbot

A full-stack AI Document Assistant built with **FastAPI**, **Streamlit**, **Qdrant**, **FastEmbed**, and **Groq LLMs**. Upload PDF, DOCX, and TXT documents to generate short or comprehensive summaries, extract key points, search & explain specific topics with page citations, and chat directly with your documents in Simple English or Hinglish.

---

## Features

- **Multi-Format Ingestion**: Upload and index multiple `.pdf`, `.docx`, and `.txt` files (up to 50 MB each) with duplicate detection and validation.
- **Document Summarization**: Choose between **Short & Clear** or **Comprehensive Structured** summaries in English or Hinglish.
- **Key Points Extractor**: Extract numbered key takeaways, definitions, technical terms, and important facts.
- **Find & Explain**: Semantic search across your document with detailed topic explanations and clickable page citations.
- **AI Document Chat**: Conversational RAG Q&A across a single document or all indexed documents, grounded strictly in retrieved context.
- **Automatic Multi-Model Failover**: Primary `openai/gpt-oss-120b` with automatic failover to `qwen/qwen3.8-27b` and `openai/gpt-oss-20b` on rate limits or transient errors.
- **Modern Document Suite UI**: Light-mode SaaS dashboard with navy sidebar navigation, drag-and-drop uploader, pastel action cards, recent documents table, and live activity feed.

---

## Tech Stack

- **Frontend**: Streamlit (`frontend/app.py`)
- **Backend API**: FastAPI + Uvicorn (`backend/main.py`)
- **Vector Database**: Qdrant (Local Persistent via `qdrant-client`)
- **Embeddings**: FastEmbed (`sentence-transformers/all-MiniLM-L6-v2`, 384-dim)
- **LLM Inference**: Groq OpenAI-compatible API (`openai` SDK)
- **Document Parsers**: `pypdf`, `python-docx`
- **Testing**: `pytest`, `httpx`

---

## Project Structure

```text
Advanced-RAG-Chatbot/
├── .streamlit/
│   ├── config.toml                # Light theme & headless server configuration
│   └── secrets.toml.example       # Template for Streamlit Cloud Secrets
├── agents/
│   └── assistant.py               # RAG orchestration (summarize, key points, find, chat)
├── backend/
│   ├── config.py                  # Centralized env configuration
│   ├── document_service.py        # Document registry, ingestion & activity tracking
│   ├── groq_service.py            # Groq client with multi-model failover
│   ├── main.py                    # FastAPI application entrypoint
│   └── schemas.py                 # Pydantic request/response schemas
├── frontend/
│   ├── app.py                     # Streamlit application entrypoint
│   └── components/
│       ├── api_client.py          # Backend HTTP client (BACKEND_URL / st.secrets)
│       ├── chat.py                # AI Document Chat view
│       ├── dashboard.py           # Home dashboard (hero, actions, recent docs)
│       ├── documents.py           # My Documents library view
│       ├── pdf_actions.py         # Summarize, Key Points, Find & Explain views
│       ├── settings.py            # Diagnostics & session settings view
│       ├── sidebar.py             # Navy navigation sidebar
│       ├── styles.py              # Custom Document Suite CSS theme
│       ├── topbar.py              # Search bar, notifications & avatar
│       └── uploader.py            # Multi-file upload & indexing widget
├── ingestion/
│   ├── chunker.py                 # Overlapping text chunking
│   └── parser.py                  # PDF, DOCX, TXT extraction & validation
├── rag/
│   ├── retriever.py               # Semantic retrieval & context formatting
│   └── vector_store.py            # Thread-safe singleton Qdrant + FastEmbed manager
├── tests/
│   ├── test_api.py                # FastAPI integration & failover tests
│   ├── test_ingestion.py          # Parser & chunking unit tests
│   └── test_setup.py              # Environment & dependency checks
├── utils/
│   └── logger.py                  # Console & file logging
├── .env.example                   # Environment variable template
├── .gitignore
└── requirements.txt
```

---

## Local Development

1. **Create and activate a virtual environment**:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # macOS/Linux:
   source .venv/bin/activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**:
   Copy `.env.example` to `.env` and add your Groq API key:
   ```bash
   cp .env.example .env
   ```
   Set `GROQ_API_KEY=...` inside `.env`.

4. **Run the FastAPI backend**:
   ```bash
   uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```

5. **Run the Streamlit frontend** (in a second terminal):
   ```bash
   streamlit run frontend/app.py --server.port 8501
   ```

6. **Run tests**:
   ```bash
   pytest tests/ -v
   ```

---

## Deployment Guide

### 1. Deploy Backend on Render (Web Service)
1. Push this repository to GitHub (verify `.env` and `.streamlit/secrets.toml` are NOT committed).
2. On **Render**, click **New + -> Web Service** and connect your GitHub repository.
3. Configure service settings:
   - **Environment**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/health`
4. Add **Environment Variables** in Render:
   - `GROQ_API_KEY`: `<your-groq-api-key>`
   - `GROQ_MODEL`: `openai/gpt-oss-120b`
   - `GROQ_FALLBACK_MODELS`: `qwen/qwen3.8-27b,openai/gpt-oss-20b`
   - `DEBUG`: `false`
   - `DATA_DIR`: `/var/data` *(only if using a Render Persistent Disk mounted at `/var/data`)*
   - `FRONTEND_URL`: `https://<your-app>.streamlit.app` *(update once Streamlit Cloud URL is live)*
5. *(Recommended for Persistence)* Attach a **Render Persistent Disk** mounted at `/var/data` and set `DATA_DIR=/var/data` so Qdrant embeddings (`qdrant_db/`), `documents.json`, and `activity.json` survive restarts/redeploys.

### 2. Deploy Frontend on Streamlit Community Cloud
1. Go to [share.streamlit.io](https://share.streamlit.io) and click **New app**.
2. Select your GitHub repository and branch.
3. Set **Main file path** to:
   ```text
   frontend/app.py
   ```
4. Open **Advanced settings -> Secrets** and add:
   ```toml
   BACKEND_URL = "https://<your-render-service>.onrender.com"
   ```
5. Click **Deploy**, then copy the deployed `https://<your-app>.streamlit.app` URL back into Render's `FRONTEND_URL` environment variable.

---

## Persistent Storage Notes

By default, this application stores vector embeddings locally in `./data/qdrant_db` and document metadata in `./data/documents.json` and `./data/activity.json`. On ephemeral cloud filesystems (such as Render's free tier without a disk), uploaded documents and vector indexes are reset whenever the container restarts or redeploys. To retain indexed documents in production on Render, attach a **Render Persistent Disk** (e.g., mounted at `/var/data`) and set `DATA_DIR=/var/data`.
