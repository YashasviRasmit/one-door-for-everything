"""Load the manifest and turn PDFs / HTML / Markdown into LangChain Documents.

Every Document keeps `source_id`, `title`, `domain`, `url` and `page` (1-based for PDFs,
None for web pages) in its metadata so answers can cite exactly where text came from.
"""

from __future__ import annotations

import copy
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

import yaml
from bs4 import BeautifulSoup
from langchain_core.documents import Document
from pypdf import PdfReader

from app.config import DOMAINS


@dataclass(frozen=True)
class SourceDoc:
    id: str
    title: str
    domain: str
    url: str
    file: str
    fetched_at: str
    # Index only pages 1..max_page of a PDF (long curriculum books: the semester tables come
    # first, the course syllabi after). The whole PDF stays viewable; page numbers are unchanged.
    max_page: int | None = None


def load_manifest(path: Path) -> list[SourceDoc]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    docs: list[SourceDoc] = []
    seen: set[str] = set()
    for item in raw.get("documents", []):
        doc = SourceDoc(
            id=str(item["id"]),
            title=str(item["title"]),
            domain=str(item["domain"]),
            url=str(item["url"]),
            file=str(item["file"]),
            fetched_at=str(item.get("fetched_at", "")),
            max_page=int(item["max_page"]) if item.get("max_page") else None,
        )
        if doc.domain not in DOMAINS:
            raise ValueError(f"{doc.id}: unknown domain {doc.domain!r}")
        if doc.id in seen:
            raise ValueError(f"duplicate document id {doc.id!r}")
        seen.add(doc.id)
        docs.append(doc)
    return docs


_WS = re.compile(r"[ \t\r\f\v]+")
_BLANKS = re.compile(r"\n\s*\n+")


def clean_text(text: str) -> str:
    text = text.replace(" ", " ").replace("�", "-")
    text = _WS.sub(" ", text)
    text = "\n".join(line.strip() for line in text.splitlines())
    return _BLANKS.sub("\n\n", text).strip()


# Navigation chrome on the university site that is not part of the page content.
_NOISE_SELECTORS = [
    "script",
    "style",
    "noscript",
    "nav",
    "header",
    "footer",
    "form",
    "iframe",
    "svg",
    "[class*=breadcrumb]",
    "[class*=menu]",
    "[class*=sidebar]",
    "[class*=modal]",
    "[class*=popup]",
]


# Some pages (the school pages) put a stub in <main> and their content outside it. When <main>
# is this short and the rest of <body> holds far more text, the whole <body> is used instead.
_STUB_MAIN_CHARS = 200
_BODY_MIN_CHARS = 2000


def _strip_noise(root):
    for sel in _NOISE_SELECTORS:
        for el in root.select(sel):
            el.decompose()
    return root


def _extract(root) -> str:
    for br in root.find_all(["br"]):
        br.replace_with("\n")
    return clean_text(root.get_text("\n"))


def content_root(html: str):
    """The part of a page that holds its content, without site navigation, header and footer."""
    soup = BeautifulSoup(html, "lxml")
    root = soup.find("main") or soup.find("article")
    if root is None:
        return _strip_noise(soup.body or soup)
    _strip_noise(root)
    if len(_extract(copy.copy(root))) < _STUB_MAIN_CHARS:
        body = BeautifulSoup(html, "lxml")  # fresh tree: noise stripping mutates
        whole = _strip_noise(body.body or body)
        if len(_extract(copy.copy(whole))) >= _BODY_MIN_CHARS:
            return whole
    return root


def html_to_text(html: str) -> str:
    return _extract(content_root(html))


def linked_urls(html: str, base_url: str) -> list[str]:
    """Absolute URLs of the links in a page's content area (not its navigation or footer)."""
    urls = []
    for a in content_root(html).find_all("a", href=True):
        url = urljoin(base_url, a["href"].strip())
        if url not in urls:
            urls.append(url)
    return urls


def _base_meta(src: SourceDoc) -> dict[str, str]:
    return {"source_id": src.id, "title": src.title, "domain": src.domain, "url": src.url}


def _ocr_pages(pdf: Path) -> list[str]:
    """Per-page text from `<name>.ocr.json`, written by scripts/ocr_pdfs.py for scanned PDFs."""
    sidecar = pdf.with_suffix(".ocr.json")
    if not sidecar.exists():
        return []
    return [str(p) for p in json.loads(sidecar.read_text(encoding="utf-8")).get("pages", [])]


def load_document(src: SourceDoc, data_dir: Path) -> list[Document]:
    """Return one Document per PDF page, or one Document for an HTML/Markdown page."""
    path = data_dir / src.file
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(str(path))
        ocr = _ocr_pages(path)
        out: list[Document] = []
        for i, page in enumerate(reader.pages, start=1):
            if src.max_page is not None and i > src.max_page:
                break
            text = clean_text(page.extract_text() or "")
            if len(text) < 20 and i <= len(ocr):  # scanned page: use the OCR sidecar
                text = clean_text(ocr[i - 1])
            if len(text) < 20:  # blank / scanned page with no text layer
                continue
            out.append(Document(page_content=text, metadata={**_base_meta(src), "page": i}))
        return strip_repeated_lines(out, min_share=0.5)
    if suffix in {".html", ".htm"}:
        text = html_to_text(path.read_text(encoding="utf-8", errors="ignore"))
    elif suffix in {".md", ".txt"}:
        text = clean_text(path.read_text(encoding="utf-8", errors="ignore"))
    else:
        raise ValueError(f"unsupported file type: {path.name}")
    if not text:
        return []
    return [Document(page_content=text, metadata={**_base_meta(src), "page": 0})]


def strip_repeated_lines(
    docs: list[Document], min_share: float, max_count: int | None = None
) -> list[Document]:
    """Drop short lines that repeat across many documents/pages (letterheads, site menus).

    A line is boilerplate if it is under 120 characters and appears in at least `min_share`
    of `docs` (and in at least 3 of them). `max_count` caps that number, so that adding pages
    from other parts of a site does not let one section's menu through as content.
    """
    if len(docs) < 3:
        return docs
    counts: Counter[str] = Counter()
    for d in docs:
        counts.update({ln for ln in d.page_content.splitlines() if 0 < len(ln) < 120})
    limit = min_share * len(docs)
    if max_count is not None:
        limit = min(limit, max_count)
    limit = max(3, limit)
    noise = {ln for ln, n in counts.items() if n >= limit}
    out = []
    for d in docs:
        kept = [ln for ln in d.page_content.splitlines() if ln not in noise]
        text = clean_text("\n".join(kept))
        if len(text) >= 20:
            out.append(Document(page_content=text, metadata=d.metadata))
    return out


def load_all(manifest: Path, data_dir: Path) -> tuple[list[SourceDoc], list[Document]]:
    sources = load_manifest(manifest)
    pdf_pages: list[Document] = []
    web_pages: list[Document] = []
    for src in sources:
        docs = load_document(src, data_dir)
        (pdf_pages if src.file.lower().endswith(".pdf") else web_pages).extend(docs)
    # Site navigation repeated across web pages (e.g. "Campus Life", "Sports") is not content.
    # Capped at 7 pages: the threshold the first 23 pages had, so a menu shared by one section
    # of the site (about 15 residential-services pages) stays out of the content.
    web_pages = strip_repeated_lines(web_pages, min_share=0.3, max_count=7)
    return sources, pdf_pages + web_pages
