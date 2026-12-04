"""Shared fixtures. Tests use a tiny deterministic embedding so they run offline and fast."""

from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path

import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.config import Settings


class HashEmbeddings(Embeddings):
    """Bag-of-words hashed into a fixed vector: same words -> similar vectors."""

    dim = 256

    def _embed(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        for w in re.findall(r"[a-z0-9]+", text.lower()):
            h = int(hashlib.md5(w.encode()).hexdigest(), 16)
            v[h % self.dim] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


@pytest.fixture
def embeddings() -> HashEmbeddings:
    return HashEmbeddings()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        chroma_dir=tmp_path / "chroma",
        embedding_provider="local",
        llm_provider="extractive",
        score_threshold=0.2,
        llm_score_threshold=0.2,
        suggestion_min_score=0.05,
        top_k=3,
    )


CORPUS = [
    ("exam", "academics", "Students must have at least 75 percent attendance to appear in the end term examination."),
    ("exam", "academics", "Re-evaluation of answer sheets can be requested within seven days of the result."),
    ("hostel", "hostel", "Hostel rooms are triple sharing and air conditioned. The laundry counter opens at 9."),
    ("hostel", "hostel", "The mess serves breakfast, lunch, snacks and dinner every day of the week."),
    ("placement", "placements", "A student who accepts a placement offer is not allowed to sit for further companies."),
    ("refund", "policy", "Fee refund: if a student withdraws before classes start the full fee minus processing charge is refunded."),
]  # fmt: skip


@pytest.fixture
def corpus_docs() -> list[Document]:
    docs = []
    for i, (sid, domain, text) in enumerate(CORPUS):
        docs.append(
            Document(
                page_content=text,
                metadata={
                    "source_id": sid,
                    "title": f"{sid.title()} document",
                    "domain": domain,
                    "url": f"https://example.edu/{sid}.pdf",
                    "page": 1 + i % 2,
                    "chunk_id": f"{sid}:c{i}",
                },
            )
        )
    return docs


@pytest.fixture
def store(settings: Settings, embeddings: HashEmbeddings, corpus_docs: list[Document]):
    from app.store import get_store

    s = get_store(settings, embeddings)
    s.add_documents(corpus_docs, ids=[d.metadata["chunk_id"] for d in corpus_docs])
    return s
