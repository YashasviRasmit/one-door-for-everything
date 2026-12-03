"""Evaluate the assistant on eval/questions.jsonl and write eval/results.json.

    python -m eval.run            # full evaluation (reports dev, held-out test, and all)
    python -m eval.run --tune     # sweep the score threshold on the DEV split only

Metrics
  intent accuracy       per classifier (keyword vs embedding), answerable + unanswerable questions
  retrieval hit@k       answerable questions: is any expected source among the top-k chunks?
  citation correctness  answerable questions: is the answer given AND does it cite an expected source?
  refusal accuracy      unanswerable questions: did the system decline instead of answering?
  false refusals        answerable questions that were declined
  latency               median / p95 of the full pipeline (ms)

Ablation: retrieval & answers WITHOUT the intent filter (search all domains) vs WITH it.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.intent import EmbeddingClassifier, KeywordClassifier
from app.llm import make_answerer
from app.pipeline import Assistant
from app.retrieval import Retriever
from app.store import get_embeddings, get_store

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "questions.jsonl"
RESULTS = HERE / "results.json"


@dataclass
class Q:
    id: str
    question: str
    expected_domain: str
    expected_source_ids: list[str]
    answerable: bool
    split: str


def load_questions(path: Path = QUESTIONS) -> list[Q]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            out.append(Q(**d))
    return out


def pct(n: int, d: int) -> float | None:
    return round(100 * n / d, 1) if d else None


def p95(xs: list[int]) -> int:
    if not xs:
        return 0
    xs = sorted(xs)
    return xs[min(len(xs) - 1, round(0.95 * (len(xs) - 1)))]


@dataclass
class Row:
    q: Q
    intent: dict[str, str] = field(default_factory=dict)
    hit: dict[str, bool] = field(default_factory=dict)
    status: dict[str, str] = field(default_factory=dict)
    cited: dict[str, list[str]] = field(default_factory=dict)
    top_score: dict[str, float] = field(default_factory=dict)
    latency: dict[str, int] = field(default_factory=dict)


CONFIGS = {
    "no_filter": "Search all domains (no classifier)",
    "keyword_filter": "Keyword classifier -> domain filter",
    "embedding_filter": "Embedding classifier -> domain filter",
    "oracle_filter": "True domain filter (upper bound)",
}


def evaluate(questions: list[Q]) -> list[Row]:
    settings = get_settings()
    emb = get_embeddings(settings)
    retriever = Retriever(get_store(settings, emb))
    answerer = make_answerer(settings, emb)
    classifiers = {"keyword": KeywordClassifier(), "embedding": EmbeddingClassifier(emb)}
    assistants = {
        name: Assistant(settings, retriever, emb, classifier=clf, answerer=answerer)
        for name, clf in classifiers.items()
    }

    class Oracle:
        name = "oracle"
        current = "other"

        def classify(self, _: str) -> str:
            return self.current

    oracle = Oracle()
    assistants["oracle"] = Assistant(settings, retriever, emb, classifier=oracle, answerer=answerer)

    rows: list[Row] = []
    for i, q in enumerate(questions, 1):
        row = Row(q)
        for name, clf in classifiers.items():
            row.intent[name] = clf.classify(q.question)
        oracle.current = q.expected_domain
        runs = {
            "no_filter": (assistants["embedding"], False),
            "keyword_filter": (assistants["keyword"], True),
            "embedding_filter": (assistants["embedding"], True),
            "oracle_filter": (assistants["oracle"], True),
        }
        for cfg, (assistant, use_filter) in runs.items():
            t0 = time.perf_counter()
            res = assistant.ask(q.question, use_filter=use_filter)
            row.latency[cfg] = int((time.perf_counter() - t0) * 1000)
            ids = [p.source_id for p in res.passages]
            row.hit[cfg] = bool(set(ids) & set(q.expected_source_ids))
            row.top_score[cfg] = res.passages[0].score if res.passages else 0.0
            row.status[cfg] = res.status
            row.cited[cfg] = [c.source_id for c in res.citations]
        rows.append(row)
        print(f"\r  evaluated {i}/{len(questions)}", end="", flush=True)
    print()
    return rows


def summarize(rows: list[Row]) -> dict[str, Any]:
    ans = [r for r in rows if r.q.answerable]
    unans = [r for r in rows if not r.q.answerable]
    out: dict[str, Any] = {
        "n_questions": len(rows),
        "n_answerable": len(ans),
        "n_unanswerable": len(unans),
        "intent_accuracy": {
            name: pct(sum(r.intent[name] == r.q.expected_domain for r in rows), len(rows))
            for name in ("keyword", "embedding")
        },
        "configs": {},
    }
    for cfg in CONFIGS:
        answered_ok = [
            r
            for r in ans
            if r.status[cfg] == "answered" and set(r.cited[cfg]) & set(r.q.expected_source_ids)
        ]
        lat = [r.latency[cfg] for r in rows]
        out["configs"][cfg] = {
            "label": CONFIGS[cfg],
            "hit_at_k": pct(sum(r.hit[cfg] for r in ans), len(ans)),
            "citation_correctness": pct(len(answered_ok), len(ans)),
            "refusal_accuracy": pct(sum(r.status[cfg] != "answered" for r in unans), len(unans)),
            "false_refusal_rate": pct(sum(r.status[cfg] != "answered" for r in ans), len(ans)),
            "latency_ms_median": int(statistics.median(lat)) if lat else 0,
            "latency_ms_p95": p95(lat),
        }
    base, best = out["configs"]["no_filter"], out["configs"]["embedding_filter"]
    out["ablation_with_minus_without"] = {
        k: (round(best[k] - base[k], 1) if best[k] is not None and base[k] is not None else None)
        for k in ("hit_at_k", "citation_correctness", "refusal_accuracy")
    }
    return out


def tune(rows: list[Row]) -> None:
    """Sweep the not-found threshold on the DEV split (never on the held-out test split)."""
    dev = [r for r in rows if r.q.split == "dev"]
    cfg = "embedding_filter"
    print(f"Threshold sweep on {len(dev)} dev questions ({cfg}):")
    print("  thr   answerable-kept  unanswerable-refused  balanced")
    best = (0.0, 0.0)
    for t in [x / 100 for x in range(10, 71, 2)]:
        a = [r for r in dev if r.q.answerable]
        u = [r for r in dev if not r.q.answerable]
        kept = sum(r.top_score[cfg] >= t for r in a) / max(len(a), 1)
        refused = sum(r.top_score[cfg] < t for r in u) / max(len(u), 1)
        bal = (kept + refused) / 2
        best = max(best, (bal, t))
        print(f"  {t:.2f}  {kept:15.2f}  {refused:20.2f}  {bal:8.3f}")
    print(f"Best balanced threshold on dev: {best[1]:.2f}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tune", action="store_true", help="sweep threshold on the dev split")
    args = parser.parse_args()

    settings = get_settings()
    questions = load_questions()
    if args.tune:
        settings.score_threshold = 0.0  # look at raw scores
    print(f"Evaluating {len(questions)} questions | embeddings={settings.embedding_model_name} "
          f"| llm={settings.llm_model_name} | k={settings.top_k} | threshold={settings.score_threshold}")
    rows = evaluate(questions)
    if args.tune:
        tune(rows)
        return

    results = {
        "settings": {
            "embedding_model": settings.embedding_model_name,
            "llm": settings.llm_model_name,
            "top_k": settings.top_k,
            "score_threshold": settings.score_threshold,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
        },
        "held_out_test": summarize([r for r in rows if r.q.split == "test"]),
        "dev": summarize([r for r in rows if r.q.split == "dev"]),
        "all": summarize(rows),
        "per_question": [
            {
                "id": r.q.id,
                "split": r.q.split,
                "answerable": r.q.answerable,
                "expected_domain": r.q.expected_domain,
                "intent": r.intent,
                "hit": r.hit,
                "status": r.status,
                "cited": r.cited,
                "top_score": r.top_score,
            }
            for r in rows
        ],
    }
    RESULTS.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print_table(results)
    print(f"\nSaved {RESULTS}")


def print_table(results: dict[str, Any]) -> None:
    for split in ("held_out_test", "all"):
        s = results[split]
        print(f"\n== {split} ({s['n_questions']} questions: {s['n_answerable']} answerable, "
              f"{s['n_unanswerable']} unanswerable)")
        print(f"Intent accuracy: keyword {s['intent_accuracy']['keyword']}% | "
              f"embedding {s['intent_accuracy']['embedding']}%")
        print(f"{'config':40} {'hit@k':>7} {'cite':>7} {'refuse':>7} {'falseref':>9} {'p50ms':>7} {'p95ms':>7}")
        for c in s["configs"].values():
            print(f"{c['label']:40} {c['hit_at_k']!s:>7} {c['citation_correctness']!s:>7} "
                  f"{c['refusal_accuracy']!s:>7} {c['false_refusal_rate']!s:>9} "
                  f"{c['latency_ms_median']:>7} {c['latency_ms_p95']:>7}")
        print(f"With classifier minus without: {s['ablation_with_minus_without']}")


if __name__ == "__main__":
    main()
