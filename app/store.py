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
from app.retrieval import Reranker

# Telemetry is off (anonymized_telemetry=False), but chromadb still logs "Failed to send telemetry
# event" because of a posthog version mismatch. Silence that harmless noise.
logging.getLogger("chromadb.telemetry.product.posthog").setLevel(logging.CRITICAL)


class QueryPrefixed(Embeddings):
    """Adds the instruction some retrieval models (BGE, E5) expect in front of search queries."""

    def __init__(self, inner: Embeddings, prefix: str) -> None:
        self.inner = inner
        self.prefix = prefix

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.inner.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self.inner.embed_query(self.prefix + text)


@lru_cache(maxsize=4)
def _local_embeddings(model: str, query_prefix: str = "") -> Embeddings:
    from langchain_huggingface import HuggingFaceEmbeddings

    emb = HuggingFaceEmbeddings(model_name=model, encode_kwargs={"normalize_embeddings": True})
    return QueryPrefixed(emb, query_prefix) if query_prefix else emb


@lru_cache(maxsize=2)
def _cross_encoder(model: str):  # noqa: ANN202 - sentence_transformers is imported lazily
    from sentence_transformers import CrossEncoder

    return CrossEncoder(model, max_length=512)


def get_reranker(settings: Settings) -> Reranker | None:
    """A local cross-encoder scoring (question, passage) pairs, or None when switched off."""
    if not settings.reranker_model:
        return None
    model = _cross_encoder(settings.reranker_model)

    def score(question: str, texts: list[str]) -> list[float]:
        if not texts:
            return []
        return [float(x) for x in model.predict([(question, t) for t in texts])]

    return score


def get_embeddings(settings: Settings) -> Embeddings:
    if settings.resolved_embedding_provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(model=settings.openai_embedding_model, api_key=settings.openai_key)
    return _local_embeddings(settings.local_embedding_model, settings.query_prefix)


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
