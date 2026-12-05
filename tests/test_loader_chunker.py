from __future__ import annotations

from pathlib import Path

import pytest
from langchain_core.documents import Document

from app.chunking import split_documents
from app.loader import SourceDoc, html_to_text, load_document, load_manifest

HTML = """<html><body>
<header><nav>Home | Admissions | Menu</nav></header>
<main>
  <div class="breadcrumb">Bennett University > Laundry</div>
  <h1>Laundry</h1>
  <p>The laundry counter is open 9:00 - 17:00 hours.</p>
  <script>var tracking = 1;</script>
  <ul class="sub-menu"><li>Clubs</li></ul>
  <p>A student may deposit up to ten garments a day.</p>
</main>
<footer>Copyright</footer>
</body></html>"""


def _minimal_pdf(pages: list[str]) -> bytes:
    """Build a tiny valid PDF with one line of text per page (no extra dependencies)."""
    objs: list[bytes] = []
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(len(pages)))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    font_id = 3 + 2 * len(pages)
    for i, text in enumerate(pages):
        content_id = 4 + 2 * i
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {content_id} 0 R "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode()
        )
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for n, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return bytes(out)


def _src(file: str, domain: str = "hostel") -> SourceDoc:
    return SourceDoc("doc1", "Doc One", domain, "https://example.edu/doc1", file, "2026-12-04")


def test_html_to_text_keeps_content_and_drops_chrome() -> None:
    text = html_to_text(HTML)
    assert "laundry counter is open" in text
    assert "ten garments" in text
    for noise in ["Admissions", "tracking", "Bennett University >", "Clubs", "Copyright"]:
        assert noise not in text


def test_load_html_document_metadata(tmp_path: Path) -> None:
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "doc1.html").write_text(HTML, encoding="utf-8")
    docs = load_document(_src("raw/doc1.html"), tmp_path)
    assert len(docs) == 1
    assert docs[0].metadata == {
        "source_id": "doc1",
        "title": "Doc One",
        "domain": "hostel",
        "url": "https://example.edu/doc1",
        "page": 0,
    }


def test_load_pdf_keeps_page_numbers(tmp_path: Path) -> None:
    (tmp_path / "doc.pdf").write_bytes(
        _minimal_pdf(
            ["Attendance must be at least seventy five percent", "Grades are on a ten point scale"]
        )
    )
    docs = load_document(_src("doc.pdf", "academics"), tmp_path)
    assert [d.metadata["page"] for d in docs] == [1, 2]
    assert "seventy five" in docs[0].page_content
    assert docs[1].metadata["url"] == "https://example.edu/doc1"


def test_max_page_indexes_only_the_first_pages(tmp_path: Path) -> None:
    (tmp_path / "book.pdf").write_bytes(
        _minimal_pdf(
            [
                "Semester I has seven courses",
                "Semester II has six courses",
                "Syllabus of unit one in detail",
            ]
        )
    )
    src = SourceDoc("b", "Book", "academics", "https://example.edu/b", "book.pdf", "", max_page=2)
    docs = load_document(src, tmp_path)
    assert [d.metadata["page"] for d in docs] == [1, 2]


def test_manifest_reads_max_page(tmp_path: Path) -> None:
    m = tmp_path / "m.yaml"
    m.write_text(
        "documents:\n"
        "  - {id: a, title: A, domain: academics, url: 'https://x', file: raw/a.pdf, max_page: 12}\n"
        "  - {id: b, title: B, domain: academics, url: 'https://y', file: raw/b.pdf}\n",
        encoding="utf-8",
    )
    assert [d.max_page for d in load_manifest(m)] == [12, None]


def test_load_markdown(tmp_path: Path) -> None:
    (tmp_path / "x.md").write_text("# Title\n\nSome   rules   here.", encoding="utf-8")
    docs = load_document(_src("x.md"), tmp_path)
    assert docs[0].page_content == "# Title\n\nSome rules here."


def test_manifest_validation(tmp_path: Path) -> None:
    good = tmp_path / "ok.yaml"
    good.write_text(
        "documents:\n  - {id: a, title: A, domain: policy, url: 'https://x', file: raw/a.html}\n",
        encoding="utf-8",
    )
    assert load_manifest(good)[0].domain == "policy"

    bad = tmp_path / "bad.yaml"
    bad.write_text(
        "documents:\n  - {id: a, title: A, domain: sports, url: 'https://x', file: raw/a.html}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unknown domain"):
        load_manifest(bad)

    dup = tmp_path / "dup.yaml"
    dup.write_text(
        "documents:\n"
        "  - {id: a, title: A, domain: policy, url: 'https://x', file: raw/a.html}\n"
        "  - {id: a, title: B, domain: policy, url: 'https://y', file: raw/b.html}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="duplicate"):
        load_manifest(dup)


def test_real_manifest_is_valid() -> None:
    root = Path(__file__).resolve().parents[1]
    docs = load_manifest(root / "data" / "sources.yaml")
    assert len(docs) >= 20
    assert {d.domain for d in docs} == {"academics", "hostel", "placements", "policy"}
    assert all(d.url.startswith("https://") for d in docs)


def test_chunker_respects_size_overlap_and_metadata() -> None:
    sentence = "Students must carry their identity card to every examination. "
    doc = Document(
        page_content=sentence * 60,
        metadata={
            "source_id": "exam",
            "title": "Exam",
            "domain": "academics",
            "url": "u",
            "page": 3,
        },
    )
    chunks = split_documents([doc], chunk_size=300, chunk_overlap=60)
    assert len(chunks) > 5
    header = "Exam (page 3)\n---\n"
    assert all(c.page_content.startswith(header) for c in chunks)
    assert all(len(c.page_content) - len(header) <= 300 for c in chunks)
    assert all(c.metadata["page"] == 3 and c.metadata["domain"] == "academics" for c in chunks)
    ids = [c.metadata["chunk_id"] for c in chunks]
    assert len(set(ids)) == len(ids)
    assert ids[0] == "exam:p3:c0"
    # consecutive chunks overlap
    assert chunks[0].page_content[-30:].strip()[:20] in chunks[1].page_content
    from app.chunking import strip_header

    assert strip_header(chunks[0].page_content).startswith("Students must carry")


def test_chunker_rejects_bad_overlap() -> None:
    with pytest.raises(ValueError):
        split_documents([], chunk_size=100, chunk_overlap=100)


def test_strip_repeated_lines_removes_letterheads() -> None:
    from app.loader import strip_repeated_lines

    head = "THE TIMES GROUP\nAddress: Plot No. 8-11, Greater Noida"
    docs = [
        Document(
            page_content=f"{head}\nUnique body text number {i} about placements.",
            metadata={"page": i},
        )
        for i in range(1, 6)
    ]
    out = strip_repeated_lines(docs, min_share=0.5)
    assert len(out) == 5
    assert all("TIMES GROUP" not in d.page_content for d in out)
    assert out[2].page_content == "Unique body text number 3 about placements."


def test_ocr_sidecar_used_for_scanned_pages(tmp_path: Path) -> None:
    import json

    (tmp_path / "scan.pdf").write_bytes(_minimal_pdf([" ", "Real text layer on page two here"]))
    (tmp_path / "scan.ocr.json").write_text(
        json.dumps({"pages": ["OCR text for the first scanned page", "ignored"]}), encoding="utf-8"
    )
    docs = load_document(_src("scan.pdf", "policy"), tmp_path)
    assert [d.metadata["page"] for d in docs] == [1, 2]
    assert docs[0].page_content == "OCR text for the first scanned page"
    assert docs[1].page_content.startswith("Real text layer")
