import sys
import os
import shutil
import traceback
import asyncio
import json
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse, FileResponse
from bson.objectid import ObjectId

from app.schemas.rag import ChatRequest

# Add the services folder to the Python path
SERVICES_DIR = Path(__file__).parent.parent / "services"
sys.path.append(str(SERVICES_DIR))

import config
from rag_scripts.main import setup_offline_pipeline
from vector_store import get_embeddings_model, build_or_load_vector_store, delete_document_vectors
from retriever import retrieve_and_rerank
from generator import generate_answer
from app.services.database import chat_collection

router = APIRouter()
vectorstore = None


def load_persisted_vectorstore():
    """
    Load an already-persisted vector store from disk WITHOUT re-ingesting a PDF.
    Called on server startup so the AI is ready after a restart.
    """
    global vectorstore
    try:
        chroma_dir = Path(str(config.CHROMA_DIR))
        if not chroma_dir.exists() or not any(chroma_dir.iterdir()):
            print("[STARTUP] No persisted vector store found. Waiting for a PDF upload.")
            return

        embeddings = get_embeddings_model()
        vectorstore = build_or_load_vector_store(None, embeddings)
        print("[STARTUP] Vector store loaded from disk. AI is ready.")
    except Exception as e:
        print(f"[STARTUP] Could not load persisted vector store: {e}")
        vectorstore = None


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    global vectorstore
    try:
        upload_dir = Path(__file__).parent.parent / "data"
        os.makedirs(upload_dir, exist_ok=True)
        target_path = upload_dir / file.filename

        with open(target_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        config.PDF_PATH = target_path
        vectorstore = setup_offline_pipeline()

        return {"status": "success", "filename": file.filename, "message": "Document ingested and AI is ready!"}
    except Exception as e:
        print("Upload Error:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


def build_citations(top_context):
    """
    Build a list of rich citation objects with real source snippets.
    Each citation: {index, source, page, snippet}. De-duplicated by (source, page).
    """
    citations = []
    seen = set()
    for d in top_context:
        page = d.metadata.get("page_number", "N/A")
        source_file = d.metadata.get("filename", "Document")
        key = (source_file, page)
        if key in seen:
            continue
        seen.add(key)

        snippet = (d.page_content or "").strip().replace("\n", " ")
        if len(snippet) > 300:
            snippet = snippet[:300].rstrip() + "..."

        citations.append({
            "index": len(citations) + 1,
            "source": source_file,
            "page": page,
            "snippet": snippet,
        })
    return citations


@router.get("/documents")
async def list_documents():
    """Return the list of ingested PDF files from the data directory."""
    data_dir = Path(__file__).parent.parent / "data"
    docs = []
    try:
        if data_dir.exists():
            for p in sorted(data_dir.glob("*.pdf")):
                try:
                    stat = p.stat()
                    size_kb = round(stat.st_size / 1024, 1)
                    modified = datetime.utcfromtimestamp(stat.st_mtime).isoformat()
                except Exception:
                    size_kb, modified = None, None
                docs.append({
                    "filename": p.name,
                    "size_kb": size_kb,
                    "modified": modified,
                })
    except Exception as e:
        print(f"Documents listing error: {e}")
    return {"documents": docs, "count": len(docs)}



@router.get("/pdf/{filename}")
async def get_pdf(filename: str):
    """Serve a source PDF from the data directory (inline, for the viewer)."""
    safe_name = Path(filename).name
    data_dir = Path(__file__).parent.parent / "data"
    target = (data_dir / safe_name).resolve()
    if not str(target).startswith(str(data_dir.resolve())) or not target.exists():
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(
        str(target),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{safe_name}"'},
    )



@router.delete("/documents/{filename}")
async def delete_document(filename: str):
    """Delete a source document: its PDF, its vectors, and its ingestion cache."""
    global vectorstore
    safe_name = Path(filename).name
    data_dir = Path(__file__).parent.parent / "data"
    target = (data_dir / safe_name).resolve()
    if not str(target).startswith(str(data_dir.resolve())):
        raise HTTPException(status_code=400, detail="Invalid filename")
    if not target.exists():
        raise HTTPException(status_code=404, detail="Document not found")

    removed = 0
    try:
        removed = delete_document_vectors(vectorstore, safe_name)
    except Exception as e:
        print(f"[DELETE] vector cleanup error: {e}")

    try:
        target.unlink()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete PDF: {e}")

    # Remove ingestion cache folder (named after the PDF stem) so re-upload re-parses.
    try:
        import shutil as _shutil
        cache_root = getattr(config, "CACHE_DIR", None)
        if cache_root is not None:
            cache_dir = Path(str(cache_root)) / target.stem
            if cache_dir.exists():
                _shutil.rmtree(cache_dir, ignore_errors=True)
    except Exception as e:
        print(f"[DELETE] cache cleanup error: {e}")

    return {"filename": safe_name, "deleted": True, "vectors_removed": removed}


@router.post("/chat/stream")
async def chat_stream_with_rag(request: ChatRequest):
    global vectorstore
    if vectorstore is None:
        raise HTTPException(status_code=400, detail="AI is sleeping! Please upload a PDF document first.")

    async def generate_stream():
        try:
            query = request.message

            top_context = retrieve_and_rerank(query, vectorstore)
            answer = generate_answer(query, top_context)

            # Build rich citations (with real snippets)
            citations = build_citations(top_context)

            # Append inline citation markers [1][2]... at the end of the answer
            # so the frontend can turn them into clickable chips with tooltips.
            if citations:
                markers = "".join(f"[{c['index']}]" for c in citations)
                answer = f"{answer} {markers}"

            words = answer.split(" ")
            for word in words:
                yield f"data: {word} \n\n"
                await asyncio.sleep(0.05)

            yield f"data: CITATIONS|||{json.dumps(citations)}\n\n"

            print(f"\n[DEBUG] Incoming Request Data: {request.model_dump()}")
            try:
                if request.chat_id:
                    print(f"[DEBUG] Found Chat ID: {request.chat_id}. Attempting to save...")
                    user_msg = {"role": "user", "content": query, "timestamp": datetime.utcnow()}
                    ai_msg = {"role": "assistant", "content": answer, "citations": citations, "timestamp": datetime.utcnow()}

                    result = await chat_collection.update_one(
                        {"_id": ObjectId(request.chat_id)},
                        {"$push": {"messages": {"$each": [user_msg, ai_msg]}}}
                    )
                    print(f"[DEBUG] MongoDB Modified Count: {result.modified_count}")
                else:
                    print("[DEBUG] WARNING: No chat_id found in the request! Saving skipped.")
            except Exception as db_err:
                print(f"Database Save Error: {db_err}")
            print("-------------------------------------------------------------\n")

            yield "data: [DONE]\n\n"

        except Exception as e:
            print("Streaming Error:")
            traceback.print_exc()
            yield f"data: ERROR|||{str(e)}\n\n"

    return StreamingResponse(generate_stream(), media_type="text/event-stream")
