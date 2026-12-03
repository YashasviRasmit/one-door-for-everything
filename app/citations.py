"""Map inline [n] markers in an answer to the passages they refer to."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from app.retrieval import Passage

_MARK = re.compile(r"\[(\d{1,2})\]")
_GROUP = re.compile(r"\[(\d{1,2}(?:\s*[,;]\s*\d{1,2})+)\]")


@dataclass(frozen=True)
class Citation:
    id: int
    title: str
    url: str
    page: int | None
    snippet: str
    source_id: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def snippet(text: str, limit: int = 240) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def cited_numbers(answer: str) -> list[int]:
    seen: list[int] = []
    for m in _MARK.finditer(answer):
        n = int(m.group(1))
        if n not in seen:
            seen.append(n)
    return seen


def split_grouped_markers(answer: str) -> str:
    """Rewrite grouped citations like [1, 2] (some LLMs write them) as [1][2]."""
    return _GROUP.sub(lambda m: "".join(f"[{n}]" for n in re.findall(r"\d+", m.group(1))), answer)


def strip_invalid_markers(answer: str, n_passages: int) -> str:
    """Remove [n] markers that do not point at a real passage (hallucinated citations).

    Grouped markers such as [1, 2] are first split into [1][2].
    """
    answer = split_grouped_markers(answer)
    return _MARK.sub(lambda m: m.group(0) if 1 <= int(m.group(1)) <= n_passages else "", answer)


def build_citations(answer: str, passages: list[Passage]) -> list[Citation]:
    out: list[Citation] = []
    for n in cited_numbers(answer):
        if 1 <= n <= len(passages):
            p = passages[n - 1]
            out.append(
                Citation(
                    id=n,
                    title=p.title,
                    url=p.url,
                    page=p.page or None,
                    snippet=snippet(p.text),
                    source_id=p.source_id,
                )
            )
    return out
