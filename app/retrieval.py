"""Similarity search over the Chroma index, routed by the predicted domain.

Two routing modes:
* hard - search only the predicted domain (Chroma `where` filter).
* soft - search everything, then re-rank with a small bonus for chunks in the predicted
         domain. A wrong or ambiguous prediction can no longer hide the right document
         (e.g. "hostel fee" lives in the policy fee-structure page).
`other` (or no prediction) always searches every domain without a bonus.

Optional hybrid re-ranking (`HYBRID_SEARCH=true`): the top vector candidates are re-ordered by
reciprocal rank fusion of their vector rank and their BM25 keyword rank. Embeddings blur exact
phrases ("engineering placements" vs pages that repeat "engineering" in every line); BM25 does not.

Optional cross-encoder re-ranking (`RERANKER_MODEL`): a model that reads the question and each
candidate passage together scores the pool, and that score orders the final top k.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace

from langchain_chroma import Chroma

from app.chunking import strip_header


@dataclass(frozen=True)
class Passage:
    text: str
    source_id: str
    title: str
    url: str
    page: int  # 0 = web page (no page number)
    domain: str
    score: float  # cosine similarity, higher is better (the raw score, before any bonus)
    chunk_id: str = ""
    rerank_score: float | None = None  # cross-encoder relevance, when a reranker is on


def domain_filter(domain: str | None) -> dict[str, str] | None:
    """Chroma `where` filter for a predicted intent. 'other'/None searches every domain."""
    if domain is None or domain == "other":
        return None
    return {"domain": domain}


def rerank(passages: list[Passage], domain: str | None, boost: float, k: int) -> list[Passage]:
    """Order by similarity + `boost` for the predicted domain; keep the best k, unique chunks."""
    seen: set[str] = set()
    unique = []
    for p in passages:
        key = p.chunk_id or f"{p.source_id}:{p.page}:{p.text[:40]}"
        if key not in seen:
            seen.add(key)
            unique.append(p)

    def ranked(p: Passage) -> float:
        routed = bool(domain) and domain != "other" and p.domain == domain
        return p.score + (boost if routed else 0.0)

    return sorted(unique, key=ranked, reverse=True)[:k]


_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    "a an and are as at be by can do does for from how i in is it my of on or should the to "
    "what when where which who whom why will with you your".split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


class BM25:
    """Okapi BM25 over a fixed set of documents (k1 = 1.5, b = 0.75, the usual defaults)."""

    def __init__(self, docs: dict[str, str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.tf = {i: Counter(tokenize(t)) for i, t in docs.items()}
        self.len = {i: sum(c.values()) for i, c in self.tf.items()}
        self.avg = (sum(self.len.values()) / len(self.len)) if self.len else 0.0
        df: Counter[str] = Counter()
        for c in self.tf.values():
            df.update(c.keys())
        n = len(self.tf)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query: str, doc_id: str) -> float:
        tf, length = self.tf.get(doc_id), self.len.get(doc_id, 0)
        if not tf:
            return 0.0
        total = 0.0
        for t in set(tokenize(query)):
            f = tf.get(t, 0)
            if f:
                norm = f + self.k1 * (1 - self.b + self.b * length / (self.avg or 1))
                total += self.idf.get(t, 0.0) * f * (self.k1 + 1) / norm
        return total


def rrf_fuse(rankings: list[list[str]], k: int = 60) -> list[str]:
    """Reciprocal rank fusion: sum of 1 / (k + rank) over the rankings; ties keep first order."""
    score: dict[str, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            score[item] = score.get(item, 0.0) + 1.0 / (k + rank)
    first = {item: i for i, item in enumerate(rankings[0])} if rankings else {}
    return sorted(score, key=lambda i: (-score[i], first.get(i, len(first))))


_CHUNK_ID = re.compile(r"(.+):p(\d+):c(\d+)")


def merge_overlap(a: str, b: str, max_overlap: int = 400) -> str:
    """Join two consecutive chunks, dropping the text they share (the splitter's overlap)."""
    for size in range(min(len(a), len(b), max_overlap), 9, -1):
        if a.endswith(b[:size]):
            return a + b[size:]
    return a + "\n" + b


# (question, passages) -> one relevance score per passage, higher is better.
Reranker = Callable[[str, list[str]], list[float]]


class Retriever:
    def __init__(self, store: Chroma, reranker: Reranker | None = None) -> None:
        self.store = store
        self.reranker = reranker
        self._bm25: BM25 | None = None

    def _keyword_index(self) -> BM25:
        if self._bm25 is None:
            got = self.store.get(include=["documents"])
            self._bm25 = BM25(dict(zip(got["ids"], got["documents"], strict=True)))
        return self._bm25

    def hybrid_search(self, question: str, k: int, pool: int = 20) -> list[Passage]:
        """Top `pool` vector candidates, re-ordered by RRF of vector rank and BM25 rank; best k.

        Scores stay the raw cosine similarities, so the refusal threshold (applied to the best
        vector score) behaves exactly as with plain vector search."""
        candidates = self._query(question, pool, None)
        if not candidates:
            return []
        bm25 = self._keyword_index()
        by_id = {p.chunk_id: p for p in candidates}
        vector_rank = list(by_id)
        keyword_rank = sorted(vector_rank, key=lambda i: -bm25.score(question, i))
        fused = rrf_fuse([vector_rank, keyword_rank])
        if self.reranker is not None:
            scores = self.reranker(question, [by_id[i].text for i in fused])
            for i, sc in zip(fused, scores, strict=True):
                by_id[i] = replace(by_id[i], rerank_score=round(sc, 4))
            order = sorted(range(len(fused)), key=lambda j: -scores[j])
            fused = [fused[j] for j in order]
        return [by_id[i] for i in fused[:k]]

    def _query(self, question: str, k: int, where: dict[str, str] | None) -> list[Passage]:
        results = self.store.similarity_search_with_score(question, k=k, filter=where)
        out: list[Passage] = []
        for doc, distance in results:
            m = doc.metadata
            out.append(
                Passage(
                    text=strip_header(doc.page_content),
                    source_id=str(m.get("source_id", "")),
                    title=str(m.get("title", "")),
                    url=str(m.get("url", "")),
                    page=int(m.get("page", 0) or 0),
                    domain=str(m.get("domain", "")),
                    score=round(1.0 - float(distance), 4),  # cosine distance -> similarity
                    chunk_id=str(m.get("chunk_id", "")),
                )
            )
        return out

    def expand(self, passages: list[Passage], n: int = 1) -> list[Passage]:
        """Append the next `n` chunks of the same document to each passage (text only; ranking,
        scores and citation targets are unchanged). Chunks already retrieved are not repeated."""
        have = {p.chunk_id for p in passages}
        out: list[Passage] = []
        for p in passages:
            text, cid = p.text, p.chunk_id
            for _ in range(n):
                nxt = self._next_chunk(cid)
                if nxt is None or nxt[0] in have:
                    break
                cid = nxt[0]
                text = merge_overlap(text, nxt[1])
            out.append(replace(p, text=text))
        return out

    def _next_chunk(self, chunk_id: str) -> tuple[str, str] | None:
        m = _CHUNK_ID.fullmatch(chunk_id)
        if not m:
            return None
        src, page, n = m.group(1), int(m.group(2)), int(m.group(3))
        candidates = [f"{src}:p{page}:c{n + 1}"] + ([f"{src}:p{page + 1}:c0"] if page else [])
        got = self.store.get(ids=candidates, include=["documents"])
        found = dict(zip(got["ids"], got["documents"], strict=True))
        for cid in candidates:
            if cid in found:
                return cid, strip_header(found[cid])
        return None

    def search(
        self,
        question: str,
        k: int,
        domain: str | None = None,
        mode: str = "hard",
        boost: float = 0.05,
    ) -> list[Passage]:
        where = domain_filter(domain)
        if where is None:
            return self._query(question, k, None)
        if mode == "hard":
            return self._query(question, k, where)
        # soft: candidates from everywhere plus the predicted domain, then re-rank
        pool = self._query(question, 3 * k, None) + self._query(question, k, where)
        return rerank(pool, domain, boost, k)
