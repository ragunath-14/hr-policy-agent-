"""
Reindex all existing policy PDFs into ChromaDB with cosine distance space.
Run this after changing hnsw:space to cosine in vector_store.py.
"""
import asyncio
import os
import sys
import shutil
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "../chroma_db")
POLICIES_DIR = os.getenv("POLICIES_DIR", "../policies")


async def main():
    chroma_path = Path(CHROMA_PERSIST_DIR)

    # 1. Delete old Chroma DB
    if chroma_path.exists():
        shutil.rmtree(chroma_path)
        print(f"[Reindex] Deleted old ChromaDB at {chroma_path}")

    # 2. Import after env is loaded
    from db.database import init_db, save_document, get_documents
    from ingest.document_loader import load_and_split
    from services.vector_store import get_vector_store, EMBED_BATCH_SIZE

    # 3. Init DB (creates tables, seeds admin user)
    await init_db()
    print("[Reindex] Database initialized.")

    # 4. Find all PDF/DOCX files in policies dir
    policies_path = Path(POLICIES_DIR)
    if not policies_path.exists():
        print(f"[Reindex] Policies directory not found: {policies_path}")
        return

    policy_files = list(policies_path.glob("*.pdf")) + list(policies_path.glob("*.docx")) + list(policies_path.glob("*.txt"))
    if not policy_files:
        print("[Reindex] No policy files found to index.")
        return

    print(f"[Reindex] Found {len(policy_files)} policy file(s) to index.")

    # 5. Check existing DB records so we can preserve doc_id <-> filename mapping
    existing_docs = await get_documents()
    # Map filename stem (UUID) -> metadata
    filename_to_meta = {d["id"]: d for d in existing_docs}

    vector_store = get_vector_store()

    for policy_path in policy_files:
        doc_id = policy_path.stem  # UUID part of filename
        meta = filename_to_meta.get(doc_id)
        original_filename = meta["filename"] if meta else policy_path.name

        print(f"\n[Reindex] Indexing: {original_filename} (id: {doc_id})")

        chunks = load_and_split(str(policy_path), original_filename)
        total = len(chunks)
        if total == 0:
            print(f"[Reindex]   WARNING: No chunks extracted from {original_filename}")
            continue

        for doc in chunks:
            doc.metadata["doc_id"] = doc_id

        # Embed in batches
        done = 0
        for start in range(0, total, EMBED_BATCH_SIZE):
            batch = chunks[start:start + EMBED_BATCH_SIZE]
            ids = [f"{doc_id}_{start + i}" for i in range(len(batch))]
            vector_store.add_documents(documents=batch, ids=ids)
            done = min(start + len(batch), total)
            print(f"[Reindex]   Embedded {done}/{total} chunks...", end="\r")

        print(f"[Reindex]   Done! {total} chunks indexed.          ")

        # Save/update DB record
        file_size_kb = policy_path.stat().st_size / 1024
        category = meta.get("category", "General") if meta else "General"
        department = meta.get("department", "All") if meta else "All"
        await save_document(doc_id, original_filename, total, file_size_kb, category, department)
        print(f"[Reindex]   Saved metadata for '{original_filename}'.")

    total_chunks = vector_store._collection.count()
    print(f"\n[Reindex] Complete! Total chunks in store: {total_chunks}")


if __name__ == "__main__":
    asyncio.run(main())
