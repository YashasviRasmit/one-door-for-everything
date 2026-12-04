"""Map inline [n] markers in an answer to the passages they refer to."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from app.llm import split_sentences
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


_TOKEN = re.compile(r"[a-z0-9]+")
_ANSWER_SENT = re.compile(r"(?<=[.!?])\s+")
_STOP = set(
    "the and for are was were with that this from have has had not any can will shall may per "
    "also their they them its into than then there these those such which who what when where "
    "your you our all one".split()
)


def _terms(text: str) -> set[str]:
    return {
        w for w in _TOKEN.findall(_MARK.sub(" ", text.lower())) if len(w) > 2 and w not in _STOP
    }


def claims_for(answer: str, n: int) -> str:
    """The answer sentences that cite passage n (the whole answer if none can be isolated)."""
    parts = [s for s in _ANSWER_SENT.split(answer) if f"[{n}]" in s]
    return " ".join(parts) or answer


def best_snippet(passage: str, claim: str, limit: int = 240) -> str:
    """The passage sentence(s) that best support `claim`, so the snippet (and the viewer's
    highlight) shows the evidence rather than the start of the chunk. Falls back to the start."""
    sentences = [x for x in split_sentences(passage) if len(x) >= 20]
    want = _terms(claim)
    if not sentences or not want:
        return snippet(passage, limit)
    scored = [(len(want & _terms(x)), -len(x), i) for i, x in enumerate(sentences)]
    overlap, _, i = max(scored)
    if overlap < 2:
        return snippet(passage, limit)
    text = sentences[i]
    if len(text) < 120 and i + 1 < len(sentences):
        text = f"{text} {sentences[i + 1]}"
    return snippet(text, limit)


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
                    snippet=best_snippet(p.text, claims_for(answer, n)),
                    source_id=p.source_id,
                )
            )
    return out
