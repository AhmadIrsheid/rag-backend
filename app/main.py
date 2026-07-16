from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings

from app.routers import health
from app.routers import rag
from app.routers import chat_history
from app.routers import feedback

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(rag.router, prefix="/api/rag", tags=["RAG"])
app.include_router(chat_history.router, prefix="/api/history", tags=["History"])
app.include_router(feedback.router, prefix="/api/feedback", tags=["Feedback"])


# Load the persisted vector store on startup so the AI is ready after a restart
@app.on_event("startup")
async def _load_vectorstore_on_startup():
    from app.routers.rag import load_persisted_vectorstore
    load_persisted_vectorstore()


@app.get("/")
def root():
    return {"message": "Server is updating correctly, Eng. Ahmad!"}
