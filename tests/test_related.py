from __future__ import annotations

from pathlib import Path

from app.loader import html_to_text, linked_urls
from app.related import rank, related_pdfs

PAGE = """<html><body>
<nav><a href="/menu.pdf">Menu</a></nav>
<main><h1>Examination Department</h1>
<p>Apply for re-evaluation with the <a href="/forms/re-evaluation.pdf">Re-evaluation Form</a>.</p>
<p>Rules are in the <a href="https://cdn.example.edu/manual.pdf">Examination Manual</a>.</p></main>
<footer><a href="/fee-refund.pdf">Fee Refund Policy</a></footer>
</body></html>"""

MANIFEST = """documents:
  - id: exam-page
    title: "Examination Department"
    domain: academics
    url: https://www.example.edu/exams/
    file: raw/exam-page.html
    fetched_at: 2026-12-05T00:00:00Z
  - id: re-eval
    title: "Re-evaluation Form"
    domain: academics
    url: https://www.example.edu/forms/re-evaluation.pdf
    file: raw/re-eval.pdf
    fetched_at: 2026-12-05T00:00:00Z
  - id: manual
    title: "Examination Manual"
    domain: academics
    url: https://cdn.example.edu/manual.pdf
    file: raw/manual.pdf
    fetched_at: 2026-12-05T00:00:00Z
  - id: refund
    title: "Fee Refund Policy"
    domain: policy
    url: https://www.example.edu/fee-refund.pdf
    file: raw/refund.pdf
    fetched_at: 2026-12-05T00:00:00Z
"""


def test_linked_urls_resolve_and_skip_navigation_and_footer() -> None:
    urls = linked_urls(PAGE, "https://www.example.edu/exams/")
    assert urls == [
        "https://www.example.edu/forms/re-evaluation.pdf",
        "https://cdn.example.edu/manual.pdf",
    ]


def test_related_pdfs_maps_pages_to_indexed_pdfs(tmp_path: Path) -> None:
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "exam-page.html").write_text(PAGE, encoding="utf-8")
    (tmp_path / "sources.yaml").write_text(MANIFEST, encoding="utf-8")
    related = related_pdfs(tmp_path / "sources.yaml", tmp_path)
    ids = [pid for pid, _, _ in related["exam-page"]]
    assert ids == ["re-eval", "manual"]  # the footer's fee refund link is not the page's own
    assert related["exam-page"][1][2] == "https://cdn.example.edu/manual.pdf"


def test_rank_puts_the_pdf_matching_the_question_first() -> None:
    pdfs = [("re-eval", "Re-evaluation Form", "u1"), ("manual", "Examination Manual", "u2")]
    assert rank(pdfs, "Where is the examination manual?")[0][0] == "manual"
    assert rank(pdfs, "unrelated words") == pdfs  # ties keep page order


def test_stub_main_falls_back_to_body_but_short_pages_stay_as_they_are() -> None:
    body = "<p>" + "School of Law faculty and programs. " * 80 + "</p>"
    stub = f"<html><body><main><p>Apply Now</p></main><section>{body}</section></body></html>"
    assert "School of Law faculty" in html_to_text(stub)
    short = "<html><body><main><p>GRIEVANCE DETAILS</p></main><p>Call us</p></body></html>"
    assert html_to_text(short) == "GRIEVANCE DETAILS"
