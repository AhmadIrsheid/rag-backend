import motor.motor_asyncio
import os

# Defaults to the local database
MONGO_DETAILS = os.getenv("MONGO_URI", "mongodb://localhost:27017")

client = motor.motor_asyncio.AsyncIOMotorClient(MONGO_DETAILS)
database = client.rag_database
chat_collection = database.get_collection("chats")

# Collection for storing user feedback (thumbs up/down)
feedback_collection = database.get_collection("feedback")


# Helper to convert MongoDB _id (ObjectId) to a plain string React understands
def chat_helper(chat) -> dict:
    return {
        "id": str(chat["_id"]),
        "title": chat.get("title", "New Chat"),
        "messages": chat.get("messages", []),
        "created_at": chat.get("created_at"),
    }
