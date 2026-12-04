"""The per-question pipeline: guard -> intent -> retrieve -> answer + citations."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from langchain_core.embeddings import Embeddings

from app.citations import Citation, build_citations, strip_invalid_markers
from app.config import Settings
from app.guard import check_question
from app.intent import IntentClassifier, make_classifier
from app.llm import NOT_FOUND, Answerer, make_answerer
from app.retrieval import Passage, Retriever

NOT_FOUND_MESSAGE = (
    "I couldn't find this in the official documents. Please check with the relevant "
    "university office, or try rephrasing your question."
)


@dataclass
class AskResult:
    answer: str
    citations: list[Citation]
    intent: str
    latency_ms: int
    status: str  # answered | not_found | refused
    passages: list[Passage] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
            "intent": self.intent,
            "latency_ms": self.latency_ms,
            "status": self.status,
        }


class Assistant:
    def __init__(
        self,
        settings: Settings,
        retriever: Retriever,
        embeddings: Embeddings,
        classifier: IntentClassifier | None = None,
        answerer: Answerer | None = None,
    ) -> None:
        self.settings = settings
        self.retriever = retriever
        self.classifier = classifier or make_classifier(settings.classifier, embeddings)
        self.answerer = answerer or make_answerer(settings, embeddings)

    def retrieve(self, question: str, intent: str, use_filter: bool) -> list[Passage]:
        if self.settings.hybrid_search and not use_filter:
            return self.retriever.hybrid_search(question, k=self.settings.top_k)
        return self.retriever.search(
            question,
            k=self.settings.top_k,
            domain=intent if use_filter else None,
            mode=self.settings.routing_mode,
            boost=self.settings.domain_boost,
        )

    def ask(self, question: str, use_filter: bool | None = None) -> AskResult:
        start = time.perf_counter()
        use_filter = self.settings.use_intent_filter if use_filter is None else use_filter

        def done(answer: str, status: str, intent: str, cits=None, passages=None) -> AskResult:
            ms = int((time.perf_counter() - start) * 1000)
            return AskResult(answer, cits or [], intent, ms, status, passages or [])

        guard = check_question(question, self.settings.max_question_chars)
        if not guard.ok:
            return done(guard.message, "refused", "other")

        question = question.strip()
        intent = self.classifier.classify(question)
        passages = self.retrieve(question, intent, use_filter)
        # Hybrid re-ranking may move the best raw similarity down the list; refusal still uses it.
        hybrid = self.settings.hybrid_search and not use_filter
        best = (max(p.score for p in passages) if hybrid else passages[0].score) if passages else 0
        if not passages or best < self.settings.score_threshold:
            return done(NOT_FOUND_MESSAGE, "not_found", intent, passages=passages)

        if self.settings.neighbor_chunks > 0:
            passages = self.retriever.expand(passages, self.settings.neighbor_chunks)
        raw = self.answerer.answer(question, passages)
        if not raw or NOT_FOUND in raw:
            return done(NOT_FOUND_MESSAGE, "not_found", intent, passages=passages)

        answer = strip_invalid_markers(raw, len(passages))
        return done(answer, "answered", intent, build_citations(answer, passages), passages)
