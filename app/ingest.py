"""Rebuild the vector index from data/sources.yaml.

Usage:  python -m app.ingest
"""

from __future__ import annotations

import json
from collections import Counter

from app.chunking import split_documents
from app.config import get_settings
from app.loader import load_all
from app.store import collection_name, rebuild


def main() -> dict[str, object]:
    settings = get_settings()
    sources, pages = load_all(settings.manifest_path, settings.data_dir)
    chunks = split_documents(pages, settings.chunk_size, settings.chunk_overlap)
    rebuild(settings, chunks)

    empty = sorted({s.id for s in sources} - {p.metadata["source_id"] for p in pages})
    summary: dict[str, object] = {
        "documents": len(sources),
        "documents_without_text": empty,
        "pages": len(pages),
        "chunks": len(chunks),
        "chunks_per_domain": dict(sorted(Counter(c.metadata["domain"] for c in chunks).items())),
        "embedding_model": settings.embedding_model_name,
        "collection": collection_name(settings),
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
    }
    stats_path = settings.chroma_dir / "index_stats.json"
    stats_path.parent.mkdir(parents=True, exist_ok=True)
    stats_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("Index rebuilt")
    for key, value in summary.items():
        print(f"  {key:22} {value}")
    return summary


if __name__ == "__main__":
    main()
