"""Quick DB + vector store check."""
import asyncio, sys, os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

async def main():
    from db.database import init_db, get_documents
    from services.vector_store import get_vector_store

    await init_db()

    docs = await get_documents()
    print(f"Documents in DB: {len(docs)}")
    for d in docs:
        print(f"  - {d['filename']} | chunks={d['chunks_count']} | id={d['id']}")

    vs = get_vector_store()
    count = vs._collection.count()
    print(f"\nChromaDB vector chunks: {count}")

if __name__ == "__main__":
    asyncio.run(main())
