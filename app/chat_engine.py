from pathlib import Path
from dotenv import load_dotenv
from groq import Groq
from app.database import ensure_session_exists, save_message, get_recent_message
from app.memory_store import save_memories, search_relevent_memories
import json
import os


load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

GROQ_MODEL = "llama-3.1-8b-instant"

def build_system_prompt(memories: list[str]) -> str:

    base_prompt = """You are a helpful, friendly AI assistant with persistent memory. 
    You remember details about the user across conversations.
    When you learn something important about the user — a preference, a decision,
    a fact about their life — you naturally incorporate it into your answers.
    Be conversational and concise."""

    if not memories:
        return base_prompt
    
    memory_block = "\n".join(f"- {m}" for m in memories)
    return f"""{base_prompt}

━━━ THINGS YOU REMEMBER ABOUT THIS USER ━━━
{memory_block}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Use these memories naturally in your responses when relevant.
Don't say "According to my memories..." — just use the info naturally."""


def extract_memories_from_message(user_message: str, assistant_reply: str) -> list[dict]:



    extraction_prompt = f"""You are a memory extraction system.
Analyze this conversation exchange and extract ONLY meaningful facts worth remembering long-term.

User said: {user_message}
Assistant replied: {assistant_reply}

Extract facts like:
- User preferences ("User prefers dark mode", "User likes Python over Java")
- Personal facts ("User works at Google", "User is learning Spanish")
- Decisions ("User decided to use PostgreSQL for their project")
- Goals ("User wants to build a REST API by Friday")
- Opinions ("User finds async code confusing")

Rules:
- Return JSON only. No markdown, no backticks.
- Format: {{"memories": [{{"content": "...", "type": "preference|fact|decision|goal|opinion"}}]}}
- Return empty list if nothing worth remembering: {{"memories": []}}
- Maximum 3 memories per exchange. Be selective.
- Do NOT store: greetings, filler words, or things already obvious from context.
"""

    try:
        response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": extraction_prompt}],
            max_tokens=300,
            temperature=0.1 
        )
        raw = response.choices[0].message.content.strip()


        raw = raw.replace("```json", "").replace("```", "").strip()

        parsed = json.loads(raw)
        return parsed.get("memories", [])

    except (json.JSONDecodeError, Exception) as e:
        print(f"[Memory extraction] Failed to parse: {e}")
        return [] 
    
    
def process_chat(session_id: str, user_message: str) -> dict:

    ensure_session_exists(session_id)

    relevent_memories = search_relevent_memories(
        query_text = user_message,
        session_id = session_id,
        n_result = 3
    )

    recent_history = get_recent_message(session_id, limit=10)

    print(f"[History] Loaded {len(recent_history)} recent messages")

    system_prompt = build_system_prompt(relevent_memories)

    messages_for_llm = recent_history + [
        {"role": "user", "content": user_message}
    ]

    response = groq_client.chat.completions.create(
        model = GROQ_MODEL,
        messages = [
            {"role": "system", "content": system_prompt},
            *messages_for_llm
        ],
        max_tokens = 1024,
        temperature = 0.7
    )

    assistant_reply = response.choices[0].message.content

    save_message(session_id, "user", user_message)
    save_message(session_id, "assistant", assistant_reply)

    new_memories = extract_memories_from_message(user_message, assistant_reply)

    for i in new_memories:
        save_memories(
            session_id = session_id,
            memory_text = i["content"],
            memory_type = i.get("type", "general")
        )


    if new_memories:
        print(f"[Memory] Stored {len(new_memories)} new memories")

    
    return{
        "reply": assistant_reply,
        "memories_used": len(relevent_memories),
        "history_used": len(recent_history)
    }
