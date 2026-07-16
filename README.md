# AIDA-RAG Backend

FastAPI backend for the **AIDA-RAG Enterprise Document Assistant**.

This service handles PDF ingestion, vector storage, retrieval-augmented generation, streamed answers, citations, chat history, document management, and feedback capture.

---

## Related Repository

Frontend repository: `<PASTE_FRONTEND_REPO_URL_HERE>`

---

## Features

- PDF upload and ingestion
- ChromaDB vector storage
- Local Qwen-powered RAG answer generation
- Server-Sent Events streaming endpoint
- Page-level citation metadata
- PDF serving endpoint with path-traversal protection
- MongoDB chat history persistence
- Conversation rename/delete
- Feedback capture for thumbs up/down and detailed reasons
- Document delete with PDF + vector + cache cleanup

---

## Tech Stack

| Layer | Technology |
|---|---|
| API | FastAPI + Uvicorn |
| Database | MongoDB via async `motor` |
| Vector Store | ChromaDB |
| LLM | Local Qwen model |
| Language | Python |

---

## Quick Start

### 1. Clone

```bash
git clone <BACKEND_REPO_URL> aida-rag-backend
cd aida-rag-backend
```

### 2. Create virtual environment

Windows:

```powershell
python -m venv venv
venv\Scripts\activate
```

macOS/Linux:

```bash
python -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

Create `.env` from `.env.example` if available, or create:

```env
MONGO_URI=mongodb://localhost:27017
MONGO_DB=aida_rag
CHROMA_DIR=./app/.cache/chroma
CACHE_DIR=./app/.cache
DATA_DIR=./app/data
LLM_MODEL_PATH=/path/to/qwen
```

### 5. Run

```bash
uvicorn app.main:app --reload --port 8000
```

Backend runs on:

```text
http://localhost:8000
```

API docs:

```text
http://localhost:8000/docs
```

---

## Main API Endpoints

### RAG

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/rag/upload` | Upload and ingest PDF |
| `GET` | `/api/rag/documents` | List ingested documents |
| `DELETE` | `/api/rag/documents/{filename}` | Delete PDF, vectors, and cache |
| `GET` | `/api/rag/pdf/{filename}` | Serve source PDF |
| `POST` | `/api/rag/chat/stream` | Stream RAG answer with citations |

### History

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/history/chats` | List chats |
| `POST` | `/api/history/chats` | Create chat |
| `GET` | `/api/history/chats/{id}` | Load chat messages |
| `PATCH` | `/api/history/chats/{id}/title` | Rename chat |
| `DELETE` | `/api/history/chats/{id}` | Delete chat |

### Feedback

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/feedback/` | Save answer feedback |

---

## Streaming Contract

The frontend consumes answers via Server-Sent Events:

```text
data: <token>
data: CITATIONS|||[{...}]
data: [DONE]
```

Citation objects:

```json
{
  "index": 1,
  "source": "document.pdf",
  "page": 12,
  "snippet": "Relevant excerpt..."
}
```

---

## Notes

- Uploaded PDFs are stored under `app/data/` and are intentionally ignored by git.
- Chroma/vector cache is stored under `app/.cache/chroma/` and is ignored by git.
- Restart `uvicorn` after backend code changes.
- Make sure MongoDB is running before using chat history or feedback endpoints.
