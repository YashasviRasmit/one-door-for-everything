"""The per-question pipeline: guard -> intent -> retrieve -> answer + citations."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

from langchain_core.embeddings import Embeddings

from app.citations import Citation, build_citations, strip_invalid_markers
from app.config import Settings
from app.glossary import expand_query
from app.guard import check_question
from app.intent import IntentClassifier, make_classifier
from app.llm import NOT_FOUND, Answerer, ExtractiveAnswerer, make_answerer
from app.retrieval import Passage, Retriever

log = logging.getLogger(__name__)

NOT_FOUND_MESSAGE = (
    "None of the official documents answers this directly. The closest ones are linked "
    "below; the office that owns the topic can confirm the details."
)
NO_MATCH_MESSAGE = (
    "This doesn't seem to be covered by the official documents I have. Please check with "
    "the relevant university office."
)
MAX_SUGGESTIONS = 3


def suggestions_from(passages: list[Passage], min_score: float) -> list[dict[str, object]]:
    """The best distinct documents among the retrieved passages, most similar first."""
    out: list[dict[str, object]] = []
    seen: set[str] = set()
    for p in sorted(passages, key=lambda p: p.score, reverse=True):
        if p.score < min_score or p.source_id in seen:
            continue
        seen.add(p.source_id)
        out.append(
            {"source_id": p.source_id, "title": p.title, "url": p.url, "page": p.page or None}
        )
    return out[:MAX_SUGGESTIONS]


@dataclass
class AskResult:
    answer: str
    citations: list[Citation]
    intent: str
    latency_ms: int
    status: str  # answered | not_found | refused
    passages: list[Passage] = field(default_factory=list)
    suggestions: list[dict[str, object]] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
            "intent": self.intent,
            "latency_ms": self.latency_ms,
            "status": self.status,
            "suggestions": self.suggestions,
        }


class Assistant:
    def __init__(
        self,
        settings: Settings,
        retriever: Retriever,
        embeddings: Embeddings,
        classifier: IntentClassifier | None = None,
        answerer: Answerer | None = None,
        llm_fallback: bool = True,
    ) -> None:
        self.settings = settings
        self.retriever = retriever
        self.classifier = classifier or make_classifier(settings.classifier, embeddings)
        self.answerer = answerer or make_answerer(settings, embeddings)
        # If the LLM call fails (quota, timeout, outage) the student still gets an answer:
        # the offline extractive answerer quotes the same retrieved passages.
        self.fallback = ExtractiveAnswerer(embeddings) if self.uses_llm and llm_fallback else None

    @property
    def uses_llm(self) -> bool:
        return self.answerer.name != "extractive"

    @property
    def threshold(self) -> float:
        """Similarity below which retrieval counts as a miss (lower when an LLM judges relevance)."""
        s = self.settings
        return s.llm_score_threshold if self.uses_llm else s.score_threshold

    def retrieve(self, question: str, intent: str, use_filter: bool) -> list[Passage]:
        if self.settings.expand_abbreviations:
            question = expand_query(question)
        if self.settings.hybrid_search and not use_filter:
            return self.retriever.hybrid_search(question, k=self.settings.top_k)
        return self.retriever.search(
            question,
            k=self.settings.top_k,
            domain=intent if use_filter else None,
            mode=self.settings.routing_mode,
            boost=self.settings.domain_boost,
        )

    def _rewrite(self, question: str) -> str | None:
        try:
            return self.answerer.rewrite(question)
        except Exception:  # noqa: BLE001 - a failed rewrite only skips the second search
            return None

    def ask(self, question: str, use_filter: bool | None = None) -> AskResult:
        start = time.perf_counter()
        use_filter = self.settings.use_intent_filter if use_filter is None else use_filter

        def done(answer: str, status: str, intent: str, cits=None, passages=None) -> AskResult:
            ms = int((time.perf_counter() - start) * 1000)
            passages = passages or []
            sugg = (
                suggestions_from(passages, self.settings.suggestion_min_score)
                if status == "not_found"
                else []
            )
            if status == "not_found" and not sugg:
                answer = NO_MATCH_MESSAGE
            return AskResult(answer, cits or [], intent, ms, status, passages, sugg)

        guard = check_question(question, self.settings.max_question_chars)
        if not guard.ok:
            return done(guard.message, "refused", "other")

        question = question.strip()
        intent = self.classifier.classify(question)
        passages = self.retrieve(question, intent, use_filter)
        # Hybrid re-ranking may move the best raw similarity down the list; refusal still uses it.
        hybrid = self.settings.hybrid_search and not use_filter
        # With a cross-encoder, its score is the refusal signal: on the dev split it separates
        # answerable from unanswerable questions better than cosine similarity does.
        reranked = bool(passages) and passages[0].rerank_score is not None
        threshold = self.settings.rerank_threshold if reranked else self.threshold
        weak = self.settings.rerank_threshold if reranked else self.settings.score_threshold

        def best_of(ps: list[Passage]) -> float:
            if not ps:
                return float("-inf") if reranked else 0.0
            if reranked:
                return max(p.rerank_score if p.rerank_score is not None else -1e9 for p in ps)
            return max(p.score for p in ps) if hybrid else ps[0].score

        best = best_of(passages)
        # A weak first search often means the student's wording differs from the documents'
        # ("NOC" vs "approved in writing"): ask the LLM to rephrase it and search again.
        if self.settings.query_rewrite and self.uses_llm and best < weak:
            rewritten = self._rewrite(question)
            if rewritten:
                # Same embedder, so raw scores compare: keep whichever search found more.
                extra = self.retrieve(rewritten, intent, use_filter)
                if best_of(extra) > best:
                    passages, best = extra, best_of(extra)
        if not passages or best < threshold:
            return done(NOT_FOUND_MESSAGE, "not_found", intent, passages=passages)

        if self.settings.neighbor_chunks > 0:
            passages = self.retriever.expand(passages, self.settings.neighbor_chunks)
        try:
            raw = self.answerer.answer(question, passages)
        except Exception:
            if self.fallback is None:
                raise
            log.warning("LLM answer failed; using the extractive answerer", exc_info=True)
            raw = self.fallback.answer(question, passages)
        if not raw or NOT_FOUND in raw:
            return done(NOT_FOUND_MESSAGE, "not_found", intent, passages=passages)

        answer = strip_invalid_markers(raw, len(passages))
        return done(answer, "answered", intent, build_citations(answer, passages), passages)
