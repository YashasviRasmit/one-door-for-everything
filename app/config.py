"""Runtime configuration, read from environment variables / `.env`."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]

DOMAINS: tuple[str, ...] = ("academics", "hostel", "placements", "policy")
INTENTS: tuple[str, ...] = (*DOMAINS, "other")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    # Paths
    data_dir: Path = ROOT / "data"
    manifest_path: Path = ROOT / "data" / "sources.yaml"
    chroma_dir: Path = ROOT / ".chroma"
    collection: str = "bennett_docs"

    # Embeddings: "auto" -> OpenAI if OPENAI_API_KEY is set, else local sentence-transformers
    embedding_provider: Literal["auto", "openai", "local"] = "auto"
    openai_embedding_model: str = "text-embedding-3-small"
    # BGE-small replaced all-MiniLM-L6-v2 (Dec 2026). Dev split, hybrid, extractive, 143 docs:
    # hit@4 92.7% -> 96.4%, MRR 0.874 -> 0.897; with the reranker below: 98.2% and 0.929.
    local_embedding_model: str = "BAAI/bge-small-en-v1.5"
    # Instruction put in front of search queries (BGE/E5 models are trained with one).
    query_prefix: str = "Represent this sentence for searching relevant passages: "
    # Local cross-encoder that re-orders the hybrid candidates; empty = off.
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    # With a reranker, refuse when the best cross-encoder score is below this. Chosen on the dev
    # split: midway between the lowest answerable (-0.82) and the next unanswerable (-3.75) score.
    rerank_threshold: float = -2.0

    # LLM: "auto" -> openai if key, else gemini if key, else the extractive (no-LLM) fallback
    llm_provider: Literal["auto", "openai", "gemini", "extractive"] = "auto"
    llm_model: str = ""  # empty -> provider default
    llm_temperature: float = 0.0

    openai_api_key: str = ""
    google_api_key: str = Field(
        "", validation_alias=AliasChoices("GOOGLE_API_KEY", "GEMINI_API_KEY")
    )

    # Chunking
    chunk_size: int = 700
    chunk_overlap: int = 120

    # Retrieval
    top_k: int = 4
    # Tuned on the dev split only (python -m eval.run --tune); see README "Design decisions".
    # Top cosine similarity below this -> "not found". Used only with the reranker off; for
    # BGE-small, 0.62 keeps every answerable dev question (it was 0.48 for MiniLM).
    score_threshold: float = 0.62
    # Gate for the LLM path when the reranker is off (the LLM can still decline on its own).
    llm_score_threshold: float = 0.62
    classifier: Literal["keyword", "embedding"] = "keyword"
    # Routing on/off. Off by default: on the dev split every routing variant lowered retrieval
    # quality slightly (eval/results-*.json). The intent is still predicted and shown in the UI.
    use_intent_filter: bool = False
    routing_mode: Literal["hard", "soft"] = "soft"
    domain_boost: float = 0.02  # soft routing: similarity bonus for the predicted domain
    # Append the next N chunks of the same document to each retrieved passage before answering,
    # so a clause cut at a chunk boundary (or a bare heading chunk) reaches the writer whole.
    # Re-rank the top 20 vector candidates with BM25 (RRF, k=60; see app/retrieval.py).
    # Chosen on the dev split, Gemini: citation correctness 85.2% -> 88.9%.
    hybrid_search: bool = True
    # Append the official wording of student shorthand (NOC, HOD, CGPA...) to the search query.
    expand_abbreviations: bool = True
    # With an LLM: when the first search is weak, rephrase the question and search again.
    query_rewrite: bool = True
    # On a miss, documents at least this similar are offered as "closest official documents".
    suggestion_min_score: float = 0.30
    neighbor_chunks: int = 1  # dev split, Gemini: 45 -> 48 of 53 answerable answered

    # API
    max_question_chars: int = 500
    rate_limit: str = "20/minute"
    cors_origins: str = "http://localhost:5173"

    @property
    def resolved_embedding_provider(self) -> str:
        if self.embedding_provider != "auto":
            return self.embedding_provider
        return "openai" if self.openai_key else "local"

    @property
    def resolved_llm_provider(self) -> str:
        if self.llm_provider != "auto":
            return self.llm_provider
        if self.openai_key:
            return "openai"
        if self.google_key:
            return "gemini"
        return "extractive"

    @property
    def embedding_model_name(self) -> str:
        if self.resolved_embedding_provider == "openai":
            return self.openai_embedding_model
        return self.local_embedding_model

    @property
    def llm_model_name(self) -> str:
        if self.llm_model:
            return self.llm_model
        return {
            "openai": "gpt-4o-mini",
            "gemini": "gemini-3.5-flash-lite",
            "extractive": "extractive (no LLM)",
        }[self.resolved_llm_provider]

    @property
    def openai_key(self) -> str:
        return self.openai_api_key or os.environ.get("OPENAI_API_KEY", "")

    @property
    def google_key(self) -> str:
        return (
            self.google_api_key
            or os.environ.get("GOOGLE_API_KEY", "")
            or os.environ.get("GEMINI_API_KEY", "")
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
