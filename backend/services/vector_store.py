import os
import asyncio
import threading
from typing import List, Optional, Callable
from langchain_chroma import Chroma  # pyrefly: ignore [missing-import]
from langchain_core.documents import Document
from .embeddings import get_embeddings

CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "../chroma_db")
COLLECTION_NAME = "hr_policies"
EMBED_BATCH_SIZE = int(os.getenv("EMBED_BATCH_SIZE", "20"))

# ── Singleton vector store ──────────────────────────────────────
_vector_store: Optional[Chroma] = None
_vs_lock = threading.Lock()


def get_vector_store() -> Chroma:
    """Get or create the ChromaDB vector store (singleton, thread-safe)."""
    global _vector_store
    if _vector_store is None:
        with _vs_lock:
            if _vector_store is None:
                _vector_store = Chroma(
                    collection_name=COLLECTION_NAME,
                    embedding_function=get_embeddings(),  # pyrefly: ignore
                    persist_directory=CHROMA_PERSIST_DIR,
                    collection_metadata={"hnsw:space": "cosine"},
                )
    return _vector_store


def reset_vector_store():
    """Reset the cached vector store (call after reindexing or model change)."""
    global _vector_store
    with _vs_lock:
        _vector_store = None


def add_documents(
    documents: List[Document],
    doc_id: str,
    on_progress: Optional[Callable[[int, int], None]] = None,
) -> int:
    """Add document chunks in batches; optional on_progress(done, total) callback."""
    for doc in documents:
        doc.metadata["doc_id"] = doc_id

    vector_store = get_vector_store()
    total = len(documents)
    if total == 0:
        return 0

    for start in range(0, total, EMBED_BATCH_SIZE):
        batch = documents[start:start + EMBED_BATCH_SIZE]
        ids = [f"{doc_id}_{start + i}" for i in range(len(batch))]
        vector_store.add_documents(documents=batch, ids=ids)
        if on_progress:
            on_progress(min(start + len(batch), total), total)

    return total


def delete_documents(doc_id: str):
    """Delete all chunks belonging to a document."""
    vector_store = get_vector_store()
    results = vector_store.get(where={"doc_id": doc_id})
    if results and results["ids"]:
        vector_store.delete(ids=results["ids"])


def similarity_search(
    query: str,
    k: int = 8,  # increased from 4 → retrieve more candidate chunks
    score_threshold: float = 0.30,  # lowered from 0.45 → cast wider net, LLM handles noise
    filter_where: dict = None,
) -> List[Document]:
    """Search for relevant chunks, filtering by score and optional metadata."""
    vector_store = get_vector_store()
    results = vector_store.similarity_search_with_relevance_scores(
        query, k=k, filter=filter_where
    )

    docs = []
    for doc, score in results:
        if score >= score_threshold:
            doc.metadata["score"] = round(score, 4)
            docs.append(doc)
    # Sort by score descending so highest relevance chunks come first
    docs.sort(key=lambda d: d.metadata.get("score", 0), reverse=True)
    return docs


async def async_similarity_search(
    query: str,
    k: int = 8,  # increased from 4 → retrieve more candidate chunks
    score_threshold: float = 0.30,  # lowered from 0.45 → cast wider net
    filter_where: dict = None,
) -> List[Document]:
    """Async wrapper — runs similarity_search in a thread executor."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        lambda: similarity_search(query, k=k, score_threshold=score_threshold, filter_where=filter_where),
    )


def get_collection_count() -> int:
    """Get total number of chunks in the store."""
    vector_store = get_vector_store()
    return vector_store._collection.count()
