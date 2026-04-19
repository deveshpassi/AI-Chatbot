import chromadb
from chromadb.utils import embedding_functions
import uuid

chroma_client = chromadb.PersistentClient(path = "./chroma_data")

embedding_fn = embedding_functions.DefaultEmbeddingFunction()

memory_collection = chroma_client.get_or_create_collection(
    name = "chat_memories",
    embedding_function = embedding_fn,
    metadata = {"hnsw:space": "cosine"}
)

def save_memories(session_id: str, memory_text: str, memory_type: str = "general"):

    memory_id = str(uuid.uuid4)

    memory_collection.add(
        ids = [memory_id],
        documents = [memory_text],
        metadatas=[{
            "session_id": session_id,
            "type": memory_type
        }]
    )

def search_relevent_memories(query_text: str, session_id: str, n_result: int = 3) -> list[str]:
    
    total_memories = memory_collection.count()

    if total_memories == 0:
        return []
    
    actual_n = min(n_result, total_memories)

    results = memory_collection.query(
        query_texts = [query_text],
        n_results = actual_n
    )

    documents = results["documents"][0]
    distances = results["distances"][0]

    relevant = [
        doc for doc, dist in zip(documents, distances)
        if dist < 0.7
    ]
    return relevant


def get_all_memories(session_id: str) -> list[dict]:

    results = memory_collection.get(
        where={"session_id": session_id}
    )
    return [
        {"id": id_, "content": doc, "metadata": meta}
        for id_, doc, meta in zip(
            results["ids"], results["documents"], results["metadatas"]
        )
    ]

def delete_memory(memory_id: str):
    memory_collection.delete(ids = memory_id)