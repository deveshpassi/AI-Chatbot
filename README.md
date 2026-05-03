# 🧠 Memory-Augmented AI Chatbot

A production-patterned FastAPI backend that gives an LLM **persistent, intelligent memory** across conversations. Instead of starting fresh every session, it dynamically retrieves relevant past context — preferences, decisions, goals — and injects them into every prompt.

Built with **FastAPI · ChromaDB · PostgreSQL · Groq (llama-3.1-8b-instant) · SQLAlchemy**.

---

## What makes this different from a basic chatbot?

Most chatbot implementations are stateless — every conversation starts from zero. This system solves two distinct memory problems simultaneously:

| Problem | Solution |
|---|---|
| **Short-term coherence** — maintain flow within a conversation | PostgreSQL stores the last N messages in order |
| **Long-term recall** — remember facts across sessions, weeks apart | ChromaDB finds semantically relevant past memories |

Example: you say *"I prefer Python over Java"* in session 1. Come back in session 10 and ask *"what language should I use for my new API?"* — the bot retrieves that memory via semantic search and answers Python, without you repeating yourself.

---

## Architecture

```
POST /chat
    │
    ├─► PostgreSQL      → ensure session exists
    ├─► ChromaDB        → semantic search: "what do I know relevant to this message?"
    ├─► PostgreSQL      → fetch last 10 messages (short-term history)
    │
    ├─► Prompt assembly → system prompt built dynamically with injected memories
    ├─► Groq API #1     → generate assistant reply  (llama-3.1-8b-instant)
    │
    ├─► PostgreSQL      → save user message + assistant reply
    ├─► Groq API #2     → extract new memories from the exchange (temperature=0.1)
    └─► ChromaDB        → embed and store extracted memories
```

### Two-database design

**PostgreSQL** answers: *"what was said recently, in order?"*
Ordered, structured, deterministic. Used for conversational coherence.

**ChromaDB** answers: *"what have we ever discussed that's relevant right now?"*
Semantic similarity search using 384-dimensional embeddings. Used for cross-session recall regardless of when something was said or how it was phrased.

---

## Tech stack

| Layer | Technology | Purpose |
|---|---|---|
| API | FastAPI + Pydantic | Request validation, routing |
| LLM | Groq — llama-3.1-8b-instant | Reply generation + memory extraction |
| Vector DB | ChromaDB (persistent) | Long-term semantic memory |
| Relational DB | PostgreSQL | Short-term ordered chat history |
| ORM/DB layer | SQLAlchemy Core | Connection pooling, parameterised queries |
| Embedding model | all-MiniLM-L6-v2 | Local sentence embeddings (no API key needed) |

---

## Project structure

```
memory-chatbot/
├── main.py           # FastAPI app — routes and startup event
├── chat_engine.py    # Orchestration pipeline — the core logic
├── memory_store.py   # ChromaDB operations — semantic memory layer
├── database.py       # PostgreSQL operations — structured history layer
├── models.py         # Pydantic schemas — ChatRequest, ChatResponse
├── requirements.txt
└── .env.example
```

### File responsibilities

- **`models.py`** — defines what comes in (`session_id` + `user_message`) and what goes out (`reply` + `memories_used` + `history_used`)
- **`database.py`** — SQLAlchemy Core engine with connection pool (`pool_size=5`), two tables (`sessions`, `messages`), four operations
- **`memory_store.py`** — ChromaDB client, `chat_memories` collection, cosine similarity search with a distance threshold of 0.7
- **`chat_engine.py`** — the 7-step pipeline: retrieve → assemble → generate → save → extract → store
- **`main.py`** — FastAPI routes, startup `init_db()`, debug endpoints

---

## Getting started

### Prerequisites

