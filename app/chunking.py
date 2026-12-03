"""Split documents into overlapping chunks, keeping metadata."""

from __future__ import annotations

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

HEADER_SEP = "\n---\n"


def chunk_header(meta: dict[str, object]) -> str:
    page = int(meta.get("page", 0) or 0)
    return f"{meta.get('title', '')}" + (f" (page {page})" if page else "")


def strip_header(text: str) -> str:
    """Remove the title header added by `split_documents` (for display)."""
    head, sep, body = text.partition(HEADER_SEP)
    return body if sep and "\n" not in head else text


def split_documents(docs: list[Document], chunk_size: int, chunk_overlap: int) -> list[Document]:
    """Recursive character split. Each chunk is prefixed with its document title so short or
    generic passages ("He is a retired judge...") still embed close to questions about them."""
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
        chunk.page_content = chunk_header(chunk.metadata) + HEADER_SEP + chunk.page_content
    return chunks
