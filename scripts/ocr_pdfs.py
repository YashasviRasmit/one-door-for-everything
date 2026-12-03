"""OCR scanned PDFs (no text layer) into a sidecar file the loader can read.

For data/raw/<name>.pdf this writes data/raw/<name>.ocr.json: {"pages": ["page 1 text", ...]}.
The loader uses the sidecar text for any page whose own text layer is empty, so page numbers
stay correct. OCR runs locally (RapidOCR / ONNX); nothing is sent to an external service.

    pip install rapidocr-onnxruntime pypdfium2
    python scripts/ocr_pdfs.py            # OCR every PDF in the manifest that lacks text
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def needs_ocr(pdf: Path) -> bool:
    from pypdf import PdfReader

    reader = PdfReader(str(pdf))
    empty = sum(len((p.extract_text() or "").strip()) < 20 for p in reader.pages)
    return empty > len(reader.pages) / 2


def ocr_pdf(pdf: Path) -> list[str]:
    import numpy as np
    import pypdfium2 as pdfium
    from rapidocr_onnxruntime import RapidOCR

    engine = RapidOCR()
    doc = pdfium.PdfDocument(str(pdf))
    pages: list[str] = []
    for i in range(len(doc)):
        image = np.asarray(doc[i].render(scale=2.0).to_pil().convert("RGB"))
        result, _ = engine(image)
        lines: list[tuple[float, float, str]] = []
        for box, text, _score in result or []:
            ys = [pt[1] for pt in box]
            xs = [pt[0] for pt in box]
            lines.append((sum(ys) / 4, min(xs), text))
        lines.sort(key=lambda t: (round(t[0] / 12), t[1]))  # top-to-bottom, then left-to-right
        out: list[str] = []
        last_row = None
        for y, _x, text in lines:
            row = round(y / 12)
            if last_row is not None and row == last_row:
                out[-1] += " " + text
            else:
                out.append(text)
            last_row = row
        pages.append("\n".join(out))
        print(f"  {pdf.name}: page {i + 1}/{len(doc)}", flush=True)
    return pages


def main() -> int:
    from app.loader import load_manifest

    data = ROOT / "data"
    for src in load_manifest(data / "sources.yaml"):
        pdf = data / src.file
        if pdf.suffix.lower() != ".pdf":
            continue
        sidecar = pdf.with_suffix(".ocr.json")
        if sidecar.exists() or not needs_ocr(pdf):
            continue
        print(f"OCR {pdf.name}")
        sidecar.write_text(
            json.dumps({"pages": ocr_pdf(pdf)}, ensure_ascii=False), encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