- Python 3.10+
- PostgreSQL running locally
- A [Groq API key](https://console.groq.com) (free tier available)

### Installation

```bash
git clone https://github.com/your-username/memory-chatbot.git
cd memory-chatbot

pip install -r requirements.txt
```

### Configuration

```bash
cp .env.example .env
```

Edit `.env`:

```env
GROQ_API_KEY=your_groq_api_key_here
DATABASE_URL=postgresql://postgres:password@localhost:5432/memory_chatbot
```

### Database setup

```bash
createdb memory_chatbot
```

Tables are created automatically on first startup via `metadata.create_all()`.

### Run

```bash
uvicorn main:app --reload
```

Open **`http://localhost:8000/docs`** for the interactive Swagger UI.

---

## API reference

### `POST /chat`

The main endpoint. Runs the full memory pipeline.

```json
// Request
{
  "session_id": "user-123",
  "user_message": "I really prefer Python over Java for backend work"
}

// Response
{
  "session_id": "user-123",
  "reply": "That makes sense! Python's ecosystem for backend...",
  "memories_used": 0,
  "history_used": 0
}
```

`memories_used` and `history_used` are your debug indicators — they show exactly how much context was injected into that prompt.

### `GET /memories/{session_id}`

Inspect everything stored in ChromaDB for a session. Shows memory content, type metadata, and ChromaDB IDs.

### `DELETE /memories/{memory_id}`

Delete a specific memory by its ChromaDB UUID. Useful if an incorrect fact was extracted.

### `GET /history/{session_id}`

View the raw PostgreSQL chat history — every message in chronological order as stored.

### `GET /health`

```json
{ "status": "ok", "message": "Memory chatbot is running" }
```

---

## How memory works

### Storage

After every exchange, a second Groq call extracts memorable facts from the conversation. The extraction uses `temperature=0.1` for deterministic output and caps at 3 memories per exchange to prevent noise accumulation.

Memories are typed on extraction:

| Type | Example |
|---|---|
| `preference` | "User prefers Python over Java for backend work" |
| `fact` | "User has 2 years of backend engineering experience" |
| `decision` | "User chose FastAPI over Django for their project" |
| `goal` | "User wants to finish their REST API by Friday" |
| `opinion` | "User finds async code confusing" |

### Retrieval

On every chat request, the user's message is used as a semantic query against ChromaDB. The local `all-MiniLM-L6-v2` model converts it to a 384-dimensional vector, HNSW graph search finds the top-3 nearest stored memories, and anything with cosine distance ≥ 0.7 is filtered out as insufficiently relevant.

### Injection

Retrieved memories are injected into the system prompt — not the message array — so the LLM treats them as persistent user context rather than a passing instruction. The prompt instructs the model to use memories naturally without revealing the mechanism.

---

## Testing memory end-to-end

```bash
# 1. Teach the bot a preference
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "dev-123", "user_message": "I really prefer Python over Java"}'

# 2. Ask something that requires that knowledge (new turn, no mention of Python)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "dev-123", "user_message": "What language should I use for my new API?"}'
# → Bot recommends Python. memories_used will be > 0.

# 3. Inspect what was stored
curl http://localhost:8000/memories/dev-123
```

---

## Key concepts

### ChromaDB and vector search

ChromaDB converts text into embeddings — lists of 384 numbers representing meaning. Semantically similar sentences produce similar number-lists. This allows search by *meaning* rather than keywords: *"what food does the user like?"* finds *"user loves pizza"* with zero matching words.

The embedding model (`all-MiniLM-L6-v2`) downloads once from HuggingFace on first run (~80MB) and runs locally on CPU. No API key required. Data persists in `./chroma_data/` across restarts.

### Simplified Model Context Protocol (MCP)

Instead of a static system prompt, the context sent to the LLM is assembled dynamically on every request based on what's relevant to *this specific message*. Different user message → different memories retrieved → different system prompt. The model always has exactly the context it needs, nothing more.

### SQLAlchemy Core (not ORM)

The database layer uses SQLAlchemy Core — raw SQL via `text()` with named parameters, wrapped in a connection pool. No ORM models, no sessions, no relationship loading. The pool (`pool_size=5, pool_pre_ping=True`) reuses connections across requests, eliminating the TCP handshake overhead of opening a new connection per query.

---

## Known limitations and future improvements

This project is built for clarity and learning. Production deployment would require:

- **Authentication** — JWT middleware binding `session_id` to an authenticated user; currently all endpoints are public
- **Background extraction** — the memory extraction Groq call doesn't affect the user's reply; it should run as a `BackgroundTask` to reduce user-facing latency by 30–50%
- **Memory deduplication** — no check for near-duplicate memories at ingestion; "User prefers Python" stored 10 times across sessions pollutes retrieval. Fix: query for distance < 0.15 before inserting, call `update()` instead of `add()` if found
- **Token-aware history** — `limit=10` is a message count cap, not a token cap; long messages can overflow the context window. Fix: use `tiktoken` to count tokens and trim from oldest message backward
- **Memory timestamps + recency scoring** — stale memories from 6 months ago can outrank recent context. Fix: store `created_at` in ChromaDB metadata and penalise old memories in retrieval scoring
- **Horizontal scaling** — `PersistentClient` stores ChromaDB state in the local process; cannot be shared across multiple server instances. Fix: migrate to `pgvector` (PostgreSQL extension) or a managed vector DB (Qdrant, Pinecone)
- **Prompt injection protection** — extracted memories are injected into system prompts without sanitisation; a malicious user could craft a memory that contains instructions. Fix: filter extracted content for instruction-like patterns before storage

---
