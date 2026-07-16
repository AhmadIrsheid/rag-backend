from datetime import datetime
from fastapi import APIRouter, HTTPException
from app.schemas.rag import FeedbackRequest
from app.services.database import feedback_collection

router = APIRouter()


@router.post("/")
async def submit_feedback(request: FeedbackRequest):
    if request.rating not in ("up", "down"):
        raise HTTPException(status_code=400, detail="rating must be 'up' or 'down'")

    doc = {
        "chat_id": request.chat_id,
        "message_text": request.message_text,
        "rating": request.rating,
        "reasons": request.reasons,
        "comment": request.comment,
        "created_at": datetime.utcnow(),
    }

    try:
        result = await feedback_collection.insert_one(doc)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to store feedback: {e}")

    return {"status": "success", "id": str(result.inserted_id)}
