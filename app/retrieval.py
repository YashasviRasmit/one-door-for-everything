"""Similarity search over the Chroma index, routed by the predicted domain.

Two routing modes:
* hard - search only the predicted domain (Chroma `where` filter).
* soft - search everything, then re-rank with a small bonus for chunks in the predicted
         domain. A wrong or ambiguous prediction can no longer hide the right document
         (e.g. "hostel fee" lives in the policy fee-structure page).
`other` (or no prediction) always searches every domain without a bonus.
"""

from __future__ import annotations

import re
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


_CHUNK_ID = re.compile(r"(.+):p(\d+):c(\d+)")


def merge_overlap(a: str, b: str, max_overlap: int = 400) -> str:
    """Join two consecutive chunks, dropping the text they share (the splitter's overlap)."""
    for size in range(min(len(a), len(b), max_overlap), 9, -1):
        if a.endswith(b[:size]):
            return a + b[size:]
    return a + "\n" + b


class Retriever:
    def __init__(self, store: Chroma) -> None:
        self.store = store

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
