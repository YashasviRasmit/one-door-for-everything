"""Intent classifiers: map a question to academics | hostel | placements | policy | other.

Two implementations share one interface so they can be compared in the evaluation:

* KeywordClassifier   - weighted keyword rules, no model, ~0 ms.
* EmbeddingClassifier - k-nearest seed questions from a small hand-written set
                        (app/intent_seeds.py), embedded with the same model as the index.

Neither was fitted on the evaluation questions (see eval/README.md).
"""

from __future__ import annotations

import math
import re
from typing import Protocol

from langchain_core.embeddings import Embeddings

from app.config import DOMAINS
from app.intent_seeds import SEEDS


class IntentClassifier(Protocol):
    name: str

    def classify(self, question: str) -> str: ...


# keyword -> weight. Multi-word phrases are matched as phrases.
KEYWORDS: dict[str, dict[str, float]] = {
    "academics": {
        "attendance": 2, "exam": 2, "examination": 2, "re-evaluation": 3, "revaluation": 3,
        "grade": 2, "grading": 2, "cgpa": 3, "sgpa": 3, "gpa": 2, "credit": 2, "credits": 2,
        "semester": 1, "course": 1, "courses": 1, "elective": 2, "backlog": 3, "supplementary": 2,
        "makeup": 2, "make-up": 2, "end term": 2, "mid term": 2, "mid-term": 2, "date sheet": 3,
        "degree": 1, "lateral entry": 3, "transfer of credits": 3, "programme": 1, "program": 1,
        "unfair means": 3, "cheating": 2, "answer sheet": 2, "admit card": 2, "debarred": 2,
        "library": 2, "books": 1, "thesis": 2, "phd": 2, "academic": 2, "scribe": 2,
        "hall ticket": 2, "result": 1, "marks": 2, "detention": 2, "convocation": 2,
    },
    "hostel": {
        "hostel": 3, "hostels": 3, "room": 2, "rooms": 2, "roommate": 3, "warden": 3, "mess": 3,
        "food": 2, "dining": 2, "laundry": 3, "wifi": 1, "curfew": 3, "in-time": 3, "guest": 2,
        "visitor": 2, "accommodation": 3, "residential": 3, "air conditioning": 2, "ac": 1,
        "bus": 2, "transport": 2, "shuttle": 2, "wellness": 2, "doctor": 2, "medical": 1,
        "security": 1, "gym": 1, "canteen": 2, "cafeteria": 2, "triple sharing": 3,
        "night out": 3, "leave": 1, "atm": 1, "bank": 1,
    },
    "placements": {
        "placement": 3, "placements": 3, "placed": 3, "recruiter": 3, "recruiters": 3,
        "internship": 3, "internships": 3, "intern": 2, "job": 2, "jobs": 2, "offer": 2,
        "offers": 2, "ctc": 3, "package": 2, "lpa": 3, "salary": 2, "career": 2, "cdc": 3,
        "career services": 3, "finishing school": 3, "bfs": 3, "dream": 2, "ppo": 3,
        "company": 1, "companies": 1, "interview": 2, "resume": 2, "opt out": 2, "opt-out": 2,
        "debar": 1, "eligibility for placement": 3,
    },
    "policy": {
        "policy": 1, "refund": 3, "fee": 2, "fees": 2, "payment": 2, "withdraw": 2,
        "withdrawal": 2, "scholarship": 3, "scholarships": 3, "ragging": 3, "anti-ragging": 3,
        "harassment": 3, "icc": 3, "grievance": 3, "complaint": 2, "ombudsman": 3, "privacy": 3,
        "personal data": 3, "data": 1, "discrimination": 2, "posh": 3, "caution money": 3,
        "security deposit": 3, "cancellation": 2,
    },
}  # fmt: skip


def _tokenize_hits(question: str, words: dict[str, float]) -> float:
    q = question.lower()
    score = 0.0
    for kw, w in words.items():
        if re.search(r"(?<![a-z])" + re.escape(kw) + r"(?![a-z])", q):
            score += w
    return score


class KeywordClassifier:
    name = "keyword"

    def scores(self, question: str) -> dict[str, float]:
        return {d: _tokenize_hits(question, KEYWORDS[d]) for d in DOMAINS}

    def classify(self, question: str) -> str:
        scores = self.scores(question)
        best = max(scores, key=lambda d: scores[d])
        ranked = sorted(scores.values(), reverse=True)
        if ranked[0] == 0 or ranked[0] == ranked[1]:
            return "other"
        return best


def _norm(v: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


class EmbeddingClassifier:
    """k-nearest seed questions per label (mean of the top-3 similarities).

    Returns 'other' when nothing is close enough. kNN beat a single centroid per label on the
    dev split: domains like "policy" mix unrelated topics (fees, ragging, privacy), so their
    centroid sits far from every individual topic.
    """

    name = "embedding"

    def __init__(self, embeddings: Embeddings, min_similarity: float = 0.25, top: int = 3) -> None:
        self.embeddings = embeddings
        self.min_similarity = min_similarity
        self.top = top
        self.examples: dict[str, list[list[float]]] = {
            label: [_norm(v) for v in embeddings.embed_documents(seeds)]
            for label, seeds in SEEDS.items()
        }
        # kept for inspection / tests
        self.centroids: dict[str, list[float]] = {
            label: _norm([sum(col) / len(vecs) for col in zip(*vecs, strict=True)])
            for label, vecs in self.examples.items()
        }

    def scores(self, question: str) -> dict[str, float]:
        q = _norm(self.embeddings.embed_query(question))
        out = {}
        for label, vecs in self.examples.items():
            sims = sorted((_dot(q, v) for v in vecs), reverse=True)[: self.top]
            out[label] = sum(sims) / len(sims)
        return out

    def classify(self, question: str) -> str:
        scores = self.scores(question)
        best = max(scores, key=lambda d: scores[d])
        if scores[best] < self.min_similarity:
            return "other"
        return best


def make_classifier(kind: str, embeddings: Embeddings | None = None) -> IntentClassifier:
    if kind == "keyword":
        return KeywordClassifier()
    if kind == "embedding":
        if embeddings is None:
            raise ValueError("embedding classifier needs an embeddings model")
        return EmbeddingClassifier(embeddings)
    raise ValueError(f"unknown classifier {kind!r}")
