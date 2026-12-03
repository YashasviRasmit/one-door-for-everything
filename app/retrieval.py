"""Domain-filtered similarity search over the Chroma index."""

from __future__ import annotations

from dataclasses import dataclass

from langchain_chroma import Chroma


@dataclass(frozen=True)
class Passage:
    text: str
    source_id: str
    title: str
    url: str
    page: int  # 0 = web page (no page number)
    domain: str
    score: float  # cosine similarity, higher is better


def domain_filter(domain: str | None) -> dict[str, str] | None:
    """Chroma `where` filter for a predicted intent. 'other'/None searches every domain."""
    if domain is None or domain == "other":
        return None
    return {"domain": domain}


class Retriever:
    def __init__(self, store: Chroma) -> None:
        self.store = store

    def search(self, question: str, k: int, domain: str | None = None) -> list[Passage]:
        results = self.store.similarity_search_with_score(question, k=k, filter=domain_filter(domain))
        out: list[Passage] = []
        for doc, distance in results:
            m = doc.metadata
            out.append(
                Passage(
                    text=doc.page_content,
                    source_id=str(m.get("source_id", "")),
                    title=str(m.get("title", "")),
                    url=str(m.get("url", "")),
                    page=int(m.get("page", 0) or 0),
                    domain=str(m.get("domain", "")),
                    score=round(1.0 - float(distance), 4),  # cosine distance -> similarity
                )
            )
        return out
