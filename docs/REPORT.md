# AIDA-RAG — Final Report
### EAD Internship Project · Enterprise RAG Assistant

**Author:** Ahmad Irsheid
**Program:** EAD Internship — Dar

---

## 1. Objectives

Build a **complete, professional full-stack Retrieval-Augmented Generation (RAG) assistant** that lets a user upload documents and ask questions in natural language, receiving **grounded, citation-backed answers**. The system had to run **fully local** (no external LLM API), persist conversations, capture user feedback, and ship with production-quality UX and documentation.

**Success criteria (the "happy path"):** send a message → receive a streamed answer with citations → open the source PDF at the cited page → regenerate → give feedback → resume a past conversation.

---

## 2. Tech Stack

| Layer | Choice | Why |
|-------|--------|-----|
| Frontend | React + Vite (JS), Tailwind v4, shadcn/ui | Fast HMR, modern styling with design tokens, accessible primitives |
| Backend | FastAPI + Uvicorn | Async, first-class SSE streaming, auto OpenAPI docs |
| LLM | Local **Qwen** | No data leaves the machine; no API cost; enterprise-privacy friendly |
| Vectors | ChromaDB (persistent) | Simple local persistence, metadata filtering for delete |
| Database | MongoDB (async `motor`) | Flexible schema for chats + feedback, non-blocking I/O |

---

## 3. AI / RAG Integration

**Ingestion:** PDFs are chunked, embedded, and stored in ChromaDB with `{filename, page}` metadata.

**Retrieval + generation:** On each query the backend embeds the question, retrieves top-k chunks, assembles a grounded prompt, and **streams** the answer from the local Qwen model over Server-Sent Events.

**Citations:** A `build_citations()` step maps retrieved chunks to `{index, source, page, snippet}`. The frontend renders inline `[n]` markers and a "sources" accordion; clicking either opens the **exact page** of the source PDF in an in-app viewer. This closes the trust gap — the user can always verify the claim against the original document.

**Streaming protocol (custom, deliberately simple):**
`data: <token>` … `data: CITATIONS|||<json>` … `data: [DONE]`.

**Feedback loop:** 👍 is stored immediately; 👎 opens a reasons + comment modal. Feedback is persisted in MongoDB keyed to the chat and message — the raw material for future prompt/model iteration.

---

## 4. AI Tooling Used

AIDA (the internal AI assistant) acted as a **pair-programming Tech Lead**: architecture guidance, component and endpoint generation, environment debugging, and documentation. See `CLAUDE.md` for the full account and the conventions it followed.

**Concrete impact:** entire features (document delete with vector + cache cleanup and optimistic-UI rollback; the zero-dependency guided tour; the PDF-citation viewer) were delivered in single sessions, with defensive coding and consistent design tokens from the outset. I remained responsible for architecture sign-off, end-to-end testing, and git hygiene.

---

## 5. Challenges Faced

1. **Corporate proxy blocked npm/npx** (`unable to get local issuer certificate`). This made adding packages unreliable and eventually broke a portable Node install.
   **Resolution → a zero-dependency strategy:** the guided tour (box-shadow spotlight) and PDF viewer (`<iframe src="…#page=N">`) were built with **no new packages**. When npm broke entirely, Vite was run directly via `node node_modules/vite/bin/vite.js`.

2. **`EBUSY: resource busy or locked`** when overwriting files while the dev server was watching them. Resolved by writing files with the server stopped / via a temp copy.

3. **Guided-tour anchors that don't exist yet.** Citation/feedback UI only exists *after* an answer renders. Solved with a **contextual second tour** that auto-starts once, only after the first real answer, and only if the anchor is in the DOM — no empty spotlights.

4. **Popover overflow** on the last tour step — fixed with two-axis viewport clamping.

---

## 6. Lessons Learned

- **Constraints drive better design.** The proxy ban on npm pushed us to zero-dependency solutions that are *lighter and more maintainable* than the libraries we'd have pulled in.
- **Context beats cleverness with AI.** Pasting the full current file before an edit produced clean merges; vague asks produced guesses.
- **Verify in the running app, every time.** AI-generated code is a strong first draft, not a finished product.
- **Small protocols win.** A three-line SSE convention was easier to debug than a heavier framework.

---

## 7. Business Value

- **Trust & compliance:** page-level citations let users verify every answer against the source — essential for engineering/QA documents where a wrong citation is a real risk.
- **Privacy & cost:** a fully local LLM means no document ever leaves the network and there is no per-token API cost — directly relevant to an enterprise like Dar.
- **Continuous improvement:** the feedback loop turns everyday usage into a labelled dataset. 👎 + reasons pinpoint *why* an answer failed (wrong source, incomplete, hallucinated), giving a concrete backlog for prompt and retrieval tuning — the product literally gets better the more it's used.
- **Adoption:** the guided tour lowers time-to-first-value for new users, which is the difference between a demo and a tool people actually keep using.

---

*Prepared for the EAD Internship final submission.*
