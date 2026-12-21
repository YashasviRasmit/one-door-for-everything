"""Evaluate the assistant on eval/questions.jsonl and write eval/results-<writer>.json.

    python -m eval.run            # full evaluation (held-out test, dev, and all)
    python -m eval.run --tune     # sweep routing boost and refusal threshold on the DEV split only

Metrics (k = TOP_K, default 4)
  intent accuracy       per classifier (keyword vs embedding), all questions
  hit@1 / hit@k / MRR   answerable questions: rank of the first chunk from an expected source
  citation correctness  answerable questions: answer given AND cites an expected source
  refusal accuracy      unanswerable questions: the system declined instead of answering
  false refusals        answerable questions that were declined
  latency               median / p95 of the full pipeline (ms)

Ablation: no routing (search every domain) vs routing by the predicted intent, both as a hard
filter and as a soft re-ranking bonus, plus the true domain as an upper bound.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.config import Settings, get_settings
from app.intent import EmbeddingClassifier, IntentClassifier, KeywordClassifier
from app.llm import Answerer, make_answerer
from app.pipeline import Assistant
from app.retrieval import Retriever
from app.store import get_embeddings, get_reranker, get_store

HERE = Path(__file__).resolve().parent
QUESTIONS = HERE / "questions.jsonl"
CACHE = HERE / ".llm_cache.json"


def results_path(settings: Settings) -> Path:
    """One results file per answer writer, e.g. results-extractive.json, results-gemini.json."""
    return HERE / f"results-{settings.resolved_llm_provider}.json"


class CachedAnswerer:
    """Disk cache + retry around an LLM answerer.

    Several configurations retrieve the same passages for a question, and re-runs repeat
    calls; the cache keeps quota use down. The original call's latency is stored, so cached
    answers still report a realistic latency (`last_cached_ms`).
    """

    def __init__(self, inner: Answerer, path: Path = CACHE, retries: int = 6) -> None:
        self.inner = inner
        self.name = inner.name
        self.path = path
        self.retries = retries
        self.cache: dict[str, dict[str, Any]] = (
            json.loads(path.read_text("utf-8")) if path.exists() else {}
        )
        self.calls = 0
        self.last_cached_ms = 0

    def _key(self, question: str, passages: list[Any]) -> str:
        blob = "\x1f".join([self.name, question, *(p.text for p in passages)])
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def answer(self, question: str, passages: list[Any]) -> str:
        key = self._key(question, passages)
        return str(self._cached(key, lambda: self.inner.answer(question, passages)))

    def rewrite(self, question: str) -> str | None:
        key = self._key("rewrite" + question, [])
        out = self._cached(key, lambda: self.inner.rewrite(question))
        return None if out is None else str(out)

    def _cached(self, key: str, call: Any) -> Any:
        if key in self.cache:
            self.last_cached_ms = int(self.cache[key]["ms"])
            return self.cache[key]["answer"]
        self.last_cached_ms = 0
        for attempt in range(self.retries):
            try:
                t0 = time.perf_counter()
                text = call()
                ms = int((time.perf_counter() - t0) * 1000)
                break
            except Exception as exc:  # noqa: BLE001 - rate limits / transient API errors
                if attempt == self.retries - 1:
                    raise
                wait = min(60, 5 * 2**attempt)
                print(f"\n  LLM error ({type(exc).__name__}); retrying in {wait}s", flush=True)
                time.sleep(wait)
        self.calls += 1
        self.cache[key] = {"answer": text, "ms": ms}
        self.path.write_text(json.dumps(self.cache), encoding="utf-8")
        return text


def make_eval_answerer(settings: Settings, emb: Any) -> Answerer:
    inner = make_answerer(settings, emb)
    return inner if settings.resolved_llm_provider == "extractive" else CachedAnswerer(inner)


@dataclass
class Q:
    id: str
    question: str
    expected_domain: str
    expected_source_ids: list[str]
    answerable: bool
    split: str


def load_questions(path: Path = QUESTIONS) -> list[Q]:
    return [Q(**json.loads(line)) for line in path.read_text("utf-8").splitlines() if line.strip()]


def pct(n: float, d: int) -> float | None:
    return round(100 * n / d, 1) if d else None


def p95(xs: list[int]) -> int:
    if not xs:
        return 0
    xs = sorted(xs)
    return xs[min(len(xs) - 1, round(0.95 * (len(xs) - 1)))]


class Oracle:
    """'Classifier' that returns the true domain: an upper bound for routing."""

    name = "oracle"

    def __init__(self) -> None:
        self.current = "other"

    def classify(self, _: str) -> str:
        return self.current


# config name -> (label, classifier key or None for no routing, routing mode)
CONFIGS: dict[str, tuple[str, str | None, str]] = {
    "no_routing": ("No routing (search all domains)", None, "hard"),
    "keyword_hard": ("Keyword intent, hard filter", "keyword", "hard"),
    "embedding_hard": ("Embedding intent, hard filter", "embedding", "hard"),
    "keyword_soft": ("Keyword intent, soft boost", "keyword", "soft"),
    "embedding_soft": ("Embedding intent, soft boost", "embedding", "soft"),
    "oracle_hard": ("True domain, hard filter (upper bound)", "oracle", "hard"),
    "oracle_soft": ("True domain, soft boost (upper bound)", "oracle", "soft"),
}


@dataclass
class Row:
    q: Q
    intent: dict[str, str] = field(default_factory=dict)
    rank: dict[str, int | None] = field(default_factory=dict)  # 1-based rank of first hit
    status: dict[str, str] = field(default_factory=dict)
    cited: dict[str, list[str]] = field(default_factory=dict)
    top_score: dict[str, float] = field(default_factory=dict)
    latency: dict[str, int] = field(default_factory=dict)


def first_hit(ids: list[str], expected: list[str]) -> int | None:
    for i, sid in enumerate(ids, 1):
        if sid in expected:
            return i
    return None


def build(settings: Settings) -> tuple[dict[str, IntentClassifier], dict[str, Assistant], Oracle]:
    emb = get_embeddings(settings)
    retriever = Retriever(get_store(settings, emb), get_reranker(settings))
    answerer = make_eval_answerer(settings, emb)
    oracle = Oracle()
    classifiers: dict[str, IntentClassifier] = {
        "keyword": KeywordClassifier(),
        "embedding": EmbeddingClassifier(emb),
        "oracle": oracle,
    }
    assistants: dict[str, Assistant] = {}
    for cfg, (_, clf, mode) in CONFIGS.items():
        s = settings.model_copy(update={"routing_mode": mode})
        # No silent extractive fallback here: an LLM failure must not count as an LLM answer.
        assistants[cfg] = Assistant(
            s,
            retriever,
            emb,
            classifier=classifiers[clf or "keyword"],
            answerer=answerer,
            llm_fallback=False,
        )
    return classifiers, assistants, oracle


def evaluate(questions: list[Q], settings: Settings) -> list[Row]:
    classifiers, assistants, oracle = build(settings)
    rows: list[Row] = []
    for i, q in enumerate(questions, 1):
        row = Row(q)
        oracle.current = q.expected_domain
        for name in ("keyword", "embedding"):
            row.intent[name] = classifiers[name].classify(q.question)
        for cfg, (_, clf, _mode) in CONFIGS.items():
            answerer = assistants[cfg].answerer
            if isinstance(answerer, CachedAnswerer):
                answerer.last_cached_ms = 0
            t0 = time.perf_counter()
            res = assistants[cfg].ask(q.question, use_filter=clf is not None)
            row.latency[cfg] = int((time.perf_counter() - t0) * 1000)
            if isinstance(answerer, CachedAnswerer):  # count the LLM time of a cached answer
                row.latency[cfg] += answerer.last_cached_ms
            row.rank[cfg] = first_hit([p.source_id for p in res.passages], q.expected_source_ids)
            row.top_score[cfg] = res.passages[0].score if res.passages else 0.0
            row.status[cfg] = res.status
            row.cited[cfg] = [c.source_id for c in res.citations]
        rows.append(row)
        print(f"\r  evaluated {i}/{len(questions)}", end="", flush=True)
    print()
    return rows


def summarize(rows: list[Row], headline: str) -> dict[str, Any]:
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
    for cfg, (label, _, _) in CONFIGS.items():
        cited_ok = sum(
            r.status[cfg] == "answered" and bool(set(r.cited[cfg]) & set(r.q.expected_source_ids))
            for r in ans
        )
        lat = [r.latency[cfg] for r in rows]
        mrr = sum(1 / r.rank[cfg] for r in ans if r.rank[cfg]) / len(ans) if ans else 0.0
        out["configs"][cfg] = {
            "label": label,
            "hit_at_1": pct(sum(r.rank[cfg] == 1 for r in ans), len(ans)),
            "hit_at_k": pct(sum(r.rank[cfg] is not None for r in ans), len(ans)),
            "mrr": round(mrr, 3),
            "citation_correctness": pct(cited_ok, len(ans)),
            "refusal_accuracy": pct(sum(r.status[cfg] != "answered" for r in unans), len(unans)),
            "false_refusal_rate": pct(sum(r.status[cfg] != "answered" for r in ans), len(ans)),
            "latency_ms_median": int(statistics.median(lat)) if lat else 0,
            "latency_ms_p95": p95(lat),
        }
    base, best = out["configs"]["no_routing"], out["configs"][headline]
    out["headline_config"] = headline
    out["ablation_with_minus_without"] = {
        k: round(best[k] - base[k], 3 if k == "mrr" else 1)
        for k in ("hit_at_1", "hit_at_k", "mrr", "citation_correctness", "refusal_accuracy")
        if best[k] is not None and base[k] is not None
    }
    return out


# ---------------------------------------------------------------------------------------
def tune(questions: list[Q], settings: Settings) -> None:
    """Sweep the soft-routing boost and the refusal threshold on the DEV split only."""
    dev = [q for q in questions if q.split == "dev"]
    ans = [q for q in dev if q.answerable]
    unans = [q for q in dev if not q.answerable]
    emb = get_embeddings(settings)
    retriever = Retriever(get_store(settings, emb), get_reranker(settings))
    clfs = {"keyword": KeywordClassifier(), "embedding": EmbeddingClassifier(emb)}
    k = settings.top_k
    print(f"Tuning on {len(dev)} dev questions ({len(ans)} answerable, {len(unans)} unanswerable)")
    for name, clf in clfs.items():
        acc = sum(clf.classify(q.question) == q.expected_domain for q in dev) / len(dev)
        print(f"  {name} intent accuracy on dev: {acc:.1%}")

    print("\nSoft-routing boost sweep (answerable dev questions): hit@1 / hit@k / MRR")
    intents = {n: {q.id: c.classify(q.question) for q in ans} for n, c in clfs.items()}
    for name in clfs:
        for boost in (0.0, 0.02, 0.04, 0.05, 0.06, 0.08, 0.10, 0.15, 1.0):
            ranks = []
            for q in ans:
                hits = retriever.search(q.question, k, intents[name][q.id], "soft", boost)
                ranks.append(first_hit([p.source_id for p in hits], q.expected_source_ids))
            h1 = sum(r == 1 for r in ranks) / len(ans)
            hk = sum(r is not None for r in ranks) / len(ans)
            mrr = sum(1 / r for r in ranks if r) / len(ans)
            print(f"  {name:9} boost={boost:<5} {h1:6.1%} {hk:6.1%} {mrr:6.3f}")

    # With an LLM writer, a question above the threshold can still be declined (NOT_FOUND),
    # so ask the LLM once per dev question with no threshold and combine both signals.
    llm_declines: dict[str, bool] = {}
    if settings.resolved_llm_provider != "extractive":
        print(f"\nAsking {settings.llm_model_name} each dev question once (threshold off)...")
        s0 = settings.model_copy(update={"score_threshold": 0.0})
        a = Assistant(
            s0, retriever, emb, KeywordClassifier(), make_eval_answerer(settings, emb), False
        )
        for q in dev:
            llm_declines[q.id] = a.ask(q.question, use_filter=False).status != "answered"

    print("\nRefusal threshold sweep (top similarity of retrieved chunks):")
    top = {q.id: (retriever.search(q.question, 1) or [None])[0] for q in dev}
    score = {qid: (p.score if p else 0.0) for qid, p in top.items()}

    def declined(q: Q, t: float) -> bool:
        return score[q.id] < t or llm_declines.get(q.id, False)

    print("  thr    kept(answerable)  refused(unanswerable)")
    for t in [x / 100 for x in range(0, 66, 3)]:
        kept = sum(not declined(q, t) for q in ans) / len(ans)
        refused = sum(declined(q, t) for q in unans) / max(len(unans), 1)
        print(f"  {t:.2f}   {kept:15.1%}  {refused:20.1%}")


def print_table(results: dict[str, Any]) -> None:
    for split in ("held_out_test", "all"):
        s = results[split]
        print(
            f"\n== {split}: {s['n_questions']} questions "
            f"({s['n_answerable']} answerable, {s['n_unanswerable']} unanswerable)"
        )
        ia = s["intent_accuracy"]
        print(f"Intent accuracy: keyword {ia['keyword']}% | embedding {ia['embedding']}%")
        hdr = ("config", "hit@1", "hit@k", "MRR", "cite", "refuse", "falseref", "p50ms", "p95ms")
        print(f"{hdr[0]:42}" + "".join(f"{h:>9}" for h in hdr[1:]))
        for c in s["configs"].values():
            vals = (
                c["hit_at_1"], c["hit_at_k"], c["mrr"], c["citation_correctness"],
                c["refusal_accuracy"], c["false_refusal_rate"],
                c["latency_ms_median"], c["latency_ms_p95"],
            )  # fmt: skip
            print(f"{c['label']:42}" + "".join(f"{v!s:>9}" for v in vals))
        print(f"{s['headline_config']} minus no_routing: {s['ablation_with_minus_without']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tune", action="store_true", help="sweep settings on the dev split")
    args = parser.parse_args()
    settings = get_settings()
    questions = load_questions()
    if args.tune:
        tune(questions, settings)
        return

    headline = f"{settings.classifier}_{settings.routing_mode}"
    print(
        f"Evaluating {len(questions)} questions | embeddings={settings.embedding_model_name} | "
        f"llm={settings.llm_model_name} | k={settings.top_k} | "
        f"threshold={settings.score_threshold} | boost={settings.domain_boost}"
    )
    rows = evaluate(questions, settings)
    results = {
        "settings": {
            "embedding_model": settings.embedding_model_name,
            "llm": settings.llm_model_name,
            "top_k": settings.top_k,
            "score_threshold": settings.score_threshold,
            "domain_boost": settings.domain_boost,
            "classifier": settings.classifier,
            "routing_mode": settings.routing_mode,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "hybrid_search": settings.hybrid_search,
            "neighbor_chunks": settings.neighbor_chunks,
        },
        "held_out_test": summarize([r for r in rows if r.q.split == "test"], headline),
        "dev": summarize([r for r in rows if r.q.split == "dev"], headline),
        "all": summarize(rows, headline),
        "per_question": [
            {
                "id": r.q.id,
                "split": r.q.split,
                "answerable": r.q.answerable,
                "expected_domain": r.q.expected_domain,
                "intent": r.intent,
                "rank": r.rank,
                "status": r.status,
                "cited": r.cited,
                "top_score": r.top_score,
            }
            for r in rows
        ],
    }
    out = results_path(settings)
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print_table(results)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
