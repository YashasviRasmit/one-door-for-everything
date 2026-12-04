"""Embeddings + persistent ChromaDB vector store."""

from __future__ import annotations

import logging
import re
from functools import lru_cache

import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.config import Settings

# Telemetry is off (anonymized_telemetry=False), but chromadb still logs "Failed to send telemetry
# event" because of a posthog version mismatch. Silence that harmless noise.
logging.getLogger("chromadb.telemetry.product.posthog").setLevel(logging.CRITICAL)


@lru_cache(maxsize=4)
def _local_embeddings(model: str) -> Embeddings:
    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(model_name=model, encode_kwargs={"normalize_embeddings": True})


def get_embeddings(settings: Settings) -> Embeddings:
    if settings.resolved_embedding_provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(model=settings.openai_embedding_model, api_key=settings.openai_key)
    return _local_embeddings(settings.local_embedding_model)


def collection_name(settings: Settings) -> str:
    """One collection per embedding model, so switching models never mixes vector sizes."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", settings.embedding_model_name.split("/")[-1]).strip("-")
    return f"{settings.collection}-{slug}".lower()[:60]


def get_store(settings: Settings, embeddings: Embeddings | None = None) -> Chroma:
    return Chroma(
        collection_name=collection_name(settings),
        embedding_function=embeddings or get_embeddings(settings),
        persist_directory=str(settings.chroma_dir),
        client_settings=chromadb.config.Settings(
            anonymized_telemetry=False,
            is_persistent=True,
            persist_directory=str(settings.chroma_dir),
        ),
        collection_metadata={"hnsw:space": "cosine"},
    )


def rebuild(settings: Settings, chunks: list[Document]) -> Chroma:
    store = get_store(settings)
    store.reset_collection()
    ids = [c.metadata["chunk_id"] for c in chunks]
    batch = 256
    for i in range(0, len(chunks), batch):
        store.add_documents(chunks[i : i + batch], ids=ids[i : i + batch])
    return store
