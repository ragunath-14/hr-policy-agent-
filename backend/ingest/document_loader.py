import os
from pathlib import Path
from typing import List
from langchain_core.documents import Document
from langchain_community.document_loaders import PyPDFLoader, Docx2txtLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter


# Increased chunk size: 800 chars captures more complete policy sections per chunk.
# Higher overlap: 150 chars reduces context loss at chunk boundaries.
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""],
)


def load_and_split(file_path: str, filename: str,
                   category: str = "General",
                   department: str = "All") -> List[Document]:
    """Load a document file and split into chunks with metadata.

    Args:
        file_path:   Absolute path to the file on disk.
        filename:    Original uploaded filename (stored as metadata).
        category:    Policy category tag (e.g. 'Leave', 'Payroll').
        department:  Target department tag (e.g. 'Engineering', 'All').
    """
    ext = Path(file_path).suffix.lower()

    if ext == ".pdf":
        loader = PyPDFLoader(file_path)
    elif ext in (".docx", ".doc"):
        loader = Docx2txtLoader(file_path)
    elif ext == ".txt":
        loader = TextLoader(file_path, encoding="utf-8")
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    raw_docs = loader.load()

    # Stamp source metadata onto every raw page/section
    for doc in raw_docs:
        doc.metadata["source"] = filename
        doc.metadata["category"] = category
        doc.metadata["department"] = department
        if "page" not in doc.metadata:
            doc.metadata["page"] = 0

    chunks = text_splitter.split_documents(raw_docs)
    return chunks
