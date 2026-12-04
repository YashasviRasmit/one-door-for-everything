"""Official PDFs that a cited web page links to.

When an answer cites a web page (say, the Examination Department page), the official PDF that
page links to (the Re-evaluation Form, the Examination Manual, ...) is usually what the student
needs. Every indexed web page is scanned for links, in its content area only (not the site
footer), to PDFs that are themselves indexed, so the UI can offer them in the built-in viewer.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from app.loader import linked_urls, load_manifest

_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"the", "and", "for", "of", "a", "an", "to", "in", "on", "at", "bu", "form", "forms"}


@lru_cache(maxsize=4)
def _related(
    manifest: Path, data_dir: Path, _mtime: float
) -> dict[str, list[tuple[str, str, str]]]:
    docs = load_manifest(manifest)
    pdf_by_url = {d.url: d for d in docs if d.file.lower().endswith(".pdf")}
    out: dict[str, list[tuple[str, str, str]]] = {}
    for d in docs:
        path = data_dir / d.file
        if path.suffix.lower() not in {".html", ".htm"} or not path.is_file():
            continue
        html = path.read_text(encoding="utf-8", errors="ignore")
        pdfs = [pdf_by_url[u] for u in linked_urls(html, d.url) if u in pdf_by_url]
        if pdfs:
            out[d.id] = [(p.id, p.title, p.url) for p in pdfs]
    return out


def related_pdfs(manifest: Path, data_dir: Path) -> dict[str, list[tuple[str, str, str]]]:
    """source id of a web page -> [(pdf source id, title, url)] for the indexed PDFs it links to."""
    mtime = manifest.stat().st_mtime if manifest.exists() else 0.0
    return _related(manifest, data_dir, mtime)


def rank(pdfs: list[tuple[str, str, str]], text: str) -> list[tuple[str, str, str]]:
    """Most relevant first: PDFs whose title shares the most words with `text`; ties keep order."""
    words = set(_WORD.findall(text.lower())) - _STOP

    def score(item: tuple[str, str, str]) -> int:
        return len((set(_WORD.findall(item[1].lower())) - _STOP) & words)

    return sorted(pdfs, key=score, reverse=True)
