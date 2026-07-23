"""One-time sync: register existing ChromaDB/policy files in PostgreSQL."""
import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.database import save_document, init_db

POLICIES_DIR = Path(os.getenv("POLICIES_DIR", "../policies"))
CHROMA_DB = Path("../chroma_db/chroma.sqlite3")

# Known from existing Chroma index + policies folder
DOC_ID = "baf95cb4-63d8-42db-bd66-a333a9adc6d7"
FILENAME = "Master - SBM Policies.pdf"
CHUNKS = 77


async def main():
    await init_db()

    pdf_path = POLICIES_DIR / f"{DOC_ID}.pdf"
    if not pdf_path.exists():
        raise SystemExit(f"Policy file not found: {pdf_path}")

    file_size_kb = pdf_path.stat().st_size / 1024
    await save_document(DOC_ID, FILENAME, CHUNKS, file_size_kb)
    print(f"Synced '{FILENAME}' -> PostgreSQL ({CHUNKS} chunks, {file_size_kb:.0f} KB)")


if __name__ == "__main__":
    asyncio.run(main())
