"""Split documents into overlapping chunks, keeping metadata."""

from __future__ import annotations

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def split_documents(docs: list[Document], chunk_size: int, chunk_overlap: int) -> list[Document]:
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", "; ", ", ", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    counters: dict[tuple[str, int], int] = {}
    for chunk in chunks:
        key = (chunk.metadata["source_id"], int(chunk.metadata.get("page", 0)))
        n = counters.get(key, 0)
        counters[key] = n + 1
        chunk.metadata["chunk_id"] = f"{key[0]}:p{key[1]}:c{n}"
    return chunks
