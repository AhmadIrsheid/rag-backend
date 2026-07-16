from pydantic import BaseModel
from typing import Optional


class ChatRequest(BaseModel):
    message: str
    chat_id: Optional[str] = None


class FeedbackRequest(BaseModel):
    chat_id: Optional[str] = None
    message_text: str
    rating: str            # "up" or "down"
    reasons: list[str] = []
    comment: Optional[str] = None
