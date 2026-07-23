import os
from functools import lru_cache
# pyrefly: ignore [missing-import]
from langchain_community.embeddings import HuggingFaceEmbeddings

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-mpnet-base-v2")


@lru_cache(maxsize=1)
def get_embeddings():
    """Load and cache the Sentence Transformer embedding model."""
    print(f"[Embeddings] Loading model: {EMBEDDING_MODEL}")
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
