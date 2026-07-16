from fastapi import APIRouter, HTTPException
from app.services.database import chat_collection, chat_helper 
from bson.objectid import ObjectId
from datetime import datetime
from pydantic import BaseModel

router = APIRouter()

@router.get("/chats")
async def get_all_chats():
    chats = []
    cursor = chat_collection.find({}, {"title": 1, "created_at": 1}).sort("created_at", -1)
    async for chat in cursor:
        chats.append({"id": str(chat["_id"]), "title": chat.get("title", "New Chat")})
    return {"chats": chats}

@router.post("/chats")
async def create_chat():
    new_chat = {
        "title": "New Conversation",
        "messages": [],
        "created_at": datetime.utcnow()
    }
    chat = await chat_collection.insert_one(new_chat)
    created_chat = await chat_collection.find_one({"_id": chat.inserted_id})
    return chat_helper(created_chat)

@router.get("/chats/{chat_id}")
async def get_chat(chat_id: str):
    try:
        chat = await chat_collection.find_one({"_id": ObjectId(chat_id)})
        if chat:
            return chat_helper(chat)
        raise HTTPException(status_code=404, detail="Chat not found")
    except:
        raise HTTPException(status_code=400, detail="Invalid Chat ID format")


class TitleUpdate(BaseModel):
    title: str


@router.patch("/chats/{chat_id}/title")
async def update_chat_title(chat_id: str, payload: TitleUpdate):
    title = payload.title.strip()
    if not title:
        raise HTTPException(status_code=422, detail="Title cannot be empty")
    try:
        result = await chat_collection.update_one(
            {"_id": ObjectId(chat_id)},
            {"$set": {"title": title}},
        )
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid Chat ID format")
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Chat not found")
    return {"id": chat_id, "title": title}


@router.delete("/chats/{chat_id}")
async def delete_chat(chat_id: str):
    try:
        result = await chat_collection.delete_one({"_id": ObjectId(chat_id)})
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid Chat ID format")
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Chat not found")
    return {"id": chat_id, "deleted": True}
