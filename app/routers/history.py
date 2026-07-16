from fastapi import APIRouter, HTTPException
from app.services.database import chat_collection, chat_helper 
from bson.objectid import ObjectId
from datetime import datetime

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