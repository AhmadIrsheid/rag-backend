# CLAUDE.md — Backend AI Tooling Guide & Conventions

AI-customization artifact for the **AIDA-RAG Backend**. Documents how AI tooling was used and the conventions any AI assistant must follow when contributing to this service.

---

## 1. AI Tooling Used

| Tool | Role |
|---|---|
| **AIDA (AI Dar Assistant)** | Pair-programming "Tech Lead": designed the RAG service, generated FastAPI endpoints, wrote patch scripts (PDF serving, document delete), and produced documentation. |
| **AI-assisted debugging** | Citation parsing edge cases, path-traversal guarding, ChromaDB metadata delete, endpoint ordering. |

**Impact:** Full backend features (e.g. document delete with PDF + Chroma vectors + cache cleanup) were delivered in single sessions with defensive coding baked in. The developer retained ownership of architecture sign-off and testing.

---

## 2. Conventions (rules for any AI contributor)

### Stack (do not change without discussion)
- Python + FastAPI, async MongoDB via `motor`, ChromaDB vector store, **local Qwen** LLM (no external API).

### Rules
- Endpoint order in `rag.py` matters: specific routes (`/documents`, `/pdf/{filename}`) must precede generic `/{param}` routes.
- Every file-serving endpoint must keep the **path-traversal guard**.
- Deleting a document must remove **PDF + Chroma vectors + cache folder** together.
- Preserve the streaming contract: `data: <token>` … `data: CITATIONS|||<json>` … `data: [DONE]`.
- Citations are `{ index, source (filename), page, snippet }`.
- Restart `uvicorn` after backend changes.
- Never commit: `.env`, `venv/`, `app/data/*.pdf`, `app/.cache/`, model weights.

---

## 3. Prompting Patterns That Worked

- Paste the current file before requesting an edit so the AI merges precisely.
- State constraints explicitly (local LLM, corporate proxy, endpoint ordering).
- Ask for copy-paste-ready commands compatible with PowerShell.
- Verify every AI change against the running API (`/docs`) before committing.

---

## Related
- Frontend repository: `<PASTE_FRONTEND_REPO_URL_HERE>`
- Full project report: `docs/REPORT.md`
