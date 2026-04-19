from fastapi import FastAPI, HTTPException
from app.schemas import ChatResponse, ChatRequest
from app.database import init_db, get_recent_message
from app.memory_store import get_all_memories, delete_memory
from app.chat_engine import process_chat

app = FastAPI(
    title="Memory-Augmented AI Chatbot",
    description="A chatbot that remembers user preferences using ChromaDB + PostgreSQL",
)

@app.on_event("startup")
def startup():

    init_db()
    print("[App] Startup complete, Ready to chat")

@app.post("/chat", response_model = ChatResponse)
def chat(requset: ChatRequest):

    if not requset.user_message.strip():
        raise HTTPException(status_code = 400, detail = "user_message cannot be empty")
    
    result = process_chat(
        session_id = requset.session_id,
        user_message = requset.user_message 
    )

    return ChatResponse(
        session_id = requset.session_id,
        reply = result["reply"],
        memories_used = result["memories_used"],
        history_used = result["history_used"]
    )

@app.get("/memories/{session_id}")
def list_memories(session_id: str):

    memories = get_all_memories(session_id)

    return {
        "session_id": session_id,
        "total": len(memories),
        "memories": memories
    }

@app.delete("/memories/{memory_id}")
def remove_memory(memory_id: str):

    delete_memory(memory_id)

    return {"deleted": memory_id}


@app.get("/history/{session_id}")
def get_history(session_id: str, limit: int = 20):

    messages = get_recent_message(session_id, limit=limit)
    return {
        "session_id": session_id,
        "total": len(messages),
        "messages": messages
    }
